import streamlit as st
from pathlib import Path

st.set_page_config(page_title="Olist Delivery SLA Root-Cause Analysis", layout="wide")


def find_project_root(start: Path, markers=('sql', 'data', 'requirements.txt')) -> Path:
    """Walk upward from this file's own location (not cwd) until a folder
    containing all marker paths is found. Works no matter where `streamlit
    run` is invoked from."""
    cur = start.resolve()
    for _ in range(6):
        if all((cur / m).exists() for m in markers):
            return cur
        if cur.parent == cur:
            break
        cur = cur.parent
    raise RuntimeError(f"Could not locate project root above {start}. "
                        f"Run streamlit from inside olist-sla-project/.")


PROJECT_ROOT = find_project_root(Path(__file__))

st.title("Olist Delivery SLA — Root-Cause Analysis")

st.markdown(
    """
    A structured diagnosis of why deliveries breach SLA on Olist's Brazilian
    marketplace — not another surface-level EDA pass on this dataset.

    **Business question:** Why are deliveries breaching SLA, which operational
    segments are driving it, and which intervention reduces late deliveries
    most efficiently?

    **Framework:** Clarify → Hypothesize → Segment → Diagnose (rule out
    measurement issues) → Prioritize → Simulate → Recommend.

    ---
    """
)

col1, col2, col3 = st.columns(3)
col1.page_link("pages/1_SLA_Overview.py", label="1. SLA Executive Overview", icon="📊")
col2.page_link("pages/2_Root_Cause.py", label="2. Root-Cause Diagnosis", icon="🔍")
col3.page_link("pages/3_Intervention_Simulator.py", label="3. Intervention Simulator", icon="🎛️")

st.markdown("---")
st.caption(
    "Data: Olist Brazilian E-Commerce Dataset (Kaggle). "
    "Built with PostgreSQL + Python + Streamlit. "
    "See memo/delivery_sla_root_cause_memo.md for the 1-page executive summary."
)
