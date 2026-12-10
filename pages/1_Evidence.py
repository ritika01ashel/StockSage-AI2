import streamlit as st

st.set_page_config(
    page_title="Evidence | StockStage AI",
    page_icon=":material/fact_check:",
    layout="wide",
)

st.title("Research evidence", icon=":material/fact_check:")
st.caption("Reliance Industries · Historical results for the quarter ended June 2025")

with st.container(border=True):
    st.markdown(
        "Every claim made by the AI Analyst Debate on StockStage AI is strictly "
        "grounded in the verified primary sources below and live exchange closing "
        "prices. Unverified headlines submitted in the research guardrail are "
        "always excluded."
    )

with st.expander("E1 — Reliance company filing", expanded=True, icon=":material/description:"):
    st.write("Published by Reliance Industries on 18 July 2025")
    st.markdown("> Highest-Ever Consolidated Quarterly EBITDA And Net Profit")
    st.markdown(
        "[Open the original filing · page 2]"
        "(https://www.ril.com/sites/default/files/2025-07/SE_MR.pdf#page=2)"
    )

with st.expander("E2 — Reuters news report", expanded=True, icon=":material/newspaper:"):
    st.write("Published by Reuters on 18 July 2025")
    st.markdown("> Consolidated profit soared 78.3% to 269.94 billion rupees")
    st.markdown(
        "[Read the original Reuters report]"
        "(https://www.reuters.com/world/india/"
        "indias-reliance-quarterly-profit-surges-78-tops-view-2025-07-18/)"
    )

st.caption("For education and paper trading only. No real trades are placed.")
