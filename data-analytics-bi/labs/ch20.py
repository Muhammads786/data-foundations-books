"""Chapter 20: tested executive decision table; not a causal prediction."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pyspark.sql import functions as F
from sct_lab import sql, read_pg, spark_session


def run_lab(out="ch20-figures"):
    result = sql("SELECT * FROM bi_marts.delivery_margin_breakeven "
                 "ORDER BY extra_cost")
    assert len(result) == 3
    r = result.iloc[0]
    assert (r.online_orders,r.newly_free,str(r.lost_fees)) == (4990,527,"5243.65")
    assert r.complete_cost_orders == 4983
    assert list(result.revenue_orders)==[64,64,64]
    assert list(result.contribution_orders)==[177,212,265]
    assert list(result.target_contribution_orders)==[231,297,413]
    assert list(result.clean_contribution_orders)==[169,202,249]
    assert r.suspect_orders==129
    spark = spark_session("df3-ch20")
    try:
        orders = read_pg(spark, "SELECT *, order_ts_local::date AS trading_date "
                         "FROM clean.orders").where(
            "store_id='S000' AND order_status='completed' AND NOT dq_future_ts "
            "AND trading_date >= '2025-01-01' AND trading_date < '2026-01-01'")
        select = (F.col("subtotal") >= 60) & (F.col("subtotal") < 75)
        s = orders.agg(F.count("*").alias("n"),
                       F.sum(F.when(select,1).otherwise(0)).alias("free"),
                       F.sum(F.when(select,F.col("delivery_fee"))
                             .otherwise(0)).alias("fees"),
                       F.sum("delivery_fee").alias("all_fees"),
                       F.sum("goods_amount").alias("goods")).first()
        assert (s.n,s.free,s.fees,s.all_fees,s.goods) == (
            r.online_orders,r.newly_free,r.lost_fees,r.fees_today,r.goods_today)
        # Independent line-cost aggregation, unknown cost stays unknown.
        fact = read_pg(spark,"dw.fact_sales")
        dim = read_pg(spark,"dw.dim_product")
        products = read_pg(spark,"raw.products")
        c = (fact.join(dim,"product_key","left")
             .join(products.select("product_id","unit_cost","unit_price"),"product_id","left")
             .groupBy("order_id").agg(
                 F.sum(F.when(F.col("unit_cost").isNull(),1).otherwise(0))
                 .alias("missing"),
                 F.sum(F.col("quantity")*F.col("unit_cost")).alias("cost"),
                 F.max(F.when(F.col("unit_cost") > F.col("unit_price"),1)
                       .otherwise(0)).alias("suspect")))
        good = orders.join(c,"order_id","left").where("missing=0")
        parity = good.agg(F.count("*").alias("n"),
                          F.round(F.avg(F.col("goods_amount")-F.col("cost")),2)
                          .alias("contribution")).first()
        from decimal import Decimal
        assert parity.n == r.complete_cost_orders
        assert parity.contribution == r.contribution.quantize(Decimal("0.01"))
        target = good.where("subtotal>=60 AND subtotal<75").agg(
            F.round(F.avg(F.col("goods_amount")-F.col("cost")),2)).first()[0]
        clean = good.where("suspect=0").agg(
            F.round(F.avg(F.col("goods_amount")-F.col("cost")),2)).first()[0]
        assert target == r.target_contribution.quantize(Decimal("0.01"))
        assert clean == r.clean_contribution.quantize(Decimal("0.01"))
        assert good.where("suspect=1").count() == r.suspect_orders
        print("Independent population, receipts and both cost sensitivities PASS")
    finally:
        spark.stop()
    print(result.to_string(index=False))
    print("Unknown cost orders:",r.online_orders-r.complete_cost_orders)
    print("No effect is assumed; cost sensitivities are not a forecast.")
    p = Path(out)
    p.mkdir(exist_ok=True)
    result.to_csv(p/"decision.csv",index=False)
    fig, ax = plt.subplots(figsize=(8,3.6))
    x = ["Revenue only"] + [f"Margin, cost A${v}" for v in result.extra_cost]
    y = [int(r.revenue_orders)] + [int(v) for v in result.contribution_orders]
    target = [int(r.revenue_orders)] + [int(v) for v in result.target_contribution_orders]
    positions = range(len(x))
    ax.barh([i-.18 for i in positions],y,height=.34,label="All costed orders",color="#176B9A")
    ax.barh([i+.18 for i in positions],target,height=.34,label="A$60–75 orders",color="#a64b38")
    ax.set_yticks(list(positions),x)
    for i,(a,b) in enumerate(zip(y,target)):
        ax.text(a+3,i-.18,str(a),va="center",fontsize=8)
        ax.text(b+3,i+.18,str(b),va="center",fontsize=8)
    ax.legend(loc="lower right",fontsize=8)
    ax.set(xlabel="Minimum additional annual orders",title="Break-even scenarios")
    ax.set_xlim(0,max(target)*1.17)
    fig.tight_layout()
    fig.savefig(p/"figure20.png",dpi=170)
    plt.close(fig)
    return result


if __name__ == "__main__":
    run_lab()
