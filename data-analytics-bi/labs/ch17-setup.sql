-- Isolated practice owner only, once Chapter 20 and the add-on exist.
CREATE SCHEMA IF NOT EXISTS bi_ops AUTHORIZATION df3_lab;
GRANT USAGE, CREATE ON SCHEMA bi_ops TO df3_lab;
GRANT USAGE ON SCHEMA bi_ref, curated, raw TO df3_lab;
GRANT SELECT ON bi_ref.store_monthly_targets, curated.daily_sales,
    raw.stores, raw.devices, clean.sensor_readings TO df3_lab;
