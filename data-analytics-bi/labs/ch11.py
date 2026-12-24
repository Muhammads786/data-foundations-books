"""Chapter 11 learner lab: build Spark inputs, then reconcile PostgreSQL."""
from decimal import Decimal
from fractions import Fraction


def bridge(rows):
    """Return exact fractions of a dollar. No rounding before reconciliation."""
    n0, n1 = rows[0]["all_n0"], rows[0]["all_n1"]
    r0, r1 = map(Fraction, (rows[0]["all_r0"], rows[0]["all_r1"]))
    if n0 == 0 or n1 == 0 or any(r["n0"] == 0 for r in rows):
        # Prior mix or AOV is undefined; show an explicit residual instead.
        return None, None, None, r1 - r0
    a0 = r0 / n0
    volume = (n1 - n0) * a0
    mix = sum((r["n1"] - Fraction(n1 * r["n0"], n0))
              * Fraction(r["r0"]) / r["n0"] for r in rows)
    within = sum(Fraction(r["r1"]) - r["n1"] * Fraction(r["r0"]) / r["n0"]
                 for r in rows)
    assert volume + mix + within == r1 - r0
    return volume, mix, within, r1 - r0


def spark_inputs(orders, stores):
    from pyspark.sql import Window, functions as F

    eligible = orders.where(
        (F.col("order_status") == "completed") & ~F.col("dq_future_ts")
    ).withColumn("day", F.to_date("order_ts_local"))
    assert eligible.where(
        F.col("goods_amount").isNull() | F.col("day").isNull()
        | ~F.coalesce(F.col("channel").isin("store", "web", "app"), F.lit(False))
    ).count() == 0, "Review unmapped or incomplete eligible rows before bridging"

    monthly = (eligible.where(F.col("day").between("2024-12-01", "2025-12-31"))
               .groupBy(F.trunc("day", "month").alias("month_start"), "channel")
               .agg(F.count("*").alias("orders"), F.sum("goods_amount").alias("goods")))
    spark = orders.sparkSession
    months = spark.range(13).select(
        F.add_months(F.lit("2024-12-01").cast("date"), F.col("id").cast("int"))
        .alias("month_start")
    )
    channels = spark.createDataFrame([("store",), ("web",), ("app",)], ["channel"])
    totals_win = Window.partitionBy("month_start")
    lag_win = Window.partitionBy("channel").orderBy("month_start")
    series = (months.crossJoin(channels)
              .join(monthly, ["month_start", "channel"], "left")
              .fillna({"orders": 0, "goods": 0})
              .withColumn("all_n", F.sum("orders").over(totals_win))
              .withColumn("all_r", F.sum("goods").over(totals_win)))
    paired = series.select(
        "month_start", "channel",
        F.lag("orders").over(lag_win).alias("n0"), F.col("orders").alias("n1"),
        F.lag("goods").over(lag_win).alias("r0"), F.col("goods").alias("r1"),
        F.lag("all_n").over(lag_win).alias("all_n0"), F.col("all_n").alias("all_n1"),
        F.lag("all_r").over(lag_win).alias("all_r0"), F.col("all_r").alias("all_r1"),
    ).where(F.col("n0").isNotNull())

    annual = (eligible.where((F.col("channel") == "store")
                              & F.col("day").between("2024-01-01", "2025-12-31"))
              .groupBy("store_id", F.year("day").alias("year"))
              .agg(F.sum("goods_amount").alias("goods"))
              .groupBy("store_id").pivot("year", [2024, 2025]).sum("goods"))
    same_store = (stores.where(F.col("store_id") != "S000")
                  .join(annual, "store_id", "left")
                  .select(
                      "store_id",
                      F.coalesce(
                          (F.to_date("opened_date") <= F.lit("2024-01-01"))
                          & (F.col("closed_date").isNull()
                             | (F.to_date("closed_date") >= F.lit("2025-12-31"))),
                          F.lit(False),
                      ).alias("comparable"),
                      F.coalesce(F.col("2024"), F.lit(0)).alias("goods_2024"),
                      F.coalesce(F.col("2025"), F.lit(0)).alias("goods_2025"),
                  ))
    return paired, same_store


def run_lab():
    from itertools import groupby
    from sct_lab import read_pg, spark_session, sql

    spark = spark_session(extra_conf={"spark.sql.session.timeZone": "UTC"})
    # Pass reporting date and exact cents over JDBC, not wall-clock timestamps
    # or binary floats. Spark still groups the independent order-level inputs.
    orders = read_pg(spark, """SELECT order_ts_local::date AS order_ts_local,
                                      channel, store_id, order_status, dq_future_ts,
                                      goods_amount::numeric(18,2) AS goods_amount
                               FROM clean.orders""")
    stores = read_pg(spark, "raw.stores")
    paired_sp, stores_sp = spark_inputs(orders, stores)
    # Cast PostgreSQL money to text to prevent pandas converting Decimal to float.
    fields = ("month_start", "channel", "n0", "n1", "r0", "r1",
              "all_n0", "all_n1", "all_r0", "all_r1")
    money = {"r0", "r1", "all_r0", "all_r1", "goods_2024", "goods_2025"}
    store_fields = ("store_id", "comparable", "goods_2024", "goods_2025")

    def canonical(records, columns):
        def normalise(k, value):
            if k in money:
                return Decimal(str(value))
            if k == "month_start":
                return str(value)[:10]
            return value
        return sorted(tuple(normalise(k, r[k]) for k in columns) for r in records)

    def pg_records(view, cols):
        projection = ", ".join(f"{c}::text AS {c}" if c in money else c for c in cols)
        return sql(f"SELECT {projection} FROM bi_marts.{view}").to_dict("records")

    sp_rows = [r.asDict() for r in paired_sp.collect()]
    sp_stores = [r.asDict() for r in stores_sp.collect()]
    assert canonical(sp_rows, fields) == canonical(
        pg_records("kpi_bridge_monthly", fields), fields
    ), "Monthly bridge inputs disagree"
    assert canonical(sp_stores, store_fields) == canonical(
        pg_records("same_store_growth", store_fields), store_fields
    ), "Comparable store inputs disagree"
    assert len({(r["month_start"], r["channel"]) for r in sp_rows}) == 36
    print("Month        Volume      Mix     Within      Total")
    for month, group in groupby(
        sorted(sp_rows, key=lambda r: r["month_start"]), key=lambda r: r["month_start"]
    ):
        values = bridge(list(group))
        output = ["n/a" if v is None else f"{float(v):.2f}" for v in values]
        print(month, " | ".join(output))
    for comparable in (True, False):
        relevant = [r for r in sp_stores if r["comparable"] == comparable]
        before = sum(r["goods_2024"] for r in relevant)
        after = sum(r["goods_2025"] for r in relevant)
        print("Comparable" if comparable else "Estate changes",
              len(relevant), before, after, after - before)
    print("PASS: PostgreSQL and PySpark inputs agree at both reporting grains.")


if __name__ == "__main__":
    run_lab()
