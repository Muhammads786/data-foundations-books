"""DF4-ADDON: a randomised win-back test for Data Foundations Volume 4.

Reads dw.customer_orders (read-only) and writes three tables in ds_addon:
  winback_assignment  eligible customers, randomised to control or treatment
  winback_outcomes    orders in the test window: real base orders, plus
                      simulated extra orders for treatment only
  truth               the true effect and how it was generated (for Truth checks)

Deterministic: seed 2026, customers processed in customer_id order.
Run it with the limited ds_ role, never the bootstrap owner.
"""

import argparse
from contextlib import closing

import numpy as np
import psycopg2

ADDON_VERSION = "1.0.0"
SEED = 2026
SCHEMA = "ds_addon"
ASSIGNED_ON = "2025-10-01"  # decision date: same as the Chapter 2 decision card
WINDOW_END = "2026-01-01"  # test window is 1 Oct to 31 Dec 2025, exclusive end
LAPSED_DAYS = 90  # eligible: no order in the 90 days before ASSIGNED_ON
TREATMENT_SHARE = 0.5
# True effect: a treated customer who would NOT have bought in the window
# buys once more with this probability. Nothing else changes.
P_EXTRA_IF_NONBUYER = 0.10
EXTRA_SPEND_SIGMA = 0.5  # lognormal spread around the median order value

DDL = [
    f"DROP TABLE IF EXISTS {SCHEMA}.winback_outcomes",
    f"DROP TABLE IF EXISTS {SCHEMA}.winback_assignment",
    f"DROP TABLE IF EXISTS {SCHEMA}.truth",
    f"""CREATE TABLE {SCHEMA}.winback_assignment (
        customer_id int PRIMARY KEY, arm text NOT NULL, assigned_on date NOT NULL,
        last_order_before date NOT NULL, orders_before int NOT NULL)""",
    f"""CREATE TABLE {SCHEMA}.winback_outcomes (
        customer_id int PRIMARY KEY, arm text NOT NULL,
        base_orders int NOT NULL, base_spend numeric(12,2) NOT NULL,
        extra_orders int NOT NULL, extra_spend numeric(12,2) NOT NULL,
        orders int NOT NULL, spend numeric(12,2) NOT NULL,
        bought boolean NOT NULL)""",
    f"""CREATE TABLE {SCHEMA}.truth (
        parameter text PRIMARY KEY, value numeric NOT NULL, note text NOT NULL)""",
]

ELIGIBLE = """
SELECT customer_id,
       max(order_ts_local)::date AS last_order_before,
       count(*) AS orders_before
FROM dw.customer_orders
WHERE customer_id IS NOT NULL AND order_ts_local < %(d)s::timestamp
GROUP BY customer_id
HAVING max(order_ts_local) < %(d)s::timestamp - make_interval(days => %(lapsed)s)
ORDER BY customer_id"""

WINDOW = """
SELECT customer_id, count(*) AS orders, coalesce(sum(goods_amount), 0) AS spend
FROM dw.customer_orders
WHERE customer_id IS NOT NULL
  AND order_ts_local >= %(d)s::timestamp AND order_ts_local < %(e)s::timestamp
GROUP BY customer_id"""

MEDIAN_ORDER = """
SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY goods_amount)
FROM dw.customer_orders
WHERE order_ts_local >= %(d)s::timestamp - interval '1 year'
  AND order_ts_local < %(d)s::timestamp"""


