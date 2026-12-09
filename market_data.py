import yfinance as yf


def get_price_history(symbol, period="1mo"):
    history = yf.Ticker(symbol).history(
        period=period,
        interval="1d",
        auto_adjust=False,
    )
    return history["Close"].dropna().sort_index()