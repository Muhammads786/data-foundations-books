"""Author gate. PG* points to an isolated lab database. No writes to raw data."""
import csv
import io
import json
import os
from pathlib import Path
import subprocess
import sys

from pyspark.sql import SparkSession

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'labs'))
from ch13_spark import evaluate


def psql(sql):
    return subprocess.run([os.environ['DF_PSQL'], '-X', '-q', '-v', 'ON_ERROR_STOP=1'],
                          input=sql, check=True, text=True, stdout=subprocess.PIPE).stdout


def read_csv(query):
    return list(csv.reader(io.StringIO(psql(f'COPY ({query}) TO STDOUT WITH CSV;'))))


def write_csv(prefix, rows, suffix=''):
    data = io.StringIO()
    csv.writer(data, lineterminator='\n', quoting=csv.QUOTE_ALL).writerows(rows)
    return prefix.rstrip() + '\n' + data.getvalue() + '\\.\n' + suffix


def main():
    path = BASE / 'fixtures/ch13-contract-cases.jsonl'
    cases = [json.loads(line) for line in path.read_text().splitlines()]
    expected = sorted((x['case_id'], x['feed'], x['version'], x['expected']) for x in cases)
    psql((BASE / 'labs/13-source-contract.sql').read_text() + write_csv("""
        BEGIN;
        CREATE TABLE IF NOT EXISTS de_ops.ch13_load_stage (LIKE de_ops.ch13_contract_input);
        TRUNCATE de_ops.ch13_load_stage;
        COPY de_ops.ch13_load_stage FROM STDIN WITH CSV;
    """, [(x['case_id'], x['feed'], x['version'], json.dumps(x['payload']), x['expected']) for x in cases], """
        INSERT INTO de_ops.ch13_contract_input SELECT * FROM de_ops.ch13_load_stage
        ON CONFLICT(case_id) DO UPDATE SET feed=excluded.feed,version=excluded.version,
        payload=excluded.payload,expected=excluded.expected;
        COMMIT;
    """))
    sql = [(c, f, int(v), r) for c,f,v,r in read_csv(
        'SELECT case_id,feed,version,reason FROM de_ops.ch13_contract_checked ORDER BY case_id')]
    versions = [(f,int(v)) for f,v in read_csv('SELECT feed,version FROM de_ops.contract_versions')]
    spark = (SparkSession.builder.master('local[2]').appName('DF2 Chapter 13')
             .config('spark.ui.enabled','false').config('spark.sql.shuffle.partitions','2')
             .getOrCreate())
    try:
        results = [tuple(r) for r in evaluate(spark, path, spark.createDataFrame(
            versions, 'feed string, version int')).orderBy('case_id').collect()]
    finally:
        spark.stop()
    if not (sql == results == expected):
        raise AssertionError({'sql':sql,'spark':results,'expected':expected})
    psql(write_csv("""
        BEGIN;
        CREATE TABLE IF NOT EXISTS de_ops.ch13_result_stage (LIKE de_ops.contract_results);
        TRUNCATE de_ops.ch13_result_stage;
        COPY de_ops.ch13_result_stage FROM STDIN WITH CSV;
    """, [('fixture-v1', engine, *row) for engine, rows in
          (('sql', sql), ('spark', results)) for row in rows], """
        INSERT INTO de_ops.contract_results SELECT * FROM de_ops.ch13_result_stage ON CONFLICT DO NOTHING;
        DO $$ BEGIN
          IF EXISTS (SELECT * FROM de_ops.ch13_result_stage EXCEPT SELECT * FROM de_ops.contract_results) THEN
            RAISE EXCEPTION 'Run ID already used for different contract results';
          END IF;
        END $$;
        COMMIT;
    """))
    counts = read_csv("""
        SELECT engine, count(*) FILTER (WHERE reason='ACCEPT'), count(*) FILTER (WHERE reason<>'ACCEPT')
        FROM de_ops.contract_results WHERE run_id='fixture-v1' GROUP BY engine ORDER BY engine
    """)
    assert counts == [['spark','4','8'],['sql','4','8']], counts
    print(json.dumps({'cases': expected, 'counts': counts, 'result':'PASS'}, indent=2))


if __name__ == '__main__':
    main()
