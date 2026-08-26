/*
    03 - Delay Decomposition & Measurement-Issue Check

    Two questions, both answered directly from delivery_ops_master
    (see sql/02_delivery_master.sql):

    Q1: When an order is late, is it because the SELLER shipped slowly or
        because the CARRIER took too long in transit?

    Q2: Is "late rate" actually measuring operational speed, or is it partly
        an artifact of how generous the estimated-delivery window is in a
        given region?

    Key findings (verified on this dataset, see README for exact numbers):
      - Among late orders, ~83% of excess delay time (vs. the on-time-order
        benchmark for that step) comes from carrier transit, ~17% from
        seller processing. Correlation with delay_days confirms this
        (transit r~0.83 vs processing r~0.09).
      - AP and AM have some of the LOWEST late rates on the platform but
        among the SLOWEST actual delivery times — their estimated-delivery
        windows are set wide enough that slow deliveries still count as
        "on time." Late rate alone would rank them as healthy; they are not.
*/

-- Q1: delay decomposition — excess time vs. on-time-order benchmark, late orders only
WITH benchmarks AS (
    SELECT
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY seller_processing_days) AS p50_processing,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY carrier_transit_days)   AS p50_transit
    FROM delivery_ops_master
    WHERE late_flag = FALSE
),
late_excess AS (
    SELECT
        GREATEST(m.seller_processing_days - b.p50_processing, 0) AS excess_processing,
        GREATEST(m.carrier_transit_days - b.p50_transit, 0)       AS excess_transit
    FROM delivery_ops_master m
    CROSS JOIN benchmarks b
    WHERE m.late_flag = TRUE
)
SELECT
    ROUND(SUM(excess_processing)::NUMERIC, 1) AS total_excess_processing_days,
    ROUND(SUM(excess_transit)::NUMERIC, 1)    AS total_excess_transit_days,
    ROUND((SUM(excess_processing) / NULLIF(SUM(excess_processing) + SUM(excess_transit), 0) * 100)::NUMERIC, 1)
        AS pct_excess_from_processing,
    ROUND((SUM(excess_transit) / NULLIF(SUM(excess_processing) + SUM(excess_transit), 0) * 100)::NUMERIC, 1)
        AS pct_excess_from_transit
FROM late_excess;

-- correlation check: which step actually moves with delay_days among late orders
SELECT
    ROUND(CORR(seller_processing_days, delay_days)::NUMERIC, 3) AS corr_processing_vs_delay,
    ROUND(CORR(carrier_transit_days, delay_days)::NUMERIC, 3)   AS corr_transit_vs_delay
FROM delivery_ops_master
WHERE late_flag = TRUE;


-- Q2: measurement check — late rate vs. actual delivery speed, by state
SELECT
    customer_state AS state,
    COUNT(*) AS total_orders,
    ROUND(AVG(late_flag::INT)::NUMERIC * 100, 2) AS late_rate_pct,
    ROUND(AVG(delivery_days)::NUMERIC, 2)         AS avg_delivery_days,
    ROUND(AVG(estimated_delivery_days)::NUMERIC, 2) AS avg_estimated_days
FROM delivery_ops_master
GROUP BY 1
HAVING COUNT(*) >= 30
ORDER BY avg_delivery_days DESC;
