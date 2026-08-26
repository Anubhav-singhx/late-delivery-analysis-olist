/*
    04 - Seller Risk Matrix

    Not "top 10 worst sellers" — a volume x late-rate quadrant, because a
    seller with a 25% late rate on 40 orders matters far less to the
    business than one with a 12% late rate on 4,000 orders. Split at the
    platform median on each axis (sellers with >= 30 orders, so the late
    rate is based on enough volume to trust):

                     HIGH LATE RATE
                           |
        Fix urgently       |   Critical
     (low vol, high late)  |  (high vol, high late)
                           |
    -----------------------+-----------------------
                           |
        Low priority       |   Monitor
                           |  (high vol, low late)
                     LOW LATE RATE

    "Critical" is the operational priority list: high enough volume that
    fixing it moves the platform number, and a late rate bad enough that
    it's actively degrading those orders' outcomes.
*/

WITH seller_stats AS (
    SELECT
        seller_id, seller_state,
        COUNT(*) AS total_orders,
        SUM(late_flag::INT) AS late_orders,
        ROUND(AVG(late_flag::INT)::NUMERIC * 100, 2) AS late_rate_pct,
        ROUND(SUM(order_value)::NUMERIC, 2) AS total_revenue
    FROM delivery_ops_master
    GROUP BY 1, 2
    HAVING COUNT(*) >= 30
),
medians AS (
    SELECT
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY total_orders) AS vol_median,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY late_rate_pct) AS late_median
    FROM seller_stats
)
SELECT
    s.seller_id, s.seller_state, s.total_orders, s.late_orders,
    s.late_rate_pct, s.total_revenue,
    CASE
        WHEN s.total_orders >= m.vol_median AND s.late_rate_pct >= m.late_median THEN 'Critical'
        WHEN s.total_orders >= m.vol_median THEN 'Monitor'
        WHEN s.late_rate_pct >= m.late_median THEN 'Fix urgently'
        ELSE 'Low priority'
    END AS quadrant
FROM seller_stats s
CROSS JOIN medians m
ORDER BY
    CASE WHEN s.total_orders >= m.vol_median AND s.late_rate_pct >= m.late_median THEN 0 ELSE 1 END,
    s.total_orders DESC;

-- summary: how much volume/lateness sits in the Critical quadrant
WITH seller_stats AS (
    SELECT seller_id, COUNT(*) AS total_orders, SUM(late_flag::INT) AS late_orders,
           ROUND(AVG(late_flag::INT)::NUMERIC * 100, 2) AS late_rate_pct
    FROM delivery_ops_master GROUP BY 1 HAVING COUNT(*) >= 30
),
medians AS (
    SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY total_orders) AS vol_median,
           PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY late_rate_pct) AS late_median
    FROM seller_stats
),
flagged AS (
    SELECT s.*, (s.total_orders >= m.vol_median AND s.late_rate_pct >= m.late_median) AS is_critical
    FROM seller_stats s CROSS JOIN medians m
)
SELECT
    COUNT(*) FILTER (WHERE is_critical) AS critical_sellers,
    SUM(total_orders) FILTER (WHERE is_critical) AS critical_orders,
    SUM(late_orders) FILTER (WHERE is_critical) AS critical_late_orders
FROM flagged;
