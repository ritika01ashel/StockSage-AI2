import streamlit as st

st.set_page_config(page_title="Evidence | StockStage AI")
st.title("Research evidence")
st.caption("Reliance Industries · Historical results for the quarter ended June 2025")

with st.expander("E1 — Reliance company filing", expanded=True):
    st.write("Published by Reliance Industries on 18 July 2025")
    st.markdown("> Highest-Ever Consolidated Quarterly EBITDA And Net Profit")
    st.markdown(
        "[Open the original filing · page 2]"
        "(https://www.ril.com/sites/default/files/2025-07/SE_MR.pdf#page=2)"
    )

with st.expander("E2 — Reuters news report", expanded=True):
    st.write("Published by Reuters on 18 July 2025")
    st.markdown("> Consolidated profit soared 78.3% to 269.94 billion rupees")
    st.markdown(
        "[Read the original Reuters report]"
        "(https://www.reuters.com/world/india/"
        "indias-reliance-quarterly-profit-surges-78-tops-view-2025-07-18/)"
    )