#!/usr/bin/env python3
"""
DF3-ADDON 1.0.1 — Deterministic Store Monthly Targets Generator (seed 2026)

Generates `bi_ref.store_monthly_targets` for Volume 3 (Data Analytics & BI)
of the Data Foundations series, reading the base Southern Cross Traders (SCT)
dataset read-only.

Design principles:
- Non-circular: FY2025 targets (2024-07-01..2025-06-01) use H2 FY2024
  (2024-01-01..2024-06-30) run-rates; H1 FY2026 targets (2025-07-01..2025-12-01)
  use H1 FY2025 (2024-07-01..2024-12-31) same-month actuals.
- Aligned to Australian Financial Year (1 July – 30 June).
- Documented +15% YoY uplift assumption (`uplift_assumption = 0.1500`).
- Deterministic under `seed = 2026`.
"""

from __future__ import annotations

import argparse
import calendar
import os
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

RELEASE_VERSION = "DF3-ADDON 1.0.1"
# Frozen target-data provenance is intentionally unchanged in release 1.0.1.
ADDON_VERSION = "DF3-ADDON 1.0.0"
DEFAULT_SEED = 2026
UPLIFT_ASSUMPTION = 0.15

# Simple retail seasonal index (mean = 1.00 across 12 months)
SEASONAL_INDEX = {
    1: 0.90,
    2: 0.88,
    3: 0.96,
    4: 0.98,
    5: 1.00,
    6: 1.02,
    7: 0.95,
    8: 0.96,
    9: 0.98,
    10: 1.01,
    11: 1.14,
    12: 1.22,
}


