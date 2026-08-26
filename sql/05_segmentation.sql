/*
    05 - Order Size & Seasonality Segmentation

    Two more hypotheses in the "why are deliveries late" tree:
    is it bigger orders (more items to pick/pack/ship), or a specific time
    of year (holiday-season carrier strain)?
*/

-- late rate by order size
SELECT
    order_size_bucket,
    COUNT(*) AS total_orders,
    ROUND(AVG(late_flag::INT)::NUMERIC * 100, 2) AS late_rate_pct
FROM delivery_ops_master
GROUP BY 1
ORDER BY MIN(item_count);

-- late rate by quarter
SELECT
    quarter,
    COUNT(*) AS total_orders,
    ROUND(AVG(late_flag::INT)::NUMERIC * 100, 2) AS late_rate_pct
FROM delivery_ops_master
GROUP BY 1
ORDER BY 1;

-- late rate: Black Friday / Cyber Monday window vs. rest of year
SELECT
    is_black_friday_period,
    COUNT(*) AS total_orders,
    ROUND(AVG(late_flag::INT)::NUMERIC * 100, 2) AS late_rate_pct
FROM delivery_ops_master
GROUP BY 1;

-- monthly SLA trend (for the executive-overview dashboard page)
SELECT
    order_month,
    COUNT(*) AS total_orders,
    SUM(late_flag::INT) AS late_orders,
    ROUND(AVG(late_flag::INT)::NUMERIC * 100, 2) AS sla_breach_pct
FROM delivery_ops_master
GROUP BY 1
ORDER BY 1;
