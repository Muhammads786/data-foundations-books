"""Run on a restricted disposable Part II clone after Chapter 12."""
import datetime
from contextlib import closing
from decimal import Decimal
import json
from pathlib import Path
import sys

import psycopg2

base = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'labs'))
from ch14_runner import run


def main():
    with closing(psycopg2.connect('')) as conn:
        def query(sql, args=()):
            with conn, conn.cursor() as cur:
                cur.execute(sql,args)
                return cur.fetchall() if cur.description else None
        query((base/'labs/sct_delivery/14-task-runner.sql').read_text())
        day = datetime.date(2025,11,4)
        def current(engine):
            return query('''
              SELECT p.run_id,count(*),sum(s.net_line_amount)
              FROM de_ops.ch14_serving s JOIN de_ops.ch14_pointer p USING (run_id)
              WHERE p.engine=%s AND p.business_date=%s GROUP BY p.run_id
            ''',(engine,day))[0]
        reference = query('''
          SELECT count(*),sum(net_line_amount) FROM de_serving.order_delivery
          WHERE delivery_version='orders-2025-11-04-v1' AND date_key=20251104
        ''')[0]
        assert reference[0]>0 and isinstance(reference[1],Decimal), reference
        out = {}
        for engine in ('sql','spark'):
            old,new,stale = engine+'-v1',engine+'-v2',engine+'-stale'
            assert run(conn,old,engine,day)
            before = current(engine)
            assert before == (old,*reference), before
            assert not run(conn,stale,engine,day,True)
            assert not run(conn,new,engine,day,True)
            assert current(engine)==before
            assert query('SELECT count(*) FROM de_ops.ch14_stage WHERE run_id=%s',(new,))==[(0,)]
            assert query('SELECT count(*) FROM de_ops.task_runs WHERE run_id=%s',(new,))==[(2,)]
            assert run(conn,new,engine,day)
            assert current(engine)==(new,*reference)
            assert not run(conn,stale,engine,day), 'A stale retry must not replace a later publish'
            assert current(engine)==(new,*reference)
            assert query('''
             SELECT reason FROM de_ops.task_runs WHERE run_id=%s AND task='publish'
            ''',(stale,))==[('ACTIVE_RELEASE_CHANGED',)]
            assert run(conn,new,engine,day)
            counts = query('''
              SELECT task,attempt,state FROM de_ops.task_runs WHERE run_id=%s
              ORDER BY array_position(ARRAY['extract','stage','test','publish'],task),attempt
            ''',(new,))
            assert counts==[('extract',1,'passed'),('stage',1,'failed'),('stage',2,'passed'),
                            ('test',1,'passed'),('publish',1,'passed')],counts
            out[engine]={'before':before,'after':current(engine),'attempts':counts}
        assert not query('''
            (SELECT order_id,line_number,net_line_amount FROM de_ops.ch14_serving WHERE run_id='sql-v2'
             EXCEPT ALL SELECT order_id,line_number,net_line_amount FROM de_ops.ch14_serving WHERE run_id='spark-v2')
            UNION ALL
            (SELECT order_id,line_number,net_line_amount FROM de_ops.ch14_serving WHERE run_id='spark-v2'
             EXCEPT ALL SELECT order_id,line_number,net_line_amount FROM de_ops.ch14_serving WHERE run_id='sql-v2')
        ''')
        print(json.dumps(out, default=str,indent=2))
        print('PASS: rollback, durable attempt history, resume, stale hold, no-op rerun and exact parity')


if __name__=='__main__':
    main()
