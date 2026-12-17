"""Run the same Part I entry points as the learner notebook on a fresh fixture."""
from argparse import ArgumentParser
import os
from pathlib import Path
import sys

PACKET=Path(__file__).absolute().parents[1]
sys.path.insert(0,str(PACKET/'labs'))
from packet_runtime import lab_session, checked  # noqa: E402


def main():
    p=ArgumentParser()
    for name in ['inputs','work','pg-bin','jdbc-jar']:
        p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--java-home',type=Path)
    args=p.parse_args()
    with lab_session(inputs=args.inputs,packet=PACKET,work=args.work,python=sys.executable,
                     pg_bin=args.pg_bin,jdbc_jar=args.jdbc_jar,java_home=args.java_home) as session:
        for ch in range(1,6):
            session.sql(ch,gate=True)
        session.tests('worked-answer-gates.sql')
        session.spark()
        # Controlled learner permission proof: deny writes to upstream and PUBLIC.
        import psycopg2
        from psycopg2.errors import InsufficientPrivilege
        creds = {k.lower()[2:]:v for k,v in session.runtime_env.items()
                 if k in ('PGHOST','PGPORT','PGUSER','PGPASSWORD')}
        creds['dbname']=session.runtime_env['PGDATABASE']
        with psycopg2.connect(**creds) as conn, conn.cursor() as cur:
            for sql in ('UPDATE raw.orders SET order_id=order_id WHERE FALSE',
                        'CREATE TABLE public.df2_not_permitted (x int)'):
                cur.execute('SAVEPOINT check_acl')
                try:
                    cur.execute(sql)
                except InsufficientPrivilege:
                    cur.execute('ROLLBACK TO SAVEPOINT check_acl')
                else:
                    cur.execute('ROLLBACK TO SAVEPOINT check_acl')
                    raise AssertionError('Upstream write unexpectedly permitted')
                cur.execute('RELEASE SAVEPOINT check_acl')
        print('PASS: fresh SQL, exercises, Spark/JDBC parity and restricted-role checks.')
if __name__=='__main__':
    main()
