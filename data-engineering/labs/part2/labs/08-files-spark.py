"""Seal a small input, land byte-identical copies and compare text parsing with SQL."""
from contextlib import closing
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil

import psycopg2
from psycopg2.extras import execute_values
from pyspark.sql import SparkSession, functions as F

host,db=os.environ['PGHOST'],os.environ['PGDATABASE']
if host!='127.0.0.1' or not db.startswith('df_colab_'):
    raise ValueError('Use the disposable Part II lab only.')
jar=str(Path(os.environ['DF_JDBC_JAR']).resolve(strict=True))
spark=(SparkSession.builder.master('local[2]').appName('DF2 Chapter 8 files')
       .config('spark.sql.session.timeZone','UTC').config('spark.sql.shuffle.partitions','4')
       .config('spark.jars',jar).getOrCreate())
spark.sparkContext.setLogLevel('WARN')
base=Path(os.environ['DF_DATA_SMALL'])
work=Path(os.environ['DF_CH08_WORK'])


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def take_lines(source,n):
    with source.open('rb') as f:
        out=b''.join(f.readline() for _ in range(n))
    return out if out.endswith(b'\n') else out+b'\n'


def main():
    try:
        work.mkdir(exist_ok=False)
        sealed, landed = work/'sealed',work/'landed'
        sealed.mkdir(); landed.mkdir()
        # The upstream dataset stays unchanged. Malformed records are labelled lab-only
        # tails in our bounded sealed inputs, never added to the Volume 1 source files.
        text={
            'orders.csv':(take_lines(base/'csv/orders.csv',7),b'not-an-order\n'),
            'web_events.jsonl':(take_lines(base/'json/web_events.jsonl',6),b'{"event_id":\n'),
            'reviews.jsonl':(take_lines(base/'json/reviews.jsonl',6),b'{"review_id":\n'),
        }
        staged_rows=[]; file_info={}; spark_keys={}
        for name,(payload,negative) in text.items():
            src=sealed/name
            src.write_bytes(payload+negative)
            dst=landed/name
            shutil.copyfile(src,dst)
            assert sha(src)==sha(dst)
            lines=dst.read_text(encoding='utf-8').splitlines()
            header=next(csv.reader([lines[0]])) if name.endswith('.csv') else None
            body=list(enumerate(lines[1:],2)) if header else list(enumerate(lines,1))
            for i,line in body:
                tokens=next(csv.reader([line],strict=True)) if header else []
                staged_rows.append((name,i,line,tokens[0] if tokens else None,len(tokens)==len(header) if header else None))
            inp=spark.createDataFrame([(line,content) for line,content in body],['line','raw'])
            if header:
                ddl=','.join(f'`{field}` STRING' for field in header)
                parsed=inp.withColumn('parsed',F.from_csv('raw',ddl,{'mode':'PERMISSIVE'}))
                parsed=parsed.withColumn('key',F.when(F.col('parsed.order_id').rlike('^[0-9]{1,18}$') &
                                                     F.col('parsed.updated_at').isNotNull(),F.col('parsed.order_id')))
            else:
                key='event_id' if name.startswith('web_') else 'review_id'
                item=F.from_json('raw',f'{key} STRING, _corrupt_record STRING',
                                 {'mode':'PERMISSIVE','columnNameOfCorruptRecord':'_corrupt_record'})
                parsed=inp.withColumn('parsed',item).withColumn('key',F.when(
                    F.col('parsed._corrupt_record').isNull(),F.col(f'parsed.{key}')))
            spark_keys[name]={r.line:r.key for r in parsed.select('line','key').collect()}
            file_info[name]=(sha(dst),dst.stat().st_size,len(body))
        evidence={}
        with closing(psycopg2.connect()) as conn,conn,conn.cursor() as cur:
            cur.execute("TRUNCATE de_landing.ch08_text_records, de_ops.file_manifest")
            execute_values(cur,"INSERT INTO de_landing.ch08_text_records VALUES %s",staged_rows)
            for name,mapping in spark_keys.items():
                cur.execute("SELECT physical_line,source_key FROM de_ops.ch08_sql_parsed WHERE file_name=%s ORDER BY physical_line",(name,))
                assert dict(cur.fetchall())==mapping,(name,mapping)
                digest,size,n=file_info[name]
                ok=sum(k is not None for k in mapping.values())
                assert (n,ok)==(7,6),name
                for engine in ('SQL','Spark'):
                    cur.execute("INSERT INTO de_ops.file_manifest VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                                (engine,name,'csv' if name.endswith('.csv') else 'jsonl',digest,size,n,ok,n-ok))
                evidence[name]={'sha256':digest,'bytes':size,'accepted':ok,'rejected':n-ok,
                                'rejected_lines':[i for i,k in mapping.items() if k is None]}
            # Spark produces the small sealed Parquet exchange first, then lands that
            # sealed file unchanged. A physical line number isn't a Parquet record ID.
            pq=(spark.read.parquet(str(base/'parquet/orders.parquet')).where(F.col('order_id').between(1,6))
                .select('order_id','store_id','total_amount'))
            assert pq.count()==6 and pq.select('order_id').distinct().count()==6
            pq.coalesce(1).write.mode('error').parquet(str(sealed/'pq-out'))
            artifact=next((sealed/'pq-out').glob('part-*.parquet'))
            landed_pq=landed/'orders-small.parquet';shutil.copyfile(artifact,landed_pq)
            assert sha(artifact)==sha(landed_pq)
            pq_back=spark.read.parquet(str(landed_pq))
            assert [tuple(r) for r in pq.orderBy('order_id').collect()]==[tuple(r) for r in pq_back.orderBy('order_id').collect()]
            digest=sha(landed_pq)
            cur.execute("INSERT INTO de_ops.file_manifest VALUES ('Spark','orders-small.parquet','parquet',%s,%s,6,6,0)",
                        (digest,landed_pq.stat().st_size))
            evidence['parquet']={'sha256':digest,'records':6,'identity':'file hash + order ID'}
        print(json.dumps(evidence,indent=2))
    finally:
        spark.stop()

if __name__=='__main__':
    main()
