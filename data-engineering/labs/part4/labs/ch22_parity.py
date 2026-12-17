"""Independent Spark aggregation over the same bounded source contract."""
import os
from pyspark.sql import SparkSession, functions as F

def main():
    if os.environ.get('DF2_TRAINING_DB')!='yes':
        raise RuntimeError('Use only the disposable training database')
    spark=(SparkSession.builder.appName('DF2 Ch22').config('spark.ui.enabled','false')
           .config('spark.sql.shuffle.partitions','4').getOrCreate())
    def read(table):
        return (spark.read.format('jdbc').option('dbtable',table)
                .option('url',f"jdbc:postgresql://{os.environ['PGHOST']}:{os.environ['PGPORT']}/{os.environ['PGDATABASE']}")
                .option('user',os.environ['PGUSER']).option('password',os.environ['PGPASSWORD'])
                .option('driver','org.postgresql.Driver').load())
    try:
        heads=read('de_ops.ch22_headers')
        bounded=heads.select('order_id')
        lines=(read('raw.order_items').join(bounded,'order_id','inner').groupBy('order_id')
               .agg(F.count('*').alias('line_count'),F.sum('line_total').cast('decimal(16,2)').alias('line_net')))
        paid=(read('raw.payments').where(F.col('payment_status')=='captured').join(bounded,'order_id','inner')
              .groupBy('order_id').agg(F.sum('amount').cast('decimal(16,2)').alias('captured')))
        region=(read('raw.stores').select('store_id','region_id')
                .join(read('raw.regions').select('region_id'),'region_id','inner')
                .select('store_id',F.col('region_id').alias('region')))
        expected=(heads.join(lines,'order_id').join(paid,'order_id','left').join(region,'store_id','left')
                  .fillna({'region':'UNKNOWN'})
                  .withColumn('captured',F.coalesce('captured',F.lit('0.00').cast('decimal(16,2)'))))
        cols=['business_date','order_id','region','line_count','line_net','captured']
        published=read('de_serving.ch22_feed').select(*cols).orderBy('order_id').collect()
        assert expected.select(*cols).orderBy('order_id').collect()==published
        assert len(published)==len({row.order_id for row in published})
        print('PASS: Spark raw-input aggregation exactly matches all',len(published),'published order rows')
    finally:
        spark.stop()
if __name__=='__main__':
    main()
