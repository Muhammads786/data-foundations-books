"""Timestamp, schema, bounded backfill and warehouse parity for Part II."""
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg2
from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (DateType, DecimalType, IntegerType, StringType, StructField, StructType, TimestampNTZType)

host,db=os.environ['PGHOST'],os.environ['PGDATABASE']
if host!='127.0.0.1' or not db.startswith('df_colab_'):
    raise ValueError('Use the disposable Part II lab only.')
jar=str(Path(os.environ['DF_JDBC_JAR']).resolve(strict=True))
spark=(SparkSession.builder.master('local[2]').appName('DF2 Part II, Ch9–12')
       .config('spark.sql.session.timeZone','UTC').config('spark.sql.shuffle.partitions','4')
       .config('spark.jars',jar).getOrCreate())
spark.sparkContext.setLogLevel('WARN')
url=f"jdbc:postgresql://{host}:{os.environ['PGPORT']}/{db}"
props={'driver':'org.postgresql.Driver','user':os.environ['PGUSER'],
       'password':os.environ['PGPASSWORD'],'preferTimestampNTZ':'true'}


def read(query):
    return spark.read.jdbc(url,f'({query}) AS q',properties=props)


def ordered(df,keys):
    return [tuple(r) for r in df.orderBy(*keys).collect()]


@F.udf(StructType([StructField('choice_count',IntegerType(),False),
                   StructField('utc_wall',StringType(),True),
                   StructField('business_date',DateType(),True),
                   StructField('decision',StringType(),False)]))
def clock(wall_text,zone,business):
    # Keep nonexistent civil times as text until the two-fold test. The Spark
    # worker's local-clock conversion must not normalise a gap before this check.
    wall=datetime.fromisoformat(wall_text)
    z=ZoneInfo(zone)
    choices=set()
    for fold in (0,1):
        as_utc=wall.replace(tzinfo=z,fold=fold).astimezone(timezone.utc)
        if as_utc.astimezone(z).replace(tzinfo=None)==wall:
            choices.add(as_utc)
    if len(choices)!=1:
        return len(choices),None,None,('NONEXISTENT_WALL_TIME' if not choices else 'AMBIGUOUS_WALL_TIME')
    utc=next(iter(choices))
    return 1,utc.strftime('%Y-%m-%d %H:%M:%S.%f'),utc.astimezone(ZoneInfo(business)).date(),'OK'


@F.udf(StructType([
    StructField('version',StringType(),True), StructField('old_json',StringType(),True),
    StructField('new_json',StringType(),True), StructField('consent_presence',StringType(),False),
    StructField('consent_is_object',IntegerType(),False)
]))
def inspect_shape(payload):
    # JSON lexical inventory, not the version-routing decision.
    src=json.loads(payload); p=src.get('properties') or {}
    def as_json(k):
        return json.dumps(p[k],sort_keys=True,separators=(',',':')) if k in p else None
    cp = 'ABSENT' if 'consent' not in src else ('EXPLICIT_NULL' if src['consent'] is None else 'PRESENT')
    return str(src['schema_version']) if src.get('schema_version') is not None else None, as_json('product_id'),as_json('item_id'),cp,int(isinstance(src.get('consent'),dict))


