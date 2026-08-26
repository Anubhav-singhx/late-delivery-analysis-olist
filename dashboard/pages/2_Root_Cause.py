import streamlit as st
import pandas as pd
import plotly.express as px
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

st.set_page_config(page_title="Root-Cause Diagnosis", layout="wide")
st.title("Root-Cause Diagnosis")
st.caption("Seller processing vs. carrier transit, measurement bias, seller risk, and segmentation")

decomp = pd.read_csv(DATA_DIR / 'delay_decomposition.csv')
state_check = pd.read_csv(DATA_DIR / 'measurement_check_by_state.csv')
seller_risk = pd.read_csv(DATA_DIR / 'seller_risk_matrix.csv')
seg = pd.read_csv(DATA_DIR / 'segmentation.csv')

# ---------- 1. Delay decomposition ----------
st.subheader("1. Delay Decomposition — Is it the Seller or the Carrier?")
fig = px.bar(decomp, x='pct_of_excess_delay', y='component', orientation='h',
             text='pct_of_excess_delay', color='component',
             color_discrete_map={'Seller processing': '#3498db', 'Carrier transit': '#e74c3c'},
             labels={'pct_of_excess_delay': '% of excess delay time (late orders)', 'component': ''})
fig.update_traces(texttemplate='%{text}%', textposition='outside')
fig.update_layout(height=280, showlegend=False)
st.plotly_chart(fig, width='stretch')
transit_pct = decomp.loc[decomp['component'] == 'Carrier transit', 'pct_of_excess_delay'].values[0]
st.error(
    f"**Carrier transit drives {transit_pct:.0f}% of excess delay time among late orders** "
    f"(seller processing accounts for the rest). This is not primarily a seller-dispatch "
    f"problem — interventions aimed only at sellers will miss most of the delay."
)

st.divider()

# ---------- 2. Measurement check ----------
st.subheader("2. Measurement Check — Late Rate Can Hide Real Slowness")
fig2 = px.scatter(state_check, x='late_rate_pct', y='avg_delivery_days', text='customer_state',
                   size='n', color='avg_estimated_days',
                   color_continuous_scale='Reds',
                   labels={'late_rate_pct': 'Late Rate (%)', 'avg_delivery_days': 'Avg Actual Delivery Days',
                           'avg_estimated_days': 'Avg Estimated Window (days)'})
fig2.update_traces(textposition='top center')
fig2.update_layout(height=500)
st.plotly_chart(fig2, width='stretch')
st.warning(
    "States in the **top-left** (low late rate, slow actual delivery — e.g. AP, AM) look healthy "
    "on the SLA-breach metric alone but are among the slowest in absolute terms: their estimated "
    "delivery windows are wide enough that slow deliveries still count as \"on time.\" "
    "Late rate alone is not a reliable ops health metric in these states."
)

st.divider()

# ---------- 3. Seller risk matrix ----------
st.subheader("3. Seller Risk Matrix")
fig3 = px.scatter(seller_risk, x='total_orders', y='late_rate_pct', size='total_revenue',
                   color='quadrant', hover_data=['seller_id', 'seller_state'],
                   color_discrete_map={'Critical': '#dc2626', 'Monitor': '#f59e0b',
                                        'Fix urgently': '#f97316', 'Low priority': '#94a3b8'},
                   labels={'total_orders': 'Order Volume', 'late_rate_pct': 'Late Rate (%)'})
fig3.update_layout(height=500)
st.plotly_chart(fig3, width='stretch')

critical = seller_risk[seller_risk['quadrant'] == 'Critical']
st.error(
    f"**{len(critical)} sellers fall in the Critical quadrant** (above-median volume AND "
    f"above-median late rate) — {int(critical['total_orders'].sum()):,} orders, "
    f"{int(critical['late_orders'].sum()):,} of them late. This is the priority list for the "
    f"seller-reassignment intervention (see Intervention Simulator)."
)

st.divider()

# ---------- 4. Segmentation ----------
st.subheader("4. Segmentation — Order Size & Seasonality")
col1, col2 = st.columns(2)
with col1:
    size_seg = seg[seg['segment_type'] == 'order_size']
    fig4 = px.bar(size_seg, x='segment', y='late_rate_pct', text='late_rate_pct',
                   labels={'late_rate_pct': 'Late Rate (%)', 'segment': ''}, title='By Order Size')
    fig4.update_traces(texttemplate='%{text}%', textposition='outside', marker_color='#3498db')
    fig4.update_layout(height=350)
    st.plotly_chart(fig4, width='stretch')
with col2:
    season_seg = seg[seg['segment_type'].isin(['quarter', 'season'])]
    fig5 = px.bar(season_seg, x='segment', y='late_rate_pct', text='late_rate_pct',
                   color='segment_type',
                   labels={'late_rate_pct': 'Late Rate (%)', 'segment': ''}, title='By Quarter / Season')
    fig5.update_traces(texttemplate='%{text}%', textposition='outside')
    fig5.update_layout(height=350, showlegend=False)
    st.plotly_chart(fig5, width='stretch')

bf_rate = seg.loc[seg['segment'] == 'Black Friday window', 'late_rate_pct'].values[0]
rest_rate = seg.loc[seg['segment'] == 'Rest of year', 'late_rate_pct'].values[0]
st.info(
    f"Order size has **little effect** on late rate (single-item orders are, if anything, "
    f"slightly more likely to be late than bulkier orders — not the driver many would guess). "
    f"Seasonality is real: the **Black Friday / Cyber Monday window runs a {bf_rate:.1f}% late "
    f"rate vs. {rest_rate:.1f}% the rest of the year** ({bf_rate/rest_rate:.1f}x), and Q1 runs "
    f"hotter than Q2/Q3 platform-wide."
)
