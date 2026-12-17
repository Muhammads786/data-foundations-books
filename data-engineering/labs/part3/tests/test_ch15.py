from contextlib import closing
from decimal import Decimal
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'labs'))
from sct_delivery.reconcile import reasons

D=Decimal


def test_dropped_page_amid_duplicate():
    expected=[(1,1,D('0.10')),(2,1,D('0.10'))]
    replaced_with_duplicate=[expected[0]]*2
    assert len(expected)==len(replaced_with_duplicate)
    assert reasons(expected,replaced_with_duplicate)==['DUPLICATE_KEY','MISSING_KEY']
    assert reasons(expected,expected)==[]


def test_values_compared_by_key_even_when_totals_match():
    expected=[(1,1,D('0.10')),(2,1,D('0.11'))]
    wrong=[(1,1,D('0.11')),(2,1,D('0.10'))]
    assert sum(r[2] for r in expected)==sum(r[2] for r in wrong)
    assert reasons(expected,wrong)==['VALUE_DIFFERENCE']


@pytest.mark.parametrize('received,expected',[
    ([(1,1,0.10)],['VALUE_DIFFERENCE']),
    ([(2,1,D('0.10'))],['MISSING_KEY','UNEXPECTED_KEY']),
])
def test_bad_type_or_key(received,expected):
    assert reasons([(1,1,D('0.10'))],received)==expected


def test_postgres_spark_roundtrip():
    if os.environ.get('DF2_TRAINING_DB')!='yes':
        pytest.skip('Run real JDBC check only in the disposable training session.')
    from pyspark.sql import SparkSession
    from pyspark.sql.types import DecimalType, IntegerType, StructField, StructType
    import psycopg2
    schema = StructType([StructField('id',IntegerType(),False),
                         StructField('amount',DecimalType(12,2),True)])
    rows=[(1,D('0.10')),(2,D('9999999999.99')),(3,None),(4,D('-0.01'))]
    spark=SparkSession.builder.appName('DF2 Ch15').config('spark.ui.enabled','false').getOrCreate()
    opts={'url':f"jdbc:postgresql://{os.environ['PGHOST']}:{os.environ['PGPORT']}/{os.environ['PGDATABASE']}",
          'dbtable':'de_ops.ch15_decimal_probe','driver':'org.postgresql.Driver',
          'user':os.environ['PGUSER'],'password':os.environ['PGPASSWORD']}
    try:
        with closing(psycopg2.connect('')) as conn:
            with conn,conn.cursor() as cur:
                cur.execute('''
                    CREATE TABLE IF NOT EXISTS de_ops.ch15_decimal_probe
                      (id integer PRIMARY KEY,amount numeric(12,2));
                    TRUNCATE de_ops.ch15_decimal_probe;
                    CREATE TABLE IF NOT EXISTS de_ops.test_results
                      (run_id text, engine text, check_name text, status text,
                       PRIMARY KEY (run_id,engine,check_name));
                ''')
            spark.createDataFrame(rows,schema).write.format('jdbc').options(**opts).mode('append').save()
            frame=spark.read.format('jdbc').options(**opts).load().orderBy('id')
            assert frame.schema['amount'].dataType==DecimalType(12,2)
            assert [tuple(r) for r in frame.collect()]==rows
            with conn,conn.cursor() as cur:
                cur.execute('SELECT id,amount FROM de_ops.ch15_decimal_probe ORDER BY id')
                assert cur.fetchall()==rows
                cur.execute('''
                   INSERT INTO de_ops.test_results VALUES
                       ('ch15-decimal-v1','postgres','exact_values','PASS'),
                       ('ch15-decimal-v1','spark','exact_values','PASS')
                   ON CONFLICT DO NOTHING
                ''')
    finally:
        spark.stop()


def test_required_page_present():
    expected=[(1,1,D('1.20')),(2,1,D('1.20'))]
    received=expected[:1] if os.environ.get('DF2_DEMO_DROPPED_PAGE')=='yes' else expected
    assert reasons(expected,received)==[]