def main():
    evidence={}
    try:
        inputs=read("""select record_id,to_char(source_wall,'YYYY-MM-DD HH24:MI:SS.US') as source_wall,
                        source_zone,business_zone from de_ops.ch09_clock_inputs""")
        clock_df=inputs.withColumn('checked',clock('source_wall','source_zone','business_zone')).select('record_id','checked.*')
        sql_clock=read("""select record_id,choice_count,to_char(utc_wall,'YYYY-MM-DD HH24:MI:SS.US') as utc_wall,
                          business_date,decision from de_staging.order_clock""")
        left_clock=ordered(clock_df,['record_id']); right_clock=ordered(sql_clock,['record_id'])
        assert left_clock==right_clock,[(a,b) for a,b in zip(left_clock,right_clock) if a!=b]
        evidence['ch09']={r.record_id:r.decision for r in clock_df.orderBy('record_id').collect() if r.record_id.startswith('edge-')}

        raw=read('select record_id,origin,payload::text as payload from de_ops.ch10_event_inputs')
        typed=(raw.withColumn('shape',inspect_shape('payload')).select('record_id','origin','shape.*')
                .withColumn('expected',F.when(F.col('version')=='1',F.col('old_json')).when(F.col('version')=='2',F.col('new_json')))
                .withColumn('other',F.when(F.col('version')=='1',F.col('new_json')).when(F.col('version')=='2',F.col('old_json')))
                .withColumn('product_key',F.when(F.col('expected').rlike('^[1-9][0-9]{0,8}$'),F.col('expected').cast('int')))
                .withColumn('decision',
                    F.when(F.col('version').isNull()|~F.col('version').isin('1','2'),'UNKNOWN_VERSION')
                    .when(F.col('expected').isNotNull()&F.col('other').isNotNull()&(F.col('expected')!=F.col('other')),'CONFLICTING_IDS')
                    .when(F.col('expected').isNull()&F.col('other').isNotNull(),'WRONG_FIELD_FOR_VERSION')
                    .when(F.col('expected').isNotNull()&F.col('product_key').isNull(),'INVALID_PRODUCT_ID')
                    .when((F.col('consent_presence')=='PRESENT')&(F.col('consent_is_object')==0),'INVALID_CONSENT_SHAPE')
                    .otherwise('ACCEPT')))
        fields=['record_id','origin','version','consent_presence','product_key','decision']
        assert ordered(typed.select(*fields),['record_id'])==ordered(read('select '+','.join(fields)+' from de_ops.ch10_decisions'),['record_id'])
        evidence['ch10']={r.decision:r['count'] for r in typed.groupBy('decision').count().collect()}

        store_orders=(read("""select order_id,order_ts_local from clean.orders
                              where order_ts_local>=timestamp '2025-11-04' and order_ts_local<timestamp '2025-11-07'""")
                      .withColumn('business_date',F.to_date('order_ts_local')))
        items=read('select order_id,line_number,quantity,unit_price,line_total,product_id,discount_amount from raw.order_items')
        batch=(store_orders.join(items,'order_id').select(
            'business_date','order_id','line_number','quantity',F.col('unit_price').cast(DecimalType(10,2)).alias('unit_price'),
            F.col('line_total').cast(DecimalType(12,2)).alias('line_total')))
        expected=read("select * from de_ops.ch11_expected_lines where business_date>=date '2025-11-04' and business_date<date '2025-11-07'")
        keys=['business_date','order_id','line_number']
        assert ordered(batch,keys)==ordered(expected,keys)

        def candidate(frame,status):
            with closing(psycopg2.connect()) as conn,conn,conn.cursor() as cur:
                cur.execute('TRUNCATE de_staging.order_backfill')
            frame.coalesce(1).write.jdbc(url,'de_staging.order_backfill',mode='append',properties=props)
            with closing(psycopg2.connect()) as conn,conn,conn.cursor() as cur:
                cur.execute("CALL de_ops.ch11_publish('2025-11-04','2025-11-07')")
                cur.execute("select decision,outside_before=outside_after from de_ops.backfill_manifest order by attempt_id desc limit 1")
                assert cur.fetchone()==(status,True)
        candidate(batch.where("business_date<>date '2025-11-05'"),'HELD')
        candidate(batch,'PUBLISHED')
        actual=read("select * from de_serving.ch11_order_lines where business_date>=date '2025-11-04' and business_date<date '2025-11-07'")
        assert ordered(actual,keys)==ordered(expected,keys)
        evidence['ch11']={'repaired_lines':batch.count(),'outside_unchanged':True,'dropped_day_held':True}

        accepted=read('select order_id from de_staging.orders_current')
        clean=read("select order_id,store_id,order_ts_local from clean.orders where not dq_future_ts")
        stores=read("select store_id,store_key from dw.dim_store")
        products=read("select product_id,product_key from dw.dim_product")
        feed=(accepted.join(clean,'order_id').join(items,'order_id').join(stores,'store_id')
              .join(products,'product_id','left').select(
            'order_id','line_number',F.date_format('order_ts_local','yyyyMMdd').cast('integer').alias('date_key'),
            'store_key',F.coalesce(F.col('product_key'),F.lit(-1)).alias('product_key'),'quantity',
            F.col('unit_price').cast(DecimalType(10,2)).alias('transaction_unit_price'),
            (F.col('quantity')*F.col('unit_price')).cast(DecimalType(14,2)).alias('gross_amount'),
            F.col('discount_amount').cast(DecimalType(12,2)).alias('line_discount'),
            F.col('line_total').cast(DecimalType(12,2)).alias('net_line_amount')))
        published=read("select "+','.join(feed.columns)+" from de_serving.order_delivery where delivery_version='orders-2025-11-04-v1'")
        assert published.schema['net_line_amount'].dataType==DecimalType(12,2)
        assert ordered(feed,['order_id','line_number'])==ordered(published,['order_id','line_number'])
        evidence['ch12']={'order_lines':feed.count(),'net_line_total':str(feed.agg(F.sum('net_line_amount')).first()[0]),
                          'release_version':'orders-2025-11-04-v1'}
        print(json.dumps(evidence,indent=2))
    finally:
        spark.stop()

if __name__=='__main__':
    main()
