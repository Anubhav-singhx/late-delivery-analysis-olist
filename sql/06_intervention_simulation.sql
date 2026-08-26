/*
    06 - Intervention Simulation

    Two scenarios, not ten — per the project brief, comparing two credible
    interventions is more useful than an exhaustive grid.

    Both scenarios work the same way: identify underperforming units
    (sellers or states), assume their late rate could be brought down to a
    stated benchmark, and calculate how many late orders that would avoid
    platform-wide. The benchmark is a real percentile of this platform's own
    performance distribution, not an arbitrary target.

    Adjust the two parameters marked below to match the dashboard's slider:
      - Scenario A: worst_pctile (default 0.90 = worst 10% of sellers by
        late rate), benchmark_pctile (default 0.25 = 25th percentile late
        rate as the "reasonable to reach" benchmark)
      - Scenario B: target_pctile (default 0.50 = bring above-median states
        down to the platform median)
*/

-- Scenario A: reassign the worst decile of sellers' volume to a benchmark late rate
WITH seller_stats AS (
    SELECT seller_id, COUNT(*) AS total_orders, SUM(late_flag::INT) AS late_orders,
           ROUND(AVG(late_flag::INT)::NUMERIC * 100, 2) AS late_rate_pct
    FROM delivery_ops_master
    GROUP BY 1
    HAVING COUNT(*) >= 30
),
params AS (
    SELECT
        PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY late_rate_pct) AS worst_cutoff,  -- worst_pctile
        PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY late_rate_pct) AS benchmark_rate -- benchmark_pctile
    FROM seller_stats
),
worst_sellers AS (
    SELECT s.* FROM seller_stats s CROSS JOIN params p WHERE s.late_rate_pct >= p.worst_cutoff
),
platform AS (
    SELECT COUNT(*) AS total_orders, SUM(late_flag::INT) AS total_late_orders
    FROM delivery_ops_master
)
SELECT
    (SELECT COUNT(*) FROM worst_sellers) AS sellers_flagged,
    (SELECT SUM(total_orders) FROM worst_sellers) AS orders_affected,
    (SELECT SUM(late_orders) FROM worst_sellers) AS current_late_orders,
    ROUND((SELECT SUM(total_orders) FROM worst_sellers) * (SELECT benchmark_rate FROM params) / 100.0, 0)
        AS simulated_late_orders,
    (SELECT SUM(late_orders) FROM worst_sellers)
        - ROUND((SELECT SUM(total_orders) FROM worst_sellers) * (SELECT benchmark_rate FROM params) / 100.0, 0)
        AS orders_avoided,
    ROUND((p.total_late_orders::NUMERIC / p.total_orders * 100), 2) AS current_overall_late_pct,
    ROUND(((p.total_late_orders - ((SELECT SUM(late_orders) FROM worst_sellers)
        - ROUND((SELECT SUM(total_orders) FROM worst_sellers) * (SELECT benchmark_rate FROM params) / 100.0, 0)))
        / p.total_orders::NUMERIC * 100), 2) AS simulated_overall_late_pct
FROM platform p;


-- Scenario B: bring above-median-late-rate states down to the platform median
WITH state_stats AS (
    SELECT customer_state, COUNT(*) AS total_orders, SUM(late_flag::INT) AS late_orders,
           AVG(late_flag::INT) AS late_rate
    FROM delivery_ops_master
    GROUP BY 1
),
params AS (
    SELECT PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY late_rate) AS target_rate  -- target_pctile
    FROM state_stats
),
worse_states AS (
    SELECT s.* FROM state_stats s CROSS JOIN params p WHERE s.late_rate > p.target_rate
),
platform AS (
    SELECT COUNT(*) AS total_orders, SUM(late_flag::INT) AS total_late_orders
    FROM delivery_ops_master
)
SELECT
    (SELECT COUNT(*) FROM worse_states) AS states_flagged,
    (SELECT SUM(total_orders) FROM worse_states) AS orders_affected,
    (SELECT SUM(late_orders) FROM worse_states) AS current_late_orders,
    ROUND((SELECT SUM(total_orders) FROM worse_states) * (SELECT target_rate FROM params), 0)
        AS simulated_late_orders,
    (SELECT SUM(late_orders) FROM worse_states)
        - ROUND((SELECT SUM(total_orders) FROM worse_states) * (SELECT target_rate FROM params), 0)
        AS orders_avoided,
    ROUND((p.total_late_orders::NUMERIC / p.total_orders * 100), 2) AS current_overall_late_pct
FROM platform p;