def _load_clean_orders(data_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Read raw orders & stores read-only and apply Vol 1 Ch 10 clean/curated rules."""
    csv_dir = data_dir / "csv"
    orders = pd.read_csv(csv_dir / "orders.csv")
    stores = pd.read_csv(csv_dir / "stores.csv")

    # Deduplicate by order_id keeping earliest created_at (Vol 1 Ch 10 rule)
    orders = orders.sort_values(["order_id", "created_at", "updated_at"]).drop_duplicates(
        subset=["order_id"], keep="first"
    )

    orders["order_ts_dt"] = pd.to_datetime(orders["order_ts"], errors="coerce")

    # S000 is UTC -> convert to Australia/Sydney before filtering date bounds
    s000_mask = orders["store_id"] == "S000"
    s000_local = (
        orders.loc[s000_mask, "order_ts_dt"]
        .dt.tz_localize("UTC")
        .dt.tz_convert("Australia/Sydney")
        .dt.tz_localize(None)
    )
    orders["order_ts_local"] = orders["order_ts_dt"]
    orders.loc[s000_mask, "order_ts_local"] = s000_local

    # Filter completed orders with valid 2024-2025 local timestamps (matches clean.orders & curated.daily_sales)
    orders = orders[
        (orders["order_status"] == "completed")
        & (orders["order_ts_local"] >= "2024-01-01")
        & (orders["order_ts_local"] < "2026-01-01")
    ].copy()

    orders["sales_date"] = orders["order_ts_local"].dt.date
    orders["month_start"] = orders["order_ts_local"].dt.to_period("M").dt.to_timestamp().dt.date

    # Vol 1 Ch 10 goods_amount = subtotal - discount_amount
    orders["goods_amount"] = orders["subtotal"] - orders["discount_amount"].fillna(0.0)

    return orders, stores


def generate_targets(data_dir: Path, seed: int = DEFAULT_SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    orders, stores = _load_clean_orders(data_dir)

    monthly_actuals = (
        orders.groupby(["store_id", "month_start"], as_index=False)
        .agg(goods_revenue=("goods_amount", "sum"), orders=("order_id", "count"))
    )

    # H2 FY2024 baseline (2024-01-01 .. 2024-06-30 = 182 days in leap year 2024)
    h2_fy24_days = (date(2024, 7, 1) - date(2024, 1, 1)).days
    h2_fy24 = orders[
        (orders["order_ts_local"] >= "2024-01-01") & (orders["order_ts_local"] < "2024-07-01")
    ]
    h2_store = (
        h2_fy24.groupby("store_id", as_index=False)
        .agg(rev=("goods_amount", "sum"), cnt=("order_id", "count"))
    )
    h2_store["daily_rev"] = h2_store["rev"] / h2_fy24_days
    h2_store["daily_orders"] = h2_store["cnt"] / h2_fy24_days

    std_stores = stores.loc[stores["store_type"] == "Standard", "store_id"]
    std_rates = h2_store[h2_store["store_id"].isin(std_stores)]
    fallback_daily_rev = float(std_rates["daily_rev"].median())
    fallback_daily_orders = float(std_rates["daily_orders"].median())

    h2_rate_map = h2_store.set_index("store_id")[["daily_rev", "daily_orders"]].to_dict("index")
    h1_fy25_map = monthly_actuals.set_index(["store_id", "month_start"])[
        ["goods_revenue", "orders"]
    ].to_dict("index")

    # Target months: FY2025 (2024-07..2025-06) and H1 FY2026 (2025-07..2025-12)
    target_months = [date(2024, m, 1) for m in range(7, 13)] + [
        date(2025, m, 1) for m in range(1, 13)
    ]

    rows = []
    for _, st in stores.sort_values("store_id").iterrows():
        sid = st["store_id"]
        opened = pd.to_datetime(st["opened_date"]).date()
        closed = pd.to_datetime(st["closed_date"]).date() if pd.notna(st["closed_date"]) else None

        for m_start in target_months:
            days_in_m = calendar.monthrange(m_start.year, m_start.month)[1]
            m_end = date(m_start.year, m_start.month, days_in_m)

            if m_end < opened or (closed is not None and m_start > closed):
                continue

            active_start = max(m_start, opened)
            active_end = min(m_end, closed) if closed is not None else m_end
            active_days = (active_end - active_start).days + 1
            active_frac = active_days / days_in_m

            fy_year = m_start.year + 1 if m_start.month >= 7 else m_start.year
            fiscal_year = f"FY{fy_year}"
            fiscal_half = "H1" if m_start.month >= 7 else "H2"

            noise = float(np.clip(rng.normal(1.0, 0.04), 0.90, 1.12))

            if fiscal_year == "FY2025":
                baseline_period = "H2_FY2024_RUN_RATE"
                rates = h2_rate_map.get(
                    sid, {"daily_rev": fallback_daily_rev, "daily_orders": fallback_daily_orders}
                )
                base_rev = rates["daily_rev"] * active_days * SEASONAL_INDEX[m_start.month]
                base_ord = rates["daily_orders"] * active_days * SEASONAL_INDEX[m_start.month]
            else:
                baseline_period = "H1_FY2025_SAME_MONTH"
                prior_month = date(m_start.year - 1, m_start.month, 1)
                prior = h1_fy25_map.get((sid, prior_month))
                if prior is None or (
                    opened > prior_month
                    and opened.month == prior_month.month
                    and opened.year == prior_month.year
                ):
                    if prior is not None and active_frac == 1.0:
                        prior_last = calendar.monthrange(prior_month.year, prior_month.month)[1]
                        prior_active_days = (date(prior_month.year, prior_month.month, prior_last) - opened).days + 1
                        scale = days_in_m / prior_active_days
                        base_rev = prior["goods_revenue"] * scale
                        base_ord = prior["orders"] * scale
                    else:
                        rates = h2_rate_map.get(
                            sid, {"daily_rev": fallback_daily_rev, "daily_orders": fallback_daily_orders}
                        )
                        base_rev = rates["daily_rev"] * active_days * SEASONAL_INDEX[m_start.month]
                        base_ord = rates["daily_orders"] * active_days * SEASONAL_INDEX[m_start.month]
                else:
                    base_rev = prior["goods_revenue"]
                    base_ord = prior["orders"]

            target_rev = round(base_rev * (1.0 + UPLIFT_ASSUMPTION) * noise, 2)
            target_ord = max(1, int(round(base_ord * (1.0 + UPLIFT_ASSUMPTION) * noise)))
            target_aov = round(target_rev / target_ord, 2)
            rows.append(
                {
                    "store_id": sid,
                    "month_start": m_start.isoformat(),
                    "fiscal_year": fiscal_year,
                    "fiscal_half": fiscal_half,
                    "baseline_period": baseline_period,
                    "uplift_assumption": f"{UPLIFT_ASSUMPTION:.4f}",
                    "target_goods_revenue": f"{target_rev:.2f}",
                    "target_orders": target_ord,
                    "target_aov": f"{target_aov:.2f}",
                    "addon_version": ADDON_VERSION,
                }
            )

    return pd.DataFrame(rows)



def reconcile_against_curated(data_dir: Path) -> None:
    """R1-026: Verify _load_clean_orders reconciles 100% with curated.daily_sales in PostgreSQL."""
    import psycopg2

    orders, _ = _load_clean_orders(data_dir)
    local_monthly = (
        orders.groupby(["store_id", "month_start"], as_index=False)
        .agg(goods_revenue=("goods_amount", "sum"), orders=("order_id", "count"))
    )
    local_monthly["goods_revenue"] = local_monthly["goods_revenue"].round(2)

    pg = dict(
        host=os.getenv("PGHOST", "localhost"),
        port=int(os.getenv("PGPORT", "5432")),
        dbname=os.getenv("PGDATABASE", "sct"),
        user=os.getenv("PGUSER", "postgres"),
        password=os.getenv("PGPASSWORD", "postgres"),
    )
    with psycopg2.connect(**pg) as conn:
        cur_df = pd.read_sql(
            """
            SELECT store_id,
                   date_trunc('month', sales_date)::date AS month_start,
                   round(sum(goods_revenue)::numeric, 2)::float AS goods_revenue,
                   sum(orders)::int AS orders
            FROM curated.daily_sales
            GROUP BY 1, 2
            ORDER BY 1, 2
            """,
            conn,
        )
    cur_df["month_start"] = pd.to_datetime(cur_df["month_start"]).dt.date
    merged = local_monthly.merge(cur_df, on=["store_id", "month_start"], how="outer", suffixes=("_addon", "_curated"))
    diffs = merged[
        (merged["orders_addon"] != merged["orders_curated"])
        | ((merged["goods_revenue_addon"] - merged["goods_revenue_curated"]).abs() > 0.001)
    ]
    assert len(diffs) == 0, f"Drift vs curated.daily_sales detected!\n{diffs}"
    print(f"[{RELEASE_VERSION}] Reconciled {len(merged)} store-months against curated.daily_sales: 0 differences.")

def load_to_postgres(df: pd.DataFrame) -> None:
    import psycopg2

    pg = dict(
        host=os.getenv("PGHOST", "localhost"),
        port=int(os.getenv("PGPORT", "5432")),
        dbname=os.getenv("PGDATABASE", "sct"),
        user=os.getenv("PGUSER", "postgres"),
        password=os.getenv("PGPASSWORD", "postgres"),
    )
    with psycopg2.connect(**pg) as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS bi_ref;")
            cur.execute("DROP TABLE IF EXISTS bi_ref.store_monthly_targets CASCADE;")
            cur.execute(
                """
                CREATE TABLE bi_ref.store_monthly_targets (
                    store_id text NOT NULL,
                    month_start date NOT NULL,
                    fiscal_year text NOT NULL,
                    fiscal_half text NOT NULL,
                    baseline_period text NOT NULL,
                    uplift_assumption numeric(5,4) NOT NULL,
                    target_goods_revenue numeric(12,2) NOT NULL,
                    target_orders integer NOT NULL,
                    target_aov numeric(10,2) NOT NULL,
                    addon_version text NOT NULL,
                    PRIMARY KEY (store_id, month_start)
                );
                """
            )
            cur.executemany(
                """
                INSERT INTO bi_ref.store_monthly_targets (
                    store_id, month_start, fiscal_year, fiscal_half, baseline_period,
                    uplift_assumption, target_goods_revenue, target_orders, target_aov, addon_version
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                list(df.itertuples(index=False, name=None)),
            )
        conn.commit()
    print(f"[{RELEASE_VERSION}] loaded {len(df)} rows into bi_ref.store_monthly_targets")


def main() -> None:
    parser = argparse.ArgumentParser(description=f"Generate {RELEASE_VERSION} store monthly targets (frozen data tag {ADDON_VERSION}).")
    parser.add_argument("--data", type=Path, default=Path("data/small"), help="Path to SCT dataset directory")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Random seed (default: 2026)")
    parser.add_argument("--out", type=Path, default=Path("addons/df3/data"), help="Output directory")
    parser.add_argument("--load-pg", action="store_true", help="Also load into PostgreSQL bi_ref.store_monthly_targets")
    parser.add_argument("--verify-curated", action="store_true", help="Reconcile against curated.daily_sales in PostgreSQL")
    args = parser.parse_args()

    df = generate_targets(args.data, seed=args.seed)
    args.out.mkdir(parents=True, exist_ok=True)
    csv_path = args.out / "store_monthly_targets.csv"
    pq_path = args.out / "store_monthly_targets.parquet"
    df.to_csv(csv_path, index=False)
    df.to_parquet(pq_path, index=False)
    print(f"[{RELEASE_VERSION}] seed={args.seed} rows={len(df)} -> {csv_path}")
    if args.verify_curated or args.load_pg:
        reconcile_against_curated(args.data)
    if args.load_pg:
        load_to_postgres(df)


if __name__ == "__main__":
    main()
