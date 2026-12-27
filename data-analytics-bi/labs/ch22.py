"""Chapter 22: one reviewed pack with frozen, explicit populations."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pyspark.sql import functions as F
from sct_lab import sql, spark_session, read_pg


def run_lab(out="ch22-figures"):
    ready = sql("SELECT snapshot_ready FROM bi_ops.close_readiness_log "
                "WHERE run_id='plus_7_days'")
    assert len(ready)==1 and bool(ready.iat[0,0]), "HOLD: readiness"
    score = sql("SELECT * FROM bi_marts.mbr_pack_dec2025 ORDER BY period")
    bridge = sql("SELECT channel,n0,r0,n1,r1,r1-r0 AS delta "
                 "FROM bi_marts.kpi_bridge_monthly "
                 "WHERE month_start=DATE '2025-12-01' ORDER BY channel")
    cohort = sql("SELECT cohort_q,q_age,cohort_size,active_buyers,retention_pct "
                 "FROM bi_marts.cohort_retention_quarterly "
                 "WHERE (cohort_q+q_age*INTERVAL '3 months')::date="
                 "DATE '2025-10-01' ORDER BY cohort_q")
    funnel = sql("SELECT month_start,sessions,viewed,carted,checkout,"
                 "gated_purchased,gated_conv_pct "
                 "FROM bi_marts.web_funnel_monthly "
                 "WHERE month_start=DATE '2025-12-01'")
    plan = sql("SELECT * FROM bi_marts.mbr_q3_plan ORDER BY forecast_month")
    trailing = sql("SELECT * FROM bi_marts.mbr_january_trailing")
    assert len(trailing)==1 and trailing.iloc[0].stores==11
    backtest = sql("SELECT * FROM bi_marts.forecast_backtest ORDER BY mae_aud")
    assert len(score)==2 and len(bridge)==3 and len(cohort)==8
    assert len(funnel)==1 and len(plan)==3 and len(backtest)==4
    dec = score[score.period=="December 2025"].iloc[0]
    assert (dec.orders,str(dec.goods),str(dec.aov))==(1118,"78055.25","69.82")
    assert bridge.r1.sum()==dec.goods and bridge.n1.sum()==dec.orders
    assert (cohort.active_buyers<=cohort.cohort_size).all()
    f = funnel.iloc[0]
    assert f.sessions>=f.viewed>=f.carted>=f.checkout>=f.gated_purchased
    spark = spark_session("df3-ch22")
    try:
        sales = read_pg(spark,"dw.fact_sales").alias("f")
        dates = read_pg(spark,"dw.dim_date")
        orders = read_pg(spark, "SELECT *,order_ts_local::date AS trading_date "
                         "FROM clean.orders").alias("o")
        s = (sales.join(dates,"date_key").join(orders,"order_id")
             .where((F.col("f.order_status")=="completed") &
                    (F.col("o.order_status")=="completed") &
                    ~F.col("o.dq_future_ts")))
        for period,start in (("December 2025","2025-12-01"),
                             ("H1 FY2026","2025-07-01")):
            q = s.where((F.col("month_start")>=start) &
                        (F.col("month_start")<"2026-01-01"))
            amt = F.sum((F.col("net_line_amount")-
                         F.col("allocated_voucher")).cast("decimal(28,10)"))
            v = q.agg(F.countDistinct("order_id").alias("n"),
                      F.round(amt,2).alias("goods"),
                      F.round(amt/F.countDistinct("order_id"),2).alias("aov"))
            row = score[score.period==period].iloc[0]
            assert tuple(v.first())==(row.orders,row.goods,row.aov)
        # Compare each channel and month to the certified fact at order grain.
        br = s.where("month_start IN ('2025-11-01','2025-12-01')")
        bg = br.groupBy(F.col("f.channel").alias("channel"),"month_start").agg(
            F.countDistinct("order_id").alias("n"),
            F.round(F.sum((F.col("net_line_amount")-
                           F.col("allocated_voucher")).cast("decimal(28,10)")),
                    2).alias("goods"))
        from datetime import date
        vals = {(r.channel,r.month_start):(r.n,r.goods) for r in bg.collect()}
        for r in bridge.itertuples():
            assert vals[(r.channel,date(2025,11,1))]==(r.n0,r.r0)
            assert vals[(r.channel,date(2025,12,1))]==(r.n1,r.r1)
        targets = read_pg(spark,"bi_ref.store_monthly_targets")
        cur = read_pg(spark,"curated.daily_sales")
        actual = cur.groupBy("store_id",F.trunc("sales_date","month")
                             .alias("month_start")).agg(
            F.round(F.sum("goods_revenue"),2).alias("actual"))
        ta = targets.join(actual,["store_id","month_start"],"left")
        for period,start in (("December 2025","2025-12-01"),
                             ("H1 FY2026","2025-07-01")):
            q = ta.where((F.col("month_start")>=start) &
                         (F.col("month_start")<"2026-01-01"))
            v = q.agg(F.count("*"),F.sum(F.coalesce("actual",F.lit(0))),
                      F.sum("target_goods_revenue")).first()
            row = score[score.period==period].iloc[0]
            assert tuple(v)==(row.target_rows,row.scoped_actual,row.target)
        stores = read_pg(spark,"raw.stores").select("store_id","opened_date","closed_date")
        pc = (cur.join(stores,"store_id")
              .where("channel='store' AND sales_date >= '2025-01-01' "
                     "AND sales_date < '2025-04-01' AND opened_date <= '2025-01-01' "
                     "AND (closed_date IS NULL OR closed_date > '2025-12-31')")
              .groupBy(F.add_months(F.trunc("sales_date","month"),12)
                       .alias("forecast_month"))
              .agg(F.countDistinct("store_id").alias("stores"),
                   F.round(F.sum("goods_revenue"),2).alias("seasonal_goods")))
        assert {tuple(r) for r in pc.collect()} == {
            tuple(r) for r in plan.itertuples(index=False,name=None)}
        recent = (cur.join(stores,"store_id")
                  .where("channel='store' AND sales_date >= '2025-10-01' "
                         "AND sales_date < '2026-01-01' AND opened_date <= '2025-01-01' "
                         "AND (closed_date IS NULL OR closed_date > '2025-12-31')")
                  .groupBy("store_id").agg(F.round(F.sum("goods_revenue")/3,2).alias("mean")))
        assert tuple(recent.agg(F.count("*"),F.sum("mean")).first()) == (
            trailing.iloc[0].stores,trailing.iloc[0].trailing_goods)
        print("Independent fact-scorecard, bridge, target and both plan checks PASS")
        # Non-sales measures are reconciled against their own input grain,
        # never against fact_sales, which has no web sessions or cohort IDs.
        ev = read_pg(spark,"clean.web_events")
        sess = ev.groupBy("session_id").agg(
            F.min("event_ts").alias("start"),
            *[F.max(F.when(F.col("event_type")==name,1).otherwise(0)).alias(k)
              for k,name in (("v","product_view"),("c","add_to_cart"),
                             ("b","begin_checkout"),("p","purchase"))])
        ds = sess.where(F.date_format(F.from_utc_timestamp("start",
                     "Australia/Sydney"),"yyyy-MM")=="2025-12")
        vv = ds.agg(F.count("*"),F.sum("v"),F.sum(F.col("v")*F.col("c")),
                    F.sum(F.col("v")*F.col("c")*F.col("b")),
                    F.sum(F.col("v")*F.col("c")*F.col("b")*F.col("p"))).first()
        assert tuple(vv)==(f.sessions,f.viewed,f.carted,f.checkout,f.gated_purchased)
        print("Stage-presence funnel parity PASS")
        xref = read_pg(spark,"clean.customer_xref")
        co = (orders.where("order_status='completed' AND NOT dq_future_ts "
                           "AND customer_id IS NOT NULL")
              .join(xref,"customer_id","left")
              .withColumn("master",F.coalesce("master_customer_id","customer_id"))
              .withColumn("q",F.date_trunc("quarter","trading_date").cast("date")))
        first = co.groupBy("master").agg(F.min("q").alias("cohort_q"))
        active = co.where("q='2025-10-01'").select("master").distinct()
        cv = first.join(active.withColumn("active",F.lit(1)),"master","left")
        rows = cv.groupBy("cohort_q").agg(F.count("*"),
                                         F.sum(F.coalesce("active",F.lit(0))))
        assert {tuple(r) for r in rows.collect()} == {
            (r.cohort_q,r.cohort_size,r.active_buyers) for r in cohort.itertuples()}
        print("Eight cohort counts independently reproduced PASS")
    finally:
        spark.stop()
    print(score.to_string(index=False))
    print(bridge.to_string(index=False))
    print(cohort.to_string(index=False))
    print(funnel.to_string(index=False))
    print(plan.to_string(index=False))
    print(trailing.to_string(index=False))
    print(backtest.to_string(index=False))
    p = Path(out)
    p.mkdir(exist_ok=True)
    for name,frame in (("score",score),("bridge",bridge),("cohort",cohort),
                       ("funnel",funnel),("plan",plan),("trailing",trailing),("backtest",backtest)):
        frame.to_csv(p/f"{name}.csv",index=False)
    fig,ax = plt.subplots(2,2,figsize=(9,6.5))
    ax[0,0].bar(bridge.channel,bridge.delta.astype(float),color="#176B9A")
    ax[0,0].axhline(0,color="#555555",lw=1)
    ax[0,0].set(title="December vs November",ylabel="Goods change (AUD)")
    ax[0,1].bar(["view","cart","checkout","purchase"],
                [f.viewed,f.carted,f.checkout,f.gated_purchased],color="#176B9A")
    ax[0,1].set(title="December stage presence",ylabel="Sessions")
    ax[1,0].bar(cohort.cohort_q.astype(str),cohort.retention_pct.astype(float),
                color="#176B9A")
    ax[1,0].tick_params(axis="x",labelrotation=65,labelsize=7)
    ax[1,0].set(title="Q4 2025 buyers by first quarter",ylabel="Active (%)")
    ax[1,1].bar(plan.forecast_month.astype(str),plan.seasonal_goods.astype(float),
                color="#176B9A")
    ax[1,1].scatter([0],[float(trailing.iloc[0].trailing_goods)],
                    marker="D",color="#a64b38",label="Jan trailing mean",zorder=3)
    ax[1,1].legend(fontsize=8)
    ax[1,1].set(title="Q3 FY2026 seasonal and Jan alternative",ylabel="Goods (AUD)")
    ax[1,1].tick_params(axis="x",labelrotation=20)
    fig.tight_layout()
    fig.savefig(p/"figure22.png",dpi=180)
    plt.close(fig)
    return score


if __name__ == "__main__":
    run_lab()
