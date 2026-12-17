#!/usr/bin/env python3
"""
Southern Cross Traders (SCT) - fictional dataset generator
Data Foundations Series, Volume 1: Data & Information Analytics

Every person, store, product, supplier and number in this dataset is fictional
and randomly generated. Any resemblance to real people or businesses is a
coincidence. Do not use the holiday or FX files for real-world decisions.

The data is deliberately imperfect: realistic data quality problems are
injected on purpose so the book's labs have real material to work with.
The answer key is written to answers/dq_issues_manifest.csv.

Usage:
    python generate_data.py --size small --out data
    python generate_data.py --size large --out data          # for PySpark
    python generate_data.py --size small --seed 7 --out data # different universe

Requires: numpy, pandas, pyarrow
"""
import argparse
import gzip
import json
import os
import time
import uuid

import numpy as np
import pandas as pd

COMPANY = "Southern Cross Traders"
DATASET_VERSION = "1.1.0"
START = pd.Timestamp("2024-01-01")
END = pd.Timestamp("2025-12-31 23:59:59")
# From this date the source system's orders.total_amount INCLUDES the delivery fee.
# Before it, total_amount EXCLUDED the delivery fee. (Definition change - see docs.)
TOTAL_DEFINITION_CHANGE = pd.Timestamp("2025-07-01")
# From this date the mobile app sends web events with schema_version 2.
EVENT_SCHEMA_V2_DATE = pd.Timestamp("2025-04-01")

SIZES = {
    "small": dict(customers=2000, products=300, stores=12, suppliers=25,
                  orders=20000, browse_sessions=8000, devices=12,
                  sensor_start="2025-10-01", sensor_days=60,
                  review_rate=0.06, formats=("csv", "parquet"), gzip_json=False),
    "large": dict(customers=50000, products=2000, stores=40, suppliers=120,
                  orders=500000, browse_sessions=150000, devices=120,
                  sensor_start="2025-01-01", sensor_days=365,
                  review_rate=0.04, formats=("parquet",), gzip_json=True),
}

# --------------------------------------------------------------------------
# Reference data
# --------------------------------------------------------------------------
REGIONS = [
    ("R0", "Online", "ONL", "UTC"),
    ("R1", "New South Wales", "NSW", "Australia/Sydney"),
    ("R2", "Victoria", "VIC", "Australia/Melbourne"),
    ("R3", "Queensland", "QLD", "Australia/Brisbane"),
    ("R4", "Western Australia", "WA", "Australia/Perth"),
    ("R5", "South Australia", "SA", "Australia/Adelaide"),
]
STATE_TZ = {s: tz for _, _, s, tz in REGIONS}
STATE_REGION = {s: r for r, _, s, _ in REGIONS}
STATE_WEIGHTS = {"NSW": 0.36, "VIC": 0.30, "QLD": 0.18, "WA": 0.09, "SA": 0.07}

SUBURBS = [  # suburb, state, postcode, lat, lon (approximate)
    ("Parramatta", "NSW", "2150", -33.815, 151.001), ("Blacktown", "NSW", "2148", -33.771, 150.906),
    ("Liverpool", "NSW", "2170", -33.920, 150.923), ("Chatswood", "NSW", "2067", -33.797, 151.180),
    ("Bankstown", "NSW", "2200", -33.917, 151.035), ("Penrith", "NSW", "2750", -33.751, 150.694),
    ("Newcastle", "NSW", "2300", -32.927, 151.776), ("Wollongong", "NSW", "2500", -34.425, 150.893),
    ("Castle Hill", "NSW", "2154", -33.729, 151.004), ("Hurstville", "NSW", "2220", -33.967, 151.102),
    ("Melbourne", "VIC", "3000", -37.814, 144.963), ("Dandenong", "VIC", "3175", -37.987, 145.215),
    ("Footscray", "VIC", "3011", -37.800, 144.900), ("Box Hill", "VIC", "3128", -37.819, 145.122),
    ("Geelong", "VIC", "3220", -38.149, 144.361), ("Werribee", "VIC", "3030", -37.900, 144.660),
    ("Craigieburn", "VIC", "3064", -37.600, 144.940),
    ("Brisbane City", "QLD", "4000", -27.470, 153.026), ("Logan Central", "QLD", "4114", -27.639, 153.109),
    ("Southport", "QLD", "4215", -27.967, 153.400), ("Toowoomba", "QLD", "4350", -27.561, 151.954),
    ("Ipswich", "QLD", "4305", -27.614, 152.760), ("Cairns", "QLD", "4870", -16.920, 145.770),
    ("Perth", "WA", "6000", -31.952, 115.861), ("Joondalup", "WA", "6027", -31.745, 115.766),
    ("Fremantle", "WA", "6160", -32.056, 115.743), ("Rockingham", "WA", "6168", -32.282, 115.729),
    ("Adelaide", "SA", "5000", -34.928, 138.600), ("Elizabeth", "SA", "5112", -34.717, 138.670),
    ("Glenelg", "SA", "5045", -34.980, 138.515), ("Mount Barker", "SA", "5251", -35.067, 138.858),
]

DEPARTMENTS = {
    "Grocery": ["Pantry Staples", "Rice & Grains", "Spices & Condiments", "Snacks"],
    "Frozen": ["Frozen Meals", "Ice Cream", "Frozen Vegetables", "Frozen Meat"],
    "Beverages": ["Soft Drinks", "Juice", "Tea & Coffee", "Water"],
    "Household": ["Cleaning", "Laundry", "Paper Goods", "Kitchenware"],
    "Personal Care": ["Hair Care", "Skin Care", "Oral Care", "Bath & Body"],
    "Electronics": ["Phone Accessories", "Small Appliances", "Batteries", "Audio"],
}
DEPT_PRICE = {  # median price AUD, sigma of lognormal, perishable?
    "Grocery": (5.5, 0.5, False), "Frozen": (8.0, 0.45, True), "Beverages": (4.5, 0.5, False),
    "Household": (9.0, 0.6, False), "Personal Care": (11.0, 0.55, False), "Electronics": (39.0, 0.8, False),
}
SUBCAT_NOUNS = {
    "Pantry Staples": ["Plain Flour", "Olive Oil", "Canned Chickpeas", "Pasta", "Lentils", "Sugar"],
    "Rice & Grains": ["Basmati Rice", "Jasmine Rice", "Brown Rice", "Rolled Oats", "Quinoa", "Couscous"],
    "Spices & Condiments": ["Garam Masala", "Chilli Sauce", "Turmeric", "Tomato Ketchup", "Cumin Seeds", "Soy Sauce"],
    "Snacks": ["Potato Chips", "Roasted Almonds", "Rice Crackers", "Chocolate Bar", "Trail Mix", "Pretzels"],
    "Frozen Meals": ["Butter Chicken", "Lasagne", "Vegetable Curry", "Beef Pie", "Dumplings", "Pizza"],
    "Ice Cream": ["Vanilla Ice Cream", "Mango Sorbet", "Choc Chip Cones", "Kulfi Sticks", "Gelato Tub"],
    "Frozen Vegetables": ["Mixed Vegetables", "Green Peas", "Sweet Corn", "Spinach", "Hash Browns"],
    "Frozen Meat": ["Chicken Breast", "Lamb Mince", "Fish Fillets", "Beef Patties", "Prawns"],
    "Soft Drinks": ["Cola", "Lemonade", "Ginger Beer", "Orange Soda", "Sparkling Lime"],
    "Juice": ["Orange Juice", "Apple Juice", "Mango Nectar", "Cranberry Juice", "Pineapple Juice"],
    "Tea & Coffee": ["Black Tea", "Green Tea", "Ground Coffee", "Instant Coffee", "Chai Masala"],
    "Water": ["Spring Water", "Sparkling Water", "Alkaline Water", "Coconut Water"],
    "Cleaning": ["Surface Spray", "Dishwashing Liquid", "Glass Cleaner", "Bleach", "Scrub Sponges"],
    "Laundry": ["Laundry Powder", "Laundry Liquid", "Fabric Softener", "Stain Remover"],
    "Paper Goods": ["Toilet Paper", "Paper Towels", "Tissues", "Serviettes"],
    "Kitchenware": ["Non-stick Pan", "Chef Knife", "Storage Containers", "Cutting Board", "Measuring Cups"],
    "Hair Care": ["Shampoo", "Conditioner", "Hair Oil", "Hair Gel"],
    "Skin Care": ["Moisturiser", "Sunscreen SPF50", "Face Wash", "Lip Balm"],
    "Oral Care": ["Toothpaste", "Toothbrush", "Mouthwash", "Dental Floss"],
    "Bath & Body": ["Body Wash", "Hand Soap", "Deodorant", "Body Lotion"],
    "Phone Accessories": ["USB-C Cable", "Phone Case", "Wireless Charger", "Screen Protector"],
    "Small Appliances": ["Electric Kettle", "Toaster", "Rice Cooker", "Blender", "Air Fryer"],
    "Batteries": ["AA Batteries", "AAA Batteries", "9V Battery", "Coin Cell Battery"],
    "Audio": ["Wireless Earbuds", "Bluetooth Speaker", "Headphones", "Aux Cable"],
}
BRANDS = ["Koala Valley", "Harbour Fresh", "Outback Pantry", "Coral Bay", "Southern Star", "Bluegum",
          "Saffron House", "Kookaburra Co", "Silver Fern", "Red Rock", "Wattle & Co", "Tasman Gold",
          "Desert Rose", "Ironbark", "Sunrise Coast", "Monsoon Kitchen"]
