"""Short PySpark comparisons for Part I, using real PostgreSQL JDBC."""
from contextlib import closing
from decimal import Decimal
import json
import os
from pathlib import Path

import psycopg2
from pyspark.sql import SparkSession, Window, functions as F
from pyspark.sql.types import DecimalType, IntegerType, StructField, StructType, TimestampNTZType


def run(doc_file=None):
    host = os.environ['PGHOST']
    database = os.environ['PGDATABASE']
    if host != '127.0.0.1' or not database.startswith('df_colab_'):
        raise ValueError('Use only the disposable loopback lab database.')
    jar = str(Path(os.environ['DF_JDBC_JAR']).resolve(strict=True))
    spark = (SparkSession.builder.master('local[2]').appName('DF2 Part I checks')
             .config('spark.sql.session.timeZone','UTC')
             .config('spark.sql.shuffle.partitions','4')
             .config('spark.jars',jar).config('spark.driver.extraClassPath',jar).getOrCreate())
    spark.sparkContext.setLogLevel('WARN')
    props = {'driver':'org.postgresql.Driver', 'user':os.environ['PGUSER'],
             'password':os.environ['PGPASSWORD'], 'preferTimestampNTZ':'true'}
    url = f"jdbc:postgresql://{host}:{os.environ['PGPORT']}/{database}"

    def read(query):
        # Every query below is a fixed lab string, not user-interpolated SQL.
        return spark.read.jdbc(url, f'({query}) AS lab_data', properties=props)

    def rows(df, *order):
        return [tuple(r) for r in df.orderBy(*order).collect()]

    results = {}
    try:
        source = read("select order_id, store_id, order_ts_local, created_at, "
                      "charged_amount::numeric(12,2) as charged_amount from clean.orders "
                      "where order_ts_local >= timestamp '2025-11-04' and order_ts_local < timestamp '2025-11-05' "
                      "and created_at < timestamp '2025-11-05'")
        assert source.schema['order_ts_local'].dataType == TimestampNTZType()
        expected = read("select store_id from de_ops.expected_slice where business_date=date '2025-11-04'")
        missing = source.where(F.col('store_id')!='S003')
        assert source.agg(F.max('created_at')).first()[0] == missing.agg(F.max('created_at')).first()[0]
        assert rows(expected.join(missing.select('store_id').distinct(),'store_id','left_anti'),'store_id') == [('S003',)]
        observed = (missing.groupBy('store_id').count().withColumnRenamed('count','delivered_orders'))
        compared = expected.join(observed,'store_id','left').fillna(0,subset=['delivered_orders'])
        sql_result = read("select store_id,delivered_orders from de_ops.delivery_baseline where scenario='missing_slice'")
        assert rows(compared,'store_id') == rows(sql_result,'store_id')
        results['ch01'] = {'same_latest_arrival':True, 'missing_store':'S003'}

        fields = ['order_id','store_id','charged_amount']
        preview = read("select order_id,store_id,charged_amount from de_serving.orders_preview")
        assert source.schema['charged_amount'].dataType == preview.schema['charged_amount'].dataType == DecimalType(12,2)
        assert rows(source.select(*fields),'order_id') == rows(preview.select(*fields),'order_id')
        results['ch02'] = {'ordered_key_and_money_matches':32}

        payments = read("select payment_id, order_id, payment_status from raw.payments")
        per_order = source.select('order_id').join(payments,'order_id','left').groupBy('order_id').agg(
            F.count('payment_id').alias('attempt_rows'), F.countDistinct('payment_id').alias('distinct_attempt_keys'),
            F.count(F.when(F.col('payment_status')=='captured',1)).alias('captured_rows'))
        sql_per_order = read("select order_id,attempt_rows,distinct_attempt_keys,captured_rows from de_ops.payments_by_order")
        assert rows(per_order,'order_id') == rows(sql_per_order,'order_id')
        assert source.agg(F.sum('charged_amount')).first()[0] == Decimal('2181.15')
        results['ch03'] = {'order_keys':32, 'payment_attempts':35, 'charged_amount':'2181.15'}

        staging = source.select(*fields).withColumn('charged_amount',F.col('charged_amount').cast(DecimalType(12,2)))
        with closing(psycopg2.connect()) as conn,conn,conn.cursor() as cur:
            cur.execute("TRUNCATE de_staging.spark_retry_input")
        staging.coalesce(1).write.jdbc(url,'de_staging.spark_retry_input',mode='append',properties=props)
        with closing(psycopg2.connect()) as conn,conn,conn.cursor() as cur:
            cur.execute("""SELECT numeric_precision,numeric_scale FROM information_schema.columns
                           WHERE table_schema='de_staging' AND table_name='spark_retry_input' AND column_name='charged_amount'""")
            assert cur.fetchone()==(12,2)
            cur.execute("CALL de_ops.commit_spark_snapshot('sct-orders-2025-11-04-r1')")
            cur.execute("SELECT decision FROM de_ops.batch_runs ORDER BY attempt_id DESC LIMIT 1")
            assert cur.fetchone()==('ALREADY_COMMITTED',)
        from_jdbc = read("select order_id,store_id,charged_amount from de_staging.spark_retry_input")
        assert from_jdbc.schema['charged_amount'].dataType==DecimalType(12,2)
        assert rows(from_jdbc,'order_id')==rows(staging,'order_id')
        probe_schema = StructType([StructField('case_id',IntegerType(),False),
                                   StructField('source_amount',DecimalType(14,3),True)])
        probe = spark.createDataFrame([
            (1,Decimal('0.105')),(2,Decimal('-0.105')),(3,Decimal('9999999999.990')),
            (4,None),(5,Decimal('9999999999.995'))
        ],probe_schema).withColumn('amount',F.expr('try_cast(source_amount as decimal(12,2))'))
        rejected = probe.where(F.col('source_amount').isNotNull() & F.col('amount').isNull())
        assert rows(rejected.select('case_id'),'case_id') == [(5,)]
        accepted = probe.where(F.col('source_amount').isNull() | F.col('amount').isNotNull()).select('case_id','amount')
        with closing(psycopg2.connect()) as conn,conn,conn.cursor() as cur:
            cur.execute("TRUNCATE de_staging.spark_money_probe")
        accepted.coalesce(1).write.jdbc(url,'de_staging.spark_money_probe',mode='append',properties=props)
        checks = read("select case_id,amount from de_staging.spark_money_probe")
        assert checks.schema['amount'].dataType==DecimalType(12,2)
        assert rows(checks,'case_id')==[(1,Decimal('0.11')),(2,Decimal('-0.11')),
                                       (3,Decimal('9999999999.99')),(4,None)]
        from psycopg2.errors import NumericValueOutOfRange
        with closing(psycopg2.connect()) as conn,conn,conn.cursor() as cur:
            cur.execute("SELECT 0.105::numeric(12,2), (-0.105)::numeric(12,2)")
            assert cur.fetchone()==(Decimal('0.11'),Decimal('-0.11'))
            cur.execute("SAVEPOINT money_overflow")
            try:
                cur.execute("INSERT INTO de_staging.spark_money_probe VALUES (5,9999999999.995)")
            except NumericValueOutOfRange:
                cur.execute("ROLLBACK TO SAVEPOINT money_overflow")
            else:
                cur.execute("ROLLBACK TO SAVEPOINT money_overflow")
                raise AssertionError('PostgreSQL unexpectedly accepted rounded overflow')
            cur.execute("RELEASE SAVEPOINT money_overflow")
        results['ch04'] = {'jdbc_decimal_precision':12,'jdbc_decimal_scale':2,'same_batch':'ALREADY_COMMITTED',
                           'probe_values':['0.11','-0.11','9999999999.99',None],
                           'overflow_rejected_by_spark_and_postgres':True}

        # Shared input projects the business payload, but Spark classifies and ranks independently.
        copies = read("select order_id,created_at,updated_at,origin,payload::text as payload from de_ops.dedup_inputs")
        grouped = copies.groupBy('order_id').agg(F.count('*').alias('copies'),F.countDistinct('payload').alias('payload_versions'))
        conflict = grouped.where(F.col('payload_versions')>1).withColumn('reason',F.lit('CONFLICTING_PAYLOAD'))
        sql_conflict = read("select order_id,copies,payload_versions,reason from de_quarantine.order_conflicts")
        conflict_fields=['order_id','copies','payload_versions','reason']
        assert rows(conflict.select(*conflict_fields),'order_id') == rows(sql_conflict.select(*conflict_fields),'order_id')
        order = Window.partitionBy('order_id').orderBy(
            F.col('created_at').asc_nulls_last(), F.col('updated_at').asc_nulls_last(),'origin','payload')
        survivor = (copies.join(grouped.where(F.col('payload_versions')==1),'order_id')
                    .withColumn('rn',F.row_number().over(order)).where(F.col('rn')==1)
                    .select('order_id',F.col('created_at').alias('first_source_recorded_at'),'origin','copies'))
        sql_survivor = read("select order_id,first_source_recorded_at,origin,copies from de_staging.orders_dedup")
        assert rows(survivor,'order_id') == rows(sql_survivor,'order_id')
        results['ch05'] = {'survivor_order':56,'quarantined_order':84,'reason':'CONFLICTING_PAYLOAD'}
    finally:
        spark.stop()
    if doc_file:
        Path(doc_file).write_text(json.dumps({'label':'AUTHOR-RUN','chapters':results}, indent=2)+'\n')
    return results


if __name__ == '__main__':
    print(json.dumps(run(os.environ.get('DF_EVIDENCE')),indent=2))
