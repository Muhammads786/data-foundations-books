"""Small, durable example runner. Uses only a disposable Part II clone."""
import argparse
from datetime import date
from decimal import Decimal
import os
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_values

STEPS = ('extract', 'stage', 'test', 'publish')


class HeldDelivery(Exception):
    """An expected lab failure with a concise reason code."""


def extract(cur, engine, day):
    # The day stays explicit: a retry at a later wall-clock time uses the same data window.
    cur.execute("""
        SELECT order_id,line_number,net_line_amount
        FROM de_ops.ch12_candidate WHERE date_key=%s ORDER BY order_id,line_number
    """, (int(day.strftime('%Y%m%d')),))
    reference = cur.fetchall()
    if engine == 'sql':
        return reference
    from pyspark.sql import SparkSession, functions as F
    spark = SparkSession.builder.appName('DF2 Ch14').config('spark.ui.enabled','false').getOrCreate()
    try:
        source = (spark.read.format('jdbc')
                  .option('url', 'jdbc:postgresql://' + os.environ['PGHOST'] + ':' +
                          os.environ['PGPORT'] + '/' + os.environ['PGDATABASE'])
                  .option('dbtable', 'de_ops.ch12_candidate')
                  .option('user', os.environ['PGUSER']).option('password', os.environ['PGPASSWORD'])
                  .option('driver','org.postgresql.Driver').load())
        rows = [tuple(row) for row in source.where(F.col('date_key') == int(day.strftime('%Y%m%d')))
                .select('order_id','line_number','net_line_amount').orderBy('order_id','line_number').collect()]
        if rows != reference or any(not isinstance(r[2],Decimal) for r in rows):
            raise HeldDelivery('EXTRACT_SQL_SPARK_MISMATCH')
        return rows
    finally:
        spark.stop()


def run_task(cur, run_id, engine, day, task, break_stage):
    if task == 'extract':
        rows = extract(cur, engine, day)
        if not rows:
            raise HeldDelivery('NO_ORDER_LINES')
        execute_values(cur, 'INSERT INTO de_ops.ch14_extract VALUES %s',
                       [(run_id,*row) for row in rows])
    elif task == 'stage':
        cur.execute('INSERT INTO de_ops.ch14_stage SELECT * FROM de_ops.ch14_extract WHERE run_id=%s',
                    (run_id,))
        if break_stage:  # raise AFTER writing and prove that the savepoint rolls that write back
            raise HeldDelivery('DELIBERATE_STAGE_FAILURE')
    elif task == 'test':
        cur.execute("""
          SELECT EXISTS (
            (SELECT * FROM de_ops.ch14_extract WHERE run_id=%(run)s EXCEPT ALL
             SELECT * FROM de_ops.ch14_stage WHERE run_id=%(run)s)
            UNION ALL
            (SELECT * FROM de_ops.ch14_stage WHERE run_id=%(run)s EXCEPT ALL
             SELECT * FROM de_ops.ch14_extract WHERE run_id=%(run)s))
        """, {'run':run_id})
        if cur.fetchone()[0]:
            raise HeldDelivery('STAGE_RECONCILIATION_FAILED')
    elif task == 'publish':
        cur.execute('SELECT previous_run_id FROM de_ops.ch14_runs WHERE run_id=%s',(run_id,))
        previous = cur.fetchone()[0]
        cur.execute('SELECT run_id FROM de_ops.ch14_pointer WHERE (engine,business_date)=(%s,%s)',
                    (engine,day))
        active = cur.fetchone()
        if previous != (active[0] if active else None):
            raise HeldDelivery('ACTIVE_RELEASE_CHANGED')
        # Verify staged rows again in the transaction that makes them visible.
        cur.execute('LOCK TABLE de_ops.ch14_stage IN SHARE MODE')
        run_task(cur,run_id,engine,day,'test',False)
        cur.execute('INSERT INTO de_ops.ch14_serving SELECT * FROM de_ops.ch14_stage WHERE run_id=%s',
                    (run_id,))
        cur.execute("""
            INSERT INTO de_ops.ch14_pointer VALUES(%s,%s,%s)
            ON CONFLICT(engine,business_date) DO UPDATE SET run_id=excluded.run_id
        """, (engine,day,run_id))


def run(connect, run_id, engine, day, break_stage=False):
    # Each stage is one transaction. Serialise this training job's release namespace.
    for task in STEPS:
        with connect as txn, txn.cursor() as cur:
            cur.execute('SELECT pg_advisory_xact_lock(140140)')
            cur.execute("""
                 INSERT INTO de_ops.ch14_runs VALUES(%s,%s,%s,(
                    SELECT run_id FROM de_ops.ch14_pointer WHERE (engine,business_date)=(%s,%s)))
                 ON CONFLICT DO NOTHING
            """, (run_id,engine,day,engine,day))
            cur.execute('SELECT engine,business_date FROM de_ops.ch14_runs WHERE run_id=%s',(run_id,))
            if cur.fetchone() != (engine,day):
                raise ValueError('Run ID belongs to a different engine or date')
            cur.execute("""
              SELECT coalesce(max(attempt),0),coalesce(bool_or(state='passed'),false)
              FROM de_ops.task_runs WHERE run_id=%s AND task=%s
            """, (run_id,task))
            previous,done = cur.fetchone()
            if done:
                continue
            if task != STEPS[0]:
                cur.execute("""
                  SELECT EXISTS (SELECT 1 FROM de_ops.task_runs
                      WHERE run_id=%s AND task=%s AND state='passed')
                """, (run_id,STEPS[STEPS.index(task)-1]))
                if not cur.fetchone()[0]:
                    raise RuntimeError('Required predecessor did not pass')
            cur.execute('SAVEPOINT task_work')
            try:
                run_task(cur, run_id, engine, day, task, break_stage)
            except HeldDelivery as error:
                cur.execute('ROLLBACK TO SAVEPOINT task_work')
                cur.execute('INSERT INTO de_ops.task_runs VALUES(%s,%s,%s,%s,%s)',
                            (run_id,task,previous+1,'failed',str(error)))
                return False  # Commit the failure record, never reach the next task.
            cur.execute('INSERT INTO de_ops.task_runs VALUES(%s,%s,%s,%s,%s)',
                        (run_id,task,previous+1,'passed',None))
    return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--run-id',required=True)
    p.add_argument('--day',type=date.fromisoformat,required=True)
    p.add_argument('--engine',choices=['sql','spark'],required=True)
    p.add_argument('--break-stage',action='store_true')
    args = p.parse_args()
    connection = psycopg2.connect('')
    try:
        with connection, connection.cursor() as cur:
            # In the learner entry point the DDL is applied once in the disposable schema.
            cur.execute((Path(__file__).with_name('14-task-runner.sql')).read_text())
        ok = run(connection,args.run_id,args.engine,args.day,args.break_stage)
        print('PASS' if ok else 'HELD', args.run_id)
        return 0 if ok else 2
    finally:
        connection.close()


if __name__ == '__main__':
    raise SystemExit(main())