SIZES_BY_DEPT = {
    "Grocery": ["250g", "500g", "1kg", "2kg"], "Frozen": ["400g", "750g", "1kg", "2L"],
    "Beverages": ["375ml", "1.25L", "2L", "6 x 375ml"], "Household": ["500ml", "1L", "12 pack", "each"],
    "Personal Care": ["100ml", "250ml", "400ml", "2 pack"], "Electronics": ["each", "each", "2 pack", "4 pack"],
}
UOM_BY_DEPT = {"Grocery": "kg", "Frozen": "kg", "Beverages": "L", "Household": "each",
               "Personal Care": "each", "Electronics": "each"}

FIRST_NAMES = ["Olivia", "Noah", "Charlotte", "Oliver", "Amelia", "Jack", "Isla", "William", "Mia", "Leo",
               "Ava", "Henry", "Grace", "Lucas", "Chloe", "Thomas", "Zara", "Ethan", "Ruby", "James",
               "Aisha", "Muhammad", "Fatima", "Ali", "Priya", "Arjun", "Ananya", "Rohan", "Mei", "Wei",
               "Jun", "Lin", "Minh", "Linh", "Sofia", "Mateo", "Elena", "Giorgos", "Nikos", "Hannah",
               "Daniel", "Sarah", "Omar", "Layla", "Yusuf", "Maryam", "Hassan", "Ayesha", "Bilal", "Sana",
               "Kai", "Aroha", "Tama", "Ella", "Max", "Sienna", "Liam", "Harper", "Ivy", "Samuel"]
LAST_NAMES = ["Smith", "Jones", "Williams", "Brown", "Wilson", "Taylor", "Nguyen", "Johnson", "Martin",
              "White", "Anderson", "Walker", "Thompson", "Thomas", "Lee", "Khan", "Ahmed", "Hussain",
              "Ali", "Patel", "Sharma", "Singh", "Chen", "Wang", "Li", "Zhang", "Tran", "Pham", "Le",
              "Papadopoulos", "Rossi", "Silva", "Kelly", "Ryan", "O'Brien", "Murphy", "Campbell",
              "Mitchell", "Clarke", "Robinson", "Qureshi", "Malik", "Siddiqui", "Rahman", "Iqbal",
              "Kaur", "Gupta", "Wong", "Ng", "Hughes", "Ngata", "Fernando", "Perera", "Costa"]
EMAIL_DOMAINS = ["example.com", "example.net", "example.org", "mail.example.com"]

CARRIERS = ["Wattle Express", "RedGum Couriers", "Coastline Freight", "SwiftRoo Delivery"]
RETURN_REASONS = ["damaged", "wrong_item", "changed_mind", "expired", "not_as_described", "other"]
PAYMENT_METHODS = ["card", "cash", "paypal", "buy_now_pay_later", "gift_card"]

REVIEW_TEXT = {
    1: (["Very disappointed", "Would not buy again", "Poor quality", "Not worth it"],
        ["Arrived damaged and nobody replied to my email.", "Tasted stale and the packaging was broken.",
         "Stopped working after two days.", "Much smaller than the picture suggests."]),
    2: (["Below expectations", "Not great", "Meh"],
        ["It does the job but quality has dropped.", "Delivery took far too long.",
         "Price went up and quality went down.", "Okay but I prefer other brands."]),
    3: (["It's okay", "Average", "Fine for the price"],
        ["Nothing special but no complaints.", "Decent value, average taste.",
         "Works as described, packaging could be better.", "Good enough for everyday use."]),
    4: (["Good product", "Happy with it", "Solid choice"],
        ["Good quality and fair price.", "Arrived on time and well packed.",
         "My family likes it, will probably buy again.", "Better than the brand I used before."]),
    5: (["Excellent!", "Love it", "Highly recommend", "Best purchase this year"],
        ["Fantastic quality, will definitely buy again.", "Fresh, tasty and great value for money.",
         "Fast delivery and exactly as described.", "Five stars, the whole family loves it."]),
}

# Simplified public holiday list for the fictional dataset (do not use for real planning).
PUBLIC_HOLIDAYS = [
    ("2024-01-01", "NAT", "New Year's Day"), ("2024-01-26", "NAT", "Australia Day"),
    ("2024-03-29", "NAT", "Good Friday"), ("2024-04-01", "NAT", "Easter Monday"),
    ("2024-04-25", "NAT", "Anzac Day"), ("2024-06-10", "NSW", "King's Birthday"),
    ("2024-06-10", "VIC", "King's Birthday"), ("2024-06-10", "SA", "King's Birthday"),
    ("2024-12-25", "NAT", "Christmas Day"), ("2024-12-26", "NAT", "Boxing Day"),
    ("2025-01-01", "NAT", "New Year's Day"), ("2025-01-27", "NAT", "Australia Day (observed)"),
    ("2025-04-18", "NAT", "Good Friday"), ("2025-04-21", "NAT", "Easter Monday"),
    ("2025-04-25", "NAT", "Anzac Day"), ("2025-06-09", "NSW", "King's Birthday"),
    ("2025-06-09", "VIC", "King's Birthday"), ("2025-06-09", "SA", "King's Birthday"),
    ("2025-12-25", "NAT", "Christmas Day"), ("2025-12-26", "NAT", "Boxing Day"),
]


class Manifest:
    """Answer key: every deliberately injected data quality issue."""

    def __init__(self):
        self.rows = []

    def add(self, table, column, issue_type, description, affected_rows, example=""):
        self.rows.append(dict(issue_id=f"DQ{len(self.rows) + 1:03d}", table_name=table, column_name=column,
                              issue_type=issue_type, description=description,
                              affected_rows=int(affected_rows), example=str(example)))

    def frame(self):
        return pd.DataFrame(self.rows)


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


# --------------------------------------------------------------------------
# Generators
# --------------------------------------------------------------------------
def make_regions():
    return pd.DataFrame(REGIONS, columns=["region_id", "region_name", "state_code", "timezone"])


def make_stores(rng, n):
    sub = pd.DataFrame(SUBURBS, columns=["suburb", "state_code", "postcode", "latitude", "longitude"])
    w = sub["state_code"].map(STATE_WEIGHTS).to_numpy()
    w = w / w.sum()
    # every state gets at least one store, the rest weighted by population
    first = sub.groupby("state_code").head(1).index.to_numpy()
    rest_n = max(n - len(first), 0)
    rest = rng.choice(len(sub), size=rest_n, replace=rest_n > len(sub), p=w)
    idx = np.concatenate([first, rest])
    s = sub.iloc[idx].reset_index(drop=True)
    s["store_id"] = [f"S{i + 1:03d}" for i in range(len(s))]
    s["store_type"] = rng.choice(["Flagship", "Standard", "Express"], size=len(s), p=[0.15, 0.6, 0.25])
    s.loc[0, "store_type"] = "Flagship"
    dup = s.groupby("suburb").cumcount()
    s["store_name"] = "SCT " + s["suburb"] + np.where(dup > 0, " " + (dup + 1).astype(str), "")
    s["region_id"] = s["state_code"].map(STATE_REGION)
    s["latitude"] = (s["latitude"] + rng.normal(0, 0.01, len(s))).round(5)
    s["longitude"] = (s["longitude"] + rng.normal(0, 0.01, len(s))).round(5)
    days = rng.integers(0, 365 * 8, len(s))
    s["opened_date"] = (pd.Timestamp("2023-12-31") - pd.to_timedelta(days, "D")).normalize()
    s["closed_date"] = pd.NaT
    s.loc[len(s) - 1, "opened_date"] = pd.Timestamp("2024-08-15")   # new store during the period
    s.loc[len(s) - 2, "closed_date"] = pd.Timestamp("2025-06-30")   # store closed during the period
    s["manager_name"] = [f"{a} {b}" for a, b in zip(rng.choice(FIRST_NAMES, len(s)), rng.choice(LAST_NAMES, len(s)))]
    online = pd.DataFrame([dict(store_id="S000", store_name="SCT Online", store_type="Online", region_id="R0",
                                suburb=None, state_code="ONL", postcode=None, latitude=None, longitude=None,
                                opened_date=pd.Timestamp("2019-03-01"), closed_date=pd.NaT,
                                manager_name="Digital Team")])
    cols = ["store_id", "store_name", "store_type", "region_id", "suburb", "state_code", "postcode",
            "latitude", "longitude", "opened_date", "closed_date", "manager_name"]
    out = pd.concat([online, s[cols]], ignore_index=True)
    out["opened_date"] = pd.to_datetime(out["opened_date"]).dt.date
    out["closed_date"] = pd.to_datetime(out["closed_date"]).dt.date
    return out


def make_categories():
    rows, cid = [], 1
    dept_ids = {}
    for d in DEPARTMENTS:
        dept_ids[d] = cid
        rows.append((cid, d, None, 1))
        cid += 1
    for d, subs in DEPARTMENTS.items():
        for sname in subs:
            rows.append((cid, sname, dept_ids[d], 2))
            cid += 1
    df = pd.DataFrame(rows, columns=["category_id", "category_name", "parent_category_id", "category_level"])
    df["parent_category_id"] = df["parent_category_id"].astype("Int64")
    return df


