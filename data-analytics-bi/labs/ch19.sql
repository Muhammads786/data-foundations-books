CREATE OR REPLACE VIEW bi_marts.pricing_product_years AS
SELECT f.product_key, p.department,
       max(f.gross_amount / nullif(f.quantity, 0))
           FILTER (WHERE d.calendar_year = 2024) AS price_before,
       max(f.gross_amount / nullif(f.quantity, 0))
           FILTER (WHERE d.calendar_year = 2025) AS price_after,
       sum(f.quantity) FILTER (WHERE d.calendar_year = 2024) AS units_before,
       sum(f.quantity) FILTER (WHERE d.calendar_year = 2025) AS units_after,
       sum(f.net_line_amount - f.allocated_voucher)
           FILTER (WHERE d.calendar_year = 2024) AS goods_before,
       sum(f.net_line_amount - f.allocated_voucher)
           FILTER (WHERE d.calendar_year = 2025) AS goods_after,
       max(r.unit_cost) AS snapshot_cost,
       sum(f.quantity) FILTER (
           WHERE d.calendar_date >= DATE '2024-01-01'
             AND d.calendar_date < DATE '2024-07-01') AS units_h1,
       sum(f.quantity) FILTER (
           WHERE d.calendar_date >= DATE '2024-07-01'
             AND d.calendar_date < DATE '2025-01-01') AS units_h2
FROM dw.fact_sales f
JOIN dw.dim_date d USING (date_key)
JOIN dw.dim_product p USING (product_key)
JOIN raw.products r ON r.product_id = p.product_id
JOIN clean.orders o USING (order_id)
WHERE f.order_status = 'completed' AND o.order_status = 'completed'
  AND NOT o.dq_future_ts AND f.product_key <> -1
  AND d.calendar_year IN (2024, 2025)
GROUP BY f.product_key, p.department;

CREATE OR REPLACE VIEW bi_marts.pricing_readout_by_dept AS
SELECT department,
       CASE WHEN price_after > price_before THEN 'raised'
            WHEN price_after = price_before THEN 'unchanged'
            ELSE 'other' END AS price_group,
       count(*) AS products,
       sum(units_before) AS units_before, sum(units_after) AS units_after,
       sum(goods_before) AS goods_before, sum(goods_after) AS goods_after,
       sum(goods_before - units_before * snapshot_cost) AS margin_before,
       sum(goods_after - units_after * snapshot_cost) AS margin_after
FROM bi_marts.pricing_product_years
GROUP BY 1, 2;
