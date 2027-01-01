#!/usr/bin/env python3
"""Generate the simulated SBT work log for Data Foundations Volume 8.

Version 1.0, LOCKED 26 December 2026. Any change needs a new version number, and every
printed figure must then be checked again.

Deterministic: one random.Random(2026), standard library only. Writes worklog_v1.0_seed.sql
beside this file. Tickets, effort and blockers are drawn from the seed; a day-by-day
simulation of eight people then does the work. Start dates, finish dates, sprint
completion and the project/run hour split are RESULTS of that simulation.

What is scripted on purpose (see WORKLOG-v1.0-LOCKED-README.md): the named SBT anchor events, and the
release blockers in SCRIPTED_RELEASE_BLOCKERS. Nothing here is real company data.
"""
import random
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

SEED = 2026
R = random.Random(SEED)
TZ = ZoneInfo("Australia/Sydney")
OUT = Path(__file__).with_name("worklog_v1.0_seed.sql")
YEAR_START, YEAR_END = date(2025, 1, 2), date(2025, 12, 31)
N_TICKETS = 640
N_BLOCKED = 206   # tickets given a possible blocker; quick jobs can finish before it bites
# National days plus NSW King's Birthday and Labour Day.
HOLIDAYS = {date(2025, 1, 27), date(2025, 4, 18), date(2025, 4, 21), date(2025, 4, 25),
            date(2025, 6, 9), date(2025, 10, 6), date(2025, 12, 25), date(2025, 12, 26)}
EXTRA_DAY = date(2025, 11, 1)   # Saturday recovery work after the freezer failure


def d(m, day):
    return date(2025, m, day)


def at(day, hh, mm=0):
    return datetime.combine(day, time(hh, mm), TZ)


