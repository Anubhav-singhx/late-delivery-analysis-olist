/*
    02 - delivery_ops_master

    Single order-level source of truth for all downstream SLA analysis.
    Everything else in this project (delay decomposition, measurement check,
    seller risk matrix, segmentation, intervention simulation) reads from
    this view instead of re-joining raw tables.

    Scope decisions (documented, not hidden):
      - order_status = 'delivered' only — can't compute a delay for an order
        that hasn't arrived.
      - December 2016 excluded — known 1-order data-collection gap, not a
        business signal (see analysis_a1_revenue_trends.sql).
      - Orders missing delivered_customer_date, estimated_delivery_date,
        delivered_carrier_date, or approved_at are dropped — can't decompose
        a timeline with missing timestamps (a few hundred rows platform-wide).
      - Rows where carrier_date < approved_at or delivered_date < carrier_date
        are dropped as data-entry errors (~1.4% of delivered orders) — a
        negative processing or transit time is not a real operational value.
      - Multi-seller orders keep one row per order, attributed to the first
        seller_id on that order (flagged via multi_seller) — order_items is
        line-item grain; the SLA clock runs at the order level.
*/

DROP VIEW IF EXISTS delivery_ops_master;

CREATE VIEW delivery_ops_master AS
WITH order_agg AS (
    SELECT
        oi.order_id,
        COUNT(*)                                   AS item_count,
        SUM(oi.price)                               AS order_value,
        SUM(oi.freight_value)                        AS freight_value,
        (ARRAY_AGG(oi.seller_id ORDER BY oi.order_item_id))[1] AS seller_id,
        COUNT(DISTINCT oi.seller_id) > 1            AS multi_seller
    FROM order_items oi
    GROUP BY oi.order_id
),
dominant_category AS (
    SELECT DISTINCT ON (oi.order_id)
        oi.order_id,
        COALESCE(t.product_category_name_english, p.product_category_name, 'uncategorized') AS category
    FROM order_items oi
    JOIN products p ON p.product_id = oi.product_id
    LEFT JOIN product_category_name_translation t ON t.product_category_name = p.product_category_name
    ORDER BY oi.order_id, oi.order_item_id
    -- DISTINCT ON picks one category per order (first item); good enough for
    -- segmentation, not meant to be a precise "majority category" (see
    -- scripts/build_master.py for the item-count-weighted version used to
    -- cross-check this).
)
SELECT
    o.order_id,
    o.customer_id,
    c.customer_state,
    c.customer_zip_code_prefix,
    oa.seller_id,
    s.seller_state,
    s.seller_zip_code_prefix,
    oa.multi_seller,
    dc.category,
    o.order_purchase_timestamp,
    o.order_approved_at,
    o.order_delivered_carrier_date,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    oa.item_count,
    oa.order_value,
    oa.freight_value,

    ROUND((EXTRACT(EPOCH FROM (o.order_delivered_carrier_date - o.order_approved_at)) / 86400)::NUMERIC, 2)
        AS seller_processing_days,
    ROUND((EXTRACT(EPOCH FROM (o.order_delivered_customer_date - o.order_delivered_carrier_date)) / 86400)::NUMERIC, 2)
        AS carrier_transit_days,
    ROUND((EXTRACT(EPOCH FROM (o.order_delivered_customer_date - o.order_purchase_timestamp)) / 86400)::NUMERIC, 2)
        AS delivery_days,
    ROUND((EXTRACT(EPOCH FROM (o.order_estimated_delivery_date - o.order_purchase_timestamp)) / 86400)::NUMERIC, 2)
        AS estimated_delivery_days,
    ROUND((EXTRACT(EPOCH FROM (o.order_delivered_customer_date - o.order_estimated_delivery_date)) / 86400)::NUMERIC, 2)
        AS delay_days,
    (o.order_delivered_customer_date > o.order_estimated_delivery_date)  AS late_flag,

    CASE
        WHEN o.order_delivered_customer_date <= o.order_estimated_delivery_date THEN 'on_time'
        WHEN EXTRACT(EPOCH FROM (o.order_delivered_customer_date - o.order_estimated_delivery_date))/86400 <= 3  THEN '1-3 days late'
        WHEN EXTRACT(EPOCH FROM (o.order_delivered_customer_date - o.order_estimated_delivery_date))/86400 <= 7  THEN '4-7 days late'
        WHEN EXTRACT(EPOCH FROM (o.order_delivered_customer_date - o.order_estimated_delivery_date))/86400 <= 14 THEN '8-14 days late'
        ELSE '15+ days late'
    END AS delay_bucket,

    CASE
        WHEN oa.item_count = 1 THEN '1 item'
        WHEN oa.item_count = 2 THEN '2 items'
        WHEN oa.item_count = 3 THEN '3 items'
        ELSE '4+ items'
    END AS order_size_bucket,

    DATE_TRUNC('month', o.order_purchase_timestamp)  AS order_month,
    EXTRACT(QUARTER FROM o.order_purchase_timestamp) AS quarter,
    (o.order_purchase_timestamp BETWEEN '2017-11-20' AND '2017-11-30') AS is_black_friday_period

FROM orders o
JOIN customers c        ON c.customer_id = o.customer_id
JOIN order_agg oa        ON oa.order_id = o.order_id
JOIN sellers s           ON s.seller_id = oa.seller_id
LEFT JOIN dominant_category dc ON dc.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND DATE_TRUNC('month', o.order_purchase_timestamp) != '2016-12-01'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_estimated_delivery_date IS NOT NULL
  AND o.order_delivered_carrier_date IS NOT NULL
  AND o.order_approved_at IS NOT NULL
  AND o.order_delivered_carrier_date >= o.order_approved_at
  AND o.order_delivered_customer_date >= o.order_delivered_carrier_date;

-- sanity check: row count and overall SLA breach rate should be close to
-- 95,081 orders / 8.20% late (verified against the Python build in this repo)
SELECT COUNT(*) AS total_orders,
       ROUND(AVG(late_flag::INT)::NUMERIC * 100, 2) AS sla_breach_pct
FROM delivery_ops_master;
