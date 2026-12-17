-- =====================================================================
-- Southern Cross Traders - RAW landing layer
-- Data Foundations Series, Volume 1
--
-- The raw layer stores data exactly as it arrived from the source systems.
-- That is why there are NO primary keys, NO foreign keys and NO checks here:
-- duplicates, orphans and bad values must be able to land so we can see,
-- measure and fix them later (Chapters 10, 18-21).
--
-- This script is idempotent: you can run it again at any time to start fresh.
-- =====================================================================

DROP SCHEMA IF EXISTS raw CASCADE;
CREATE SCHEMA raw;

CREATE TABLE raw.regions (
    region_id    text,
    region_name  text,
    state_code   text,
    timezone     text
);

CREATE TABLE raw.stores (
    store_id      text,
    store_name    text,
    store_type    text,
    region_id     text,
    suburb        text,
    state_code    text,
    postcode      text,
    latitude      numeric(9,5),
    longitude     numeric(9,5),
    opened_date   date,
    closed_date   date,
    manager_name  text
);

CREATE TABLE raw.categories (
    category_id         integer,
    category_name       text,
    parent_category_id  integer,
    category_level      integer
);

CREATE TABLE raw.suppliers (
    supplier_id    text,
    supplier_name  text,
    country        text,
    abn            text,
    contact_email  text,
    is_active      boolean
);

CREATE TABLE raw.products (
    product_id       integer,
    sku              text,
    product_name     text,
    category_id      integer,
    supplier_id      text,
    brand            text,
    unit_price       numeric(10,2),
    unit_cost        numeric(10,2),
    unit_of_measure  text,
    pack_size        text,
    is_perishable    boolean,
    is_active        boolean,
    created_at       date
);

CREATE TABLE raw.customers (
    customer_id       integer,
    first_name        text,
    last_name         text,
    email             text,
    phone             text,
    date_of_birth     date,
    loyalty_tier      text,
    address_line      text,
    suburb            text,
    state_code        text,
    postcode          text,
    signup_ts         timestamp,   -- local time of the channel used
    signup_channel    text,
    marketing_opt_in  boolean,
    updated_at        timestamp
);

CREATE TABLE raw.customer_changes (       -- change data capture (CDC) log
    change_id    integer,
    customer_id  integer,
    changed_at   timestamp,
    operation    text,                   -- U = update
    column_name  text,
    old_value    text,
    new_value    text
);

CREATE TABLE raw.orders (
    order_id         bigint,
    order_number     text,
    order_ts         timestamp,   -- store orders: store LOCAL time; online (S000): UTC
    channel          text,
    customer_id      bigint,      -- NULL = guest (walk-in) customer
    store_id         text,
    order_status     text,
    payment_method   text,
    subtotal         numeric(12,2),
    discount_amount  numeric(12,2),
    delivery_fee     numeric(12,2),
    total_amount     numeric(12,2), -- definition changed on 2025-07-01, see docs
    currency         text,
    created_at       timestamp,   -- UTC, when the row landed in the database
    updated_at       timestamp    -- UTC
);

CREATE TABLE raw.order_items (
    order_item_id    bigint,
    order_id         bigint,
    line_number      integer,
    product_id       integer,
    quantity         integer,
    unit_price       numeric(10,2),
    discount_amount  numeric(10,2),
    line_total       numeric(12,2)
);

CREATE TABLE raw.payments (
    payment_id      bigint,
    order_id        bigint,
    payment_ts      timestamp,
    payment_method  text,
    amount          numeric(12,2),
    payment_status  text
);

CREATE TABLE raw.deliveries (
    delivery_id        bigint,
    order_id           bigint,
    carrier            text,
    dispatched_ts      timestamp,  -- UTC
    delivered_ts       timestamp,  -- UTC (mostly - see Chapter 6)
    delivery_status    text,
    delivery_postcode  text
);

CREATE TABLE raw.returns (
    return_id      bigint,
    order_id       bigint,
    product_id     integer,
    return_ts      timestamp,
    quantity       integer,
    reason         text,
    refund_amount  numeric(12,2)
);

CREATE TABLE raw.devices (
    device_id         text,
    store_id          text,
    device_type       text,
    target_temp_c     numeric(5,1),
    install_date      date,
    firmware_version  text
);

CREATE TABLE raw.sensor_readings (
    device_id     text,
    reading_ts    timestamptz,
    temperature   numeric(8,2),
    temp_unit     text,
    humidity_pct  numeric(5,1),
    battery_pct   numeric(5,1),
    received_ts   timestamptz
);

CREATE TABLE raw.fx_rates (
    rate_date       date,
    base_currency   text,
    quote_currency  text,
    rate            numeric(12,5),
    source          text
);

CREATE TABLE raw.public_holidays (
    holiday_date  date,
    state_code    text,
    holiday_name  text
);

-- Semi-structured sources land as JSON documents, one row per line in the file.
CREATE TABLE raw.web_events (
    event      jsonb,
    loaded_at  timestamptz DEFAULT now()
);

CREATE TABLE raw.reviews (
    review     jsonb,
    loaded_at  timestamptz DEFAULT now()
);
