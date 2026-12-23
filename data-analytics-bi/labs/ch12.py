"""Recalculate Chapter 12 evidence with PySpark and compare all keyed rows."""
from pyspark.sql import Window, functions as F


def aggregate(data, check_name, month_column, segment, flag, missing):
    return (data.withColumn("month_start", F.trunc(F.to_date(month_column), "month"))
            .withColumn("segment", segment)
            .groupBy("month_start", "segment")
            .agg(F.count("*").alias("inspected"),
                 F.count(F.when(flag, 1)).alias("flagged"),
                 F.count(F.when(missing, 1)).alias("unavailable"))
            .withColumn("check_name", F.lit(check_name)))


def run_lab():
    from sct_lab import read_pg, spark_session, sql

    spark = spark_session(extra_conf={"spark.sql.session.timeZone": "UTC"})
    # Transport time values as strings so Spark's explicit UTC interpretation
    # does not depend on the JDBC driver's default time zone.
    orders = read_pg(spark, """SELECT order_ts_local::date::text AS local_day,
        (order_instant AT TIME ZONE 'UTC')::text AS event_utc,
        created_at::text AS arrival_utc, channel, order_status, dq_future_ts
        FROM clean.orders""")
    pos = orders.where(
        (F.col("channel") == "store") & (F.col("order_status") == "completed")
        & ~F.col("dq_future_ts") & F.col("local_day").between("2025-01-01", "2025-12-31")
    )
    lag = (F.unix_micros(F.to_timestamp("arrival_utc"))
           - F.unix_micros(F.to_timestamp("event_utc")))
    a = aggregate(pos, "pos_arrival", "local_day", F.lit("store"),
                  lag > 86_400_000_000,
                  F.col("event_utc").isNull() | F.col("arrival_utc").isNull())

    events = read_pg(spark, """SELECT event::text AS payload,
        (loaded_at AT TIME ZONE 'UTC')::text AS loaded
        FROM raw.web_events""")
    for col, path in {
        "id": "$.event_id", "kind": "$.event_type", "device": "$.device.type",
        "event_ts": "$.event_ts", "version": "$.schema_version",
        "old_id": "$.properties.product_id", "new_id": "$.properties.item_id",
    }.items():
        events = events.withColumn(col, F.get_json_object("payload", path))
    sequence = Window.partitionBy("id").orderBy(F.col("loaded").asc_nulls_last(), "payload")
    app = (events.where(F.col("id").isNotNull() & (F.col("kind") == "product_view")
                        & (F.col("device") == "mobile_app"))
           .withColumn("copy", F.row_number().over(sequence)).where(F.col("copy") == 1)
           .withColumn("observed", F.to_date(F.to_timestamp("event_ts")))
           .where(F.col("observed").between("2025-03-01", "2025-04-30")))
    b = aggregate(app, "app_old_key", "observed",
                  F.coalesce("version", F.lit("unknown")),
                  F.col("old_id").isNull() & F.col("new_id").isNotNull(),
                  F.col("old_id").isNull() & F.col("new_id").isNull())

    deliveries = read_pg(spark, """SELECT carrier, dispatched_ts::text AS sent,
        delivered_ts::text AS received FROM raw.deliveries""")
    deliveries = deliveries.withColumn("day", F.to_date("sent")).where(
        F.col("day").between("2025-01-01", "2025-12-31"))
    c = aggregate(deliveries, "delivery_inversion", "day",
                  F.coalesce("carrier", F.lit("unknown")),
                  F.to_timestamp("received") < F.to_timestamp("sent"),
                  F.col("received").isNull())
    fields = ["month_start", "check_name", "segment", "inspected", "flagged", "unavailable"]
    rows = a.unionByName(b).unionByName(c).select(*fields).collect()
    spark_result = sorted((str(r[0]), *r[1:]) for r in rows)
    pg = sql("SELECT " + ", ".join(fields) + " FROM bi_marts.anomaly_triage_log")
    pg_result = sorted((str(row[0])[:10], *row[1:])
                       for row in pg.itertuples(index=False, name=None))
    assert spark_result == pg_result, "Triage counts disagree at month/check/segment grain"
    assert all(0 <= r[4] + r[5] <= r[3] for r in spark_result)
    print(pg.sort_values(fields[:3]).to_string(index=False))
    print(f"PASS: reconciled {len(rows)} month/check/segment rows.")


if __name__ == "__main__":
    run_lab()

