"""Bounded Structured Streaming replay and independent PostgreSQL alert check."""
from argparse import ArgumentParser
from contextlib import closing
import csv
from itertools import islice
import json
import os
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_values
from pyspark.sql import SparkSession, Window, functions as F

TYPES='device_id string, reading_ts timestamp, temp double, unit string, received_ts timestamp, device_type string, target double'


def timestamp_text(name):
    return F.date_format(name,"yyyy-MM-dd'T'HH:mm:ssXXX").alias(name)


def main():
    p=ArgumentParser()
    p.add_argument('csv_folder',type=Path)
    p.add_argument('new_output',type=Path)
    a=p.parse_args()
    if os.environ.get('DF2_TRAINING_DB')!='yes':
        p.error('Use the disposable lab session')
    cohort={f'TMP-{i:04d}' for i in range(1,6)}
    a.new_output.mkdir(exist_ok=False)
    incoming=a.new_output/'incoming'
    incoming.mkdir()
    with (a.csv_folder/'devices.csv').open(newline='') as f:
        devices={r['device_id']:r for r in csv.DictReader(f) if r['device_id'] in cohort}
    def rows():
        with (a.csv_folder/'sensor_readings.csv').open(newline='') as f:
            for r in csv.DictReader(f):
                k=r['device_id']
                if k in devices:
                    d=devices[k]
                    yield (k,r['reading_ts'],float(r['temperature']),r['temp_unit'],r['received_ts'],
                           d['device_type'],float(d['target_temp_c']))
    columns=['device_id','reading_ts','temp','unit','received_ts','device_type','target']
    with closing(psycopg2.connect('')) as conn,conn,conn.cursor() as cur:
        cur.execute(Path(__file__).with_name('ch20_freezer.sql').read_text())
        expected_rows=0
        source=rows()
        for i in range(200):
            chunk=list(islice(source,3000))
            if not chunk:
                break
            expected_rows+=len(chunk)
            with (incoming/f'received-{i:03d}.jsonl').open('w') as out:
                for r in chunk:
                    out.write(json.dumps(dict(zip(columns,r)))+'\n')
            execute_values(cur,'INSERT INTO de_ops.ch20_input VALUES %s',chunk)
        assert not next(source,None)
        cur.execute('SELECT disposition,count(*) FROM de_ops.ch20_classified GROUP BY disposition ORDER BY disposition')
        sql_counts=cur.fetchall()
        assert sum(n for _,n in sql_counts)==expected_rows
        cur.execute('''
          SELECT device_id,to_char(streak_start AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS"Z"'),
                 to_char(confirmed_at AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS"Z"')
          FROM de_ops.ch20_sql_alerts ORDER BY device_id,streak_start
        ''')
        expected=cur.fetchall()
    spark=(SparkSession.builder.appName('DF2 Ch20').config('spark.ui.enabled','false')
           .config('spark.sql.session.timeZone','UTC').config('spark.sql.shuffle.partitions','2').getOrCreate())
    try:
        source=(spark.readStream.schema(TYPES).option('maxFilesPerTrigger',1).json(str(incoming)))
        lag=F.col('received_ts').cast('long')-F.col('reading_ts').cast('long')
        classified=source.withColumn('disposition',
            F.when(lag<0,'CLOCK_INVERSION').when(lag>1800,'LATE')
             .when((F.col('temp')==-999)|(~F.col('unit').isin('C','F')),'INVALID_READING').otherwise('ACCEPT'))
        landing=a.new_output/'classified'
        def run():
            q=(classified.writeStream.format('parquet').option('path',str(landing))
              .option('checkpointLocation',str(a.new_output/'checkpoint')).trigger(availableNow=True).start())
            q.awaitTermination()
        run()
        run()  # same source and checkpoint, no newly appended files
        bounded=spark.read.parquet(str(landing))
        counts=[tuple(r) for r in bounded.groupBy('disposition').count().orderBy('disposition').collect()]
        assert counts==sql_counts,(counts,sql_counts)
        c=F.when(F.col('unit')=='F',(F.col('temp')-32)*5/9).otherwise(F.col('temp'))
        warm=(bounded.where((F.col('disposition')=='ACCEPT')&(F.col('device_type')=='freezer')&
                            (c>F.col('target')+7)).select('device_id','reading_ts').distinct())
        sort=Window.partitionBy('device_id').orderBy('reading_ts')
        streak=warm.withColumn('run',F.col('reading_ts').cast('long')-F.row_number().over(sort)*900)
        alerts=(streak.groupBy('device_id','run').agg(F.min('reading_ts').alias('streak_start'),F.count('*').alias('n'))
                .where('n>=4').withColumn('confirmed_at',F.expr('streak_start + INTERVAL 45 MINUTES')))
        found=[tuple(r) for r in alerts.select('device_id',timestamp_text('streak_start'),timestamp_text('confirmed_at'))
               .orderBy('device_id','streak_start').collect()]
        assert found==expected==[('TMP-0001','2025-10-31T04:30:00Z','2025-10-31T05:15:00Z')],(found,expected)
    finally:
        spark.stop()
    with closing(psycopg2.connect('')) as conn,conn,conn.cursor() as cur:
        for _ in range(2):
            execute_values(cur,'INSERT INTO de_ops.freezer_alerts VALUES %s ON CONFLICT DO NOTHING',found)
        cur.execute('SELECT count(*) FROM de_ops.freezer_alerts')
        assert cur.fetchone()==(1,)
    print(json.dumps({'accepted_and_held':sql_counts,'alerts':found,'total':expected_rows}))
    print('PASS: file repeat preserved counts, cold-chain incident matched SQL, no duplicate alerts')
if __name__=='__main__':
    main()
