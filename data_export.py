"""
Runs the SQL in sql/02-06 against the project's PostgreSQL database and
writes every CSV the dashboard reads to data/exports/. Run this after
sql/00_load.sql has loaded the raw Olist data and sql/02_delivery_master.sql
has created the delivery_ops_master view.

    python data_export.py

Connection string matches the existing project convention
(test_connection.py / load.sql) — edit if your local setup differs.
"""
from pathlib import Path
from sqlalchemy import create_engine, text
import pandas as pd

ENGINE = create_engine("postgresql://postgres:olist123@localhost:5432/olist")
OUT = Path(__file__).resolve().parent / 'data' / 'exports'
OUT.mkdir(parents=True, exist_ok=True)


def run(sql, **params):
    with ENGINE.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


print("Exporting KPI summary + monthly trend...")
kpi_row = run("""
    SELECT
        COUNT(*) AS total_orders,
        SUM(late_flag::INT) AS late_orders,
        ROUND(AVG(late_flag::INT)::NUMERIC * 100, 2) AS sla_breach_pct,
        ROUND(AVG(delivery_days)::NUMERIC, 2) AS avg_delivery_days,
        ROUND(AVG(delay_days) FILTER (WHERE late_flag)::NUMERIC, 2) AS avg_delay_days_late_only
    FROM delivery_ops_master
""").iloc[0]

review_row = run("""
    SELECT
        ROUND(AVG((r.review_score <= 2)::INT)::NUMERIC * 100, 2) AS bad_review_pct,
        ROUND(AVG((r.review_score <= 2)::INT) FILTER (WHERE m.late_flag)::NUMERIC * 100, 2) AS bad_review_pct_late,
        ROUND(AVG((r.review_score <= 2)::INT) FILTER (WHERE NOT m.late_flag)::NUMERIC * 100, 2) AS bad_review_pct_ontime
    FROM delivery_ops_master m
    JOIN reviews r ON r.order_id = m.order_id
""").iloc[0]

kpi = pd.concat([kpi_row, review_row])
kpi.to_frame('value').to_csv(OUT / 'kpi_summary.csv')

trend = run("""
    SELECT order_month, COUNT(*) AS total_orders, SUM(late_flag::INT) AS late_orders,
           ROUND(AVG(late_flag::INT)::NUMERIC * 100, 2) AS sla_breach_pct
    FROM delivery_ops_master GROUP BY 1 ORDER BY 1
""")
trend.to_csv(OUT / 'monthly_sla_trend.csv', index=False)

print("Exporting delay decomposition...")
decomp = run("""
    WITH benchmarks AS (
        SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY seller_processing_days) AS p50_processing,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY carrier_transit_days) AS p50_transit
        FROM delivery_ops_master WHERE late_flag = FALSE
    ), late_excess AS (
        SELECT GREATEST(m.seller_processing_days - b.p50_processing, 0) AS excess_processing,
               GREATEST(m.carrier_transit_days - b.p50_transit, 0) AS excess_transit
        FROM delivery_ops_master m CROSS JOIN benchmarks b WHERE m.late_flag = TRUE
    )
    SELECT 'Seller processing' AS component,
           ROUND((SUM(excess_processing)/NULLIF(SUM(excess_processing)+SUM(excess_transit),0)*100)::NUMERIC,1) AS pct_of_excess_delay
    FROM late_excess
    UNION ALL
    SELECT 'Carrier transit',
           ROUND((SUM(excess_transit)/NULLIF(SUM(excess_processing)+SUM(excess_transit),0)*100)::NUMERIC,1)
    FROM late_excess
""")
decomp.to_csv(OUT / 'delay_decomposition.csv', index=False)

print("Exporting measurement check by state...")
state_check = run("""
    SELECT customer_state, COUNT(*) AS n,
           ROUND(AVG(late_flag::INT)::NUMERIC*100,2) AS late_rate_pct,
           ROUND(AVG(delivery_days)::NUMERIC,2) AS avg_delivery_days,
           ROUND(AVG(estimated_delivery_days)::NUMERIC,2) AS avg_estimated_days
    FROM delivery_ops_master GROUP BY 1 HAVING COUNT(*) >= 30 ORDER BY avg_delivery_days DESC
""")
state_check.to_csv(OUT / 'measurement_check_by_state.csv', index=False)

print("Exporting seller risk matrix...")
seller_risk = run("""
    WITH seller_stats AS (
        SELECT seller_id, seller_state, COUNT(*) AS total_orders, SUM(late_flag::INT) AS late_orders,
               ROUND(AVG(late_flag::INT)::NUMERIC*100,2) AS late_rate_pct, ROUND(SUM(order_value)::NUMERIC,2) AS total_revenue
        FROM delivery_ops_master GROUP BY 1,2 HAVING COUNT(*) >= 30
    ), medians AS (
        SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY total_orders) AS vol_median,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY late_rate_pct) AS late_median
        FROM seller_stats
    )
    SELECT s.*, CASE
        WHEN s.total_orders >= m.vol_median AND s.late_rate_pct >= m.late_median THEN 'Critical'
        WHEN s.total_orders >= m.vol_median THEN 'Monitor'
        WHEN s.late_rate_pct >= m.late_median THEN 'Fix urgently'
        ELSE 'Low priority' END AS quadrant
    FROM seller_stats s CROSS JOIN medians m
""")
seller_risk.to_csv(OUT / 'seller_risk_matrix.csv', index=False)

