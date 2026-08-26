import streamlit as st
import pandas as pd
import plotly.graph_objects as go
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

st.set_page_config(page_title="SLA Overview", layout="wide")
st.title("SLA Executive Overview")
st.caption("Platform-wide delivery SLA performance and trend")

kpi = pd.read_csv(DATA_DIR / 'kpi_summary.csv', index_col=0)['value']
trend = pd.read_csv(DATA_DIR / 'monthly_sla_trend.csv', parse_dates=['order_month'])

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Orders", f"{int(kpi['total_orders']):,}")
col2.metric("SLA Breach Rate", f"{kpi['sla_breach_pct']:.2f}%")
col3.metric("Avg Delivery Days", f"{kpi['avg_delivery_days']:.1f}")
col4.metric("Avg Delay (late orders)", f"{kpi['avg_delay_days_late_only']:.1f} days")

col1, col2 = st.columns(2)
col1.metric("Bad Review Rate — Late Orders", f"{kpi['bad_review_pct_late']:.1f}%")
col2.metric("Bad Review Rate — On-Time Orders", f"{kpi['bad_review_pct_ontime']:.1f}%",
            delta=f"{kpi['bad_review_pct_late'] - kpi['bad_review_pct_ontime']:.1f} pp gap",
            delta_color="inverse")

st.divider()
st.subheader("Monthly SLA Breach Trend")

fig = go.Figure()
fig.add_trace(go.Bar(x=trend['order_month'], y=trend['total_orders'], name='Total Orders',
                      marker_color='#cbd5e1', yaxis='y'))
fig.add_trace(go.Scatter(x=trend['order_month'], y=trend['sla_breach_pct'], name='SLA Breach %',
                          mode='lines+markers', line=dict(color='#dc2626', width=3), yaxis='y2'))
fig.update_layout(
    yaxis=dict(title='Total Orders'),
    yaxis2=dict(title='SLA Breach %', overlaying='y', side='right'),
    height=450, legend=dict(x=0.01, y=0.99),
)
st.plotly_chart(fig, width='stretch')

st.info(
    f"Platform-wide SLA breach rate is **{kpi['sla_breach_pct']:.2f}%** "
    f"({int(kpi['late_orders']):,} of {int(kpi['total_orders']):,} delivered orders). "
    f"A late delivery is associated with a **{kpi['bad_review_pct_late']/kpi['bad_review_pct_ontime']:.1f}x** "
    f"higher rate of a bad review (score ≤ 2) — this is the business cost of the SLA breach, "
    f"not just an operational vanity metric. See **Root-Cause Diagnosis** for why deliveries "
    f"are late and **Intervention Simulator** for what fixing it is worth."
)
