import streamlit as st

from market_data import get_price_history


st.set_page_config(page_title="StockStage AI")


@st.cache_data(ttl=300, show_spinner=False)
def load_prices(symbol, period):
    return get_price_history(symbol, period=period)


def show_forecast(stock, benchmark):
    st.subheader("Four-week forecast baseline")

    try:
        stock_year = load_prices(stock, "1y")
        index_year = load_prices(benchmark, "1y")
    except Exception:
        st.warning("Could not load the one-year price history.")
        return

    history = stock_year.rename("Reliance").to_frame().join(
        index_year.rename("Nifty 50"), how="inner"
    ).dropna()

    # Starting from the latest date, take one price every 20 trading days.
    endpoints = history.iloc[::-20].sort_index()
    periods = endpoints.pct_change().dropna()

    if len(periods) < 6:
        st.info("Too few complete periods to estimate a forecast.")
        return

    wins = int((periods["Reliance"] > periods["Nifty 50"]).sum())
    total = len(periods)
    rate = wins / total

    st.metric("Estimated chance of beating Nifty 50", f"{rate:.0%}")
    st.write(
        f"Reliance beat Nifty 50 in {wins} of {total} past periods. "
        "Each period covered 20 trading days, or about four weeks."
    )
    st.caption(
        "This baseline uses the past year's win rate as a rough forecast "
        "for the next 20 trading days. The sample is small."
    )


def show_market_analysis(stock, benchmark):
    try:
        stock_prices = load_prices(stock, "1mo")
    except Exception:
        st.error("Could not fetch Reliance prices. Please try again.")
        return

    if stock_prices.empty:
        st.warning("No price data was returned for Reliance.")
        return

    latest_close = stock_prices.iloc[-1]
    trading_date = stock_prices.index[-1].strftime("%d %b %Y")

    st.metric("Latest available daily close", f"₹{latest_close:,.2f}")
    st.caption(f"Trading date — {trading_date}")

    try:
        benchmark_prices = load_prices(benchmark, "1mo")
    except Exception:
        st.warning("Could not load Nifty 50 prices.")
        st.line_chart(stock_prices)
        return

    prices = stock_prices.rename("Reliance").to_frame().join(
        benchmark_prices.rename("Nifty 50"), how="inner"
    ).dropna()

    st.subheader("Reliance vs Nifty 50")

    if len(prices) < 2:
        st.info("At least two shared trading dates are needed for comparison.")
        st.line_chart(stock_prices)
    else:
        returns = (prices / prices.iloc[0] - 1) * 100
        stock_return = returns["Reliance"].iloc[-1]
        index_return = returns["Nifty 50"].iloc[-1]

        left, right = st.columns(2)
        left.metric("Reliance price change", f"{stock_return:+.2f}%")
        right.metric("Nifty 50 price change", f"{index_return:+.2f}%")

        start = prices.index[0].strftime("%d %b")
        end = prices.index[-1].strftime("%d %b %Y")
        difference = stock_return - index_return

        st.caption(
            f"{start} to {end} · Reliance minus Nifty 50: "
            f"{difference:+.2f} percentage points"
        )
        st.line_chart(returns, y_label="Price change (%)")

    show_forecast(stock, benchmark)


st.title("StockStage AI")
st.write("An AI research desk for Indian stocks.")

stock = st.selectbox("Choose a stock", ["RELIANCE.NS"])
benchmark = "^NSEI"

headline = st.text_input("Add a headline to test")
if headline.strip():
    st.warning("Unverified. This headline is excluded from the analysis.")

if st.button("Run Analysis"):
    st.session_state["analysis_started"] = True

if st.session_state.get("analysis_started", False):
    with st.spinner("Fetching market data..."):
        show_market_analysis(stock, benchmark)

    st.markdown(
        "[Reliance price history](https://finance.yahoo.com/quote/RELIANCE.NS/history/)"
        " · "
        "[Nifty 50 price history](https://finance.yahoo.com/quote/%5ENSEI/history/)"
    )

st.subheader("Paper portfolio stress test")

portfolio_value = 100000
st.caption("Simulated portfolio: ₹1,00,000. The remaining money stays in cash.")

weight = st.slider("Portfolio invested in Reliance (%)", 0, 20, 10)
drop = st.slider("Simulated fall in Reliance price (%)", 0, 50, 10)

invested = portfolio_value * weight / 100
loss = invested * drop / 100
loss_percent = loss / portfolio_value * 100

st.metric("Simulated portfolio loss", f"₹{loss:,.2f}")
st.metric("Portfolio value after the fall", f"₹{portfolio_value - loss:,.2f}")

if loss_percent >= 5:
    st.warning(
        f"Risk limit reached. The portfolio would lose {loss_percent:.1f}%."
    )
else:
    st.success(
        f"Within the 5% risk limit. Simulated loss: {loss_percent:.1f}%."
    )

st.caption("For education and paper trading only. No real trades are placed.")