def at_h(day, hours):
    mins = int(round(hours * 60))
    return at(day, mins // 60, mins % 60)


def is_workday(x):
    return x.weekday() < 5 and x not in HOLIDAYS


def next_workday(x, n=1):
    while n > 0:
        x += timedelta(days=1)
        if is_workday(x):
            n -= 1
    return x


DAYS = [YEAR_START + timedelta(days=i) for i in range((YEAR_END - YEAR_START).days + 1)]
WORKDAYS = [x for x in DAYS if is_workday(x)]

# id, name, role, lane, weekly hours, active from, ticketed hours per working day
MEMBERS = [
    (1, "Priya Raman", "Product Owner", "project", 37.5, date(2023, 3, 6), 3.0),
    (2, "Daniel Okafor", "Delivery Lead", "project", 37.5, date(2023, 7, 17), 3.0),
    (3, "Mei Tanaka", "Data Architect", "project", 37.5, date(2022, 9, 5), 5.5),
    (4, "Tom Gallagher", "Platform Engineer", "run", 37.5, date(2022, 5, 16), 6.0),
    (5, "Aisha Rahman", "Data Engineer", "project", 37.5, date(2023, 2, 13), 6.0),
    (6, "Luca Moretti", "Analytics Engineer", "project", 37.5, date(2024, 3, 4), 6.0),
    (7, "Grace Nguyen", "BI Analyst", "run", 37.5, date(2023, 10, 9), 6.0),
    (8, "Sione Taufa", "Data Steward", "run", 22.5, date(2024, 8, 5), 6.0),
]
LANE_DEFAULT = {m[0]: m[3] for m in MEMBERS}

# Leave blocks: member -> list of (first day, last day)
LEAVE = {
    1: [(d(4, 14), d(4, 24)), (d(12, 15), d(12, 31))],
    2: [(d(7, 14), d(7, 25)), (d(12, 22), d(12, 31))],
    3: [(d(1, 2), d(1, 10)), (d(9, 22), d(10, 3)), (d(12, 22), d(12, 31))],
    4: [(d(5, 12), d(5, 23)), (d(12, 29), d(12, 31))],
    5: [(d(6, 10), d(6, 20)), (d(12, 15), d(12, 31))],
    6: [(d(1, 2), d(1, 8)), (d(8, 11), d(8, 22)), (d(12, 22), d(12, 31))],
    7: [(d(9, 1), d(9, 12)), (d(12, 22), d(12, 31))],
    8: [(d(3, 17), d(3, 28)), (d(12, 15), d(12, 31))],
}

# One Product Goal per sprint: goal, product area, the thing being built, release title
GOALS = [
    ("One trusted daily sales view for store managers", "Trading reporting", "daily store sales", "Daily store sales view"),
    ("Supplier deliveries visible the day they arrive", "Supplier feed", "supplier deliveries", "Supplier delivery tracker"),
    ("Discount and margin visible every trading morning", "Trading reporting", "discount and margin", "Daily discount and margin report"),
    ("One agreed list of stores and regions", "Data platform", "store reference data", "Store and region reference table"),
    ("Finance can trace refunds to orders", "Finance close", "refunds", "Refund to order trace"),
    ("Stock on hand trusted before the morning order", "Inventory and cold chain", "stock on hand", "Stock on hand view"),
    ("Web visits linked to orders", "Online store feed", "web events", "Web visit to order link"),
    ("Loyalty activity ready for the retention review", "Customer and loyalty", "loyalty activity", "Loyalty activity table"),
    ("Old reporting server ready to retire", "Data platform", "legacy report extracts", "First legacy extracts moved"),
    ("End of financial year pack from one source", "Finance close", "year-end sales", "Year-end sales pack"),
    ("Delivery fees reported separately from goods", "Finance close", "delivery fees", "Delivery fee breakdown"),
    ("Promotions measured against a fair baseline", "Trading reporting", "promotion results", "Promotion results table"),
    ("Order totals mean the same thing everywhere", "Finance close", "order totals", "Order total definition update"),
    ("Returns visible by reason and store", "Customer and loyalty", "product returns", "Returns by reason view"),
    ("Cold chain readings kept and searchable", "Inventory and cold chain", "temperature readings", "Cold chain readings table"),
    ("Supplier scorecard ready for contract talks", "Supplier feed", "supplier scores", "Supplier scorecard"),
    ("Customer contact fields masked by default", "Customer and loyalty", "customer contact fields", "Masked customer view"),
    ("Warehouse history moved to the new platform", "Data platform", "warehouse history", "First warehouse history load"),
    ("Second half of warehouse history moved", "Data platform", "older warehouse history", "Second warehouse history load"),
    ("Store rosters compared with trading hours", "Trading reporting", "roster hours", "Roster and trading hours view"),
    ("Freight cost visible per online order", "Online store feed", "freight cost", "Freight cost per order"),
    ("Month-end close pack built without manual steps", "Finance close", "month-end close", "Month-end close pack"),
    ("Peak trading dashboard ready before December", "Trading reporting", "peak trading", "Peak trading dashboard"),
    ("Retention rules applied to retired feeds", "Data platform", "retired feeds", "Retention rules for retired feeds"),
]
SPRINTS = [(i + 1, d(1, 6) + timedelta(days=14 * i), d(1, 6) + timedelta(days=14 * i + 13)) for i in range(24)]

# Ten planned cards around each goal: title, work type, stage, owners, mean effort hours
CARDS = [
    ("Profile the source for {}", "discovery", "source", (5, 3), 18),
    ("Agree field definitions for {}", "governance", "source", (1, 8), 14),
    ("Build the capture job for {}", "build", "capture", (5, 4), 30),
    ("Design storage for {}", "build", "store", (3,), 20),
    ("Load history for {}", "migration", "store", (5, 4), 30),
    ("Build the core table for {}", "build", "process", (6, 5), 32),
    ("Add reconciliation tests for {}", "build", "process", (6, 7), 24),
    ("Build the report layer for {}", "build", "serve", (7, 6), 28),
    ("Document owner and lineage for {}", "governance", "serve", (8, 1), 10),
    ("Set retention and masking rules for {}", "governance", "retain_or_delete", (8, 3), 12),
]

AREAS = ["Trading reporting", "Finance close", "Inventory and cold chain", "Customer and loyalty",
         "Online store feed", "Supplier feed", "Data platform"]
STORES = ["Brisbane City", "Parramatta", "Melbourne", "Perth", "Adelaide", "Online"]   # SBT stores used in Volume 1
# Run-lane demand: weight, title, work type, class, stage, area, owners, mean hours, toil?
RUN = [
    (10, "Rerun late sales load: {store}", "data_fix", "standard", "capture", "Trading reporting", (4, 5), 5, True),
    (8, "Fix duplicate supplier rows", "data_fix", "standard", "process", "Supplier feed", (4, 5), 7, False),
    (8, "Correct store mapping: {store}", "data_fix", "standard", "process", "Trading reporting", (8, 7), 6, True),
    (12, "Finance extract: {month} sales by store", "adhoc_request", "standard", "serve", "Finance close", (7,), 5, True),
    (9, "One-off promotion numbers for Marketing", "adhoc_request", "standard", "serve", "Trading reporting", (7, 6), 6, False),
    (7, "Loyalty list for the retention team", "adhoc_request", "standard", "serve", "Customer and loyalty", (7, 8), 5, True),
    (6, "Explain a stock variance: {store}", "adhoc_request", "standard", "serve", "Inventory and cold chain", (7,), 7, False),
    (11, "Grant report access: {store}", "access_request", "standard", "serve", "Data platform", (8,), 1.5, True),
    (6, "Review access list for customer data", "access_request", "intangible", "store", "Customer and loyalty", (8,), 5, True),
    (8, "Patch a platform component", "maintenance", "intangible", "store", "Data platform", (4,), 11, True),
    (6, "Tune a slow overnight job", "maintenance", "intangible", "process", "Data platform", (4, 6), 11, False),
    (5, "Renew source credentials", "maintenance", "fixed_date", "source", "Data platform", (4,), 4, True),
    (7, "Reconcile {month} totals with Finance", "reconciliation", "fixed_date", "serve", "Finance close", (7, 6), 9, True),
    (5, "Backfill missing readings: {store}", "backfill", "standard", "process", "Inventory and cold chain", (4, 5), 9, True),
    (4, "Retire an unused report", "retirement", "intangible", "retain_or_delete", "Trading reporting", (7,), 6, False),
    (3, "Delete expired customer extracts", "retirement", "fixed_date", "retain_or_delete", "Customer and loyalty", (8,), 4, True),
]
INCIDENTS = [
    ("Morning sales report late", "serve", "Trading reporting", "job_failure"),
    ("Overnight order load failed", "capture", "Online store feed", "job_failure"),
    ("Stock report shows negative stock", "process", "Inventory and cold chain", "logic_error"),
    ("Supplier file missing columns", "capture", "Supplier feed", "unannounced_upstream_change"),
    ("Loyalty points double counted", "process", "Customer and loyalty", "logic_error"),
    ("Warehouse storage nearly full", "store", "Data platform", "capacity"),
    ("Expired credential stopped a feed", "source", "Data platform", "expired_credential"),
    ("Temperature readings stopped arriving", "source", "Inventory and cold chain", "source_outage"),
]
BLOCKER_TEAMS = {
    "upstream_change": ["Online Store", "Supplier Integration", "Store Systems", "Mobile App"],
    "access_wait": ["Security", "Platform Hosting"],
    "unclear_requirement": ["Trading", "Finance", "Marketing"],
    "environment": ["Platform Hosting", "Data Team"],
    "test_failure": ["Data Team"],
    "approval_wait": ["Finance", "Legal and Privacy"],
}
UPSTREAM_BY_AREA = {
    "Trading reporting": ["Online Store", "Store Systems"], "Finance close": ["Online Store", "Store Systems"],
    "Inventory and cold chain": ["Store Systems"], "Customer and loyalty": ["Online Store", "Mobile App"],
    "Online store feed": ["Online Store", "Mobile App"], "Supplier feed": ["Supplier Integration"],
    "Data platform": ["Store Systems", "Supplier Integration"],
}
BLOCKER_WEIGHTS = [("upstream_change", 24), ("access_wait", 20), ("unclear_requirement", 22),
                   ("environment", 12), ("test_failure", 14), ("approval_wait", 8)]

# Sprint release -> blocker: type, team, opened, resolved
SCRIPTED_RELEASE_BLOCKERS = {
    2: ("upstream_change", "Supplier Integration", at(d(1, 29), 10, 20), at(d(2, 3), 11, 30)),
    3: ("upstream_change", "Online Store", at(d(2, 10), 9, 5), at(d(2, 17), 14, 15)),
    5: ("test_failure", "Data Team", at(d(3, 13), 15, 10), at(d(3, 18), 11, 0)),
    7: ("upstream_change", "Mobile App", at(d(4, 1), 9, 50), at(d(4, 11), 15, 0)),
    13: ("unclear_requirement", "Finance", at(d(7, 1), 10, 30), at(d(7, 8), 16, 0)),
    17: ("approval_wait", "Legal and Privacy", at(d(8, 27), 13, 0), at(d(9, 2), 10, 30)),
    22: ("approval_wait", "Finance", at(d(11, 3), 9, 30), at(d(11, 11), 12, 0)),
}

# Release preparation normally starts on the second Tuesday. Where a scripted blocker lands,
# preparation starts early enough for the blocker to interrupt it.
RELEASE_PREP = {2: d(1, 28), 3: d(2, 6), 5: d(3, 11), 7: d(3, 31), 13: d(6, 27), 17: d(8, 25), 22: d(10, 30)}

CHECKOUT, RENAME, TOTAL, FREEZER = ("checkout_release", "web_field_rename", "order_total_change", "freezer_failure")


def wchoice(pairs):
    return R.choices([p[0] for p in pairs], [p[1] for p in pairs])[0]


def effort(mean):
    # Mean hours per card type are design inputs chosen so a shared team is busy in both lanes.
    return max(0.5, round(mean * R.lognormvariate(-0.08, 0.40) * 2) / 2)


class Ticket:
    def __init__(self, title, lane, wt, cos, stage, area, owner, eff, created, ready, toil=False,
                 sprint=None, ref=None, blocker=None, incident=None, prio=5, helpers=None, cancel=False):
        self.title, self.lane, self.wt, self.cos, self.stage, self.area = title, lane, wt, cos, stage, area
        self.owner, self.eff, self.created, self.ready, self.toil = owner, eff, created, ready, toil
        self.sprint, self.ref, self.incident, self.prio = sprint, ref, incident, prio
        self.helpers, self.cancel = helpers, cancel
        self.fixed_blocker = blocker      # (type, team, opened, resolved)
        self.random_blocker = None        # (type, team, fraction of effort, working days)
        self.blockers = []
        self.done_h, self.started, self.last_end, self.closed = 0.0, None, None, None
        self.review_at, self.outcome = None, "open"

    @property
    def left(self):
        return self.eff - self.done_h


tickets = []


def add(**k):
    t = Ticket(**k)
    tickets.append(t)
    return t


# ---------------------------------------------------------------- project lane
for (sid, s0, s1), (goal, area, thing, rel) in zip(SPRINTS, GOALS):
    def planned_at():
        lo = max(YEAR_START, s0 - timedelta(days=R.randint(4, 18)))
        while not is_workday(lo):
            lo += timedelta(days=1)
        if lo >= s0:
            lo = YEAR_START
        return at(lo, R.randint(9, 16), R.randrange(0, 60, 5))
    blk = SCRIPTED_RELEASE_BLOCKERS.get(sid)
    ref = {3: CHECKOUT, 7: RENAME, 13: TOTAL}.get(sid)
    add(title=f"Release: {rel}", lane="project", wt="release", cos="fixed_date", stage="serve", area=area,
        owner=2, eff=float(R.choice([14, 15, 16, 18])), created=planned_at(), ready=RELEASE_PREP.get(sid, s0 + timedelta(days=8)), sprint=sid, ref=ref,
        blocker=blk, prio=2 if blk else 3, helpers=(2, 6, 5, 7))
    # Most sprints commit to all ten cards; some commit to fewer. Anchor sprints keep all ten.
    keep = 10 if sid in (3, 7, 13) else R.choice([8, 9, 10, 10])
    cards = [CARDS[i] for i in sorted(R.sample(range(10), keep))]
    for title, wt, stage, owners, mean in cards:
        t = add(title=title.format(thing), lane="project", wt=wt, cos="standard", stage=stage, area=area,
                owner=R.choice(owners), eff=effort(mean), created=planned_at(),
                ready=s0 + timedelta(days=R.choice([0, 0, 0, 1, 2, 3])), sprint=sid, cancel=R.random() < 0.02)
        # Anchor events stop capture and process cards already in flight.
        if sid == 3 and title.startswith("Add reconciliation"):
            t.fixed_blocker, t.ref, t.prio, t.cancel = ("upstream_change", "Online Store", at(d(2, 10), 10, 40), at(d(2, 14), 11, 0)), CHECKOUT, 2, False
            t.eff, t.helpers = 14.0, (6, 7, 5)
        if sid == 3 and title.startswith(("Build the", "Design")):
            t.prio, t.cancel, t.ready = 3, False, s0     # the report cannot ship before its own tables
        if sid == 7 and title.startswith(("Build the capture", "Build the core")):
            t.fixed_blocker = ("upstream_change", "Mobile App", at(d(4, 1), 9, 55 if stage == "capture" else 58), at(d(4, 8), 16, 0))
            t.ref, t.prio, t.cancel, t.ready = RENAME, 2, False, s0
        if sid == 13 and title.startswith("Add reconciliation"):
            t.fixed_blocker, t.ref, t.prio, t.cancel = ("unclear_requirement", "Finance", at(d(7, 1), 11, 0), at(d(7, 8), 16, 5)), TOTAL, 2, False

# ---------------------------------------------------------------- anchor events, run lane
def run(title, wt, cos, stage, area, owner, eff, created, ref, incident=None, toil=False, helpers=None, prio=0, blocker=None):
    return add(title=title, lane="run", wt=wt, cos=cos, stage=stage, area=area, owner=owner, eff=float(eff),
               created=created, ready=created.date(), toil=toil, ref=ref, incident=incident, prio=prio,
               helpers=helpers, blocker=blocker)

# 8 Feb 2025 (Saturday): checkout update moves the discount without warning.
run("Trading report missing online discount totals", "incident", "expedite", "serve", "Trading reporting", 7, 9,
    at(d(2, 10), 8, 12), CHECKOUT, ("Sev-2", at(d(2, 10), 9, 40), "unannounced_upstream_change"), helpers=(7, 4))
run("Read discount from the new checkout field", "data_fix", "expedite", "capture", "Online store feed", 5, 16,
    at(d(2, 10), 10, 25), CHECKOUT, helpers=(5, 4))
run("Backfill online discounts from 8 February", "backfill", "expedite", "process", "Online store feed", 6, 12,
    at(d(2, 11), 14, 10), CHECKOUT, toil=True, helpers=(6, 4))
run("Reconcile restated discounts with Finance", "reconciliation", "expedite", "serve", "Finance close", 7, 8,
    at(d(2, 12), 15, 30), CHECKOUT, toil=True, helpers=(7,))
# 1 Apr 2025: item field renamed in web events.
run("Web events rejected after item field rename", "incident", "expedite", "capture", "Online store feed", 4, 11,
    at(d(4, 1), 8, 20), RENAME, ("Sev-2", at(d(4, 1), 10, 45), "unannounced_upstream_change"), helpers=(4, 5))
run("Accept both item field names in capture", "data_fix", "expedite", "capture", "Online store feed", 5, 20,
    at(d(4, 1), 11, 15), RENAME, helpers=(5, 4))
run("Backfill web events from 1 April", "backfill", "expedite", "process", "Online store feed", 6, 24,
    at(d(4, 3), 13, 0), RENAME, toil=True, helpers=(6, 4, 5))
# 1 Jul 2025: order total now includes the delivery fee.
run("Order totals jumped overnight", "incident", "expedite", "serve", "Finance close", 7, 10,
    at(d(7, 1), 8, 35), TOTAL, ("Sev-2", at(d(7, 1), 9, 55), "definition_change"), helpers=(7, 6))
run("Settle the order total contract with Finance", "reconciliation", "expedite", "source", "Finance close", 8, 14,
    at(d(7, 1), 13, 20), TOTAL, helpers=(8, 1, 3),
    blocker=("unclear_requirement", "Finance", at(d(7, 3), 11, 0), at(d(7, 8), 15, 30)))
run("Rework July reconciliation for delivery fees", "reconciliation", "expedite", "process", "Finance close", 6, 22,
    at(d(7, 3), 10, 0), TOTAL, toil=True, helpers=(6, 7))
run("Restate order totals under one definition", "backfill", "standard", "process", "Finance close", 5, 18,
    at(d(7, 8), 16, 30), TOTAL, toil=True, helpers=(5, 6), prio=1)
# 31 Oct 2025 (Friday): 05:15 UTC in Volume 2 is 16:15 in Sydney.
run("Freezer warm: rebuild readings for stock write-off", "incident", "expedite", "source", "Inventory and cold chain", 4, 14,
    at(d(10, 31), 16, 15), FREEZER, ("Sev-1", at(d(10, 31), 16, 50), "equipment_failure"), helpers=(4, 5))
run("Month-end close extract: October", "reconciliation", "fixed_date", "serve", "Finance close", 7, 14,
    at(d(10, 29), 9, 30), FREEZER, toil=True, helpers=(7, 6), prio=1,
    blocker=("approval_wait", "Finance", at(d(10, 31), 16, 40), at(d(11, 3), 11, 0)))
run("Stock write-off numbers for the insurer", "adhoc_request", "expedite", "serve", "Inventory and cold chain", 7, 9,
    at(d(11, 3), 8, 45), FREEZER, helpers=(7, 6))

# ---------------------------------------------------------------- ordinary run lane
anchor_incidents = sum(1 for t in tickets if t.incident)
INC_DAYS = sorted(R.sample([x for x in WORKDAYS if x not in (d(2, 10), d(4, 1), d(7, 1), d(10, 31))], 36 - anchor_incidents))
for x in INC_DAYS:
    title, stage, area, cause = R.choice(INCIDENTS)
    sev = wchoice([("Sev-2", 9), ("Sev-3", 23)])
    c = at(x, R.choice([7, 7, 8]), R.randrange(0, 60))
    told = c + timedelta(minutes=R.randint(15, 300)) if R.random() < 0.8 else None
    exp = sev == "Sev-2"
    add(title=title, lane="run", wt="incident", cos="expedite" if exp else "standard", stage=stage, area=area,
        owner=R.choice([4, 4, 5, 7]), eff=effort(11 if exp else 6), created=c, ready=x if exp else next_workday(x),
        incident=(sev, told, cause), prio=0 if exp else 1)
while len(tickets) < N_TICKETS:
    x = R.choice([w for w in WORKDAYS if w <= d(12, 19)] )
    _, title, wt, cos, stage, area, owners, mean, toil = R.choices(RUN, [r[0] for r in RUN])[0]
    prev = x.replace(day=1) - timedelta(days=1)
    add(title=title.format(store=R.choice(STORES), month=prev.strftime("%B")), lane="run", wt=wt, cos=cos, stage=stage,
        area=area, owner=R.choice(owners), eff=effort(mean), created=at(x, R.randint(8, 16), R.randrange(0, 60)),
        ready=next_workday(x), toil=toil, cancel=R.random() < 0.03,
        prio={"fixed_date": 2, "standard": 4, "intangible": 6}[cos])

# ---------------------------------------------------------------- random blockers
N_FIXED = sum(1 for t in tickets if t.fixed_blocker)
pool = [t for t in tickets if not t.fixed_blocker and t.wt != "release" and t.cos != "expedite" and not t.cancel
        and t.eff >= 3 and t.ref is None and not (t.sprint == 3 and t.prio == 3) and t.created.date() < d(12, 1)]
weights = [3 if t.lane == "project" else 1.5 for t in pool]
keyed = sorted(range(len(pool)), key=lambda i: R.random() ** (1 / weights[i]), reverse=True)
for i in sorted(keyed[:N_BLOCKED - N_FIXED]):
    bt = wchoice(BLOCKER_WEIGHTS)
    teams = UPSTREAM_BY_AREA[pool[i].area] if bt == "upstream_change" else BLOCKER_TEAMS[bt]
    if bt == "unclear_requirement" and pool[i].area == "Finance close":
        teams = ["Finance"]
    pool[i].random_blocker = (bt, R.choice(teams), R.choice([0.2, 0.35, 0.5, 0.65]), R.choice([1, 1, 2, 2, 3, 3, 4, 6]))

# ---------------------------------------------------------------- do the work, day by day
entries = []   # (day, member, ticket, hours)


def on_leave(m, x):
    return any(a <= x <= b for a, b in LEAVE[m])


def blocked_on(t, x):
    return any(b[2].date() <= x and (b[3] is None or b[3].date() >= x) for b in t.blockers)


def usable(t, x):
    """Hours that may still be worked today, leaving work for a scheduled blocker to stop."""
    fb = t.fixed_blocker
    if fb and x <= fb[3].date():
        if x >= fb[2].date():
            return 0.0
        return max(0.0, round(t.eff * 0.55 * 2) / 2 - t.done_h)
    return t.left


def finish(t, x):
    end = t.last_end
    if t.lane == "project":
        t.review_at = end
        mins = R.choice([20, 35, 50, 75])
        t.closed = end + timedelta(minutes=mins) if R.random() < 0.6 or t.wt == "release" else at(next_workday(x), 10, R.randrange(0, 60))
        if t.closed.date() > YEAR_END:
            t.closed = end + timedelta(minutes=mins)
    else:
        t.closed = end
    t.outcome = "done"


for t in tickets:       # work withdrawn before anyone starts it
    if t.cancel:
        t.closed = at(next_workday(max(t.created.date(), t.ready), R.randint(1, 4)), 11, R.randrange(0, 60))
        t.outcome = "cancelled"

for x in DAYS:
    saturday = x == EXTRA_DAY
    if not is_workday(x) and not saturday:
        continue
    order = MEMBERS[:]
    R.shuffle(order)
    for mid, _, _, lane, _, _, cap in order:
        if on_leave(mid, x) or (mid == 8 and x.weekday() not in (0, 1, 3)) or (saturday and mid not in (4, 5)):
            continue
        rem = max(2.0, cap + R.choice([-1, -0.5, 0, 0, 0.5, 0.5]))
        clock, used = 9 + R.choice([0, 5, 10, 15, 25, 30]) / 60, set()
        want = R.choice([2, 2, 2, 3]) if cap > 4 else R.choice([1, 1, 2])
        n = 0
        while rem >= 0.5 and n < 4:
            cands = []
            for i, t in enumerate(tickets):
                if t.closed or i in used or t.ready > x or t.created.date() > x or blocked_on(t, x) or usable(t, x) <= 0:
                    continue
                if t.created.date() == x and (t.created.hour + t.created.minute / 60) > clock and t.prio > 0:
                    continue
                if t.created.date() == x and t.prio == 0 and t.created.hour + t.created.minute / 60 > clock + 2:
                    continue
                if saturday and t.ref != FREEZER:
                    continue
                own = t.owner == mid
                if t.prio == 0:
                    if t.helpers and mid not in t.helpers:
                        continue
                    key = (0, 0 if own else 1)
                elif t.prio == 1:
                    if not own and not (t.helpers and mid in t.helpers):
                        continue
                    key = (1, 0 if own else 1)
                elif t.fixed_blocker or t.wt == "release":
                    if not own and not (t.helpers and mid in t.helpers):
                        continue
                    key = (2, 0 if own else 1)
                elif own:
                    first = lane if n == 0 else ("run" if lane == "project" else "project")
                    key = (3, 0 if t.lane == first else 1)
                else:
                    if (x - t.ready).days < 2 or (mid in (1, 2) and t.wt not in ("governance", "discovery", "release", "adhoc_request")):
                        continue
                    key = (4, 0 if t.lane == lane else 1)
                cands.append((key + (t.prio, 0 if t.started else 1, t.ready.toordinal(), i), i, t))
            if not cands:
                break
            _, i, t = min(cands, key=lambda c: c[0])
            chunk = rem if n + 1 >= want or t.prio == 0 else R.choice([1.5, 2.0, 2.5, 3.0])
            h = min(rem, usable(t, x), chunk)
            start = clock
            if t.created.date() == x:
                start = max(start, t.created.hour + t.created.minute / 60 + 0.1)
            if start + h > 19:
                h = max(0.5, int((19 - start) * 2) / 2)
            s_ts, e_ts = at_h(x, start), at_h(x, start + h)
            entries.append((x, mid, t, h))
            t.started = min(t.started, s_ts) if t.started else s_ts
            t.last_end = max(t.last_end, e_ts) if t.last_end else e_ts
            t.done_h += h
            clock = start + h + (0.75 if start < 12.5 <= start + h else 0.1)
            rem -= h
            used.add(i)
            n += 1
            rb = t.random_blocker
            if rb and not t.blockers and t.done_h >= rb[2] * t.eff and t.left > 0:
                res_day = next_workday(x, rb[3])
                t.blockers.append((rb[0], rb[1], t.last_end, at(res_day, R.randint(9, 16), R.randrange(0, 60))))
            if t.left <= 0:
                finish(t, x)

        # A Sev-1 or other expedite that lands late in the day is started that day, as overtime.
        for i, t in enumerate(tickets):
            if (t.prio == 0 and t.created.date() == x and i not in used and not t.closed and t.created.hour >= 16
                    and t.helpers and mid in t.helpers and usable(t, x) > 0):
                start = max(clock, t.created.hour + t.created.minute / 60 + 0.1)
                h = min(2.0, usable(t, x))
                s_ts, e_ts = at_h(x, start), at_h(x, start + h)
                entries.append((x, mid, t, h))
                t.started = min(t.started, s_ts) if t.started else s_ts
                t.last_end = max(t.last_end, e_ts) if t.last_end else e_ts
                t.done_h += h
                if t.left <= 0:
                    finish(t, x)

for t in tickets:
    if t.fixed_blocker:
        assert t.started and t.started < t.fixed_blocker[2], (t.title, t.started, t.fixed_blocker)
        t.blockers.append(t.fixed_blocker)

# ---------------------------------------------------------------- ids and derived rows
tickets.sort(key=lambda t: (t.created, t.sprint or 0, t.title))
for n, t in enumerate(tickets, 1):
    t.id = f"DT-{n:04d}"

def acting(member, ts):
    """Product Owner and Delivery Lead cover for each other during leave."""
    return {1: 2, 2: 1}[member] if on_leave(member, ts.date()) else member


events = []
for t in tickets:
    by = acting(1, t.created) if t.lane == "project" else (t.owner if t.incident else acting(2, t.created))
    opened = t.created
    if t.lane == "project":
        s0 = SPRINTS[t.sprint - 1][1]
        ready = min(at(s0, 8, 45), t.started or at(s0, 8, 45))
        if ready <= opened:
            ready = opened + timedelta(minutes=5)
        events += [(opened, t, None, "backlog", by), (ready, t, "backlog", "ready", acting(2, ready))]
    else:
        events.append((opened, t, None, "ready", by))
    if t.outcome == "cancelled":
        events.append((t.closed, t, "ready", "cancelled", acting(1, t.closed)))
        continue
    if not t.started:
        continue
    events.append((t.started, t, "ready", "in_progress", t.owner))
    for _, _, o, r in t.blockers:
        events.append((o, t, "in_progress", "blocked", t.owner))
        if r and r.date() <= YEAR_END:
            events.append((r, t, "blocked", "in_progress", acting(2, r)))
    if t.closed:
        if t.lane == "project":
            events += [(t.review_at, t, "in_progress", "in_review", t.owner), (t.closed, t, "in_review", "done", acting(1, t.closed))]
        else:
            events.append((t.closed, t, "in_progress", "done", t.owner))
events = [e for _, e in sorted(enumerate(events), key=lambda p: (p[1][0], p[1][1].id, p[0]))]

sprint_rows = []
for (sid, s0, s1), g in zip(SPRINTS, GOALS):
    ts = [t for t in tickets if t.sprint == sid]
    sprint_rows.append((sid, s0, s1, g[0], len(ts), sum(1 for t in ts if t.outcome == "done" and t.closed.date() <= s1)))

blockers = sorted(((t, b) for t in tickets for b in t.blockers), key=lambda p: (p[1][2], p[0].id))
entries.sort(key=lambda e: (e[0], e[1], e[2].id))
incidents = [t for t in tickets if t.incident]

# ---------------------------------------------------------------- integrity checks
assert len(tickets) == N_TICKETS and len(incidents) == 36 and len(sprint_rows) == 24
per_day = defaultdict(float)
worked = defaultdict(float)
for x, mid, t, h in entries:
    per_day[x, mid] += h
    worked[t.id] += h
    assert t.started.date() <= x and (t.closed is None or x <= t.closed.date()), t.title
    assert not any(b[2].date() < x < b[3].date() for b in t.blockers), t.title
assert max(per_day.values()) <= 9
assert all(v <= 7.5 or x == d(10, 31) for (x, _), v in per_day.items())
for t in tickets:
    assert (t.id in worked) == (t.started is not None)
last = {}
for ts, t, a, b, _ in events:       # each move starts where the previous one ended, in time order
    ps, pts = last.get(t.id, (None, None))
    assert ps == a and (pts is None or ts >= pts), (t.id, t.title, ps, a, pts, ts)
    last[t.id] = (b, ts)
for t in tickets:
    assert last[t.id][0] == t.outcome or t.outcome == "open"
    assert len({b[2] for b in t.blockers}) == len(t.blockers)
for ref in (CHECKOUT, RENAME, TOTAL, FREEZER):
    assert any(t.ref == ref and t.incident for t in tickets)


# ---------------------------------------------------------------- write SQL
def q(v):
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, datetime):
        return "'" + v.isoformat(sep=" ", timespec="minutes") + "'"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def insert(f, table, cols, rows):
    rows = list(rows)
    for i in range(0, len(rows), 200):
        f.write(f"INSERT INTO worklog.{table} ({cols}) VALUES\n")
        f.write(",\n".join("(" + ", ".join(q(v) for v in r) + ")" for r in rows[i:i + 200]) + ";\n")
    f.write("\n")
    return len(rows)


