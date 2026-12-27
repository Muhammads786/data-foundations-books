-- Complete Chapters 6, 7 and 14 first, using the practice role.
CREATE OR REPLACE VIEW bi_marts.viz_channel_indexed AS
WITH monthly AS (
    SELECT channel, month_start,
           round(sum(completed_goods), 2) AS goods
    FROM bi_semantic.v_sales_star
    GROUP BY channel, month_start
), baseline AS (
    SELECT channel, goods AS base_goods
    FROM monthly WHERE month_start = DATE '2024-01-01'
)
SELECT m.channel, m.month_start, m.goods, b.base_goods,
       round(100 * m.goods / nullif(b.base_goods, 0), 2) AS idx
FROM monthly m LEFT JOIN baseline b USING (channel);
