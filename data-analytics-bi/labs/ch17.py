"""Chapter 17: two dashboard audiences, two grains, explicit QA."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from pyspark.sql import functions as F
from sct_lab import read_pg, spark_session, sql


def run_lab(out="ch17-figures"):
    out = Path(out)
    out.mkdir(exist_ok=True)
    executive = sql("""
        SELECT * FROM bi_marts.exec_dashboard_feed ORDER BY month_start
    """)
    ops = sql("""
        SELECT * FROM bi_marts.ops_dashboard_feed ORDER BY device_id
    """)
    qa = sql("""
        SELECT * FROM bi_ops.dashboard_qa_reconciliation ORDER BY month_start
    """)
    assert len(executive) == 12 and executive.month_start.is_unique
    assert len(qa) == 12 and qa.sales_ok.all()
    assert ops.device_id.is_unique and len(ops) == 8
    assert ops.target_temp_c.notna().all()
    cols = ["missing_slots", "invalid_slots", "late_slots",
            "warm_slots", "within_slots"]
    assert (ops[cols].sum(axis=1) == ops.expected_slots).all()
    assert (ops.expected_slots == 5760).all()
    spark = spark_session("df3-ch17")
    sales = read_pg(spark, "bi_semantic.v_orders_kpi")
    monthly = sales.where(
        F.col("month_start").between("2025-01-01", "2025-12-01")
    ).groupBy("month_start").agg(
        F.count("*").alias("orders"),
        F.round(F.sum(F.col("completed_goods").cast("decimal(28,10)")), 2)
        .alias("goods")
    )
    assert {(r.month_start, r.orders, r.goods) for r in monthly.collect()} == {
        (r.month_start, r.orders, r.goods) for r in executive.itertuples()}
    prior = sales.where(
        F.col("month_start").between("2024-01-01", "2024-12-01")
    ).groupBy(F.add_months("month_start", 12).alias("month_start")).agg(
        F.round(F.sum(F.col("completed_goods").cast("decimal(28,10)")), 2)
        .alias("goods")
    )
    assert {(r.month_start, r.goods) for r in prior.collect()} == {
        (r.month_start, r.prior_year_goods) for r in executive.itertuples()}
    targets = read_pg(spark, "bi_marts.target_variance_monthly")
    scoped = targets.where(
        F.col("month_start").between("2025-01-01", "2025-12-01")
    ).groupBy("month_start").agg(
        F.count("*").alias("rows"),
        F.sum("actual_revenue").alias("actual"),
        F.sum("target_revenue").alias("target")
    )
    assert {(r.month_start, r.rows, r.actual, r.target)
            for r in scoped.collect()} == {
        (r.month_start, r.target_rows, r.scoped_actual, r.scoped_target)
        for r in executive.itertuples()}
    spark.stop()
    print("Sales and target scope SQL/JDBC Spark parity: PASS")
    print("Device-slot conservation: PASS")
    for name, frame in [("executive", executive), ("operations", ops),
                        ("qa", qa)]:
        frame.to_csv(out / f"{name}.csv", index=False)
    last = executive.iloc[-1]
    print(last.to_string())
    print(ops.to_string(index=False))

    fig, (a, b) = plt.subplots(2, 1, figsize=(8.3, 6.0))
    fig.suptitle("SCT executive scorecard | December 2025", fontsize=14)
    m = pd.to_datetime(executive.month_start)
    a.plot(m, executive.goods.astype(float), marker="o",
           label="2025 completed goods", color="#176B9A")
    a.plot(m, executive.prior_year_goods.astype(float), ls="--",
           label="Same month last year", color="#767676")
    a.set_ylabel("AUD")
    a.set_ylim(0, 1.15 * float(executive.goods.max()))
    a.legend(fontsize=8, loc="upper left")
    a.set_title(f"December: AUD {last.goods:,.2f} | "
                f"{last.orders:,} orders | AOV {last.aov:,.2f} AUD",
                fontsize=10)
    b.plot(m, executive.scoped_attainment_pct.astype(float),
           marker="o", color="#176B9A")
    b.axhline(100, color="#767676", ls="--", label="100% of target")
    b.set_ylabel("Attainment (%)")
    b.set_ylim(0, 1.10 * float(executive.scoped_attainment_pct.max()))
    b.legend(fontsize=8)
    b.set_title("Target-covered store-months only (weighted total)",
                fontsize=10)
    for ax in (a, b):
        ax.grid(axis="y", alpha=.25)
        ax.tick_params(axis="x", labelrotation=20)
    fig.tight_layout(rect=(0, 0, 1, .94))
    fig.savefig(out / "executive.png", dpi=170)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.3, 4.5))
    p = ops.set_index("device_id")
    colors = ["#777777", "#D9A441", "#987EA6", "#B44C44"]
    for i, col in enumerate(cols[:-1]):
        ax.barh(range(len(p)), p[col], left=p[cols[:i]].sum(axis=1)
                if i else 0, color=colors[i], label=col.replace("_", " "))
    ax.set_yticks(range(len(p)), p.index)
    ax.invert_yaxis()
    ax.set_xlabel("15-minute slots (exception counts, not incidents)")
    ax.set_title("Freezer review | 1 Oct–29 Nov 2025 UTC")
    ax.legend(ncol=4, fontsize=8, loc="upper center",
              bbox_to_anchor=(.5, -.16))
    ax.grid(axis="x", alpha=.25)
    fig.tight_layout(rect=(0, .08, 1, 1))
    fig.savefig(out / "operations.png", dpi=170)
    plt.close(fig)
    print("CH17 DASHBOARD QA PASS")


if __name__ == "__main__":
    run_lab()
