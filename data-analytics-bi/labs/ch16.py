"""Chapter 16: reconcile four chart inputs before rendering."""
from pathlib import Path
from decimal import Decimal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from pyspark.sql import functions as F
from sct_lab import read_pg, spark_session, sql

BLUE, GREY = "#176B9A", "#767676"


def run_lab(out="ch16-figures"):
    out = Path(out)
    out.mkdir(exist_ok=True)
    channels = sql("""
        SELECT * FROM bi_marts.viz_channel_indexed
        ORDER BY channel, month_start
    """)
    cohort = sql("""
        SELECT cohort_q, q_age, cohort_size, retention_pct
        FROM bi_marts.cohort_retention_quarterly
        ORDER BY cohort_q, q_age
    """)
    pareto = sql("""
        SELECT overall_rank, product_id, goods_revenue, cum_rev_pct
        FROM bi_marts.product_pareto ORDER BY overall_rank
    """)
    stores = sql("""
        SELECT store_id, month_start,
               round(sum(completed_goods), 2) AS goods
        FROM bi_semantic.v_sales_star WHERE channel = 'store'
        GROUP BY store_id, month_start ORDER BY store_id, month_start
    """)
    # Recompute every chart total from line-grain JDBC rows.
    spark = spark_session("df3-ch16")
    lines = read_pg(spark, "bi_semantic.v_sales_star")
    exact = F.col("completed_goods").cast("decimal(28,10)")
    monthly = lines.groupBy("channel", "month_start").agg(
        F.round(F.sum(exact), 2).alias("goods")
    )
    expected = {(r.channel, r.month_start): r.goods
                for r in channels.itertuples()}
    actual = {(r.channel, r.month_start): r.goods
              for r in monthly.collect()}
    assert expected == actual, "Channel totals differ"
    base = {r.channel: r.goods for r in channels.itertuples()
            if str(r.month_start) == "2024-01-01"}
    assert set(base) == set(channels.channel) and all(
        x > 0 for x in base.values())
    for r in channels.itertuples():
        assert r.base_goods == base[r.channel]
        assert r.idx == (100 * r.goods / r.base_goods).quantize(
            Decimal(".01"), rounding="ROUND_HALF_UP")
    assert len(channels) == 72
    physical = lines.where(F.col("channel") == "store").groupBy(
        "store_id", "month_start"
    ).agg(F.round(F.sum(exact), 2).alias("goods"))
    assert {(r.store_id, r.month_start): r.goods
            for r in stores.itertuples()} == {
        (r.store_id, r.month_start): r.goods for r in physical.collect()
    }
    # Chapters 6 and 7 own their populations and definitions.
    # Validate the shape and the cumulative curve, rather than relabel it.
    assert len(cohort) == 64 and cohort.retention_pct.isna().sum() == 28
    assert (cohort.loc[cohort.q_age == 0, "retention_pct"] == 100).all()
    assert len(pareto) == 284 and pareto.cum_rev_pct.iloc[-1] == 100
    total = sum(pareto.goods_revenue)
    running = Decimal(0)
    for r in pareto.itertuples():
        running += r.goods_revenue
        assert r.cum_rev_pct == (100 * running / total).quantize(
            Decimal(".01"), rounding="ROUND_HALF_UP")
    assert pareto.goods_revenue.is_monotonic_decreasing
    for name, frame in [("channel", channels), ("cohort", cohort),
                        ("pareto", pareto), ("store", stores)]:
        frame.to_csv(out / f"{name}.csv", index=False)

    def finish(fig, name):
        fig.savefig(out / f"{name}.png", dpi=160, bbox_inches="tight")
        plt.close(fig)

    # Index is a relative level, not a dollar total.
    fig, ax = plt.subplots(figsize=(8, 3.6), layout="constrained")
    for channel, g in channels.groupby("channel"):
        x = pd.to_datetime(g.month_start)
        y = g.idx.astype(float)
        ax.plot(x, y, label=channel, color=BLUE if channel == "app" else GREY,
                linestyle={"app": "-", "store": "--", "web": ":"}[channel])
    ax.axhline(100, color="black", linewidth=.7)
    ax.set(title="Channel goods revenue, January 2024 = 100",
           ylabel="Index", ylim=(0, None))
    ax.legend(frameon=False, ncol=3)
    finish(fig, "channel")

    mat = cohort.pivot(index="cohort_q", columns="q_age",
                       values="retention_pct").astype(float)
    fig, ax = plt.subplots(figsize=(7.6, 4.7), layout="constrained")
    cmap = plt.get_cmap("Blues").copy()
    cmap.set_bad("#dddddd")
    im = ax.imshow(np.ma.masked_invalid(mat), vmin=0, vmax=100, cmap=cmap)
    for i in range(len(mat.index)):
        for j in range(len(mat.columns)):
            v = mat.iloc[i, j]
            ax.text(j, i, "–" if np.isnan(v) else f"{v:.0f}",
                    ha="center", va="center", fontsize=8,
                    color="white" if v > 65 else "black")
    ax.set_xticks(range(8), [f"Q{i}" for i in range(8)])
    ax.set_yticks(range(8), [str(x) for x in mat.index])
    ax.set(title="Buyer retention (%) | grey = not yet observable",
           xlabel="Quarters since first observed purchase")
    fig.colorbar(im, ax=ax, label="% of cohort", shrink=.8)
    finish(fig, "cohort")

    fig, ax = plt.subplots(figsize=(7.6, 3.6), layout="constrained")
    x = np.r_[0, pareto.overall_rank.to_numpy()]
    y = np.r_[0, pareto.cum_rev_pct.astype(float).to_numpy()]
    ax.plot(x, y, color=BLUE)
    ax.axhline(80, color=GREY, linestyle="--")
    hit = pareto.loc[pareto.cum_rev_pct >= 80].iloc[0]
    ax.scatter([hit.overall_rank], [float(hit.cum_rev_pct)], color=BLUE)
    ax.annotate(f"{hit.overall_rank} SKUs (first at or above 80%)",
                (hit.overall_rank, float(hit.cum_rev_pct)),
                xytext=(10, -25), textcoords="offset points")
    ax.set(xlabel="SKUs ranked by revenue", ylabel="Cumulative goods %",
           ylim=(0, 105), xlim=(0, len(pareto)),
           title="Known-product revenue concentration")
    finish(fig, "pareto")

    # Four illustrative stores, selected by stable ID rather than outcome.
    chosen = sorted(stores.store_id.unique())[:4]
    fig, axes = plt.subplots(2, 2, figsize=(8, 5),
                             sharey=True, sharex=True, layout="constrained")
    months = pd.date_range("2024-01-01", "2025-12-01", freq="MS")
    for ax, store in zip(axes.flat, chosen):
        g = stores[stores.store_id == store].copy()
        g.index = pd.to_datetime(g.month_start)
        # Missing months are gaps, not invented zeroes.
        ax.plot(months, g.goods.astype(float).reindex(months),
                color=BLUE if store == "S002" else GREY)
        ax.set_title(store)
        ax.set_xticks(months[::6], [d.strftime("%b %y") for d in months[::6]])
        ax.yaxis.set_major_formatter(mticker.StrMethodFormatter("{x:,.0f}"))
    ymax = float(stores.loc[stores.store_id.isin(chosen), "goods"].max())
    axes[0, 0].set_ylim(0, ymax * 1.08)
    assert all(ax.get_ylim()[1] >= ymax for ax in axes.flat)
    fig.suptitle("Physical-store monthly goods revenue (AUD)")
    finish(fig, "store")
    print("Channel months:", len(channels), "cohort censored:", 28)
    print("Known SKUs:", len(pareto), "80% crossing rank:", hit.overall_rank)
    print("Store months:", len(stores), "illustrative stores:", chosen)
    print(channels[channels.month_start.astype(str) ==
                   "2025-12-01"].to_string(index=False))
    print("CH16 FOUR CHART INPUTS PASS")


if __name__ == "__main__":
    run_lab()