print("Exporting segmentation (order size, quarter, season)...")
size_seg = run("""
    SELECT 'order_size' AS segment_type, order_size_bucket AS segment, COUNT(*) AS n,
           ROUND(AVG(late_flag::INT)::NUMERIC*100,2) AS late_rate_pct
    FROM delivery_ops_master GROUP BY 1,2
""")
quarter_seg = run("""
    SELECT 'quarter' AS segment_type, 'Q' || quarter AS segment, COUNT(*) AS n,
           ROUND(AVG(late_flag::INT)::NUMERIC*100,2) AS late_rate_pct
    FROM delivery_ops_master GROUP BY 1,2
""")
season_seg = run("""
    SELECT 'season' AS segment_type,
           CASE WHEN is_black_friday_period THEN 'Black Friday window' ELSE 'Rest of year' END AS segment,
           COUNT(*) AS n, ROUND(AVG(late_flag::INT)::NUMERIC*100,2) AS late_rate_pct
    FROM delivery_ops_master GROUP BY 1,2
""")
pd.concat([size_seg, quarter_seg, season_seg]).to_csv(OUT / 'segmentation.csv', index=False)

print("Exporting intervention grids (seller reassignment + regional)...")
seller_rows = []
for pct_worst in [5, 10, 15, 20, 25]:
    for bench in [10, 25, 50]:
        row = run("""
            WITH seller_stats AS (
                SELECT seller_id, COUNT(*) AS total_orders, SUM(late_flag::INT) AS late_orders,
                       ROUND(AVG(late_flag::INT)::NUMERIC*100,2) AS late_rate_pct
                FROM delivery_ops_master GROUP BY 1 HAVING COUNT(*) >= 30
            ), params AS (
                SELECT PERCENTILE_CONT(:worst_p) WITHIN GROUP (ORDER BY late_rate_pct) AS worst_cutoff,
                       PERCENTILE_CONT(:bench_p) WITHIN GROUP (ORDER BY late_rate_pct) AS benchmark_rate
                FROM seller_stats
            ), worst AS (
                SELECT s.* FROM seller_stats s CROSS JOIN params p WHERE s.late_rate_pct >= p.worst_cutoff
            ), platform AS (
                SELECT COUNT(*) AS total_orders, SUM(late_flag::INT) AS total_late FROM delivery_ops_master
            )
            SELECT :pct_worst AS pct_worst_sellers, :bench AS benchmark_pctile,
                   (SELECT COUNT(*) FROM worst) AS sellers_flagged,
                   (SELECT SUM(total_orders) FROM worst) AS orders_affected,
                   (SELECT SUM(late_orders) FROM worst) AS current_late_orders,
                   ROUND((SELECT SUM(total_orders) FROM worst) * (SELECT benchmark_rate FROM params) / 100.0, 0) AS simulated_late_orders,
                   (SELECT SUM(late_orders) FROM worst) - ROUND((SELECT SUM(total_orders) FROM worst) * (SELECT benchmark_rate FROM params) / 100.0, 0) AS orders_avoided,
                   ROUND((p.total_late::NUMERIC/p.total_orders*100),2) AS current_overall_late_pct,
                   ROUND(((p.total_late - ((SELECT SUM(late_orders) FROM worst) - ROUND((SELECT SUM(total_orders) FROM worst) * (SELECT benchmark_rate FROM params) / 100.0, 0)))
                          / p.total_orders::NUMERIC * 100), 2) AS simulated_overall_late_pct,
                   ROUND((((SELECT SUM(late_orders) FROM worst) - ROUND((SELECT SUM(total_orders) FROM worst) * (SELECT benchmark_rate FROM params) / 100.0, 0))
                          / p.total_late::NUMERIC * 100), 1) AS relative_reduction_pct
            FROM platform p
        """, worst_p=1 - pct_worst/100, bench_p=bench/100, pct_worst=pct_worst, bench=bench)
        seller_rows.append(row.iloc[0])
pd.DataFrame(seller_rows).to_csv(OUT / 'intervention_seller_grid.csv', index=False)

region_rows = []
for target_pctile in [25, 50, 75]:
    row = run("""
        WITH state_stats AS (
            SELECT customer_state, COUNT(*) AS total_orders, SUM(late_flag::INT) AS late_orders,
                   AVG(late_flag::INT) AS late_rate
            FROM delivery_ops_master GROUP BY 1
        ), params AS (
            SELECT PERCENTILE_CONT(:target_p) WITHIN GROUP (ORDER BY late_rate) AS target_rate FROM state_stats
        ), worse AS (
            SELECT s.* FROM state_stats s CROSS JOIN params p WHERE s.late_rate > p.target_rate
        ), platform AS (
            SELECT COUNT(*) AS total_orders, SUM(late_flag::INT) AS total_late FROM delivery_ops_master
        )
        SELECT :target_pctile AS target_pctile,
               (SELECT COUNT(*) FROM worse) AS states_affected,
               (SELECT SUM(total_orders) FROM worse) AS orders_affected,
               (SELECT SUM(late_orders) FROM worse) - ROUND((SELECT SUM(total_orders) FROM worse) * (SELECT target_rate FROM params), 0) AS orders_avoided,
               ROUND(((p.total_late - ((SELECT SUM(late_orders) FROM worse) - ROUND((SELECT SUM(total_orders) FROM worse) * (SELECT target_rate FROM params), 0)))
                      / p.total_orders::NUMERIC * 100), 2) AS simulated_overall_late_pct,
               ROUND((((SELECT SUM(late_orders) FROM worse) - ROUND((SELECT SUM(total_orders) FROM worse) * (SELECT target_rate FROM params), 0))
                      / p.total_late::NUMERIC * 100), 1) AS relative_reduction_pct
        FROM platform p
    """, target_p=target_pctile/100, target_pctile=target_pctile)
    region_rows.append(row.iloc[0])
pd.DataFrame(region_rows).to_csv(OUT / 'intervention_region_grid.csv', index=False)

print(f"All exports written to {OUT}")
