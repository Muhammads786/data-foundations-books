"""Run an available-now file stream twice against one durable checkpoint."""
from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
import json
import os

import psycopg2
from psycopg2.extras import execute_values
from pyspark.sql import SparkSession, functions as F


def load_events(path):
    seen={}
    with path.open() as f:
        for line in f:
            event=json.loads(line)
            key=event.get('event_id')
            if key and event.get('event_ts') and event.get('event_type'):
                seen.setdefault(key,{'event_id':key,'event_ts':event['event_ts'],'event_type':event['event_type']})
            if len(seen)==18:
                return list(seen.values())
    raise ValueError('Expected the pinned SCT small web events fixture')


def write_batch(root,num,rows):
    scratch=root/f'batch-{num}.tmp'
    scratch.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
    scratch.rename(root/'incoming'/f'batch-{num}.jsonl')


def main():
    p=ArgumentParser()
    p.add_argument('web_events',type=Path)
    p.add_argument('new_output',type=Path)
    a=p.parse_args()
    if os.environ.get('DF2_TRAINING_DB')!='yes':
        p.error('Use the disposable lab session')
    events=load_events(a.web_events)
    batches=[events[:6],events[6:12]+events[2:3],events[12:]+events[8:9]]
    a.new_output.mkdir(exist_ok=False)
    incoming=a.new_output/'incoming'
    incoming.mkdir()
    with closing(psycopg2.connect('')) as conn,conn,conn.cursor() as cur:
        cur.execute("""
         CREATE TABLE de_ops.ch19_events (
          engine text NOT NULL,event_id text NOT NULL,event_ts timestamptz NOT NULL,
          event_type text NOT NULL,PRIMARY KEY(engine,event_id)
         );
         CREATE TABLE de_ops.ch19_input_batch (event_id text,event_ts timestamptz,event_type text);
         CREATE TABLE de_ops.stream_runs (
          engine text NOT NULL,batch_id bigint NOT NULL,received integer NOT NULL,
          inserted integer NOT NULL,PRIMARY KEY(engine,batch_id)
         );
        """)

    def save(rows,engine,batch_id):
        # Idempotent sink: one transaction records both durable evidence and event rows.
        with closing(psycopg2.connect('')) as conn,conn,conn.cursor() as cur:
            cur.execute('LOCK TABLE de_ops.ch19_events IN SHARE ROW EXCLUSIVE MODE')
            cur.execute('SELECT 1 FROM de_ops.stream_runs WHERE engine=%s AND batch_id=%s',(engine,batch_id))
            already=cur.fetchone() is not None
            cur.execute('TRUNCATE de_ops.ch19_input_batch')
            execute_values(cur,'INSERT INTO de_ops.ch19_input_batch VALUES %s',rows)
            cur.execute('''
              SELECT EXISTS (
                SELECT 1 FROM de_ops.ch19_input_batch i JOIN de_ops.ch19_events e USING(event_id)
                  WHERE e.engine=%s AND (i.event_ts,i.event_type) IS DISTINCT FROM (e.event_ts,e.event_type)
                UNION ALL
                SELECT 1 FROM de_ops.ch19_input_batch GROUP BY event_id HAVING count(DISTINCT (event_ts,event_type))>1
              )
            ''',(engine,))
            if cur.fetchone()[0]:
                raise ValueError('Same event ID has different content; hold for investigation')
            cur.execute('''
              INSERT INTO de_ops.ch19_events
              SELECT DISTINCT %s,event_id,event_ts,event_type FROM de_ops.ch19_input_batch
              ON CONFLICT DO NOTHING
            ''',(engine,))
            added=cur.rowcount
            if already and added:
                raise RuntimeError('A completed batch ID has new event keys')
            if not already:
                cur.execute('INSERT INTO de_ops.stream_runs VALUES(%s,%s,%s,%s)',
                            (engine,batch_id,len(rows),added))

    spark=(SparkSession.builder.appName('DF2 Ch19').config('spark.ui.enabled','false')
           .config('spark.sql.session.timeZone','UTC').config('spark.sql.shuffle.partitions','2')
           .getOrCreate())
    try:
        stream=(spark.readStream.schema('event_id string,event_ts timestamp,event_type string')
                .option('maxFilesPerTrigger',1).json(str(incoming)))
        cp=str(a.new_output/'checkpoint')
        def deliver(batch,batch_id):
            # Convert in Spark's explicit UTC session, not from a naive Python timestamp.
            printable=batch.select('event_id',F.date_format('event_ts', "yyyy-MM-dd'T'HH:mm:ss.SSSSSS'Z'")
                                   .alias('event_ts'),'event_type')
            rows=[tuple(r) for r in printable.collect()]
            if rows:
                save(rows,'spark',batch_id)
        def run():
            q=(stream.writeStream.foreachBatch(deliver)
               .option('checkpointLocation',cp).trigger(availableNow=True).start())
            q.awaitTermination()
        # First process one file, stop, resume after each additional file, then replay with no files.
        for n,rows in enumerate(batches):
            write_batch(a.new_output,n,rows)
            run()
            save([(r['event_id'],r['event_ts'],r['event_type']) for r in rows],'sql',n)
        run()
        # Replay an already committed tx to exercise database idempotency separately from checkpoint.
        save([(r['event_id'],r['event_ts'],r['event_type']) for r in batches[2]],'sql',2)
    finally:
        spark.stop()
    with closing(psycopg2.connect('')) as conn,conn,conn.cursor() as cur:
        cur.execute('SELECT engine,batch_id,received,inserted FROM de_ops.stream_runs ORDER BY engine,batch_id')
        outcomes=cur.fetchall()
        expected=[(e,*r) for e in ('spark','sql') for r in ((0,6,6),(1,7,6),(2,7,6))]
        assert outcomes==expected,outcomes
        cur.execute('''
            SELECT event_id,count(*) FROM de_ops.ch19_events
            GROUP BY event_id HAVING count(*)=2 AND count(DISTINCT (event_ts,event_type))=1
        ''')
        assert len(cur.fetchall())==18
        print(json.dumps(outcomes))
        print('PASS: two resumed file arrivals, 18 unique events, two repeats held to one key, no extra batch')
if __name__=='__main__':
    main()