def make_suppliers(rng, n):
    countries = rng.choice(["Australia", "New Zealand", "India", "Pakistan", "China", "Vietnam", "Thailand", "Italy"],
                           size=n, p=[0.45, 0.1, 0.1, 0.07, 0.12, 0.06, 0.05, 0.05])
    words = ["Pacific", "Golden", "Harvest", "Unity", "Evergreen", "Summit", "Riverbend", "Crescent", "Prime",
             "Heritage", "Orchard", "Lotus", "Anchor", "Meridian", "Sapphire", "Cedar"]
    kinds = ["Foods", "Trading", "Imports", "Distributors", "Wholesale", "Supplies", "Goods"]
    names = [f"{a} {b} Pty Ltd" if c == "Australia" else f"{a} {b} Ltd"
             for a, b, c in zip(rng.choice(words, n), rng.choice(kinds, n), countries)]
    df = pd.DataFrame(dict(
        supplier_id=[f"SUP{i + 1:04d}" for i in range(n)],
        supplier_name=names, country=countries,
        abn=["" if c != "Australia" else "".join(rng.choice(list("0123456789"), 11)) for c in countries],
        contact_email=[f"orders{i + 1}@supplier{i + 1}.example.com" for i in range(n)],
        is_active=rng.random(n) > 0.08,
    ))
    df.loc[df["abn"] == "", "abn"] = None
    return df