counts = {}
with OUT.open("w", encoding="utf-8", newline="\n") as f:
    f.write("-- Generated by worklog_v1.0_generate.py (seed 2026, version 1.0 LOCKED). Do not edit by hand.\n"
            "-- Simulated data for teaching measurement. Run worklog_v1.0_schema.sql first.\n"
            "\\set ON_ERROR_STOP on\nBEGIN;\n\n")
    counts["wl_team_members"] = insert(f, "wl_team_members", "member_id, full_name, role, lane_default, weekly_hours, active_from, active_to",
        ((m[0], m[1], m[2], m[3], m[4], m[5], None) for m in MEMBERS))
    counts["wl_sprints"] = insert(f, "wl_sprints", "sprint_id, start_date, end_date, product_goal, planned_items, completed_items", sprint_rows)
    counts["wl_tickets"] = insert(f, "wl_tickets", "ticket_id, title, lane, work_type, class_of_service, lifecycle_stage, product_area, sprint_id, owner_id, created_at, started_at, closed_at, outcome_status, sbt_event_ref",
        ((t.id, t.title, t.lane, t.wt, t.cos, t.stage, t.area, t.sprint, t.owner, t.created, t.started, t.closed, t.outcome, t.ref) for t in tickets))
    counts["wl_status_events"] = insert(f, "wl_status_events", "event_id, ticket_id, from_status, to_status, changed_at, actor_id",
        ((n, t.id, a, b, ts, who) for n, (ts, t, a, b, who) in enumerate(events, 1)))
    counts["wl_blockers"] = insert(f, "wl_blockers", "blocker_id, ticket_id, blocker_type, owner_team, opened_at, resolved_at",
        ((n, t.id, b[0], b[1], b[2], b[3]) for n, (t, b) in enumerate(blockers, 1)))
    counts["wl_time_entries"] = insert(f, "wl_time_entries", "entry_id, member_id, ticket_id, work_date, hours, lane, is_toil",
        ((n, mid, t.id, x, h, t.lane, t.toil) for n, (x, mid, t, h) in enumerate(entries, 1)))
    counts["wl_incidents"] = insert(f, "wl_incidents", "incident_id, ticket_id, severity, detected_at, users_notified_at, resolved_at, root_cause_tag, sbt_event_ref",
        ((n, t.id, t.incident[0], t.created, t.incident[1], t.closed, t.incident[2], t.ref) for n, t in enumerate(incidents, 1)))
    f.write("COMMIT;\nANALYZE;\n")

hrs = Counter()
for _, _, t, h in entries:
    hrs[t.lane] += h
print("Row counts:", counts)
print("Hours:", dict(hrs), "project share: %.1f%%" % (100 * hrs["project"] / sum(hrs.values())))
print("Outcomes:", dict(Counter(t.outcome for t in tickets)))
if __name__ == "__main__":
    print("Wrote", OUT.name)
