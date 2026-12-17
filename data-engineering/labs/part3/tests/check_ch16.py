"""Check monitor decisions against an explicit lab calendar after Chapter 15."""
from contextlib import closing
import csv
from datetime import date
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_values
from pyspark.sql import SparkSession, functions as F

BASE=Path(__file__).resolve().parents[1]
FIXTURE=BASE/'fixtures/ch16-days.csv'


def main():
    with FIXTURE.open(newline='') as handle:
        records=list(csv.DictReader(handle))
    expected=[(date.fromisoformat(r['business_date']),r['expected']) for r in records]
    observations=[(date.fromisoformat(r['business_date']),r['producer_closed']=='true',
                 int(r['producer_count']),r['run_recorded']=='true',r['checks_passed']=='true',
                 int(r['served_rows'])) for r in records]
    with closing(psycopg2.connect('')) as conn:
        with conn,conn.cursor() as cur:
            cur.execute((BASE/'labs/16-delivery-health.sql').read_text())
            # Verify the first day's ticket against the actual practice release and lab evidence.
            cur.execute('''
                SELECT count(*) FROM de_ops.ch14_pointer p
                JOIN de_ops.ch14_serving USING (run_id)
                WHERE p.run_id='ch15-cli' AND p.business_date='2025-11-04'
            ''')
            assert cur.fetchone()==(100,)
            cur.execute("SELECT count(*) FROM de_ops.test_results WHERE status='PASS' AND run_id='ch15-decimal-v1'")
            assert cur.fetchone()==(2,)
            execute_values(cur,'''
               INSERT INTO de_ops.ch16_observations VALUES %s ON CONFLICT DO NOTHING
            ''',observations)
            cur.execute('SELECT business_date,outcome FROM de_ops.delivery_health ORDER BY business_date')
            sql=cur.fetchall()
            assert sql==expected,sql
            cur.execute("CALL de_ops.ch16_record_alerts('2025-11-10T00:00:00+00:00');")
            cur.execute("CALL de_ops.ch16_record_alerts('2025-11-10T00:05:00+00:00');")
            cur.execute('SELECT business_date,reason FROM de_ops.alerts ORDER BY business_date')
            noted=cur.fetchall()
            assert noted==[r for r in expected if r[1] in {'MISSING_RUN','SHORT_BATCH','CHECK_FAILED'}],noted
    spark=SparkSession.builder.appName('DF2 Ch16').config('spark.ui.enabled','false').getOrCreate()
    try:
        source=spark.read.csv(str(FIXTURE),header=True,schema=(
            'business_date date,producer_closed boolean,producer_count long,'
            'run_recorded boolean,checks_passed boolean,served_rows long,expected string'))
        outcomes=source.select('business_date',
          F.when(~F.col('producer_closed'),'AWAITING_SOURCE')
           .when(~F.col('run_recorded'),'MISSING_RUN')
           .when(~F.col('checks_passed'),'CHECK_FAILED')
           .when(F.col('served_rows')<F.col('producer_count'),'SHORT_BATCH')
           .when(F.col('served_rows')>F.col('producer_count'),'EXCESS_ROWS')
           .when(F.col('producer_count')==0,'VERIFIED_EMPTY')
           .otherwise('COMPLETE').alias('outcome')).orderBy('business_date')
        assert [tuple(r) for r in outcomes.collect()]==expected
        outcomes.show(truncate=False)
    finally:
        spark.stop()
    print('PASS: six SQL/Spark states matched, three alerts, retry added none.')


if __name__=='__main__':
    main()
