"""Chapter 13: rolling-origin planning baselines, checked against PostgreSQL."""
from decimal import Decimal

from pyspark.sql import Window, functions as F


def run_lab():
    from sct_lab import read_pg, spark_session, sql

    spark = spark_session(extra_conf={"spark.sql.session.timeZone": "UTC"})
    stores = read_pg(spark, "raw.stores").where(F.col("store_id") != "S000")
    sales = read_pg(spark, """SELECT sales_date, store_id,
        goods_revenue::numeric(16,2) AS goods_revenue, channel
        FROM curated.daily_sales""")
    data = (sales.where(F.col("channel") == "store")
            .groupBy("store_id", F.trunc("sales_date", "month").alias("month_start"))
            .agg(F.sum("goods_revenue").alias("actual")))
    calendar = spark.range(24).select(
        F.add_months(F.lit("2024-01-01").cast("date"), F.col("id").cast("int"))
        .alias("month_start")
    )
    scaffold = (stores.crossJoin(calendar).join(data, ["store_id", "month_start"], "left")
                .select("store_id", "month_start", F.when(
                    (F.col("opened_date") <= F.col("month_start"))
                    & (F.col("closed_date").isNull()
                       | (F.col("closed_date") >= F.last_day("month_start"))),
                    F.coalesce("actual", F.lit(0)).cast("decimal(16,2)")
                ).alias("actual")))
    w = Window.partitionBy("store_id").orderBy("month_start")
    history = scaffold.select("*", *[F.lag("actual", n).over(w).alias(f"m{n}")
                                    for n in (1, 2, 3, 12, 13, 14, 15)])
    targets = read_pg(spark, """SELECT store_id, month_start, target_goods_revenue
        AS target FROM bi_ref.store_monthly_targets""")
    recent = F.col("m1") + F.col("m2") + F.col("m3")
    last_year = F.col("m13") + F.col("m14") + F.col("m15")
    forecast = (history.where(F.col("month_start") >= F.lit("2025-04-01"))
                .dropna(subset=["actual", "m1", "m2", "m3", "m12", "m13", "m14", "m15"])
                .where(last_year > 0).join(targets, ["store_id", "month_start"])
                .select("store_id", "month_start", "actual", "target",
                        F.col("m12").alias("seasonal_naive"),
                        F.round(recent / 3, 2).alias("trailing_mean"),
                        F.round((F.col("m12") * recent) / last_year, 2).alias("yoy_scaled")))
    money = ("actual", "seasonal_naive", "trailing_mean", "yoy_scaled", "target")
    fields = ("store_id", "month_start", *money)
    projection = ", ".join(f"{c}::text AS {c}" if c in money else c for c in fields)
    pg = sql(f"SELECT {projection} FROM bi_marts.forecast_baselines")

    def key(row):
        return (row[0], str(row[1])[:10], *(Decimal(str(v)) for v in row[2:]))

    from_spark = sorted(key(row) for row in forecast.select(*fields).collect())
    assert from_spark, "No eligible store/month forecasts"
    assert len({r[:2] for r in from_spark}) == len(from_spark)
    assert from_spark == sorted(key(r) for r in pg.itertuples(index=False, name=None))
    print(f"PASS: PostgreSQL and PySpark matched {len(from_spark)} store/month forecasts.")
    print(sql("SELECT * FROM bi_marts.forecast_backtest ORDER BY mae_aud, method")
          .to_string(index=False))


if __name__ == "__main__":
    run_lab()

