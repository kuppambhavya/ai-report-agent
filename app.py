"""Web interface. Run locally with:  streamlit run app.py"""

from pathlib import Path

import pandas as pd
import streamlit as st

from report_agent import analyse
from report_agent.cleaning import clean_dataframe

SAMPLE = Path(__file__).parent / "data" / "messy_sales.csv"

st.set_page_config(page_title="AI Report Agent", page_icon="📊", layout="wide")
st.title("📊 AI Report Agent")
st.caption(
    "Upload a messy CSV. The agent cleans it, flags suspicious values, and writes "
    "a summary where every number is checked against the data."
)

# Streamlit Cloud stores secrets separately; copy the key into the environment
try:
    import os

    if "ANTHROPIC_API_KEY" in st.secrets and not os.environ.get("ANTHROPIC_API_KEY"):
        os.environ["ANTHROPIC_API_KEY"] = st.secrets["ANTHROPIC_API_KEY"]
except Exception:  # no secrets file: run with the template summary
    pass

uploaded = st.file_uploader("CSV file", type="csv")
use_sample = st.button("…or try the messy sample sales data")
if use_sample:
    st.session_state["use_sample"] = True
if uploaded is not None:
    st.session_state["use_sample"] = False

if uploaded is not None:
    raw = pd.read_csv(uploaded)
elif st.session_state.get("use_sample"):
    raw = pd.read_csv(SAMPLE)
else:
    st.stop()

with st.expander("Raw data (before cleaning)"):
    st.dataframe(raw, use_container_width=True)

numeric_options = clean_dataframe(raw).numeric_columns
if not numeric_options:
    st.error("This file has no numeric columns to report on.")
    st.stop()


@st.cache_data(show_spinner=False)
def run(raw: pd.DataFrame, metric: str | None):
    return analyse(raw, metric=metric)


metric = st.selectbox("Report on", ["(choose automatically)"] + numeric_options)
with st.spinner("Cleaning, checking and writing the summary…"):
    report = run(raw, None if metric.startswith("(") else metric)

left, right = st.columns([3, 2])
with left:
    st.subheader("Summary")
    st.markdown(report.summary.text)
    s = report.summary
    if s.source == "ai":
        st.success(f"✅ Every number verified against the data (attempt {s.attempts}).")
        if s.rejected:
            st.caption(f"Earlier drafts were rejected for these numbers: {s.rejected}")
    elif s.attempts:
        st.warning("The AI summary failed the number check, so a template summary is shown.")
    else:
        st.info("No API key set, so this is the template summary.")

with right:
    st.subheader("What was cleaned")
    for line in report.cleaning.log:
        st.markdown(f"- {line}")

st.subheader(f"Anomalies ({len(report.anomalies)})")
if report.anomalies:
    st.dataframe(pd.DataFrame(report.anomalies), use_container_width=True, hide_index=True)
else:
    st.write("None found.")

facts = report.facts
if "monthly" in facts:
    st.subheader(f"{facts['metric']} by month")
    st.bar_chart(pd.Series(facts["monthly"]["totals"], name=facts["metric"]))
for col, groups in facts.get("breakdowns", {}).items():
    st.subheader(f"{facts['metric']} by {col}")
    st.bar_chart(pd.DataFrame(groups).set_index("name")["total"])

st.subheader("Download")
c1, c2 = st.columns(2)
c1.download_button(
    "Cleaned data (CSV)",
    report.cleaning.data.to_csv(index=False),
    file_name="cleaned.csv",
)
c2.download_button("Report (Markdown)", report.to_markdown(), file_name="report.md")
