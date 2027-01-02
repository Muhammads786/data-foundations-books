"""Chapter 21: retrospective readiness plus planted failure cases."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pyspark.sql import functions as F
from sct_lab import sql, spark_session, read_pg


def ready(final, arrived, late, unknown, mismatched):
    return final > 0 and arrived == final and late == unknown == mismatched == 0


def run_lab(out="ch21-figures"):
    staged = sql("SELECT * FROM bi_ops.close_readiness_log ORDER BY cutoff_utc")
    alert = sql("SELECT * FROM bi_ops.variance_alerts ORDER BY store_id")
    assert len(staged)==2 and alert.store_id.is_unique
    assert list(staged.arrived_orders)==[1115,1118]
    assert list(staged.snapshot_ready)==[False,True]
    assert set(alert.loc[alert.action=="investigate","store_id"])=={
        "S004","S007","S009"}
    for r in staged.itertuples():
        assert bool(r.snapshot_ready) == ready(r.final_source_orders,
            r.arrived_orders,r.late_orders,r.unknown_arrival,r.mismatched)
    assert ready(10,10,0,0,0)
    for vals in [(10,9,1,0,0),(10,9,0,1,0),(10,10,0,0,1),(0,0,0,0,0)]:
        assert not ready(*vals)
    # Source-order arrival clock is UTC, even though order_ts_local is local.
    spark = spark_session("df3-ch21")
    try:
        s = read_pg(spark, "SELECT *, order_ts_local::date AS trading_date, "
                    "created_at::text AS arrival_text FROM clean.orders").where(
            "order_status='completed' AND NOT dq_future_ts AND "
            "trading_date >= '2025-12-01' AND trading_date < '2026-01-01'")
        for r in staged.itertuples():
            # Compare timestamp without timezone values in the pinned UTC session.
            cutoff = F.lit(str(r.cutoff_utc)).cast("timestamp")
            a = s.agg(F.count("*").alias("n"),
                      F.sum(F.when(F.to_timestamp("arrival_text") < cutoff,1)
                            .otherwise(0)).alias("known"),
                      F.sum(F.when(F.to_timestamp("arrival_text") >= cutoff,1)
                            .otherwise(0)).alias("late"),
                      F.sum(F.when(F.col("created_at").isNull(),1)
                            .otherwise(0)).alias("unknown"),
                      F.sum(F.when(F.to_timestamp("arrival_text") < cutoff,
                                   F.col("goods_amount"))).alias("goods")).first()
            assert (a.n,a.known,a.late,a.unknown,a.goods)==(
                r.final_source_orders,r.arrived_orders,r.late_orders,
                r.unknown_arrival,r.arrived_goods)
        print("Two cutoff arrival and goods checks PASS; four faults stopped")
    finally:
        spark.stop()
    print(staged.to_string(index=False))
    print(alert.to_string(index=False))
    p = Path(out)
    p.mkdir(exist_ok=True)
    staged.to_csv(p/"readiness.csv",index=False)
    alert.to_csv(p/"alerts.csv",index=False)
    fig, ax = plt.subplots(figsize=(7.6,3.6))
    ax.barh(alert.store_id,alert.dollar_variance.astype(float),
            color=["#a64b38" if x=="investigate" else "#176B9A"
                   for x in alert.action])
    ax.axvline(0,color="#555555",lw=1)
    ax.set(xlabel="Actual minus target (AUD)",title="December 2025 target variance")
    fig.tight_layout()
    fig.savefig(p/"figure21.png",dpi=170)
    plt.close(fig)
    return staged


if __name__ == "__main__":
    run_lab()
