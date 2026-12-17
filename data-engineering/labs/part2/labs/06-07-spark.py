"""PySpark lead for Chapter 6 and independently checked CDC replay for Chapter 7."""
from contextlib import closing
from decimal import Decimal
import csv
import json
import os
from pathlib import Path

import psycopg2
from pyspark.sql import SparkSession, Window, functions as F
from pyspark.sql.types import DecimalType

host=os.environ['PGHOST']
db=os.environ['PGDATABASE']
if host!='127.0.0.1' or not db.startswith('df_colab_'):
    raise ValueError('Use the disposable Part II lab only.')
jar=str(Path(os.environ['DF_JDBC_JAR']).resolve(strict=True))
spark=(SparkSession.builder.master('local[2]').appName('DF2 Part II, Ch6–7')
       .config('spark.jars',jar).config('spark.driver.extraClassPath',jar)
       .config('spark.sql.session.timeZone','UTC').config('spark.sql.shuffle.partitions','4').getOrCreate())
spark.sparkContext.setLogLevel('WARN')
url=f"jdbc:postgresql://{host}:{os.environ['PGPORT']}/{db}"
props={'driver':'org.postgresql.Driver','user':os.environ['PGUSER'],
       'password':os.environ['PGPASSWORD'],'preferTimestampNTZ':'true'}


def read(query):
    return spark.read.jdbc(url,f'({query}) AS q',properties=props)


def ordered(df,*keys):
    return [tuple(r) for r in df.orderBy(*keys).collect()]


def stage_increment(df):
    assert df.schema['raw_total_amount'].dataType==DecimalType(12,2)
    with closing(psycopg2.connect()) as conn,conn,conn.cursor() as c:
        c.execute('TRUNCATE de_landing.order_increment')
    # Staging isn't publication. All rows go to a pre-typed disposable table.
    df.coalesce(1).write.jdbc(url,'de_landing.order_increment',mode='append',properties=props)


def publish(expected_status,expected_release):
    with closing(psycopg2.connect()) as conn,conn,conn.cursor() as c:
        c.execute("CALL de_ops.ch06_publish(timestamp '2025-11-05 08:00',7)")
        c.execute("SELECT decision FROM de_ops.ch06_publish_attempt ORDER BY attempt_no DESC LIMIT 1")
        assert c.fetchone()==(expected_status,)
        c.execute("SELECT release_through FROM de_ops.source_cursor WHERE source_name='orders_training'")
        assert c.fetchone()==(expected_release,)


def main():
    evidence={}
    try:
        checkpoint=read("select created_through,release_through from de_ops.source_cursor where source_name='orders_training'").first()
        assert checkpoint['release_through']==3,'Restore only the disposable Chapter 6 state before testing.'
        # Source pushdown: scan only the sealed cohort visible by the second release cutoff.
        visible=read("""select * from de_ops.ch06_sealed_source
                        where release_seq<=7 and lab_created_at<=timestamp '2025-11-05 08:00'""")
        cursor=F.lit(str(checkpoint['created_through'])).cast('timestamp_ntz')
        naive=visible.where(F.col('lab_created_at')>cursor)
        overlap=visible.where(F.col('lab_created_at')>=cursor-F.expr('INTERVAL 1 DAY'))
        assert ordered(naive.select('receipt_id'),'receipt_id')==[('r7',)]
        control=read("select * from de_ops.ch06_expected(timestamp '2025-11-05 08:00',7)")
        assert ordered(overlap,'receipt_id')==ordered(control,'receipt_id')
        stage_increment(overlap.where(F.col('receipt_id')!='r4'))
        publish('HELD',3)
        stage_increment(overlap)
        publish('PUBLISHED',7)
        found=read("select receipt_id from de_serving.ch06_published_receipts")
        outliers=visible.select('receipt_id').join(found,'receipt_id','left_anti')
        assert ordered(outliers,'receipt_id')==[('r6',)]
        assert ordered(outliers,'receipt_id')==ordered(read("select receipt_id from de_ops.ch06_outside_window"),'receipt_id')
        evidence['ch06']={'strict_ids':['r7'],'overlap_ids':[r[0] for r in ordered(overlap.select('receipt_id'),'receipt_id')],
                          'outside_ids':['r6'],'held_cursor':3,'published_cursor':7}

        prior=read("select order_id,amount from de_staging.ch07_prior_orders")
        fields=['source_seq','event_id','op','order_id','old_amount','new_amount']
        events=read("select receipt_no,source_seq,event_id,op,order_id,old_amount,new_amount from de_ops.ch07_events")
        csv_file=Path(__file__).resolve().parents[1]/'fixtures/DF2-CH07-order-events-v1.0.csv'
        with csv_file.open(newline='') as f:
            evidence_rows=[(int(x['receipt_no']),int(x['source_seq']),x['event_id'],x['op'],int(x['order_id']),
                            Decimal(x['old_amount']) if x['old_amount'] else None,
                            Decimal(x['new_amount']) if x['new_amount'] else None) for x in csv.DictReader(f)]
        assert ordered(events,['receipt_no'])==evidence_rows,'Embedded notebook fixture differs from the versioned file'
        distinct=events.select(*fields).distinct()
        assert distinct.count()==3
        assert not distinct.groupBy('source_seq').count().where('count<>1').take(1)
        assert not distinct.groupBy('event_id').count().where('count<>1').take(1)
        assert ordered(distinct.select('source_seq'),'source_seq')==[(1,),(2,),(3,)]
        chain=Window.partitionBy('order_id').orderBy('source_seq')
        decorated=(distinct.join(prior.withColumnRenamed('amount','prior_amount'),'order_id','left')
                   .withColumn('i',F.row_number().over(chain))
                   .withColumn('previous_value',F.when(F.col('i')==1,F.col('prior_amount'))
                               .otherwise(F.lag('new_amount').over(chain))))
        assert not decorated.where(~F.col('previous_value').eqNullSafe(F.col('old_amount'))).take(1)
        assert not decorated.where(
            ((F.col('op')=='I')&(F.col('old_amount').isNotNull()|F.col('new_amount').isNull())) |
            ((F.col('op')=='U')&(F.col('old_amount').isNull()|F.col('new_amount').isNull())) |
            ((F.col('op')=='D')&(F.col('old_amount').isNull()|F.col('new_amount').isNotNull()))
        ).take(1)
        terminal=(distinct.withColumn('last',F.row_number().over(Window.partitionBy('order_id').orderBy(F.desc('source_seq'))))
                  .where('last=1'))
        before_unaffected=prior.join(terminal.select('order_id'),'order_id','left_anti')
        final=before_unaffected.unionByName(terminal.where("op!='D'").select('order_id',F.col('new_amount').alias('amount')))
        with closing(psycopg2.connect()) as conn,conn,conn.cursor() as c:
            c.execute('CALL de_ops.ch07_apply(); CALL de_ops.ch07_apply()')
        assert ordered(final,'order_id')==[(501,Decimal('11.50')),(503,Decimal('30.00'))]
        assert ordered(final,'order_id')==ordered(read("select order_id,amount from de_staging.ch07_current_orders"),'order_id')
        evidence['ch07']={'start_keys':[501,502],'final':[[k,str(v)] for k,v in ordered(final,'order_id')],
                          'unique_events':3,'deleted_key_absent_on_replay':502}
    finally:
        spark.stop()
    print(json.dumps(evidence,indent=2))


if __name__=='__main__':
    main()
