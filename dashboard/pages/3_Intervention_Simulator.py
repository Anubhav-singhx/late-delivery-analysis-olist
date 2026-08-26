import streamlit as st
import pandas as pd
from pathlib import Path


def find_project_root(start: Path, markers=('sql', 'data', 'requirements.txt')) -> Path:
    cur = start.resolve()
    for _ in range(6):
        if all((cur / m).exists() for m in markers):
            return cur
        if cur.parent == cur:
            break
        cur = cur.parent
    raise RuntimeError(f"Could not locate project root above {start}.")


PROJECT_ROOT = find_project_root(Path(__file__))
DATA_DIR = PROJECT_ROOT / 'data' / 'exports'

st.set_page_config(page_title="Intervention Simulator", layout="wide")
st.title("Intervention Simulator")
st.caption(
    "What would fixing the problem actually be worth? Two scenarios, both driven by this "
    "platform's own performance distribution — not arbitrary targets."
)

kpi = pd.read_csv(DATA_DIR / 'kpi_summary.csv', index_col=0)['value']
seller_grid = pd.read_csv(DATA_DIR / 'intervention_seller_grid.csv')
region_grid = pd.read_csv(DATA_DIR / 'intervention_region_grid.csv')

st.metric("Current Platform SLA Breach Rate", f"{kpi['sla_breach_pct']:.2f}%")
st.divider()

# ---------- Scenario A: seller reassignment ----------
st.subheader("Scenario A — Reassign Worst-Performing Sellers' Volume")
st.markdown(
    "Assume the worst-performing X% of sellers (by late rate, min. 30 orders) had their volume "
    "brought down to a benchmark late rate — a real percentile of this platform's own sellers, "
    "not an arbitrary number."
)

col1, col2 = st.columns(2)
with col1:
    pct_worst = st.select_slider("Worst % of sellers targeted", options=sorted(seller_grid['pct_worst_sellers'].unique()), value=10)
with col2:
    benchmark = st.select_slider("Benchmark late rate (percentile of sellers)", options=sorted(seller_grid['benchmark_pctile'].unique()), value=25,
                                  format_func=lambda x: f"{x}th percentile")

row = seller_grid[(seller_grid['pct_worst_sellers'] == pct_worst) & (seller_grid['benchmark_pctile'] == benchmark)].iloc[0]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Sellers Flagged", f"{int(row['sellers_flagged'])}")
c2.metric("Orders Affected", f"{int(row['orders_affected']):,}")
c3.metric("Late Orders Avoided", f"{int(row['orders_avoided']):,}")
c4.metric("New SLA Breach Rate", f"{row['simulated_overall_late_pct']:.2f}%",
          delta=f"{row['simulated_overall_late_pct'] - row['current_overall_late_pct']:.2f} pp",
          delta_color="inverse")

st.success(
    f"Reassigning the worst **{pct_worst}%** of sellers' volume to a **{benchmark}th-percentile** "
    f"benchmark late rate would avoid an estimated **{int(row['orders_avoided']):,} late deliveries** "
    f"— a **{row['relative_reduction_pct']:.1f}%** relative reduction in total late orders, taking "
    f"the platform from {row['current_overall_late_pct']:.2f}% to {row['simulated_overall_late_pct']:.2f}% "
    f"SLA breach."
)

st.divider()

# ---------- Scenario B: regional improvement ----------
st.subheader("Scenario B — Bring Underperforming States to the Platform Median")
st.markdown(
    "Assume every state with an above-median late rate improved to the platform median "
    "(e.g. via a carrier/route intervention, not a seller-level fix)."
)

target_pctile = st.select_slider("Target percentile (states above this are 'fixed')",
                                  options=sorted(region_grid['target_pctile'].unique()), value=50,
                                  format_func=lambda x: f"{x}th percentile")
rrow = region_grid[region_grid['target_pctile'] == target_pctile].iloc[0]

c1, c2, c3, c4 = st.columns(4)
c1.metric("States Flagged", f"{int(rrow['states_affected'])}")
c2.metric("Orders Affected", f"{int(rrow['orders_affected']):,}")
c3.metric("Late Orders Avoided", f"{int(rrow['orders_avoided']):,}")
c4.metric("New SLA Breach Rate", f"{rrow['simulated_overall_late_pct']:.2f}%",
          delta=f"{rrow['simulated_overall_late_pct'] - kpi['sla_breach_pct']:.2f} pp",
          delta_color="inverse")

st.success(
    f"Bringing states above the **{target_pctile}th percentile** late rate down to that target "
    f"would avoid an estimated **{int(rrow['orders_avoided']):,} late deliveries** — a "
    f"**{rrow['relative_reduction_pct']:.1f}%** relative reduction."
)

st.divider()
st.subheader("Which Intervention First?")
default_a = seller_grid[(seller_grid['pct_worst_sellers'] == 10) & (seller_grid['benchmark_pctile'] == 25)].iloc[0]
default_b = region_grid[region_grid['target_pctile'] == 50].iloc[0]

# Rendered as a plain Markdown table rather than st.table()/st.dataframe():
# both of those call into streamlit's dataframe_util, which imports pyarrow
# just to detect the data type — even for a 2-row table. Markdown avoids
# that code path entirely, so this renders even where pyarrow's DLL is
# blocked by a local Application Control / Smart App Control policy.
compare_md = (
    "| Intervention | Late Orders Avoided | Relative Reduction | Operational Difficulty |\n"
    "|---|---|---|---|\n"
    f"| A. Seller reassignment (worst 10% → 25th pctile) | {int(default_a['orders_avoided']):,} "
    f"| {default_a['relative_reduction_pct']:.1f}% | Medium — reroute volume between existing sellers |\n"
    f"| B. Regional/carrier fix (above-median states → median) | {int(default_b['orders_avoided']):,} "
    f"| {default_b['relative_reduction_pct']:.1f}% | High — requires carrier/logistics-route changes |\n"
)
st.markdown(compare_md)
st.info(
    "Both interventions are worth roughly the same order-of-magnitude improvement, but Scenario A "
    "is operationally cheaper to execute (reassign volume within the existing seller network) than "
    "Scenario B (renegotiating carrier routes/regional logistics) — start there, and treat regional "
    "carrier improvement as the harder follow-on."
)
