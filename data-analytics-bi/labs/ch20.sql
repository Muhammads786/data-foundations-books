CREATE OR REPLACE VIEW bi_marts.delivery_order_cost AS
WITH line_cost AS (
    SELECT f.order_id, count(*) AS line_count,
           count(*) FILTER (WHERE p.unit_cost IS NULL) AS unknown_lines,
           sum(f.quantity * p.unit_cost) AS snapshot_cost,
           bool_or(p.unit_cost > p.unit_price) AS suspect_cost
    FROM dw.fact_sales f
    LEFT JOIN dw.dim_product d USING (product_key)
    LEFT JOIN raw.products p USING (product_id)
    GROUP BY f.order_id
)
SELECT o.order_id, o.subtotal, o.delivery_fee, o.goods_amount,
       c.line_count, c.unknown_lines, c.snapshot_cost,
       CASE WHEN c.line_count > 0 AND c.unknown_lines=0
            THEN o.goods_amount - c.snapshot_cost END AS goods_contribution,
       c.suspect_cost
FROM clean.orders o LEFT JOIN line_cost c USING (order_id)
WHERE o.store_id='S000' AND o.order_status='completed'
  AND NOT o.dq_future_ts
  AND o.order_ts_local >= TIMESTAMP '2025-01-01'
  AND o.order_ts_local < TIMESTAMP '2026-01-01';

CREATE OR REPLACE VIEW bi_marts.delivery_margin_breakeven AS
WITH base AS (
    SELECT count(*) AS online_orders,
           count(*) FILTER (WHERE subtotal >=60 AND subtotal <75)
               AS newly_free,
           sum(delivery_fee) FILTER (WHERE subtotal >=60 AND subtotal <75)
               AS lost_fees,
           sum(delivery_fee) AS fees_today, sum(goods_amount) AS goods_today,
           avg(goods_amount) AS aov,
           count(goods_contribution) AS complete_cost_orders,
           avg(goods_contribution) AS contribution,
           avg(goods_contribution) FILTER (WHERE subtotal>=60 AND subtotal<75)
               AS target_contribution,
           count(goods_contribution) FILTER (WHERE suspect_cost) AS suspect_orders,
           avg(goods_contribution) FILTER (WHERE NOT suspect_cost) AS clean_contribution
    FROM bi_marts.delivery_order_cost
)
SELECT b.*, s.extra_cost,
       ceil(lost_fees/nullif(aov,0))::int AS revenue_orders,
       CASE WHEN contribution > s.extra_cost
            THEN ceil(lost_fees/(contribution-s.extra_cost))::int
       END AS contribution_orders,
       CASE WHEN target_contribution>s.extra_cost
            THEN ceil(lost_fees/(target_contribution-s.extra_cost))::int
       END AS target_contribution_orders,
       CASE WHEN clean_contribution>s.extra_cost
            THEN ceil(lost_fees/(clean_contribution-s.extra_cost))::int
       END AS clean_contribution_orders
FROM base b CROSS JOIN (VALUES (0::numeric),(5::numeric),(10::numeric)) s(extra_cost);
