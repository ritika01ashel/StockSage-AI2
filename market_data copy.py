from __future__ import annotations

import hashlib
import html
import math
import os
from pathlib import Path
from typing import Any

import pandas as pd
import requests
import yfinance as yf
from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent
load_dotenv(APP_DIR / ".env")

TWELVE_DATA_BASE_URL = "https://api.twelvedata.com"

PERIOD_TO_OUTPUTSIZE = {
    "1mo": 25,
    "3mo": 68,
    "6mo": 132,
    "1y": 260,
}

BENCHMARK_ENTRY: dict[str, Any] = {
    "symbol": "^NSEI",
    "yf_symbol": "^NSEI",
    "name": "Nifty 50 Index (Benchmark)",
    "exchange": "NSE",
    "currency": "INR",
    "is_benchmark": True,
}

# Featured Indian NSE large-caps surfaced first for fast selection,
# followed by all live NSE tickers fetched from the Twelve Data API.
POPULAR_NSE_STOCKS: list[dict[str, Any]] = [
    {"symbol": "RELIANCE", "name": "Reliance Industries Limited"},
    {"symbol": "INFY", "name": "Infosys Limited"},
    {"symbol": "TCS", "name": "Tata Consultancy Services Limited"},
    {"symbol": "HDFCBANK", "name": "HDFC Bank Limited"},
    {"symbol": "ICICIBANK", "name": "ICICI Bank Limited"},
    {"symbol": "SBIN", "name": "State Bank of India"},
    {"symbol": "BHARTIARTL", "name": "Bharti Airtel Limited"},
    {"symbol": "ITC", "name": "ITC Limited"},
    {"symbol": "LT", "name": "Larsen & Toubro Limited"},
    {"symbol": "HINDUNILVR", "name": "Hindustan Unilever Limited"},
    {"symbol": "BAJFINANCE", "name": "Bajaj Finance Limited"},
    {"symbol": "WIPRO", "name": "Wipro Limited"},
    {"symbol": "MARUTI", "name": "Maruti Suzuki India Limited"},
    {"symbol": "SUNPHARMA", "name": "Sun Pharmaceutical Industries Limited"},
    {"symbol": "KOTAKBANK", "name": "Kotak Mahindra Bank Limited"},
    {"symbol": "AXISBANK", "name": "Axis Bank Limited"},
    {"symbol": "HCLTECH", "name": "HCL Technologies Limited"},
    {"symbol": "TITAN", "name": "Titan Company Limited"},
    {"symbol": "ASIANPAINT", "name": "Asian Paints Limited"},
    {"symbol": "NTPC", "name": "NTPC Limited"},
    {"symbol": "ULTRACEMCO", "name": "UltraTech Cement Limited"},
    {"symbol": "M&M", "name": "Mahindra & Mahindra Limited"},
    {"symbol": "ADANIENT", "name": "Adani Enterprises Limited"},
    {"symbol": "POWERGRID", "name": "Power Grid Corporation of India Limited"},
    {"symbol": "ONGC", "name": "Oil & Natural Gas Corporation Limited"},
]

POPULAR_ORDER = {item["symbol"]: idx for idx, item in enumerate(POPULAR_NSE_STOCKS)}

# Warm, editorial-compatible badge colors with white text contrast >= 4.5:1
MONOGRAM_PALETTE = [
    "#B83B12",
    "#0F766E",
    "#334EAC",
    "#8E5B10",
    "#9D174D",
    "#0369A1",
    "#3F6212",
    "#5B21B6",
]


def get_api_key(env_name: str) -> str | None:
    """Load an API key from .env / environment variables, with st.secrets fallback."""
    load_dotenv(APP_DIR / ".env")
    env_val = os.getenv(env_name, "").strip()
    if env_val:
        return env_val

    try:
        import streamlit as st

        secret_val = st.secrets.get(env_name, "")
        if isinstance(secret_val, str) and secret_val.strip():
            return secret_val.strip()
    except Exception:
        pass

    return None


def _normalize_yf_symbol(symbol: str) -> str:
    clean = symbol.strip()
    if not clean:
        return clean
    if clean.startswith("^") or "." in clean:
        return clean
    return f"{clean}.NS"


