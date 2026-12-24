CREATE OR REPLACE VIEW bi_semantic.v_customer_aswas AS
SELECT f.order_id, f.line_number,
       hist.customer_scd_key AS version_at_sale,
       CASE WHEN f.customer_key = 0 THEN 'Guest'
            ELSE coalesce(hist.loyalty_tier, 'Unknown')
       END AS tier_at_sale,
       coalesce(now.loyalty_tier, 'Unknown') AS tier_today
FROM dw.fact_sales f
JOIN dw.dim_customer now USING (customer_key)
LEFT JOIN dw.dim_customer_scd2 hist USING (customer_scd_key);

CREATE OR REPLACE VIEW bi_semantic.v_sales_star AS
SELECT f.order_id, f.line_number, d.calendar_date, d.month_start,
       s.store_id, s.state_code AS store_state,
       f.channel, p.product_id, p.department,
       f.quantity, f.gross_amount, f.line_discount,
       f.net_line_amount, f.allocated_voucher,
       f.net_line_amount - f.allocated_voucher AS completed_goods,
       c.version_at_sale, c.tier_at_sale, c.tier_today
FROM dw.fact_sales f
JOIN dw.dim_date d USING (date_key)
JOIN dw.dim_store s USING (store_key)
JOIN dw.dim_product p USING (product_key)
JOIN bi_semantic.v_customer_aswas c USING (order_id, line_number)
WHERE f.order_status = 'completed'
  AND EXISTS (
      SELECT 1 FROM clean.orders o
      WHERE o.order_id = f.order_id AND NOT o.dq_future_ts
        AND o.order_status = 'completed'
  );

CREATE OR REPLACE VIEW bi_semantic.v_orders_kpi AS
SELECT order_id, calendar_date, month_start, store_id, store_state,
       channel, count(*) AS line_count, sum(completed_goods) AS completed_goods
FROM bi_semantic.v_sales_star
GROUP BY order_id, calendar_date, month_start, store_id, store_state,
         channel;
