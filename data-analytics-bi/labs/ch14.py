"""Reconcile the learner's views at the line and order grain."""
from decimal import Decimal
from pyspark.sql import functions as F
from sct_lab import read_pg, spark_session, sql


def run_lab():
    grain = sql("""
        SELECT
          (SELECT count(*) - count(DISTINCT (order_id, line_number))
           FROM bi_semantic.v_sales_star) AS duplicate_lines,
          (SELECT count(*) - count(DISTINCT order_id)
           FROM bi_semantic.v_orders_kpi) AS duplicate_orders,
          (SELECT count(*) FROM dw.fact_sales f
           WHERE f.order_status = 'completed'
             AND EXISTS (
                 SELECT 1 FROM clean.orders o
                 WHERE o.order_id = f.order_id AND NOT o.dq_future_ts
                   AND o.order_status = 'completed'
             ))
            - (SELECT count(*) FROM bi_semantic.v_sales_star) AS lost_lines
    """)
    assert tuple(grain.iloc[0]) == (0, 0, 0), grain
    print(grain.to_string(index=False))
    # Per-order verification catches cancelling rounding or scope errors.
    check = sql("""
        WITH clean_scope AS (
            SELECT order_id, goods_amount FROM clean.orders
            WHERE order_status = 'completed' AND NOT dq_future_ts
        )
        SELECT count(*) AS discrepancies
        FROM clean_scope c
        FULL JOIN bi_semantic.v_orders_kpi b USING (order_id)
        WHERE c.order_id IS NULL OR b.order_id IS NULL
           OR c.goods_amount IS DISTINCT FROM round(b.completed_goods, 2)
    """)
    assert int(check.iloc[0, 0]) == 0, check
    print(check.to_string(index=False))

    spark = spark_session("df3-ch14")
    lines = read_pg(spark, "bi_semantic.v_sales_star")
    order_spark = lines.groupBy("order_id").agg(
        F.sum(F.col("completed_goods").cast("decimal(28,10)")).alias("completed_goods")
    )
    month = "month_start = DATE '2025-12-01'"
    expected = sql(f"""
        SELECT count(*) AS orders, round(sum(completed_goods), 2) AS net,
               round(sum(completed_goods) / count(*), 2) AS aov
        FROM bi_semantic.v_orders_kpi WHERE {month}
    """).iloc[0]
    month_keys = lines.where(month).select("order_id").distinct()
    actual = order_spark.join(month_keys, "order_id").agg(
        F.count("*").alias("orders"),
        F.round(F.sum("completed_goods"), 2).alias("net"),
    ).first()
    assert (actual.orders, actual.net) == (
        int(expected.orders), expected.net
    ), (actual, expected.to_dict())
    assert (actual.orders, actual.net) == (1118, Decimal("78055.25"))
    print(f"December orders: {actual.orders}; goods: {actual.net}; "
          f"AOV: {expected.aov}")
    moved = sql("""
        SELECT count(DISTINCT order_id) AS changed_tier_orders
        FROM bi_semantic.v_sales_star
        WHERE version_at_sale IS NOT NULL AND tier_at_sale <> tier_today
    """)
    print(moved.to_string(index=False))


if __name__ == "__main__":
    run_lab()