def _clean_price_series(series: pd.Series) -> pd.Series:
    """Normalize a price series to timezone-naive daily dates sorted ascending."""
    if series is None or series.empty:
        return pd.Series(dtype="float64")
    cleaned = pd.to_numeric(series, errors="coerce").dropna()
    if cleaned.empty:
        return pd.Series(dtype="float64")
    idx = pd.to_datetime(cleaned.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    cleaned.index = idx.normalize()
    cleaned = cleaned[~cleaned.index.duplicated(keep="last")].sort_index()
    return cleaned.astype("float64")


def get_price_history(symbol: str, period: str = "1mo") -> pd.Series:
    """Fetch daily Close price history from Yahoo Finance (backward-compatible API)."""
    yf_symbol = _normalize_yf_symbol(symbol)
    history = yf.Ticker(yf_symbol).history(
        period=period,
        interval="1d",
        auto_adjust=False,
    )
    if history is None or history.empty or "Close" not in history:
        return pd.Series(dtype="float64")
    return _clean_price_series(history["Close"])


def _build_fallback_companies() -> list[dict[str, Any]]:
    companies: list[dict[str, Any]] = [dict(BENCHMARK_ENTRY)]
    for item in POPULAR_NSE_STOCKS:
        sym = item["symbol"]
        companies.append(
            {
                "symbol": sym,
                "yf_symbol": f"{sym}.NS",
                "name": item["name"],
                "exchange": "NSE",
                "currency": "INR",
                "is_benchmark": False,
            }
        )
    return companies


def fetch_nse_companies(api_key: str | None = None) -> tuple[list[dict[str, Any]], str]:
    """Fetch available NSE companies from Twelve Data API with clean fallback."""
    key = api_key or get_api_key("TWELVE_DATA_API_KEY")
    if not key:
        return _build_fallback_companies(), "Curated NSE list (API key not configured)"

    try:
        resp = requests.get(
            f"{TWELVE_DATA_BASE_URL}/stocks",
            params={"exchange": "NSE", "country": "India"},
            headers={"Authorization": f"apikey {key}"},
            timeout=15,
        )
        payload = resp.json()
        rows = payload.get("data") if isinstance(payload, dict) else None
        if not resp.ok or not isinstance(rows, list) or not rows:
            return _build_fallback_companies(), "Curated NSE list (Twelve Data unavailable)"

        seen: set[str] = set()
        parsed: list[dict[str, Any]] = []
        for row in rows:
            sym = str(row.get("symbol", "")).strip().upper()
            name = str(row.get("name", "")).strip()
            if not sym or not name:
                continue
            if "NSETEST" in sym or "TEST" == sym:
                continue
            if sym in seen:
                continue
            seen.add(sym)
            parsed.append(
                {
                    "symbol": sym,
                    "yf_symbol": f"{sym}.NS",
                    "name": name,
                    "exchange": str(row.get("exchange") or "NSE"),
                    "currency": str(row.get("currency") or "INR"),
                    "is_benchmark": False,
                }
            )

        # Ensure all featured NSE blue-chips are present even if filtered
        for item in POPULAR_NSE_STOCKS:
            if item["symbol"] not in seen:
                seen.add(item["symbol"])
                parsed.append(
                    {
                        "symbol": item["symbol"],
                        "yf_symbol": f"{item['symbol']}.NS",
                        "name": item["name"],
                        "exchange": "NSE",
                        "currency": "INR",
                        "is_benchmark": False,
                    }
                )

        parsed.sort(
            key=lambda c: (
                0 if c["symbol"] in POPULAR_ORDER else 1,
                POPULAR_ORDER.get(c["symbol"], 999999),
                c["name"].lower(),
            )
        )
        full_list = [dict(BENCHMARK_ENTRY)] + parsed
        return full_list, f"Twelve Data NSE API ({len(parsed):,} stocks)"
    except (requests.RequestException, ValueError):
        return _build_fallback_companies(), "Curated NSE list (offline fallback)"


def fetch_company_logo(
    symbol: str,
    exchange: str = "NSE",
    api_key: str | None = None,
) -> str | None:
    """Fetch a company logo URL from Twelve Data API; return None when unavailable."""
    clean = symbol.strip().upper()
    if not clean or clean.startswith("^"):
        return None
    if clean.endswith(".NS"):
        clean = clean[:-3]

    key = api_key or get_api_key("TWELVE_DATA_API_KEY")
    if not key:
        return None

    try:
        resp = requests.get(
            f"{TWELVE_DATA_BASE_URL}/logo",
            params={"symbol": clean, "exchange": exchange},
            headers={"Authorization": f"apikey {key}"},
            timeout=6,
        )
        if not resp.ok:
            return None
        data = resp.json()
        url = data.get("url") if isinstance(data, dict) else None
        if isinstance(url, str) and url.startswith(("http://", "https://")):
            return url
    except (requests.RequestException, ValueError):
        return None
    return None


def make_monogram_svg(symbol: str, name: str = "", size: int = 40) -> str:
    """Generate a crisp, theme-friendly SVG monogram badge when a logo URL is unavailable."""
    clean_sym = symbol.replace("^", "").replace(".NS", "").strip().upper()
    if clean_sym == "NSEI":
        initials = "N50"
    elif len(clean_sym) <= 3:
        initials = clean_sym
    else:
        words = [w for w in name.replace("&", " ").split() if w and w[0].isalnum()]
        if len(words) >= 2:
            initials = (words[0][0] + words[1][0]).upper()
        else:
            initials = clean_sym[:2]

    digest = int(hashlib.md5(clean_sym.encode("utf-8")).hexdigest()[:8], 16)
    bg = MONOGRAM_PALETTE[digest % len(MONOGRAM_PALETTE)]
    safe_initials = html.escape(initials)
    font_size = 13 if len(initials) >= 3 else 15

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 40 40">'
        f'<rect width="40" height="40" rx="10" fill="{bg}"/>'
        f'<text x="20" y="21" dominant-baseline="central" text-anchor="middle" '
        f'fill="#FFFFFF" font-family="system-ui, -apple-system, sans-serif" '
        f'font-size="{font_size}" font-weight="700" letter-spacing="0.4">'
        f"{safe_initials}</text></svg>"
    )


