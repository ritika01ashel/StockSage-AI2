import streamlit as st

from market_data import fetch_live_price, fetch_nse_companies, format_inr, get_api_key

st.set_page_config(
    page_title="Price Check | StockStage AI",
    page_icon=":material/currency_rupee:",
    layout="wide",
)


@st.cache_data(ttl="1h", max_entries=4, show_spinner=False)
def load_directory():
    return fetch_nse_companies()


@st.cache_data(ttl="2m", max_entries=50, show_spinner=False)
def load_live_quote(symbol: str):
    return fetch_live_price(symbol, exchange="NSE")


st.title("NSE live price check", icon=":material/currency_rupee:")
st.caption("Instant rupee share quotes via Twelve Data API with Yahoo Finance fallback")

api_ready = bool(get_api_key("TWELVE_DATA_API_KEY"))
if api_ready:
    st.badge("Twelve Data API connected", icon=":material/check_circle:", color="green")
else:
    st.badge("Using Yahoo Finance fallback", icon=":material/info:", color="orange")

# Preserve quick Infosys check required by the original 2_Price_Check.py workflow
with st.container(border=True):
    st.subheader("Infosys price check")
    st.write("Infosys Limited · NSE · Indian rupees")

    if st.button("Check Infosys price", type="primary", icon=":material/bolt:"):
        result = load_live_quote("INFY")
        if result["price"] is not None:
            st.metric("Price per share", format_inr(result["price"]))
            st.caption(
                f"Source: {result['source']}. "
                "The response contains no intraday price timestamp."
            )
        else:
            st.warning(result["error"] or "No price was returned.")

# Dynamic lookup across any NSE company fetched from Twelve Data
with st.container(border=True):
    st.subheader("Check any NSE company")
    companies, source_label = load_directory()
    stocks_only = [c for c in companies if not c.get("is_benchmark")]
    label_to_symbol = {f"{c['name']} ({c['symbol']})": c["symbol"] for c in stocks_only}
    options = list(label_to_symbol.keys())

    col_select, col_btn = st.columns([4, 1], vertical_alignment="bottom")
    with col_select:
        chosen_label = st.selectbox(
            "Choose an NSE company",
            options=options,
            index=0,
            key="price_check_company",
        )
    with col_btn:
        run_lookup = st.button(
            "Check price",
            key="price_check_custom_btn",
            width="stretch",
            icon=":material/search:",
        )

    st.caption(f"Directory source: {source_label}")

    if run_lookup and chosen_label:
        sym = label_to_symbol[chosen_label]
        quote = load_live_quote(sym)
        if quote["price"] is not None:
            st.metric(
                f"{sym} price per share",
                format_inr(quote["price"]),
            )
            st.caption(f"Source: {quote['source']} · Exchange: NSE · Currency: INR")
        else:
            st.error(
                quote["error"]
                or "Could not read the price from Twelve Data. Please try again."
            )