def build(eligible, window, median_order):
    """Pure function: same inputs and seed give the same rows."""
    rng = np.random.default_rng(SEED)
    ids = np.array([r[0] for r in eligible])
    u_arm = rng.random(len(ids))
    u_extra = rng.random(len(ids))
    z_spend = rng.standard_normal(len(ids))
    arm = np.where(u_arm < TREATMENT_SHARE, "treatment", "control")
    assignment, outcomes = [], []
    for i, (cid, last, n_before) in enumerate(eligible):
        assignment.append((int(cid), str(arm[i]), ASSIGNED_ON, last, int(n_before)))
        b_orders, b_spend = window.get(cid, (0, 0.0))
        extra = int(
            arm[i] == "treatment"
            and b_orders == 0
            and u_extra[i] < P_EXTRA_IF_NONBUYER
        )
        e_spend = (
            round(float(median_order * np.exp(EXTRA_SPEND_SIGMA * z_spend[i])), 2)
            if extra
            else 0.0
        )
        orders = int(b_orders) + extra
        outcomes.append(
            (
                int(cid),
                str(arm[i]),
                int(b_orders),
                round(float(b_spend), 2),
                extra,
                e_spend,
                orders,
                round(float(b_spend) + e_spend, 2),
                orders > 0,
            )
        )
    n_t = int((arm == "treatment").sum())
    n_extra = sum(o[4] for o in outcomes)
    truth = [
        ("addon_version_1_0_0", 1, f"DF4-ADDON {ADDON_VERSION}, seed {SEED}"),
        (
            "p_extra_if_nonbuyer",
            P_EXTRA_IF_NONBUYER,
            "Chance a treated customer with no base order in the window buys once",
        ),
        ("eligible_customers", len(ids), "No order in the 90 days before 1 Oct 2025"),
        ("treatment_customers", n_t, "Assigned with probability 0.5 each"),
        (
            "extra_buyers_simulated",
            n_extra,
            "Treated customers given one extra order",
        ),
        (
            "true_lift_buy_rate",
            round(n_extra / n_t, 6),
            "Extra buyers per treated customer: true effect on the buy rate here",
        ),
        (
            "true_lift_orders_per_customer",
            round(n_extra / n_t, 6),
            "Each extra buyer has exactly one extra order",
        ),
        (
            "median_order_value",
            round(float(median_order), 2),
            "Extra orders are lognormal around this median, sigma 0.5",
        ),
        (
            "aa_true_effect",
            0,
            "Base orders do not depend on the arm: any A/A difference is chance",
        ),
    ]
    return assignment, outcomes, truth


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirm-restricted-role", action="store_true", required=True)
    p.parse_args()
    with closing(psycopg2.connect()) as conn, conn, conn.cursor() as cur:
        cur.execute(
            "SELECT rolsuper, rolcreatedb, rolcreaterole, rolbypassrls "
            "FROM pg_roles WHERE rolname = current_user"
        )
        flags = cur.fetchone()
        if not flags or any(flags):
            raise ValueError("Use the limited ds_ role, not the bootstrap owner.")
        args = {"d": ASSIGNED_ON, "e": WINDOW_END, "lapsed": LAPSED_DAYS}
        cur.execute(ELIGIBLE, args)
        eligible = cur.fetchall()
        cur.execute(WINDOW, args)
        window = {r[0]: (r[1], float(r[2])) for r in cur.fetchall()}
        cur.execute(MEDIAN_ORDER, args)
        median_order = float(cur.fetchone()[0])
        assignment, outcomes, truth = build(eligible, window, median_order)
        for stmt in DDL:
            cur.execute(stmt)
        cur.executemany(
            f"INSERT INTO {SCHEMA}.winback_assignment VALUES (%s,%s,%s,%s,%s)",
            assignment,
        )
        cur.executemany(
            f"INSERT INTO {SCHEMA}.winback_outcomes "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            outcomes,
        )
        cur.executemany(f"INSERT INTO {SCHEMA}.truth VALUES (%s,%s,%s)", truth)
        # Verify: what is stored equals what was built, and base orders match source
        cur.execute(
            f"SELECT count(*), sum(orders), sum(extra_orders) "
            f"FROM {SCHEMA}.winback_outcomes"
        )
        n, total, extra = cur.fetchone()
        if (n, total, extra) != (
            len(outcomes),
            sum(o[6] for o in outcomes),
            sum(o[4] for o in outcomes),
        ):
            raise RuntimeError("Stored outcomes differ from the generated rows")
        cur.execute(
            f"""SELECT count(*) FROM {SCHEMA}.winback_outcomes w
                        LEFT JOIN ({WINDOW}) s USING (customer_id)
                        WHERE w.base_orders <> coalesce(s.orders, 0)""",
            args,
        )
        if cur.fetchone()[0] != 0:
            raise RuntimeError("Base orders do not match dw.customer_orders")
    t = dict((k, v) for k, v, _ in truth)
    print(
        f"DF4-ADDON {ADDON_VERSION}; seed {SEED}; eligible {len(assignment)}; "
        f"treatment {t['treatment_customers']}; extra buyers "
        f"{t['extra_buyers_simulated']}"
    )


if __name__ == "__main__":
    main()
