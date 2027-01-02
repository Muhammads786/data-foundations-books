"""Chapter 19: descriptive price readout and uncertainty sensitivity."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import chisquare
from pyspark.sql import functions as F
from sct_lab import sql, spark_session, read_pg


def experiment_gate(assigned, outcomes):
    # Equal planned allocation; set and arm checks precede any readout.
    for frame in (assigned, outcomes):
        if frame.id.isna().any() or not frame.id.is_unique:
            raise ValueError("Invalid or duplicate unit ID")
        if set(frame.arm) != {"control", "treatment"}:
            raise ValueError("Missing or unknown arm")
    if set(assigned.id) != set(outcomes.id):
        raise ValueError("Assignment coverage mismatch")
    joined = assigned.merge(outcomes, on="id", suffixes=("_plan", "_obs"),
                            validate="one_to_one")
    if not joined.arm_plan.eq(joined.arm_obs).all():
        raise ValueError("Arm mismatch")
    if joined.outcome.isna().any():
        raise ValueError("Missing outcome")
    counts = assigned.arm.value_counts()
    p = chisquare(counts)[1]
    if p < .01:
        raise ValueError("Sample ratio mismatch")
    return float(p)


def growth(before, after):
    return after.sum() / before.sum() - 1


def gap(a, b, before, after):
    return 100 * (growth(a[before], a[after]) -
                  growth(b[before], b[after]))


def run_lab(out="ch19-figures"):
    p = sql("SELECT * FROM bi_marts.pricing_product_years "
            "ORDER BY product_key")
    # The frozen case contains a positive baseline and cost for each SKU.
    assert p.product_key.is_unique and len(p) == 284
    assert p.notna().all().all()
    assert (p[["units_before", "units_after", "units_h1", "units_h2"]] > 0).all().all()
    assert (p.snapshot_cost >= 0).all()
    assert (p.price_after >= p.price_before).all()
    p["price_group"] = np.where(p.price_after > p.price_before,
                                "raised", "unchanged")
    a = p[p.price_group == "raised"]
    b = p[p.price_group == "unchanged"]
    assert (len(a), len(b)) == (98, 186)
    print("Price groups:", len(a), len(b))
    # Independent JDBC re-aggregation from the certified fact population.
    spark = spark_session("df3-ch19")
    try:
        f = read_pg(spark, "dw.fact_sales").alias("f")
        d = read_pg(spark, "dw.dim_date").alias("d")
        o = read_pg(spark, "clean.orders").alias("o")
        s = (f.join(d, "date_key").join(o, "order_id")
             .where((F.col("f.order_status") == "completed") &
                    (F.col("o.order_status") == "completed") &
                    ~F.col("o.dq_future_ts") & (F.col("product_key") != -1) &
                    F.col("calendar_year").isin(2024, 2025)))
        v = s.groupBy("product_key", "calendar_year").agg(
            F.sum("quantity").alias("units"),
            F.round(F.sum((F.col("net_line_amount") -
                           F.col("allocated_voucher")).cast("decimal(28,10)")),
                    2).alias("goods"))
        expected = sql("""
            SELECT product_key, 2024 AS yr, units_before AS units,
                   round(goods_before,2) AS goods
            FROM bi_marts.pricing_product_years
            UNION ALL
            SELECT product_key, 2025, units_after, round(goods_after,2)
            FROM bi_marts.pricing_product_years
        """)
        assert {tuple(r) for r in v.collect()} == {
            tuple(r) for r in expected.itertuples(index=False, name=None)
        }
        print("568 SKU-year unit and goods checks PASS")
    finally:
        spark.stop()
    # Work with full precision in SQL; floats only for statistics and chart.
    m = sql("SELECT * FROM bi_marts.pricing_readout_by_dept "
            "ORDER BY department, price_group")
    for col in ("units_before", "units_after", "goods_before", "goods_after",
                "margin_before", "margin_after"):
        m[col] = m[col].astype(float)
    m["volume_growth_pct"] = 100*(m.units_after/m.units_before-1)
    m["goods_growth_pct"] = 100*(m.goods_after/m.goods_before-1)
    m["margin_change"] = m.margin_after-m.margin_before
    print(m[["department","price_group","products","units_before","units_after",
             "volume_growth_pct","goods_growth_pct","margin_change"]].round(2)
          .to_string(index=False))
    for group, q in (("raised",a), ("unchanged",b)):
        print(group, "units", int(q.units_before.sum()), int(q.units_after.sum()),
              "goods", round(q.goods_before.sum(),2), round(q.goods_after.sum(),2))
    # Sample whole SKU rows separately within observed price groups.
    # These draws do not identify a causal effect or account for shared shocks.
    rng = np.random.default_rng(2026)
    draws = []
    for _ in range(2000):
        aa = a.iloc[rng.integers(len(a), size=len(a))]
        bb = b.iloc[rng.integers(len(b), size=len(b))]
        draws.append(gap(aa, bb, "units_before", "units_after"))
    low, high = np.quantile(draws, [.025, .975])
    point = gap(a,b,"units_before","units_after")
    placebo = gap(a,b,"units_h1","units_h2")
    print(f"Volume gap {point:.2f} pp; SKU bootstrap [{low:.2f}, {high:.2f}] pp")
    print(f"Pre-period H2/H1 growth gap {placebo:.2f} pp")
    # Guardrail: measure department shares of completed goods, not a mean of shares.
    mix = m.groupby("department")[["goods_before","goods_after"]].sum()
    print("Department share change (pp):",
          (100*(mix.goods_after/mix.goods_after.sum() -
                mix.goods_before/mix.goods_before.sum())).round(2).to_dict())
    assignment = pd.DataFrame({"id": range(100),
                               "arm": ["control"]*50 + ["treatment"]*50})
    outcome = assignment.assign(outcome=1)
    assert experiment_gate(assignment,outcome) == 1
    failures = [outcome.iloc[:-1], pd.concat([outcome,outcome.iloc[:1]]),
                outcome.assign(arm=outcome.arm.mask(outcome.id==0,"treatment")),
                outcome.assign(outcome=outcome.outcome.mask(outcome.id==0)),
                outcome.assign(id=outcome.id.mask(outcome.id==0,100))]
    for bad in failures:
        try:
            experiment_gate(assignment,bad)
        except ValueError:
            continue
        raise AssertionError("Bad readout accepted")
    skew = assignment.assign(arm=["control"]*80+["treatment"]*20)
    try:
        experiment_gate(skew,skew.assign(outcome=1))
    except ValueError:
        pass
    else:
        raise AssertionError("SRM not stopped")
    print("Illustrative randomised gate: six faults rejected")
    target = Path(out)
    target.mkdir(exist_ok=True)
    m.to_csv(target/"department-readout.csv", index=False)
    pd.DataFrame({"estimate_pp":[point],"low_pp":[low],"high_pp":[high],
                  "pre_period_pp":[placebo]}).to_csv(target/"interval.csv",index=False)
    piv = m.pivot(index="department",columns="price_group",
                  values="volume_growth_pct")
    ax = (piv.raised-piv.unchanged).plot.barh(color="#176B9A",figsize=(8,4))
    ax.axvline(0,color="#555555",lw=1)
    ax.set(xlabel="Raised minus unchanged volume growth (percentage points)",
           ylabel="",title="SCT: observed volume-growth gap by department")
    ax.figure.tight_layout()
    ax.figure.savefig(target/"figure19.png",dpi=170)
    plt.close(ax.figure)
    return m


if __name__ == "__main__":
    run_lab()
