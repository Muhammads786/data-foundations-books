"""Prove a candidate file layout before switching the practice manifest."""
from argparse import ArgumentParser
from contextlib import closing
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path

import psycopg2
from pyspark.sql import SparkSession, functions as F

DAY=date(2025,11,4)
PROJECT=['business_date','order_id','line_number','quantity','unit_price','line_total']


def canonical(frame):
    return [tuple(r) for r in frame.select(*PROJECT).orderBy(*PROJECT[:3]).collect()]


def count_files(path):
    return len(list(path.rglob('*.parquet')))


def scan(frame):
    # Attach input_file_name before collecting; count files that actually supply rows.
    return (frame.withColumn('filename',F.input_file_name()).select('filename').distinct().collect(),
            frame._jdf.queryExecution().executedPlan().toString())


def main():
    p=ArgumentParser()
    p.add_argument('new_output',type=Path)
    a=p.parse_args()
    if os.environ.get('DF2_TRAINING_DB')!='yes':
        p.error('Use the disposable lab session')
    a.new_output.mkdir(parents=False,exist_ok=False)
    flat,spread,compact=[a.new_output/name for name in ('flat','by-date-v1','by-date-v2')]
    opts={'url':f"jdbc:postgresql://{os.environ['PGHOST']}:{os.environ['PGPORT']}/{os.environ['PGDATABASE']}",
          'dbtable':'de_serving.ch11_order_lines','driver':'org.postgresql.Driver',
          'user':os.environ['PGUSER'],'password':os.environ['PGPASSWORD']}
    spark=(SparkSession.builder.appName('DF2 Ch18').config('spark.ui.enabled','false')
           .config('spark.sql.parquet.filterPushdown','false')
           .config('spark.sql.adaptive.enabled','false').getOrCreate())
    try:
        src=spark.read.format('jdbc').options(**opts).load()
        contents=canonical(src)
        src.coalesce(1).write.parquet(str(flat))
        src.repartition(8,'order_id').write.partitionBy('business_date').parquet(str(spread))
        read=spark.read.parquet
        old=read(str(spread))
        old.repartition(5,'business_date').write.partitionBy('business_date').parquet(str(compact))
        new=read(str(compact))
        day_expr=F.col('business_date')==F.lit(DAY)
        assert canonical(old)==canonical(new)==contents
        assert canonical(read(str(flat)).where(day_expr))==canonical(new.where(day_expr))
        filtered=new.where(day_expr)
        flat_subset=read(str(flat)).where(day_expr)
        flat_files,flat_plan=scan(flat_subset)
        pruned_files,pruned_plan=scan(filtered)
        assert len(pruned_files)==1 and not ('PartitionFilters: []' in pruned_plan)
        assert count_files(compact)<count_files(spread)
        # Retain the old files; a manifest switch is a metadata change, not a directory rename.
        digest=sha256(json.dumps(contents,default=str,separators=(',',':')).encode()).hexdigest()
        with closing(psycopg2.connect('')) as conn, conn,conn.cursor() as cur:
            cur.execute("""
              CREATE TABLE IF NOT EXISTS de_ops.layout_manifest (
                version text PRIMARY KEY, path_label text NOT NULL,
                files integer NOT NULL, rows bigint NOT NULL, content_hash text NOT NULL);
              CREATE TABLE IF NOT EXISTS de_ops.ch18_layout_pointer (
                name text PRIMARY KEY, version text NOT NULL REFERENCES de_ops.layout_manifest);
              CREATE TABLE IF NOT EXISTS de_ops.ch18_sql_lines
                (LIKE de_serving.ch11_order_lines INCLUDING DEFAULTS)
                PARTITION BY RANGE (business_date);
            """)
            for child,lo,hi in [('before','2025-11-03','2025-11-04'),
                                ('target','2025-11-04','2025-11-05'),
                                ('after','2025-11-05','2025-11-08')]:
                # Child names are constants of the lab.
                cur.execute(f'CREATE TABLE IF NOT EXISTS de_ops.ch18_sql_{child} '
                            'PARTITION OF de_ops.ch18_sql_lines FOR VALUES FROM (%s) TO (%s)',(lo,hi))
            cur.execute('INSERT INTO de_ops.ch18_sql_lines SELECT * FROM de_serving.ch11_order_lines')
            cur.execute('EXPLAIN (COSTS OFF) SELECT * FROM de_ops.ch18_sql_lines WHERE business_date=%s',(DAY,))
            sql_plan='\n'.join(r[0] for r in cur)
            assert 'ch18_sql_target' in sql_plan and 'ch18_sql_after' not in sql_plan
            cur.execute('SELECT business_date,order_id,line_number,quantity,unit_price,line_total '
                        'FROM de_ops.ch18_sql_lines WHERE business_date=%s ORDER BY order_id,line_number',(DAY,))
            assert cur.fetchall()==canonical(filtered)
            for version,path in [('v1',spread),('v2',compact)]:
                cur.execute('INSERT INTO de_ops.layout_manifest VALUES(%s,%s,%s,%s,%s)',
                            (version,path.name,count_files(path),len(contents),digest))
                if version=='v1':
                    cur.execute("INSERT INTO de_ops.ch18_layout_pointer VALUES ('orders','v1')")
            cur.execute("UPDATE de_ops.ch18_layout_pointer SET version='v2' WHERE name='orders' AND version='v1'")
            assert cur.rowcount==1
        print(json.dumps({'rows':len(contents),'rows_on_target_day':filtered.count(),'v1_files':count_files(spread),
                          'v2_files':count_files(compact),'flattened_plan':flat_plan,
                          'pruned_plan':pruned_plan,'postgres_partition_plan':sql_plan,
                          'flat_files_with_result_rows':len(flat_files),
                          'pruned_files_with_result_rows':len(pruned_files),'digest':digest},indent=2))
    finally:
        spark.stop()
if __name__=='__main__':
    main()
