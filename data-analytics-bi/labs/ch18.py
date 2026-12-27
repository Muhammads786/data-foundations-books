"""Chapter 18: parameterised, aggregate-only interactive exploration."""
from datetime import date
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pyspark.sql import functions as F
from sct_lab import sql, read_pg, spark_session


def explore(year, channel):
    if type(year) is not int or year not in (2024, 2025):
        raise ValueError("Choose 2024 or 2025.")
    if channel not in ("all", "app", "store", "web"):
        raise ValueError("Choose all, app, store or web.")
    start, end = date(year, 1, 1), date(year + 1, 1, 1)
    frame = sql("""
        SELECT month_start, sum(orders)::bigint AS orders,
               round(sum(goods_unrounded), 2) AS goods,
               round(sum(goods_unrounded) /
                     nullif(sum(orders), 0), 2) AS aov
        FROM bi_marts.explore_channel_month
        WHERE month_start >= %s AND month_start < %s
          AND (%s = 'all' OR channel = %s)
        GROUP BY month_start ORDER BY month_start
    """, (start, end, channel, channel))
    return frame


def render(frame, year, channel, out):
    out = Path(out)
    out.mkdir(exist_ok=True)
    # Only the selected monthly aggregates enter the browser payload.
    months = pd.to_datetime(frame.month_start)
    goods = frame.goods.astype(float)
    label = f"SCT completed goods | {year} | {channel}"
    fig = go.Figure(go.Scatter(
        x=months, y=goods, mode="lines+markers",
        hovertemplate="%{x|%b %Y}: AUD %{y:,.2f}<extra></extra>",
        line={"color": "#176B9A"}
    ))
    fig.update_layout(title=label, yaxis_title="Goods (AUD)",
                      yaxis_rangemode="tozero", xaxis_title="Month")
    fig.write_html(out / "selection.html", include_plotlyjs=True)
    frame.to_csv(out / "selection.csv", index=False)
    static, ax = plt.subplots(figsize=(8.3, 3.8))
    ax.plot(months, goods, marker="o", color="#176B9A")
    ax.set(title=label, ylabel="Goods (AUD)", xlabel="Month")
    ax.set_ylim(bottom=0)
    ax.grid(axis="y", alpha=.25)
    ax.tick_params(axis="x", labelrotation=20)
    static.tight_layout()
    static.savefig(out / "selection.png", dpi=170)
    plt.close(static)


def run_lab(out="ch18-figures"):
    spark = spark_session("df3-ch18")
    try:
        source = read_pg(spark, "bi_semantic.v_orders_kpi")
        for year in (2024, 2025):
            for channel in ("all", "app", "store", "web"):
                frame = explore(year, channel)
                s = source.where(F.year("month_start") == year)
                if channel != "all":
                    s = s.where(F.col("channel") == channel)
                amount = F.sum(
                    F.col("completed_goods").cast("decimal(28,10)")
                )
                independent = s.groupBy("month_start").agg(
                    F.count("*").alias("orders"),
                    F.round(amount, 2).alias("goods"),
                    F.round(amount / F.count("*"), 2).alias("aov")
                )
                # The pinned case has a populated row in every month.
                assert len(frame) == 12 and frame.month_start.is_unique
                assert {tuple(r) for r in frame.itertuples(
                    index=False, name=None
                )} == {tuple(r) for r in independent.collect()}
                print(f"{year} {channel}: 12 monthly rows, parity PASS")
    finally:
        spark.stop()

    for invalid in ((2026, "all"), (2025, "web' OR 1=1 --"),
                    ("2025", "store")):
        try:
            explore(*invalid)
        except ValueError:
            continue
        raise AssertionError("Unexpected input accepted")

    frame = explore(2025, "all")
    print(frame.tail(1).to_string(index=False))
    render(frame, 2025, "all", out)
    print("Parameter rejection and aggregate-only rendering PASS")
    return frame


if __name__ == "__main__":
    run_lab()