def fetch_live_price(
    symbol: str,
    exchange: str = "NSE",
    api_key: str | None = None,
) -> dict[str, Any]:
    """Fetch the latest price via Twelve Data /price, falling back to Yahoo Finance."""
    clean = symbol.strip().upper()
    td_sym = clean[:-3] if clean.endswith(".NS") else clean
    key = api_key or get_api_key("TWELVE_DATA_API_KEY")

    if key and not td_sym.startswith("^"):
        try:
            resp = requests.get(
                f"{TWELVE_DATA_BASE_URL}/price",
                params={"symbol": td_sym, "exchange": exchange},
                headers={"Authorization": f"apikey {key}"},
                timeout=10,
            )
            data = resp.json()
            if resp.ok and isinstance(data, dict) and data.get("price") is not None:
                return {
                    "price": float(data["price"]),
                    "source": "Twelve Data",
                    "error": None,
                    "currency": "INR",
                }
            td_message = data.get("message") if isinstance(data, dict) else None
        except (requests.RequestException, ValueError) as exc:
            td_message = str(exc)
    else:
        td_message = None

    try:
        series = get_price_history(clean, period="5d")
        if not series.empty:
            return {
                "price": float(series.iloc[-1]),
                "source": "Yahoo Finance",
                "error": None,
                "currency": "INR",
            }
    except Exception as exc:
        return {
            "price": None,
            "source": "Unavailable",
            "error": td_message or str(exc),
            "currency": "INR",
        }

    return {
        "price": None,
        "source": "Unavailable",
        "error": td_message or "No price was returned.",
        "currency": "INR",
    }


def get_historical_prices(
    symbol: str,
    period: str = "1mo",
    exchange: str = "NSE",
    api_key: str | None = None,
) -> tuple[pd.Series, str]:
    """Fetch daily Close history via Twelve Data API first, falling back to Yahoo Finance."""
    clean = symbol.strip().upper()
    td_sym = clean[:-3] if clean.endswith(".NS") else clean
    outputsize = PERIOD_TO_OUTPUTSIZE.get(period, 30)
    key = api_key or get_api_key("TWELVE_DATA_API_KEY")

    if key and not td_sym.startswith("^"):
        try:
            resp = requests.get(
                f"{TWELVE_DATA_BASE_URL}/time_series",
                params={
                    "symbol": td_sym,
                    "exchange": exchange,
                    "interval": "1day",
                    "outputsize": outputsize,
                },
                headers={"Authorization": f"apikey {key}"},
                timeout=10,
            )
            data = resp.json()
            values = data.get("values") if isinstance(data, dict) else None
            if resp.ok and isinstance(values, list) and len(values) >= 2:
                frame = pd.DataFrame(values)
                frame["datetime"] = pd.to_datetime(frame["datetime"])
                frame["close"] = pd.to_numeric(frame["close"], errors="coerce")
                series = frame.set_index("datetime")["close"].dropna().sort_index()
                cleaned = _clean_price_series(series)
                if len(cleaned) >= 2:
                    return cleaned, "Twelve Data"
        except (requests.RequestException, ValueError, KeyError):
            pass

    try:
        yf_series = get_price_history(clean, period=period)
        if not yf_series.empty:
            return yf_series, "Yahoo Finance"
    except Exception:
        pass

    return pd.Series(dtype="float64"), "Unavailable"


def format_inr(amount: float, decimals: int = 2, signed: bool = False) -> str:
    """Format a number in Indian Rupee grouping (e.g., ₹1,00,000.00)."""
    sign = ""
    if amount < 0:
        sign = "-"
    elif signed and amount > 0:
        sign = "+"

    abs_val = abs(amount)
    fixed = f"{abs_val:.{decimals}f}"
    if "." in fixed:
        int_part, dec_part = fixed.split(".")
        dec_suffix = f".{dec_part}"
    else:
        int_part = fixed
        dec_suffix = ""

    if len(int_part) > 3:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        formatted_int = ",".join(reversed(groups)) + "," + last3
    else:
        formatted_int = int_part

    return f"{sign}₹{formatted_int}{dec_suffix}"


