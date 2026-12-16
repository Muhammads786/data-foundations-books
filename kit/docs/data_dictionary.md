# Data Dictionary — Southern Cross Traders (dataset v1.1.0)

Fictional Australian retail, online and delivery business. Period: **1 Jan 2024 – 31 Dec 2025**.
All amounts in AUD. Small dataset row counts are for seed 2026.

## Entity overview

```
regions 1─< stores 1─< orders >─1 customers 1─< customer_changes
                         │  1                    
                         ├─< order_items >─1 products >─1 categories (2 levels)
                         ├─< payments              └─>1 suppliers
                         ├─< deliveries
                         └─< returns
stores 1─< devices 1─< sensor_readings
web_events  (JSON, links to customers, products and orders)
reviews     (JSON, links to customers, products and orders)
fx_rates, public_holidays (external reference files)
```

## Tables

### regions — one row per region (state) *(6 rows)*
| Column | Type | Description |
|---|---|---|
| region_id | text | `R0`–`R5`. `R0` = Online |
| region_name | text | e.g. New South Wales |
| state_code | text | NSW, VIC, QLD, WA, SA, ONL |
| timezone | text | IANA time zone, e.g. `Australia/Sydney` |

### stores — one row per store *(13 rows small)*
| Column | Type | Description |
|---|---|---|
| store_id | text | `S000` = online store; `S001`… physical stores |
| store_name, store_type | text | Flagship, Standard, Express, Online |
| region_id, suburb, state_code, postcode | text | Location |
| latitude, longitude | numeric | Approximate coordinates |
| opened_date, closed_date | date | `closed_date` NULL = still open |
| manager_name | text | Current manager |

### categories — product hierarchy *(30 rows)*
| Column | Type | Description |
|---|---|---|
| category_id | int | |
| category_name | text | |
| parent_category_id | int | NULL for departments (level 1) |
| category_level | int | 1 = department, 2 = category |

### suppliers *(25 rows small)*
supplier_id, supplier_name, country, abn (Australian suppliers only, fictional), contact_email, is_active.

### products — product master, current state *(301 rows small)*
| Column | Type | Description |
|---|---|---|
| product_id | int | Surrogate key |
| sku | text | Business key, e.g. `SCT-100001` |
| product_name, brand, pack_size | text | |
| category_id | int | Level-2 category |
| supplier_id | text | |
| unit_price | numeric | **Current** list price |
| unit_cost | numeric | Current cost |
| unit_of_measure | text | each, kg, L |
| is_perishable, is_active | boolean | |
| created_at | date | |

### customers — customer master, current state *(2,040 rows small)*
| Column | Type | Description |
|---|---|---|
| customer_id | int | Surrogate key |
| first_name, last_name, email, phone | text | Fictional PII — treat as personal data |
| date_of_birth | date | |
| loyalty_tier | text | Bronze, Silver, Gold, Platinum (current) |
| address_line, suburb, state_code, postcode | text | Current address |
| signup_ts | timestamp | |
| signup_channel | text | store, web, app |
| marketing_opt_in | boolean | |
| updated_at | timestamp | Last change |

### customer_changes — change log (CDC) *(1,005 rows small)*
| Column | Type | Description |
|---|---|---|
| change_id | int | |
| customer_id | int | |
| changed_at | timestamp | When the change happened |
| operation | text | `U` = update |
| column_name | text | loyalty_tier, suburb, state_code, postcode |
| old_value, new_value | text | |

### orders — one row per order (header) *(20,000 orders, 20,060 rows small)*
| Column | Type | Description |
|---|---|---|
| order_id | bigint | Surrogate key (**not unique in raw** — see changelog) |
| order_number | text | Business key, e.g. `SO-2025-0001234` |
| order_ts | timestamp | When the order happened (**local for stores, UTC for online**) |
| channel | text | store, web, app |
| customer_id | bigint | NULL = guest |
| store_id | text | `S000` for web/app |
| order_status | text | completed, cancelled, refunded, pending |
| payment_method | text | card, cash, paypal, buy_now_pay_later, gift_card |
| subtotal | numeric | Sum of line totals |
| discount_amount | numeric | Order-level voucher |
| delivery_fee | numeric | 9.95 for online orders under $75 |
| total_amount | numeric | **Definition changed 2025-07-01** (see changelog) |
| currency | text | AUD |
| created_at, updated_at | timestamp | UTC system timestamps |

### order_items — one row per order line *(60,104 rows small)*
order_item_id, order_id, line_number, product_id, quantity, unit_price (price *at the time of sale*), discount_amount, line_total.

### payments — one row per payment attempt *(≈21,500 rows small)*
payment_id, order_id, payment_ts, payment_method, amount (negative for refunds), payment_status (captured, failed, refunded). An order can have several payments: failed attempts, split payments, refunds.

### deliveries — one row per online delivery *(≈8,000 rows small)*
delivery_id, order_id, carrier, dispatched_ts, delivered_ts, delivery_status (delivered, in_transit, failed, returned_to_sender, awaiting_dispatch), delivery_postcode.

### returns — one row per returned order line *(≈2,000 rows small)*
return_id, order_id, product_id, return_ts, quantity, reason, refund_amount.

### devices — temperature sensors in stores *(12 rows small)*
device_id, store_id, device_type (freezer, chiller), target_temp_c, install_date, firmware_version.

### sensor_readings — one reading every 15 minutes per device *(≈69,000 rows small; Oct–Nov 2025)*
device_id, reading_ts (UTC), temperature, temp_unit (C/F), humidity_pct, battery_pct, received_ts (UTC). Freezers defrost every 8 hours (short +6°C peaks are normal).

### fx_rates — external file, business days only *(fictional rates)*
rate_date, base_currency (AUD), quote_currency (USD, NZD, GBP, EUR), rate, source.

### public_holidays — external file (simplified, fictional use only)
holiday_date, state_code (`NAT` = national), holiday_name.

### web_events — JSON lines, one event per line *(≈128,700 lines small)*
```json
{"event_id": "uuid", "schema_version": 1, "event_ts": "2025-05-21T15:08:56.531Z",
 "event_type": "page_view | product_view | add_to_cart | remove_from_cart | begin_checkout | purchase",
 "session_id": "...", "anonymous_id": "...", "customer_id": 822 or null,
 "page_url": "/product/1234",
 "device": {"type": "desktop | mobile_web | tablet | mobile_app", "os": "...", "app_version": "5.0.1 or null"},
 "geo": {"country": "AU", "state": "NSW"},
 "properties": {"product_id": 1234, "price": 5.49, "order_id": 1234},
 "consent": {"analytics": true, "marketing": false}}
```
`schema_version` 2 (app 5.0+, from 2025-04-01) uses `properties.item_id` instead of `properties.product_id` and adds `consent`.

### reviews — JSON lines, one review per line *(≈3,100 lines small)*
review_id, product_id, customer_id, order_id, rating (1–5), review_ts, title, body, language, verified_purchase.

## Sizes

| | small | large |
|---|---|---|
| Purpose | PostgreSQL + PySpark labs | PySpark-only labs |
| Formats | CSV + Parquet + JSONL | Parquet + JSONL.gz |
| Orders | 20,000 | 500,000 |
| Order lines | ~60,000 | ~1.5 million |
| Web events | ~130,000 | ~2.9 million |
| Sensor readings | ~69,000 (60 days, 12 devices) | ~4.2 million (365 days, 120 devices) |
| Generation time | ~10 s | ~2–3 min |
