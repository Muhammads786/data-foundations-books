"""Measure physical join choices on the pinned SCT large order-lines projection."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
from time import perf_counter

from pyspark.sql import SparkSession, functions as F


def main():
    p=ArgumentParser()
    p.add_argument('projection',type=Path)
    p.add_argument('evidence',type=Path)
    p.add_argument('--sql-parity',action='store_true')
    a=p.parse_args()
    spark=(SparkSession.builder.appName('DF2 Ch17').config('spark.ui.enabled','false')
           .config('spark.sql.autoBroadcastJoinThreshold','-1')
           .config('spark.sql.adaptive.enabled','false')
           .config('spark.sql.shuffle.partitions','8').getOrCreate())
    try:
        def read(name): return spark.read.parquet(str(a.projection/f'{name}.parquet'))
        raw=read('orders')
        headers=raw.select('order_id','store_id').distinct()
        if headers.groupBy('order_id').count().where('count > 1').take(1):
            raise ValueError('Conflicting stores for one order; cannot safely choose a header')
        items=read('order_items').select('order_id','line_number','product_id',
                                        F.col('line_total').cast('decimal(14,2)').alias('net'))
        products=read('products').select('product_id','category_id')
        if products.groupBy('product_id').count().where('count > 1').take(1):
            raise ValueError('Product key duplicates would multiply lines')
        lines=items.join(headers,'order_id','inner')
        if lines.count()!=items.count():
            raise AssertionError('Joining orders changed the line count')
        stores=[r.asDict() for r in lines.groupBy('store_id').count().orderBy(F.desc('count'),'store_id').collect()]
        def report(dim):
            return (lines.join(dim,'product_id','left').groupBy('store_id')
                    .agg(F.count('*').alias('lines'),F.sum('net').alias('line_net'),
                         F.sum(F.when(F.col('category_id').isNull(),1).otherwise(0)).alias('unknown_products'))
                    .orderBy('store_id'))
        base,better=report(products),report(F.broadcast(products))
        start=perf_counter()
        ref=base.collect()
        base_s=perf_counter()-start
        start=perf_counter()
        assert better.collect()==ref
        tuned_s=perf_counter()-start
        plain_plan=base._jdf.queryExecution().executedPlan().toString()
        better_plan=better._jdf.queryExecution().executedPlan().toString()
        assert 'SortMergeJoin' in plain_plan and 'BroadcastHashJoin' in better_plan
        if a.sql_parity:
            if os.environ.get('DF2_TRAINING_DB')!='yes':
                raise ValueError('Use the disposable training database for SQL parity')
            from contextlib import closing
            import psycopg2
            with closing(psycopg2.connect('')) as conn,conn,conn.cursor() as cur:
                cur.execute('''
                  WITH headers AS (SELECT DISTINCT order_id,store_id FROM raw.orders)
                  SELECT o.store_id,count(*),sum(i.line_total),
                         count(*) FILTER (WHERE p.category_id IS NULL)
                  FROM headers o JOIN raw.order_items i USING(order_id)
                  LEFT JOIN raw.products p USING(product_id)
                  GROUP BY o.store_id ORDER BY o.store_id
                ''')
                assert cur.fetchall()==[tuple(r) for r in ref]
                cur.execute('''
                    CREATE TABLE IF NOT EXISTS de_ops.scale_runs (
                      profile text PRIMARY KEY, sku_plan text NOT NULL,
                      lines bigint NOT NULL, largest_store_lines bigint NOT NULL
                    );
                    INSERT INTO de_ops.scale_runs VALUES ('small-sql-parity',%s,%s,%s)
                    ON CONFLICT (profile) DO UPDATE SET sku_plan=excluded.sku_plan,
                      lines=excluded.lines,largest_store_lines=excluded.largest_store_lines;
                ''',('BroadcastHashJoin',sum(x['count'] for x in stores),stores[0]['count']))
        p_sizes=[r.asDict() for r in
                 lines.repartition(8,'store_id').groupBy(F.spark_partition_id().alias('partition'))
                 .count().orderBy('partition').collect()]
        prepared=lines.persist()
        try:
            start=perf_counter()
            prepared.count() # first query pays materialisation
            build_s=perf_counter()-start
            warm=prepared.groupBy('store_id').count().orderBy('store_id')
            start=perf_counter()
            warm.collect()
            repeat_s=perf_counter()-start
            cache_plan=warm._jdf.queryExecution().executedPlan().toString()
            assert 'InMemoryTableScan' in cache_plan
        finally:
            prepared.unpersist()
        evidence={'store_line_counts':stores,'hash_partitions':p_sizes,
                  'by_store': [r.asDict() for r in ref],
                  'plans':{'plain':plain_plan,'broadcast_product':better_plan,'cached':cache_plan},
                  'seconds_illustrative':{'sort_merge':base_s,'broadcast':tuned_s,
                                          'cache_materialise':build_s,'cached_reuse':repeat_s},
                  'spark':spark.version,'note':'Source bytes read not asserted; see actual scan metrics in Spark UI when available.'}
        a.evidence.write_text(json.dumps(evidence,default=str,indent=2)+'\n')
        print('PASS: identical rows and decimal amounts; product broadcast and cache verified in plans')
    finally:
        spark.stop()
if __name__=='__main__':
    main()