def make_products(rng, n, categories, suppliers, mf):
    subcats = categories[categories["category_level"] == 2].reset_index(drop=True)
    parent_name = categories.set_index("category_id")["category_name"]
    sc = subcats.iloc[rng.integers(0, len(subcats), n)].reset_index(drop=True)
    dept = sc["parent_category_id"].map(parent_name).to_numpy()
    nouns = np.array([rng.choice(SUBCAT_NOUNS[s]) for s in sc["category_name"]])
    brands = rng.choice(BRANDS, n)
    sizes = np.array([rng.choice(SIZES_BY_DEPT[d]) for d in dept])
    med = np.array([DEPT_PRICE[d][0] for d in dept])
    sig = np.array([DEPT_PRICE[d][1] for d in dept])
    price = np.round(np.exp(np.log(med) + rng.normal(0, 1, n) * sig), 1) - 0.01
    price = np.clip(price, 0.99, None)
    cost = np.round(price * rng.uniform(0.45, 0.75, n), 2)
    df = pd.DataFrame(dict(
        product_id=np.arange(1001, 1001 + n),
        sku=[f"SCT-{i:06d}" for i in range(100001, 100001 + n)],
        product_name=[f"{b} {nn}" + ("" if sz == "each" else f" {sz}") for b, nn, sz in zip(brands, nouns, sizes)],
        category_id=sc["category_id"].to_numpy(),
        supplier_id=rng.choice(suppliers["supplier_id"], n),
        brand=brands,
        unit_price=np.round(price, 2),
        unit_cost=cost,
        unit_of_measure=[UOM_BY_DEPT[d] for d in dept],
        pack_size=sizes,
        is_perishable=[DEPT_PRICE[d][2] for d in dept],
        is_active=rng.random(n) > 0.05,
        created_at=pd.Timestamp("2023-06-01") + pd.to_timedelta(rng.integers(0, 900, n), "D"),
    ))
    df.loc[df["created_at"] > pd.Timestamp("2025-06-30"), "created_at"] = pd.Timestamp("2023-06-01")
    df["created_at"] = df["created_at"].dt.date
    # --- injected DQ ---
    k = max(2, n // 150)
    idx = rng.choice(n, k, replace=False)
    df.loc[idx, "unit_cost"] = (df.loc[idx, "unit_price"] * rng.uniform(1.05, 1.4, k)).round(2)
    mf.add("products", "unit_cost", "business_rule", "unit_cost greater than unit_price (selling at a loss)", k,
           df.loc[idx[0], "product_id"])
    k = max(2, n // 100)
    idx = rng.choice(np.where(df["unit_of_measure"] == "kg")[0], k, replace=False)
    df.loc[idx, "unit_of_measure"] = rng.choice(["KG", "Kilogram", "kgs"], k)
    mf.add("products", "unit_of_measure", "inconsistent_coding", "Unit of measure spelled differently (KG, Kilogram, kgs)",
           k, df.loc[idx[0], "unit_of_measure"])
    k = max(1, n // 300)
    idx = rng.choice(n, k, replace=False)
    df.loc[idx, "unit_price"] = 0.0
    mf.add("products", "unit_price", "invalid_value", "Zero list price on a product", k, df.loc[idx[0], "product_id"])
    # duplicate SKU in different case (re-keyed product)
    k = max(1, n // 300)
    src = rng.choice(n, k, replace=False)
    dups = df.loc[src].copy()
    dups["product_id"] = np.arange(df["product_id"].max() + 1, df["product_id"].max() + 1 + k)
    dups["sku"] = dups["sku"].str.lower()
    dups["is_active"] = False
    df = pd.concat([df, dups], ignore_index=True)
    mf.add("products", "sku", "duplicate_entity", "Same product re-created with a lower-case SKU and new product_id",
           k, dups["sku"].iloc[0])
    return df


def make_customers(rng, n, mf):
    states = rng.choice(list(STATE_WEIGHTS), n, p=np.array(list(STATE_WEIGHTS.values())))
    sub = pd.DataFrame(SUBURBS, columns=["suburb", "state_code", "postcode", "lat", "lon"])
    by_state = {s: g.reset_index(drop=True) for s, g in sub.groupby("state_code")}
    suburb, postcode = [], []
    for s in states:
        g = by_state[s]
        r = g.iloc[rng.integers(0, len(g))]
        suburb.append(r["suburb"])
        postcode.append(r["postcode"])
    first = rng.choice(FIRST_NAMES, n)
    last = rng.choice(LAST_NAMES, n)
    ids = np.arange(1, n + 1)
    emails = [f"{f.lower()}.{l.lower().replace(chr(39), '')}{i}@{d}" for f, l, i, d in
              zip(first, last, ids, rng.choice(EMAIL_DOMAINS, n))]
    phones_raw = rng.integers(10_000_000, 99_999_999, n)
    fmt = rng.choice(3, n, p=[0.6, 0.25, 0.15])
    phones = []
    for p, f in zip(phones_raw, fmt):
        s = f"4{p:08d}"[:9]
        if f == 0:
            phones.append(f"0{s[:3]} {s[3:6]} {s[6:]}")
        elif f == 1:
            phones.append(f"0{s}")
        else:
            phones.append(f"+61 {s[:3]} {s[3:6]} {s[6:]}")
    age_days = rng.integers(18 * 365, 85 * 365, n)
    dob = (pd.Timestamp("2025-12-31") - pd.to_timedelta(age_days, "D")).normalize()
    # 50% signed up before 2024, rest spread across the two years (front-loaded)
    pre = rng.random(n) < 0.50
    signup = np.where(pre,
                      (pd.Timestamp("2021-01-01") + pd.to_timedelta(rng.integers(0, 1095, n), "D")).to_numpy(),
                      (START + pd.to_timedelta((rng.beta(1.2, 1.8, n) * 720).astype(int), "D")).to_numpy())
    signup = pd.to_datetime(signup) + pd.to_timedelta(rng.integers(8 * 3600, 21 * 3600, n), "s")
    df = pd.DataFrame(dict(
        customer_id=ids, first_name=first, last_name=last, email=emails, phone=phones,
        date_of_birth=dob.date, loyalty_tier="Bronze",
        address_line=[f"{rng.integers(1, 250)} {rng.choice(['George', 'King', 'Queen', 'Church', 'Station', 'Park', 'High', 'Victoria', 'Albert', 'Railway'])} {rng.choice(['St', 'Rd', 'Ave', 'Pde', 'Ln'])}" for _ in range(n)],
        suburb=suburb, state_code=states, postcode=postcode,
        signup_ts=signup, signup_channel=rng.choice(["store", "web", "app"], n, p=[0.45, 0.35, 0.20]),
        marketing_opt_in=rng.random(n) < 0.55,
    ))
    return df


def evolve_customers(rng, cust, mf):
    """Tier upgrades and address moves -> change log (CDC style) + current snapshot."""
    n = len(cust)
    changes = []
    tiers = ["Bronze", "Silver", "Gold", "Platinum"]
    cur_tier = np.zeros(n, dtype=int)
    # pre-period customers may already be above Bronze at the start
    pre = cust["signup_ts"] < START
    cur_tier[pre.to_numpy()] = rng.choice(4, pre.sum(), p=[0.55, 0.28, 0.13, 0.04])
    last_change = cust["signup_ts"].copy()
    n_up = rng.binomial(2, 0.22, n)
    for i in np.where(n_up > 0)[0]:
        t0 = max(cust.at[i, "signup_ts"], START)
        times = sorted(t0 + pd.to_timedelta(rng.integers(30, 700, n_up[i]), "D")
                       + pd.to_timedelta(rng.integers(0, 86400, n_up[i]), "s"))
        for t in times:
            if t > END or cur_tier[i] >= 3:
                continue
            changes.append((int(cust.at[i, "customer_id"]), t, "loyalty_tier", tiers[cur_tier[i]], tiers[cur_tier[i] + 1]))
            cur_tier[i] += 1
            last_change[i] = max(last_change[i], t)
    # address moves (8%), sometimes interstate
    movers = np.where(rng.random(n) < 0.08)[0]
    sub = pd.DataFrame(SUBURBS, columns=["suburb", "state_code", "postcode", "lat", "lon"])
    for i in movers:
        t0 = max(cust.at[i, "signup_ts"], START)
        t = t0 + pd.to_timedelta(int(rng.integers(20, 690)), "D") + pd.to_timedelta(int(rng.integers(0, 86400)), "s")
        if t > END:
            continue
        if rng.random() < 0.75:
            cand = sub[(sub["state_code"] == cust.at[i, "state_code"]) & (sub["suburb"] != cust.at[i, "suburb"])]
        else:
            cand = sub[sub["state_code"] != cust.at[i, "state_code"]]
        new = cand.iloc[rng.integers(0, len(cand))]
        for col in ["suburb", "state_code", "postcode"]:
            if cust.at[i, col] == new[col]:
                continue
            changes.append((int(cust.at[i, "customer_id"]), t, col, cust.at[i, col], new[col]))
            cust.at[i, col] = new[col]
        last_change[i] = max(last_change[i], t)
    cust["loyalty_tier"] = [tiers[t] for t in cur_tier]
    cust["updated_at"] = last_change
    ch = pd.DataFrame(changes, columns=["customer_id", "changed_at", "column_name", "old_value", "new_value"])
    ch = ch.sort_values(["changed_at", "customer_id"]).reset_index(drop=True)
    ch.insert(0, "change_id", np.arange(1, len(ch) + 1))
    ch.insert(3, "operation", "U")
    return cust, ch


def damage_customers(rng, cust, mf):
    n = len(cust)
    # duplicates of the same person (re-registered online)
    k = max(3, int(n * 0.02))
    src = rng.choice(n, k, replace=False)
    d = cust.iloc[src].copy()
    d["customer_id"] = np.arange(n + 1, n + 1 + k)
    variant = rng.choice(3, k)
    d["email"] = np.where(variant == 0, d["email"].str.upper(),
                          np.where(variant == 1, "  " + d["email"] + " ", d["email"].str.replace("@", "+shop@", regex=False)))
    d["phone"] = d["phone"].str.replace(" ", "", regex=False)
    d["signup_ts"] = d["signup_ts"] + pd.to_timedelta(rng.integers(60, 400, k), "D")
    d.loc[d["signup_ts"] > END, "signup_ts"] = END - pd.Timedelta(days=3)
    d["signup_channel"] = "web"
    d["loyalty_tier"] = "Bronze"
    d["updated_at"] = d["signup_ts"]
    cust = pd.concat([cust, d], ignore_index=True)
    mf.add("customers", "customer_id", "duplicate_entity",
           "Same person registered twice (email in different case/whitespace/+alias, phone without spaces)", k,
           f"customer {int(src[0]) + 1} vs {int(d['customer_id'].iloc[0])}")
    n = len(cust)
    k = max(3, int(n * 0.01))
    idx = rng.choice(n, k, replace=False)
    bad = rng.choice(["n/a", "none", "{f}@", "{f}.gmail.com", "test@test"], k)
    cust.loc[idx, "email"] = [b.replace("{f}", str(cust.at[i, "first_name"]).lower()) for b, i in zip(bad, idx)]
    mf.add("customers", "email", "invalid_format", "Email addresses that are not valid (n/a, missing @, missing domain)",
           k, cust.at[idx[0], "email"])
    k = max(3, int(n * 0.02))
    idx = rng.choice(n, k, replace=False)
    cust.loc[idx, "postcode"] = None
    mf.add("customers", "postcode", "missing_value", "Postcode missing", k)
    variants = {"NSW": ["N.S.W.", "New South Wales", "nsw"], "VIC": ["Vic", "Victoria", "vic."],
                "QLD": ["Qld", "Queensland"], "WA": ["W.A.", "Western Australia"], "SA": ["S.A.", "South Aust"]}
    k = max(3, int(n * 0.03))
    idx = rng.choice(n, k, replace=False)
    cust.loc[idx, "state_code"] = [rng.choice(variants[s]) for s in cust.loc[idx, "state_code"]]
    mf.add("customers", "state_code", "inconsistent_coding", "State written in non-standard forms (N.S.W., Victoria, Qld...)",
           k, cust.at[idx[0], "state_code"])
    k = max(3, int(n * 0.01))
    idx = rng.choice(n, k, replace=False)
    cust.loc[idx, "date_of_birth"] = pd.Timestamp("1900-01-01").date()
    mf.add("customers", "date_of_birth", "default_value", "Placeholder date of birth 1900-01-01 (unknown entered as default)", k)
    k = max(1, int(n * 0.002))
    idx = rng.choice(n, k, replace=False)
    cust.loc[idx, "date_of_birth"] = pd.Timestamp("2031-05-17").date()
    mf.add("customers", "date_of_birth", "invalid_value", "Date of birth in the future", k)
    return cust


def day_weights(days):
    """Seasonality: growth trend, weekday pattern, December peak, late-November sale."""
    t = (days - days[0]).days.to_numpy() / 730.0
    trend = 1.0 + 0.30 * t
    wd = np.array([0.85, 0.88, 0.92, 0.97, 1.12, 1.30, 1.10])[days.dayofweek]
    month = np.where(days.month == 12, 1.35, np.where(days.month == 1, 0.88, 1.0))
    sale = np.where((days.month == 11) & (days.day >= 25), 1.8, 1.0)
    holiday = np.isin(days.strftime("%m-%d"), ["12-25"]) * -0.9 + 1.0
    return trend * wd * month * sale * holiday


def make_orders(rng, size, cust_clean, stores, products, mf):
    n = size["orders"]
    days = pd.date_range(START, END.normalize(), freq="D")
    w = day_weights(days)
    # app grows over time, web shrinks slightly
    day_idx = rng.choice(len(days), n, p=w / w.sum())
    t = day_idx / len(days)
    u = rng.random(n)
    p_app = 0.10 + 0.12 * t
    p_web = 0.27 - 0.04 * t
    channel = np.where(u < p_app, "app", np.where(u < p_app + p_web, "web", "store"))
    # customers: heavy-tailed loyalty (a few customers buy a lot)
    cw = rng.gamma(0.6, 1.0, len(cust_clean))
    cust_idx = rng.choice(len(cust_clean), n, p=cw / cw.sum())
    cust_id = cust_clean["customer_id"].to_numpy()[cust_idx].astype(float)
    cust_state = cust_clean["state_code"].to_numpy()[cust_idx]
    signup = cust_clean["signup_ts"].to_numpy()[cust_idx]
    guest = (channel == "store") & (rng.random(n) < 0.18)
    cust_id[guest] = np.nan
    # time of day
    store_hour = rng.choice(np.arange(8, 22), n, p=np.array([2, 4, 6, 7, 9, 8, 6, 5, 6, 8, 9, 7, 4, 2]) / 83)
    online_hour = rng.choice(24, n, p=np.array([1, 1, 1, 1, 1, 2, 3, 4, 4, 4, 4, 5, 5, 4, 4, 4, 5, 6, 8, 9, 9, 8, 5, 3]) / 101)
    hour = np.where(channel == "store", store_hour, online_hour)
    ts = days[day_idx] + pd.to_timedelta(hour, "h") + pd.to_timedelta(rng.integers(0, 3600, n), "s")
    ts = pd.DatetimeIndex(ts)
    # Online customers shop on Australian (Sydney) local time, but the online order
    # system records order_ts in UTC. Convert online orders from local to UTC.
    on_mask = channel != "store"
    local_online = ts[on_mask].tz_localize("Australia/Sydney", ambiguous=np.zeros(on_mask.sum(), dtype=bool),
                                           nonexistent="shift_forward")
    ts_vals = ts.to_numpy().copy()
    ts_vals[on_mask] = local_online.tz_convert("UTC").tz_localize(None).to_numpy()
    ts = pd.DatetimeIndex(ts_vals)
    # an order cannot happen before the customer signed up
    early = (~guest) & (ts.to_numpy() < signup)
    ts = pd.DatetimeIndex(np.where(early, signup + rng.integers(600, 86400 * 20, n).astype("timedelta64[s]"), ts.to_numpy()))
    ts = pd.DatetimeIndex(np.minimum(ts.to_numpy(), np.datetime64(END)))
    # store assignment: customer's home state (or random for guests), respecting open/close dates
    phys = stores[stores["store_type"] != "Online"].reset_index(drop=True)
    open_d = pd.to_datetime(phys["opened_date"]).to_numpy()
    close_d = pd.to_datetime(phys["closed_date"]).fillna(pd.Timestamp("2099-01-01")).to_numpy()
    store_id = np.empty(n, dtype=object)
    online = channel != "store"
    store_id[online] = "S000"
    state_for_store = np.where(guest, rng.choice(list(STATE_WEIGHTS), n, p=np.array(list(STATE_WEIGHTS.values()))), cust_state)
    for st in STATE_WEIGHTS:
        cand = np.where(phys["state_code"].to_numpy() == st)[0]
        rows = np.where((~online) & (state_for_store == st))[0]
        if len(rows) == 0:
            continue
        pick = cand[rng.integers(0, len(cand), len(rows))]
        # re-pick if store not open at order time
        ok = (ts.to_numpy()[rows] >= open_d[pick]) & (ts.to_numpy()[rows] < close_d[pick])
        for _ in range(5):
            bad = np.where(~ok)[0]
            if len(bad) == 0:
                break
            pick[bad] = cand[rng.integers(0, len(cand), len(bad))]
            ok = (ts.to_numpy()[rows] >= open_d[pick]) & (ts.to_numpy()[rows] < close_d[pick])
        still = ~ok
        if still.any():  # fall back to the first (flagship) store of any open state
            pick[still] = 0
        store_id[rows] = phys["store_id"].to_numpy()[pick]
    orders = pd.DataFrame(dict(order_ts=ts, channel=channel, customer_id=cust_id, store_id=store_id))
    orders = orders.sort_values("order_ts", kind="stable").reset_index(drop=True)
    orders.insert(0, "order_id", np.arange(1, n + 1))
    yr = orders["order_ts"].dt.year.astype(str)
    seq = orders.groupby(yr).cumcount() + 1
    orders.insert(1, "order_number", "SO-" + yr + "-" + seq.astype(str).str.zfill(7))
    orders["customer_id"] = orders["customer_id"].astype("Int64")
    # status
    u = rng.random(n)
    status = np.where(u < 0.03, "cancelled", np.where(u < 0.05, "refunded", "completed"))
    recent = orders["order_ts"] > END - pd.Timedelta(days=2)
    status = np.where(recent & (rng.random(n) < 0.5) & (orders["channel"] != "store"), "pending", status)
    orders["order_status"] = status
    pm = np.where(orders["channel"] == "store",
                  rng.choice(["card", "cash", "gift_card"], n, p=[0.78, 0.17, 0.05]),
                  rng.choice(["card", "paypal", "buy_now_pay_later", "gift_card"], n, p=[0.6, 0.2, 0.17, 0.03]))
    orders["payment_method"] = pm
    return orders


def make_order_items(rng, orders, products):
    n = len(orders)
    lam = np.where(orders["channel"] == "store", 1.6, 2.6)
    n_items = 1 + rng.poisson(lam)
    oid = np.repeat(orders["order_id"].to_numpy(), n_items)
    ots = np.repeat(orders["order_ts"].to_numpy(), n_items)
    m = len(oid)
    active = products[products["is_active"]].reset_index(drop=True)
    pop = 1.0 / np.arange(1, len(active) + 1) ** 0.9
    perm = rng.permutation(len(active))
    pidx = perm[rng.choice(len(active), m, p=pop / pop.sum())]
    prod = active.iloc[pidx].reset_index(drop=True)
    qty = 1 + np.minimum(rng.poisson(0.45, m), 9)
    base_price = prod["unit_price"].to_numpy()
    # price rise on 1 Jan 2025 for ~35% of products (legitimate price change)
    rise = (prod["product_id"].to_numpy() % 3 == 0) & (ots >= np.datetime64("2025-01-01"))
    unit_price = np.round(np.where(rise, base_price * 1.06, base_price / 1.0), 2)
    # zero-priced products in the master still sell at a sensible price in POS
    unit_price = np.where(unit_price <= 0, 4.99, unit_price)
    promo = rng.random(m) < 0.10
    disc = np.round(np.where(promo, unit_price * qty * rng.choice([0.1, 0.2, 0.3], m), 0.0), 2)
    items = pd.DataFrame(dict(order_id=oid, product_id=prod["product_id"].to_numpy(), quantity=qty,
                              unit_price=unit_price, discount_amount=disc))
    items["line_total"] = np.round(items["quantity"] * items["unit_price"] - items["discount_amount"], 2)
    items.insert(1, "line_number", items.groupby("order_id").cumcount() + 1)
    items.insert(0, "order_item_id", np.arange(1, m + 1))
    return items


def finish_orders(rng, orders, items, mf):
    n = len(orders)
    sub = items.groupby("order_id")["line_total"].sum().round(2)
    orders["subtotal"] = orders["order_id"].map(sub).to_numpy()
    voucher = rng.random(n) < 0.05
    orders["discount_amount"] = np.where(voucher, rng.choice([5.0, 10.0], n), 0.0)
    orders["discount_amount"] = np.minimum(orders["discount_amount"], orders["subtotal"])
    online = orders["channel"] != "store"
    orders["delivery_fee"] = np.where(online & (orders["subtotal"] < 75), 9.95, 0.0)
    after = orders["order_ts"] >= TOTAL_DEFINITION_CHANGE
    orders["total_amount"] = np.round(orders["subtotal"] - orders["discount_amount"]
                                      + np.where(after, orders["delivery_fee"], 0.0), 2)
    orders["currency"] = "AUD"
    # created_at = system time in UTC when the order landed in the database
    local = orders["order_ts"].copy()
    tz_of_store = orders["store_id"].map(STORE_TZ_LOOKUP)
    created = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns]")
    for tz in tz_of_store.unique():
        m = tz_of_store == tz
        created[m] = (local[m].dt.tz_localize(tz, ambiguous="NaT", nonexistent="shift_forward")
                      .dt.tz_convert("UTC").dt.tz_localize(None))
    created = created.fillna(local)
    orders["created_at"] = created + pd.to_timedelta(rng.integers(1, 90, n), "s")
    orders["updated_at"] = orders["created_at"]
    chg = orders["order_status"].isin(["cancelled", "refunded"])
    orders.loc[chg, "updated_at"] = orders.loc[chg, "created_at"] + pd.to_timedelta(rng.integers(1, 20, chg.sum()), "D")
    mf.add("orders", "total_amount", "definition_change",
           "Before 2025-07-01 total_amount EXCLUDES delivery_fee; from 2025-07-01 it INCLUDES it (source system change, documented in docs/source_system_changelog.md)",
           int((online & (orders["delivery_fee"] > 0)).sum()))
    # --- injected DQ ---
    k = max(3, int(n * 0.01))
    idx = rng.choice(n, k, replace=False)
    lag = pd.to_timedelta(rng.integers(2, 11, k), "D")
    orders.loc[idx, "created_at"] = orders.loc[idx, "created_at"] + lag
    orders.loc[idx, "updated_at"] = orders.loc[idx, ["created_at", "updated_at"]].max(axis=1)
    mf.add("orders", "created_at", "late_arriving", "Order reached the database 2-10 days after it happened (POS offline sync)",
           k, orders.at[idx[0], "order_number"])
    k = max(3, int(n * 0.005))
    idx = rng.choice(np.where(orders["order_status"] == "completed")[0], k, replace=False)
    orders.loc[idx, "total_amount"] = (orders.loc[idx, "total_amount"] + rng.choice([-1, 1], k) * rng.choice([0.01, 1.0, 10.0], k)).round(2)
    mf.add("orders", "total_amount", "reconciliation", "total_amount does not match the sum of order lines (manual edit / rounding bug)",
           k, orders.at[idx[0], "order_number"])
    k = max(1, int(n * 0.0005))
    idx = rng.choice(np.where(orders["channel"] == "store")[0], k, replace=False)
    orders.loc[idx, "order_ts"] = orders.loc[idx, "order_ts"].apply(lambda x: x.replace(year=2052) if not (x.month == 2 and x.day == 29) else x.replace(year=2052, day=28))
    mf.add("orders", "order_ts", "invalid_value", "Order timestamp in the future (year typed as 2052 at a POS terminal)",
           k, orders.at[idx[0], "order_number"])
    k = max(2, int(n * 0.002))
    idx = rng.choice(np.where(orders["customer_id"].notna())[0], k, replace=False)
    orders.loc[idx, "customer_id"] = orders["customer_id"].max() + 1000 + np.arange(k)
    mf.add("orders", "customer_id", "orphan_key", "customer_id does not exist in customers", k, orders.at[idx[0], "order_number"])
    # duplicate rows re-sent by the integration
    k = max(3, int(n * 0.003))
    idx = rng.choice(n, k, replace=False)
    d = orders.loc[idx].copy()
    d["created_at"] = d["created_at"] + pd.Timedelta(minutes=5)
    d["updated_at"] = d["created_at"]
    orders = pd.concat([orders, d], ignore_index=True).sort_values(["order_id", "created_at"]).reset_index(drop=True)
    mf.add("orders", "order_id", "duplicate_record", "Same order delivered twice by the integration (identical except created_at)",
           k, d["order_number"].iloc[0])
    return orders


def make_payments(rng, orders_unique):
    o = orders_unique
    rows = []
    charge = np.round(o["subtotal"] - o["discount_amount"] + o["delivery_fee"], 2).to_numpy()
    oid = o["order_id"].to_numpy()
    ts = o["order_ts"].to_numpy()
    pm = o["payment_method"].to_numpy()
    st = o["order_status"].to_numpy()
    r = rng.random(len(o))
    r2 = rng.random(len(o))
    for i in range(len(o)):
        t = pd.Timestamp(ts[i])
        if st[i] == "pending":
            continue
        if st[i] == "cancelled":
            rows.append((oid[i], t + pd.Timedelta(seconds=20), pm[i], charge[i], "failed"))
            continue
        if r[i] < 0.04 and pm[i] != "cash":
            rows.append((oid[i], t + pd.Timedelta(seconds=15), pm[i], charge[i], "failed"))
        if r2[i] < 0.03 and charge[i] > 20 and pm[i] != "gift_card":
            gc = round(float(min(20.0, charge[i] / 2)), 2)
            rows.append((oid[i], t + pd.Timedelta(seconds=40), "gift_card", gc, "captured"))
            rows.append((oid[i], t + pd.Timedelta(seconds=45), pm[i], round(charge[i] - gc, 2), "captured"))
        else:
            rows.append((oid[i], t + pd.Timedelta(seconds=45), pm[i], charge[i], "captured"))
        if st[i] == "refunded":
            rows.append((oid[i], t + pd.Timedelta(days=int(rng.integers(1, 20))), pm[i], -charge[i], "refunded"))
    p = pd.DataFrame(rows, columns=["order_id", "payment_ts", "payment_method", "amount", "payment_status"])
    p.insert(0, "payment_id", np.arange(1, len(p) + 1))
    return p


def make_deliveries(rng, orders_unique, cust_clean, mf):
    o = orders_unique[(orders_unique["channel"] != "store") & (orders_unique["order_status"] != "cancelled")].reset_index(drop=True)
    n = len(o)
    pc = cust_clean.set_index("customer_id")["postcode"]
    st = cust_clean.set_index("customer_id")["state_code"]
    dispatched = o["order_ts"] + pd.to_timedelta(rng.integers(2 * 3600, 30 * 3600, n), "s")
    state = o["customer_id"].map(st).fillna("NSW").to_numpy()
    extra = np.where(np.isin(state, ["WA"]), 2, 0)
    delivered = dispatched + pd.to_timedelta(rng.integers(20, 120, n) + extra * 24, "h")
    u = rng.random(n)
    status = np.where(u < 0.02, "failed", np.where(u < 0.03, "returned_to_sender", "delivered"))
    status = np.where(delivered > END, "in_transit", status)
    status = np.where(o["order_status"] == "pending", "awaiting_dispatch", status)
    d = pd.DataFrame(dict(
        delivery_id=np.arange(1, n + 1), order_id=o["order_id"],
        carrier=rng.choice(CARRIERS, n, p=[0.4, 0.3, 0.2, 0.1]),
        dispatched_ts=dispatched.where(status != "awaiting_dispatch"),
        delivered_ts=delivered.where(status == "delivered"),
        delivery_status=status,
        delivery_postcode=o["customer_id"].map(pc).to_numpy(),
    ))
    k = max(2, int(n * 0.003))
    idx = rng.choice(np.where(d["delivery_status"] == "delivered")[0], k, replace=False)
    d.loc[idx, "delivered_ts"] = d.loc[idx, "dispatched_ts"] - pd.to_timedelta(rng.integers(1, 10, k), "h")
    mf.add("deliveries", "delivered_ts", "logical_inconsistency",
           "delivered_ts earlier than dispatched_ts (carrier sends local time, we store UTC)", k, int(d.at[idx[0], "delivery_id"]))
    return d


def make_returns(rng, orders_unique, items):
    o = orders_unique[orders_unique["order_status"].isin(["completed", "refunded"])]
    pick = o[(o["order_status"] == "refunded") | (rng.random(len(o)) < 0.04)]
    it = items[items["order_id"].isin(pick["order_id"])].merge(pick[["order_id", "order_ts", "order_status"]], on="order_id")
    full = it["order_status"] == "refunded"
    one = it[~full].groupby("order_id").sample(n=1, random_state=int(rng.integers(0, 1e9)))
    r = pd.concat([it[full], one]).sort_values(["order_id", "line_number"]).reset_index(drop=True)
    n = len(r)
    r_qty = np.where(r["order_status"] == "refunded", r["quantity"], np.maximum(1, (r["quantity"] * rng.random(n)).astype(int)))
    out = pd.DataFrame(dict(
        return_id=np.arange(1, n + 1), order_id=r["order_id"], product_id=r["product_id"],
        return_ts=r["order_ts"] + pd.to_timedelta(rng.integers(1, 30, n), "D") + pd.to_timedelta(rng.integers(0, 36000, n), "s"),
        quantity=r_qty, reason=rng.choice(RETURN_REASONS, n, p=[0.25, 0.15, 0.3, 0.1, 0.12, 0.08]),
        refund_amount=np.round(r["line_total"] * r_qty / r["quantity"], 2),
    ))
    return out


def make_web_events(rng, size, orders_unique, cust_clean, products, mf, out_path):
    """Clickstream: purchase sessions linked to online orders + browse-only sessions."""
    on = orders_unique[orders_unique["channel"] != "store"].reset_index(drop=True)
    nb = size["browse_sessions"]
    days = pd.date_range(START, END.normalize(), freq="D")
    w = day_weights(days)
    b_start = days[rng.choice(len(days), nb, p=w / w.sum())] + pd.to_timedelta(rng.integers(0, 86400, nb), "s")
    known = cust_clean["customer_id"].to_numpy()
    b_cust = np.where(rng.random(nb) < 0.45, rng.choice(known, nb), -1)
    sess = pd.DataFrame(dict(
        kind=np.r_[np.ones(len(on), dtype=int), np.zeros(nb, dtype=int)],
        end_ts=np.r_[on["order_ts"].to_numpy(), b_start.to_numpy()],
        customer_id=np.r_[on["customer_id"].fillna(-1).astype(int).to_numpy(), b_cust],
        channel=np.r_[on["channel"].to_numpy(), rng.choice(["web", "app"], nb, p=[0.6, 0.4])],
        order_id=np.r_[on["order_id"].to_numpy(), np.full(nb, -1)],
    ))
    S = len(sess)
    buy = sess["kind"].to_numpy() == 1
    n_pv = 1 + rng.poisson(2.0, S)
    n_prod = np.where(buy, 1 + rng.poisson(2.5, S), rng.poisson(1.8, S))
    atc_b = (rng.random(S) < 0.30) & (n_prod > 0)
    n_atc = np.where(buy, 1 + rng.poisson(0.8, S), atc_b * (1 + rng.poisson(0.3, S)))
    n_rm = np.where(n_atc > 1, rng.binomial(1, 0.25, S), 0)
    n_chk = np.where(buy, 1, (n_atc > 0) & (rng.random(S) < 0.35)).astype(int)
    n_pur = buy.astype(int)
    types = ["page_view", "product_view", "add_to_cart", "remove_from_cart", "begin_checkout", "purchase"]
    counts = [n_pv, n_prod, n_atc, n_rm, n_chk, n_pur]
    sid_parts, type_parts = [], []
    for code, c in enumerate(counts):
        sid_parts.append(np.repeat(np.arange(S), c))
        type_parts.append(np.full(c.sum(), code))
    sid = np.concatenate(sid_parts)
    tcode = np.concatenate(type_parts)
    order = np.lexsort((tcode, sid))
    sid, tcode = sid[order], tcode[order]
    E = len(sid)
    gap = rng.exponential(45, E).astype(int) + 2
    ev = pd.DataFrame(dict(sid=sid, tcode=tcode, gap=gap))
    cum = ev.groupby("sid")["gap"].cumsum().to_numpy()
    total = ev.groupby("sid")["gap"].transform("sum").to_numpy()
    end_ts = sess["end_ts"].to_numpy()[sid]
    # purchase sessions end at the order timestamp; browse sessions start at end_ts
    event_ts = np.where(buy[sid], end_ts - (total - cum).astype("timedelta64[s]"),
                        end_ts + cum.astype("timedelta64[s]"))
    ev["event_ts"] = pd.to_datetime(event_ts)
    ev["event_type"] = np.array(types)[tcode]
    prod_ids = products.loc[products["is_active"], "product_id"].to_numpy()
    prices = products.set_index("product_id")["unit_price"]
    ev["product_id"] = np.where(np.isin(tcode, [1, 2, 3]), rng.choice(prod_ids, E), -1)
    pages = np.array(["/", "/specials", "/category/frozen", "/category/grocery", "/category/beverages",
                      "/category/household", "/search", "/account", "/category/electronics"])
    ev["page_url"] = pages[rng.integers(0, len(pages), E)]
    is_p = ev["product_id"] > 0
    ev.loc[is_p, "page_url"] = "/product/" + ev.loc[is_p, "product_id"].astype(str)
    ev.loc[ev["tcode"] >= 4, "page_url"] = "/checkout"
    # session ids, anonymous ids, devices
    sess_uuid = np.array([f"{x:016x}" for x in rng.integers(0, 2**63, S)])
    anon = np.array([f"a{x:011x}"[:12] for x in rng.integers(0, 2**43, S)])
    ch = sess["channel"].to_numpy()
    dev_type = np.where(ch == "app", "mobile_app", rng.choice(["desktop", "mobile_web", "tablet"], S, p=[0.45, 0.45, 0.10]))
    mobile_os = rng.choice(["iOS", "Android"], S, p=[0.55, 0.45])
    desktop_os = rng.choice(["Windows", "macOS"], S, p=[0.7, 0.3])
    os_ = np.where(dev_type == "desktop", desktop_os, mobile_os)
    start_of_sess = ev.groupby("sid")["event_ts"].transform("min")
    sess_first = pd.Series(start_of_sess.to_numpy()).groupby(sid).first().reindex(range(S)).to_numpy()
    app_ver = np.where(ch == "app", np.where(pd.to_datetime(sess_first) >= EVENT_SCHEMA_V2_DATE, "5.0." + rng.integers(0, 4, S).astype(str),
                                             "4." + rng.integers(1, 9, S).astype(str) + ".0"), None)
    cust_state = cust_clean.set_index("customer_id")["state_code"]
    cid = sess["customer_id"].to_numpy()
    geo_state = np.array([cust_state.get(c, None) if c > 0 else None for c in cid], dtype=object)
    rand_state = rng.choice(list(STATE_WEIGHTS), S, p=np.array(list(STATE_WEIGHTS.values())))
    geo_state = np.where(pd.isna(geo_state), rand_state, geo_state)
    oid = sess["order_id"].to_numpy()
    # --- injected DQ (decided up front so we can stream to disk) ---
    k_dup = max(5, int(E * 0.005))
    dup_set = set(rng.choice(E, k_dup, replace=False).tolist())
    k_bad = max(3, int(E * 0.002))
    bad_set = set(rng.choice(E, k_bad, replace=False).tolist())
    hi, lo = rng.integers(0, 2**63, E), rng.integers(0, 2**63, E)
    ts_ms = rng.integers(0, 1000, E)
    ts_s = ev["event_ts"].dt.strftime("%Y-%m-%dT%H:%M:%S").to_numpy()
    et = ev["event_type"].to_numpy()
    pid = ev["product_id"].to_numpy()
    pu = ev["page_url"].to_numpy()
    price_map = prices.to_dict()
    mkt = rng.random(S) < 0.5
    clock = rng.integers(0, 60, E)
    is_v2 = (ch == "app") & np.array([v is not None and str(v).startswith("5.") for v in app_ver])
    v2n = 0
    first_dup = None

    def record(i):
        s = sid[i]
        v2 = bool(is_v2[s])
        props = {}
        if pid[i] > 0:
            props["item_id" if v2 else "product_id"] = int(pid[i])
            props["price"] = float(price_map.get(pid[i], 0.0))
        if et[i] == "purchase":
            props["order_id"] = int(oid[s])
        ts = ("1970-01-01T00:00:%02d.000Z" % clock[i]) if i in bad_set else f"{ts_s[i]}.{ts_ms[i]:03d}Z"
        r = {"event_id": str(uuid.UUID(int=(int(hi[i]) << 64) | int(lo[i]), version=4)),
             "schema_version": 2 if v2 else 1, "event_ts": ts,
             "event_type": et[i], "session_id": sess_uuid[s], "anonymous_id": anon[s],
             "customer_id": int(cid[s]) if cid[s] > 0 else None, "page_url": pu[i],
             "device": {"type": dev_type[s], "os": os_[s], "app_version": app_ver[s]},
             "geo": {"country": "AU", "state": geo_state[s]}, "properties": props}
        if v2:
            r["consent"] = {"analytics": True, "marketing": bool(mkt[s])}
        return r

    opener = gzip.open if out_path.endswith(".gz") else open
    written = 0
    with opener(out_path, "wt", encoding="utf-8") as fh:
        for i in rng.permutation(E):  # files arrive in no particular order
            r = record(i)
            line = json.dumps(r, ensure_ascii=False) + "\n"
            fh.write(line)
            written += 1
            v2n += r["schema_version"] == 2
            if i in dup_set:
                fh.write(line)
                written += 1
                v2n += r["schema_version"] == 2
                first_dup = first_dup or r["event_id"]
    mf.add("web_events", "event_id", "duplicate_record", "Same event delivered twice (at-least-once delivery from the tracking SDK)",
           k_dup, first_dup)
    mf.add("web_events", "event_ts", "invalid_value", "Event time 1970-01-01 (device clock reset)", k_bad)
    mf.add("web_events", "properties.product_id", "schema_drift",
           "From app 5.0 (2025-04-01) events use schema_version 2: properties.product_id renamed to properties.item_id, new consent object",
           v2n)
    return written


def make_devices(rng, size, stores):
    phys = stores[(stores["store_type"] != "Online") & stores["closed_date"].isna()].reset_index(drop=True)
    n = size["devices"]
    st = phys["store_id"].to_numpy()[np.arange(n) % len(phys)]
    kind = np.where(np.arange(n) % 3 == 2, "chiller", "freezer")
    return pd.DataFrame(dict(
        device_id=[f"TMP-{i + 1:04d}" for i in range(n)], store_id=st, device_type=kind,
        target_temp_c=np.where(kind == "freezer", -18.0, 3.0),
        install_date=(pd.Timestamp("2022-01-01") + pd.to_timedelta(rng.integers(0, 900, n), "D")).date,
        firmware_version=rng.choice(["2.1.0", "2.1.4", "2.2.0"], n),
    ))


def make_sensor_readings(rng, size, devices, mf):
    start = pd.Timestamp(size["sensor_start"])
    steps = size["sensor_days"] * 96
    t = start + pd.to_timedelta(np.arange(steps) * 15, "min")
    n_dev = len(devices)
    D = np.repeat(np.arange(n_dev), steps)
    T = np.tile(t.to_numpy(), n_dev)
    tt = pd.DatetimeIndex(T)
    target = devices["target_temp_c"].to_numpy()[D]
    local_hour = (tt.hour + 10) % 24  # roughly AEST
    open_hours = (local_hour >= 8) & (local_hour < 21)
    temp = target + open_hours * rng.uniform(0.5, 1.5, len(D)) + rng.normal(0, 0.4, len(D))
    defrost = ((tt.hour % 8) == 2) & (tt.minute < 30) & (devices["device_type"].to_numpy()[D] == "freezer")
    temp = temp + defrost * 6.0
    hum = np.clip(rng.normal(55, 8, len(D)), 20, 95)
    batt = np.clip(100 - (np.arange(len(D)) % steps) / steps * rng.uniform(5, 25, n_dev)[D], 0, 100)
    df = pd.DataFrame(dict(device_id=devices["device_id"].to_numpy()[D], reading_ts=tt, temperature=temp,
                           temp_unit="C", humidity_pct=hum.round(1), battery_pct=batt.round(0)))
    # --- a REAL incident (not a data error): freezer 1 fails for 6 hours ---
    inc_day = start + pd.Timedelta(days=size["sensor_days"] // 2, hours=3)
    m = (df["device_id"] == devices["device_id"].iloc[0]) & (df["reading_ts"] >= inc_day) & (df["reading_ts"] < inc_day + pd.Timedelta(hours=6))
    ramp = np.linspace(0, 23, m.sum())
    df.loc[m, "temperature"] = df.loc[m, "temperature"] + ramp
    mf.add("sensor_readings", "temperature", "real_event_not_error",
           f"Genuine freezer failure on {devices['device_id'].iloc[0]}: temperature climbs ~23C over 6 hours from {inc_day} UTC. This is a real incident, not bad data.",
           int(m.sum()))
    # --- injected DQ ---
    drift_dev = devices["device_id"].iloc[1]
    m = df["device_id"] == drift_dev
    days_since = (df.loc[m, "reading_ts"] - start).dt.total_seconds() / 86400
    df.loc[m, "temperature"] = df.loc[m, "temperature"] + 0.05 * days_since
    mf.add("sensor_readings", "temperature", "sensor_drift", f"{drift_dev} drifts upward ~0.05C per day (needs calibration)", int(m.sum()))
    f_dev = devices["device_id"].iloc[min(4, n_dev - 1)]
    fw_from = start + pd.Timedelta(days=size["sensor_days"] * 2 // 3)
    m = (df["device_id"] == f_dev) & (df["reading_ts"] >= fw_from)
    df.loc[m, "temperature"] = df.loc[m, "temperature"] * 9 / 5 + 32
    df.loc[m, "temp_unit"] = "F"
    mf.add("sensor_readings", "temperature", "unit_mismatch", f"{f_dev} reports Fahrenheit after a firmware update on {fw_from.date()}", int(m.sum()))
    k = max(5, int(len(df) * 0.001))
    idx = rng.choice(len(df), k, replace=False)
    df.loc[idx, "temperature"] = -999.0
    mf.add("sensor_readings", "temperature", "sentinel_value", "-999.0 written when the probe cannot read", k)
    gap_rows = []
    for dev in devices["device_id"].iloc[[2, min(3, n_dev - 1)]]:
        g0 = start + pd.Timedelta(days=int(rng.integers(3, max(4, size["sensor_days"] - 5))))
        g1 = g0 + pd.Timedelta(hours=int(rng.integers(24, 72)))
        m = (df["device_id"] == dev) & (df["reading_ts"] >= g0) & (df["reading_ts"] < g1)
        gap_rows.append(int(m.sum()))
        df = df[~m]
    mf.add("sensor_readings", "reading_ts", "missing_records", "Two devices offline for 1-3 days (no readings at all)", sum(gap_rows))
    df = df.reset_index(drop=True)
    df["received_ts"] = df["reading_ts"] + pd.to_timedelta(rng.integers(5, 60, len(df)), "s")
    k = max(5, int(len(df) * 0.01))
    idx = rng.choice(len(df), k, replace=False)
    df.loc[idx, "received_ts"] = df.loc[idx, "reading_ts"] + pd.to_timedelta(rng.integers(3600, 6 * 3600, k), "s")
    mf.add("sensor_readings", "received_ts", "late_arriving", "Reading received 1-6 hours after it was taken (gateway buffering)", k)
    k = max(5, int(len(df) * 0.003))
    idx = rng.choice(len(df), k, replace=False)
    df = pd.concat([df, df.loc[idx]], ignore_index=True)
    mf.add("sensor_readings", "reading_ts", "duplicate_record", "Same reading delivered twice", k)
    df["temperature"] = df["temperature"].round(2)
    df = df.sort_values(["received_ts"]).reset_index(drop=True)
    df["reading_ts"] = df["reading_ts"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    df["received_ts"] = df["received_ts"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return df


def make_reviews(rng, size, orders_unique, items, products, mf):
    o = orders_unique[(orders_unique["order_status"] == "completed") & orders_unique["customer_id"].notna()]
    it = items[items["order_id"].isin(o["order_id"])]
    it = it.sample(frac=size["review_rate"], random_state=int(rng.integers(0, 1e9)))
    it = it.merge(o[["order_id", "customer_id", "order_ts"]], on="order_id")
    n = len(it)
    rating = rng.choice([1, 2, 3, 4, 5], n, p=[0.07, 0.08, 0.15, 0.32, 0.38])
    recs = []
    ts = it["order_ts"] + pd.to_timedelta(rng.integers(2, 25, n), "D")
    ts = ts.where(ts <= END, END - pd.Timedelta(hours=1))
    for i in range(n):
        titles, bodies = REVIEW_TEXT[rating[i]]
        body = " ".join(rng.choice(bodies, int(rng.integers(1, 3)), replace=False))
        recs.append({"review_id": f"RV{i + 1:07d}", "product_id": int(it["product_id"].iat[i]),
                     "customer_id": int(it["customer_id"].iat[i]), "order_id": int(it["order_id"].iat[i]),
                     "rating": int(rating[i]), "review_ts": ts.iat[i].strftime("%Y-%m-%dT%H:%M:%S"),
                     "title": str(rng.choice(titles)), "body": body, "language": "en",
                     "verified_purchase": True})
    k = max(2, int(n * 0.003))
    for i in rng.choice(n, k, replace=False):
        recs[i]["rating"] = int(rng.choice([0, 6]))
    mf.add("reviews", "rating", "out_of_range", "Rating outside 1-5 (0 or 6)", k)
    k = max(3, int(n * 0.02))
    for i in rng.choice(n, k, replace=False):
        recs[i]["body"] = ""
    mf.add("reviews", "body", "missing_value", "Empty review text", k)
    k = max(3, int(n * 0.01))
    for i in rng.choice(n, k, replace=False):
        recs[i]["body"] = recs[i]["body"].replace(" and ", " &amp; ") + " &quot;10/10&quot;"
    mf.add("reviews", "body", "encoding", "HTML entities (&amp; &quot;) left in text", k)
    k = max(2, int(n * 0.005))
    idx = rng.choice(n, k, replace=False)
    recs.extend([dict(recs[i], review_id=f"RV{n + j + 1:07d}") for j, i in enumerate(idx)])
    mf.add("reviews", "review_id", "duplicate_entity", "Same review submitted twice (double click) - different review_id, same content",
           k)
    return recs


def make_fx(rng, mf):
    days = pd.bdate_range(START, END.normalize())
    keep = rng.random(len(days)) > 0.01
    days = days[keep]
    mf.add("fx_rates", "rate_date", "missing_records", "No rates on weekends (by design) and a few missing business days", int((~keep).sum()))
    base = {"USD": 0.66, "NZD": 1.09, "GBP": 0.52, "EUR": 0.61}
    rows = []
    for q, b in base.items():
        walk = b * np.exp(np.cumsum(rng.normal(0, 0.004, len(days))))
        rows.append(pd.DataFrame(dict(rate_date=days.date, base_currency="AUD", quote_currency=q, rate=walk.round(5))))
    df = pd.concat(rows).sort_values(["rate_date", "quote_currency"]).reset_index(drop=True)
    df["source"] = "Fictional FX feed (not real rates)"
    return df


# --------------------------------------------------------------------------
# Writers
# --------------------------------------------------------------------------
def write_table(df, name, out, formats):
    for f in formats:
        os.makedirs(os.path.join(out, f), exist_ok=True)
        path = os.path.join(out, f, f"{name}.{f}")
        if f == "csv":
            df.to_csv(path, index=False, date_format="%Y-%m-%d %H:%M:%S")
        else:
            d = df.copy()
            for c in d.columns:
                if d[c].dtype == object and d[c].map(lambda v: isinstance(v, (pd.Timestamp,))).any():
                    d[c] = pd.to_datetime(d[c])
            # microsecond timestamps: readable by Spark, DuckDB, pandas and most tools
            d.to_parquet(path, index=False, engine="pyarrow", coerce_timestamps="us", allow_truncated_timestamps=True)


def write_jsonl(recs, name, out, gz):
    os.makedirs(os.path.join(out, "json"), exist_ok=True)
    path = os.path.join(out, "json", f"{name}.jsonl" + (".gz" if gz else ""))
    opener = gzip.open if gz else open
    with opener(path, "wt", encoding="utf-8") as fh:
        for r in recs:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


STORE_TZ_LOOKUP = {}


def main():
    ap = argparse.ArgumentParser(description=f"{COMPANY} fictional dataset generator")
    ap.add_argument("--size", choices=list(SIZES), default="small")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", default="data")
    args = ap.parse_args()
    size = SIZES[args.size]
    rng = np.random.default_rng(args.seed)
    out = os.path.join(args.out, args.size)
    os.makedirs(out, exist_ok=True)
    mf = Manifest()
    fmts = size["formats"]
    t0 = time.time()

    log(f"{COMPANY} | size={args.size} seed={args.seed} -> {out}")
    regions = make_regions()
    stores = make_stores(rng, size["stores"])
    STORE_TZ_LOOKUP.update({r.store_id: STATE_TZ[r.state_code] for r in stores.itertuples()})
    categories = make_categories()
    suppliers = make_suppliers(rng, size["suppliers"])
    products = make_products(rng, size["products"], categories, suppliers, mf)
    log("reference data done")

    cust = make_customers(rng, size["customers"], mf)
    cust, changes = evolve_customers(rng, cust, mf)
    cust_clean = cust.copy()
    customers = damage_customers(rng, cust.copy(), mf)
    log(f"customers: {len(customers):,}  changes: {len(changes):,}")

    orders = make_orders(rng, size, cust_clean, stores, products, mf)
    items = make_order_items(rng, orders, products)
    orders = finish_orders(rng, orders, items, mf)
    orders_unique = orders.drop_duplicates("order_id").reset_index(drop=True)
    # orphan product on a few order lines (product deleted from master)
    k = max(2, int(len(items) * 0.0005))
    idx = rng.choice(len(items), k, replace=False)
    items.loc[idx, "product_id"] = 999999
    mf.add("order_items", "product_id", "orphan_key", "product_id 999999 does not exist in products (deleted product)", k)
    log(f"orders: {len(orders):,}  items: {len(items):,}")

    payments = make_payments(rng, orders_unique)
    deliveries = make_deliveries(rng, orders_unique, cust_clean, mf)
    returns = make_returns(rng, orders_unique, items)
    log(f"payments: {len(payments):,}  deliveries: {len(deliveries):,}  returns: {len(returns):,}")

    os.makedirs(os.path.join(out, "json"), exist_ok=True)
    ev_path = os.path.join(out, "json", "web_events.jsonl" + (".gz" if size["gzip_json"] else ""))
    n_events = make_web_events(rng, size, orders_unique, cust_clean, products, mf, ev_path)
    log(f"web events: {n_events:,}")
    devices = make_devices(rng, size, stores)
    sensors = make_sensor_readings(rng, size, devices, mf)
    log(f"sensor readings: {len(sensors):,}")
    reviews = make_reviews(rng, size, orders_unique, items, products, mf)
    fx = make_fx(rng, mf)
    hol = pd.DataFrame(PUBLIC_HOLIDAYS, columns=["holiday_date", "state_code", "holiday_name"])

    customers = customers.rename(columns={})
    tables = dict(regions=regions, stores=stores, categories=categories, suppliers=suppliers, products=products,
                  customers=customers, customer_changes=changes, orders=orders, order_items=items,
                  payments=payments, deliveries=deliveries, returns=returns, devices=devices,
                  sensor_readings=sensors, fx_rates=fx, public_holidays=hol)
    for name, df in tables.items():
        write_table(df, name, out, fmts)
    write_jsonl(reviews, "reviews", out, size["gzip_json"])
    ans = os.path.join(args.out, "answers")
    os.makedirs(ans, exist_ok=True)
    mf.frame().to_csv(os.path.join(ans, f"dq_issues_manifest_{args.size}.csv"), index=False)
    counts = {k: len(v) for k, v in tables.items()}
    counts.update(web_events=n_events, reviews=len(reviews))
    meta = dict(company=COMPANY, dataset_version=DATASET_VERSION, size=args.size, seed=args.seed,
                period=[str(START.date()), str(END.date())], row_counts=counts,
                generated_seconds=round(time.time() - t0, 1))
    with open(os.path.join(out, "_metadata.json"), "w") as fh:
        json.dump(meta, fh, indent=2)
    log("row counts: " + ", ".join(f"{k}={v:,}" for k, v in counts.items()))
    log(f"done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
