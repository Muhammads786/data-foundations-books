"""
sct_lab - small helpers used in every lab of Data Foundations Volume 1.

    from sct_lab import sql, run, spark_session, read_pg, write_pg

    sql("SELECT count(*) FROM raw.orders")          # -> pandas DataFrame
    spark = spark_session()
    orders = read_pg(spark, "raw.orders")           # -> Spark DataFrame via JDBC
    orders_pq = spark.read.parquet(f"{DATA_DIR}/parquet/orders.parquet")

Connection settings come from environment variables (PGHOST, PGPORT, PGDATABASE,
PGUSER, PGPASSWORD) with defaults that match the Lab 0 setup.
"""
import os

import pandas as pd
import psycopg2

PG = dict(
    host=os.getenv("PGHOST", "localhost"),
    port=int(os.getenv("PGPORT", "5432")),
    dbname=os.getenv("PGDATABASE", "sct"),
    user=os.getenv("PGUSER", "postgres"),
    password=os.getenv("PGPASSWORD", "postgres"),
)
JDBC_URL = f"jdbc:postgresql://{PG['host']}:{PG['port']}/{PG['dbname']}"
JDBC_PROPS = {"user": PG["user"], "password": PG["password"], "driver": "org.postgresql.Driver"}
PG_JDBC_PACKAGE = os.getenv("PG_JDBC_PACKAGE", "org.postgresql:postgresql:42.7.4")
DATA_DIR = os.getenv("SCT_DATA_DIR", "data/small")


def _connect():
    return psycopg2.connect(**PG)


def sql(query, params=None):
    """Run a SELECT in PostgreSQL and return the result as a pandas DataFrame."""
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            if cur.description is None:
                return None
            cols = [c.name for c in cur.description]
            return pd.DataFrame(cur.fetchall(), columns=cols)


def run(statement, params=None):
    """Run DDL/DML (CREATE, INSERT, UPDATE...) in PostgreSQL and commit."""
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(statement, params)
            return cur.rowcount


def spark_session(app="sct-lab", use_jdbc=True, extra_conf=None):
    """Create (or reuse) a local Spark session configured for the labs.

    - session time zone = UTC (so timestamps print the same for every reader)
    - small shuffle partition count (we run on one machine)
    - the PostgreSQL JDBC driver is downloaded from Maven Central on first use
    """
    from pyspark.sql import SparkSession

    b = (SparkSession.builder.appName(app).master("local[*]")
         .config("spark.sql.session.timeZone", "UTC")
         .config("spark.sql.shuffle.partitions", "8")
         .config("spark.driver.memory", os.getenv("SPARK_DRIVER_MEMORY", "4g")))
    if use_jdbc:
        b = b.config("spark.jars.packages", PG_JDBC_PACKAGE)
    for k, v in (extra_conf or {}).items():
        b = b.config(k, v)
    spark = b.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def read_pg(spark, table_or_query):
    """Read a PostgreSQL table (e.g. 'raw.orders') or a SELECT statement into Spark via JDBC."""
    src = table_or_query.strip()
    if src.lower().startswith("select") or src.lower().startswith("with"):
        src = f"({src}) AS q"
    return spark.read.jdbc(JDBC_URL, src, properties=JDBC_PROPS)


def write_pg(df, table, mode="overwrite"):
    """Write a Spark DataFrame to PostgreSQL via JDBC (mode: overwrite | append)."""
    df.write.jdbc(JDBC_URL, table, mode=mode, properties=JDBC_PROPS)


def show(df, n=20):
    """Pretty-print the first n rows of a Spark or pandas DataFrame."""
    if hasattr(df, "toPandas"):
        return df.limit(n).toPandas()
    return df.head(n)
