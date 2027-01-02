CREATE OR REPLACE VIEW bi_marts.explore_channel_month AS
SELECT month_start, channel, count(*) AS orders,
       sum(completed_goods) AS goods_unrounded
FROM bi_semantic.v_orders_kpi
GROUP BY month_start, channel;