def analyze_basket(
    series_map: dict[str, pd.Series],
    investment_amount: float,
) -> dict[str, Any]:
    """Compute equal-weighted portfolio return, ₹ gain/loss, and risk stats."""
    valid = {k: v for k, v in series_map.items() if v is not None and len(v) >= 2}
    if not valid:
        return {
            "valid": False,
            "return_pct": None,
            "gain_inr": None,
            "projected_value_inr": None,
            "volatility_pct": None,
            "max_drawdown_pct": None,
            "max_drawdown_inr": None,
            "normalized_curve": pd.Series(dtype="float64"),
            "per_stock": [],
            "start_date": None,
            "end_date": None,
        }

    # Align on shared dates (outer + ffill + bfill only if partial overlap, inner preferred)
    df = pd.DataFrame(valid).dropna(how="all").ffill().dropna()
    if len(df) < 2:
        # Fallback: take inner join per stock individually
        df = pd.DataFrame(valid).dropna()

    if len(df) < 2:
        return {
            "valid": False,
            "return_pct": None,
            "gain_inr": None,
            "projected_value_inr": None,
            "volatility_pct": None,
            "max_drawdown_pct": None,
            "max_drawdown_inr": None,
            "normalized_curve": pd.Series(dtype="float64"),
            "per_stock": [],
            "start_date": None,
            "end_date": None,
        }

    normalized = (df / df.iloc[0] - 1.0) * 100.0
    basket_curve = normalized.mean(axis=1)
    basket_return_pct = float(basket_curve.iloc[-1])
    gain_inr = investment_amount * (basket_return_pct / 100.0)
    projected_value_inr = investment_amount + gain_inr

    equity_curve = 1.0 + (basket_curve / 100.0)
    daily_rets = equity_curve.pct_change().dropna()
    volatility_pct = (
        float(daily_rets.std() * math.sqrt(252) * 100.0)
        if len(daily_rets) >= 2
        else 0.0
    )
    rolling_peak = equity_curve.cummax()
    drawdowns = (equity_curve / rolling_peak - 1.0) * 100.0
    max_drawdown_pct = float(drawdowns.min()) if not drawdowns.empty else 0.0
    max_drawdown_inr = investment_amount * (abs(max_drawdown_pct) / 100.0)

    per_stock: list[dict[str, Any]] = []
    allocation = investment_amount / len(df.columns)
    for col in df.columns:
        s = df[col]
        ret_pct = float((s.iloc[-1] / s.iloc[0] - 1.0) * 100.0)
        stock_gain = allocation * (ret_pct / 100.0)
        per_stock.append(
            {
                "label": col,
                "latest_close": float(s.iloc[-1]),
                "trading_date": s.index[-1].strftime("%d %b %Y"),
                "return_pct": ret_pct,
                "allocated_inr": allocation,
                "gain_inr": stock_gain,
                "projected_value_inr": allocation + stock_gain,
            }
        )

    return {
        "valid": True,
        "return_pct": basket_return_pct,
        "gain_inr": gain_inr,
        "projected_value_inr": projected_value_inr,
        "volatility_pct": volatility_pct,
        "max_drawdown_pct": max_drawdown_pct,
        "max_drawdown_inr": max_drawdown_inr,
        "normalized_curve": basket_curve,
        "per_stock": per_stock,
        "start_date": df.index[0].strftime("%d %b %Y"),
        "end_date": df.index[-1].strftime("%d %b %Y"),
    }


def compute_win_rate_20d(
    left_curve: pd.Series,
    right_curve: pd.Series,
) -> dict[str, Any]:
    """Calculate the 20-trading-day outperformance win rate of Left vs Right over 1 year."""
    if left_curve is None or right_curve is None or left_curve.empty or right_curve.empty:
        return {"wins": None, "total": None, "rate": None}

    joined = pd.DataFrame({"left": left_curve, "right": right_curve}).dropna()
    if len(joined) < 40:
        return {"wins": None, "total": None, "rate": None}

    endpoints = joined.iloc[::-20].sort_index()
    # Curves may be raw prices or % returns; convert safely if needed
    if (endpoints <= 0).any().any():
        endpoints = 100.0 + endpoints
    periods = endpoints.pct_change().dropna()
    if len(periods) < 6:
        return {"wins": None, "total": None, "rate": None}

    wins = int((periods["left"] > periods["right"]).sum())
    total = len(periods)
    return {"wins": wins, "total": total, "rate": wins / total}
