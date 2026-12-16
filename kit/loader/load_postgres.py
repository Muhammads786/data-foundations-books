#!/usr/bin/env python3
"""
Load the Southern Cross Traders CSV/JSON files into PostgreSQL (schema: raw).

Usage:
    python load_postgres.py --data data/small --schema-sql sql/01_raw_schema.sql
    python load_postgres.py --data data/small --host localhost --db sct --user postgres --password postgres

The load is idempotent: it drops and recreates the raw schema every time.
Requires: psycopg2 (pip install psycopg2-binary)
"""
import argparse
import gzip
import os
import sys
import time

import psycopg2

CSV_TABLES = ["regions", "stores", "categories", "suppliers", "products", "customers", "customer_changes",
              "orders", "order_items", "payments", "deliveries", "returns", "devices", "sensor_readings",
              "fx_rates", "public_holidays"]
JSON_TABLES = {"web_events": "event", "reviews": "review"}


def connect(a):
    return psycopg2.connect(host=a.host, port=a.port, dbname=a.db, user=a.user, password=a.password)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/small", help="folder that contains csv/ and json/")
    ap.add_argument("--schema-sql", default="sql/01_raw_schema.sql")
    ap.add_argument("--host", default=os.getenv("PGHOST", "localhost"))
    ap.add_argument("--port", default=int(os.getenv("PGPORT", "5432")), type=int)
    ap.add_argument("--db", default=os.getenv("PGDATABASE", "sct"))
    ap.add_argument("--user", default=os.getenv("PGUSER", "postgres"))
    ap.add_argument("--password", default=os.getenv("PGPASSWORD", "postgres"))
    a = ap.parse_args()

    csv_dir = os.path.join(a.data, "csv")
    if not os.path.isdir(csv_dir):
        sys.exit(f"No csv/ folder in {a.data}. Generate the SMALL dataset for PostgreSQL "
                 f"(the large dataset is Parquet-only and meant for PySpark).")
    t0 = time.time()
    conn = connect(a)
    conn.autocommit = False
    cur = conn.cursor()
    cur.execute(open(a.schema_sql, encoding="utf-8").read())
    print("raw schema created")

    for t in CSV_TABLES:
        path = os.path.join(csv_dir, f"{t}.csv")
        with open(path, encoding="utf-8") as fh:
            cur.copy_expert(f"COPY raw.{t} FROM STDIN WITH (FORMAT csv, HEADER true)", fh)
        print(f"  raw.{t:<18} {cur.rowcount:>10,} rows")

    for t, col in JSON_TABLES.items():
        path = os.path.join(a.data, "json", f"{t}.jsonl")
        opener = open
        if not os.path.exists(path):
            path += ".gz"
            opener = gzip.open
        with opener(path, "rt", encoding="utf-8") as fh:
            # Each line is one JSON document. QUOTE/DELIMITER are set to characters that never
            # appear in the data so that COPY passes every line through untouched.
            cur.copy_expert(f"COPY raw.{t} ({col}) FROM STDIN WITH (FORMAT csv, QUOTE e'\\x01', DELIMITER e'\\x02')", fh)
        print(f"  raw.{t:<18} {cur.rowcount:>10,} rows")

    conn.commit()
    cur.execute("ANALYZE")
    conn.commit()
    conn.close()
    print(f"done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
