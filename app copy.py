from __future__ import annotations

from urllib.parse import quote

import pandas as pd
import streamlit as st

from ai_debate import generate_ai_debate
from market_data import (
    analyze_basket,
    compute_win_rate_20d,
    fetch_company_logo,
    fetch_nse_companies,
    format_inr,
    get_api_key,
    get_historical_prices,
    make_monogram_svg,
)

st.set_page_config(
    page_title="StockStage AI — Compare Indian stocks",
    page_icon=":material/monitoring:",
    layout="wide",
)

BRAND_LOGO_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" width="52" height="52" viewBox="0 0 52 52">
  <rect width="52" height="52" rx="14" fill="#C2410C"/>
  <path d="M12 35 L20 26 L27 30 L39 16" fill="none" stroke="#FFFBF5" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>
  <polyline points="32,16 39,16 39,23" fill="none" stroke="#FFFBF5" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="20" cy="26" r="2.6" fill="#FDE68A"/>
  <circle cx="27" cy="30" r="2.6" fill="#FDE68A"/>
</svg>
""".strip()

VS_BADGE_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" width="58" height="58" viewBox="0 0 58 58">
  <circle cx="29" cy="29" r="26" fill="#F3EEE4" stroke="#C2410C" stroke-width="2.5"/>
  <text x="29" y="30" dominant-baseline="central" text-anchor="middle"
        fill="#1F1A14" font-family="Georgia, serif" font-size="17" font-weight="700"
        letter-spacing="0.6">V/S</text>
</svg>
""".strip()

TIMEFRAME_MAP = {
    "1M": ("1mo", "1-month"),
    "3M": ("3mo", "3-month"),
    "6M": ("6mo", "6-month"),
    "1Y": ("1y", "1-year"),
}

PRESET_AMOUNTS = {
    "₹25,000": 25000,
    "₹1,00,000": 100000,
    "₹5,00,000": 500000,
    "₹10,00,000": 1000000,
}


@st.cache_data(ttl="1h", max_entries=4, show_spinner=False)
def load_companies():
    return fetch_nse_companies()


@st.cache_data(ttl="24h", max_entries=200, show_spinner=False)
def load_logo_url(symbol: str, exchange: str = "NSE") -> str | None:
    return fetch_company_logo(symbol, exchange=exchange)


@st.cache_data(ttl="5m", max_entries=200, show_spinner=False)
def load_prices(symbol: str, period: str = "1mo"):
    return get_historical_prices(symbol, period=period)


def _format_option(company: dict) -> str:
    return f"{company['name']} ({company['symbol']})"


def _short_basket_name(companies: list[dict], fallback: str) -> str:
    if not companies:
        return fallback
    if len(companies) == 1:
        sym = companies[0]["symbol"]
        return "Nifty 50" if sym == "^NSEI" else companies[0]["name"].replace(" Limited", "")
    syms = [
        "Nifty 50" if c["symbol"] == "^NSEI" else c["symbol"]
        for c in companies[:3]
    ]
    extra = f" +{len(companies) - 3}" if len(companies) > 3 else ""
    return f"{' + '.join(syms)}{extra}"


def _render_selected_badges(selected_companies: list[dict], empty_hint: str) -> None:
    if not selected_companies:
        st.caption(empty_hint)
        return

    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        for company in selected_companies[:4]:
            logo_url = load_logo_url(company["symbol"], company.get("exchange", "NSE"))
            avatar = (
                logo_url
                if logo_url
                else make_monogram_svg(company["symbol"], company["name"], size=36)
            )
            st.image(avatar, width=36, alt=f"{company['name']} logo")
            short_name = (
                "Nifty 50"
                if company["symbol"] == "^NSEI"
                else company["name"].replace(" Limited", "")
            )
            st.markdown(f"**{short_name}**  \n`{company['symbol']}`")
        if len(selected_companies) > 4:
            st.badge(f"+{len(selected_companies) - 4} more", color="gray")


def _progress_share(ret_pct: float | None, max_abs: float) -> float:
    if ret_pct is None or max_abs <= 0:
        return 0.0
    # Scale into 0.08..1.0 so small non-zero moves remain visible
    return min(1.0, max(0.08, abs(ret_pct) / max_abs))


def _render_side_result_card(
    title: str,
    companies: list[dict],
    analysis: dict,
    investment_amount: float,
    max_abs_return: float,
    accent_badge_color: str,
    side_tag: str,
) -> None:
    with st.container(border=True):
        top_left, top_right = st.columns([4, 2], vertical_alignment="center")
        with top_left:
            lead = companies[0]
            logo_url = load_logo_url(lead["symbol"], lead.get("exchange", "NSE"))
            avatar = (
                logo_url
                if logo_url
                else make_monogram_svg(lead["symbol"], lead["name"], size=36)
            )
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                st.image(avatar, width=34, alt=f"{title} emblem")
                st.markdown(f"**{title}**")
        with top_right:
            st.badge(side_tag, color=accent_badge_color)

        if not analysis["valid"]:
            st.warning("Price history is currently unavailable for this selection.")
            return

        ret_pct = analysis["return_pct"]
        gain_inr = analysis["gain_inr"]
        proj_val = analysis["projected_value_inr"]
        drawdown_pct = analysis["max_drawdown_pct"]
        drawdown_inr = analysis["max_drawdown_inr"]
        vol_pct = analysis["volatility_pct"]

        m_left, m_right = st.columns(2)
        m_left.metric(
            "Expected return (%)",
            f"{ret_pct:+.2f}%",
            delta=f"{'Gain' if ret_pct >= 0 else 'Loss'} over window",
            delta_color="normal" if ret_pct >= 0 else "inverse",
        )
        m_right.metric(
            "Projected value (₹)",
            format_inr(proj_val, decimals=0),
            delta=format_inr(gain_inr, decimals=0, signed=True),
        )

        st.progress(
            _progress_share(ret_pct, max_abs_return),
            text=(
                f"Return magnitude: {ret_pct:+.2f}% · "
                f"Est. P&L: {format_inr(gain_inr, decimals=2, signed=True)}"
            ),
        )
        st.caption(
            f"Max drawdown: {drawdown_pct:.2f}% ({format_inr(-drawdown_inr, decimals=0)}) · "
            f"Ann. volatility: {vol_pct:.1f}% · "
            f"Dates: {analysis['start_date']} to {analysis['end_date']}"
        )


def _init_session_state() -> None:
    st.session_state.setdefault("investment_amount_input", 100000)
    st.session_state.setdefault("timeframe_selector", "1M")
    st.session_state.setdefault("debate_cache_key", None)
    st.session_state.setdefault("debate_result", None)


def _apply_preset_amount() -> None:
    pick = st.session_state.get("investment_preset_pills")
    if pick in PRESET_AMOUNTS:
        st.session_state["investment_amount_input"] = PRESET_AMOUNTS[pick]


_init_session_state()

# Load company directory from Twelve Data API (cached)
companies, directory_source = load_companies()
option_labels = [_format_option(c) for c in companies]
label_to_company = {_format_option(c): c for c in companies}

default_left = [
    lbl for lbl in option_labels if "(RELIANCE)" in lbl
][:1] or option_labels[1:2]
default_right = [
    lbl for lbl in option_labels if "(^NSEI)" in lbl
][:1] or option_labels[2:3]

# =====================================================================
# SECTION 1 — HEADER
# =====================================================================
with st.container(border=True):
    hdr_brand, hdr_controls = st.columns([5, 3], vertical_alignment="center")
    with hdr_brand:
        with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
            st.image(BRAND_LOGO_SVG, width=48, alt="StockStage AI emblem")
            with st.container(gap=None):
                st.title("StockStage AI")
                st.caption("An easy way to decide where to invest your money.")

    with hdr_controls:
        with st.container(horizontal_alignment="right"):
            api_connected = bool(get_api_key("TWELVE_DATA_API_KEY"))
            if api_connected:
                st.badge(
                    directory_source,
                    icon=":material/verified:",
                    color="green",
                )
            else:
                st.badge(
                    directory_source,
                    icon=":material/info:",
                    color="orange",
                )
            timeframe_choice = st.segmented_control(
                "Comparison window",
                options=list(TIMEFRAME_MAP.keys()),
                key="timeframe_selector",
                label_visibility="collapsed",
            )
            if timeframe_choice is None:
                timeframe_choice = "1M"

period_code, period_label = TIMEFRAME_MAP[timeframe_choice]

# =====================================================================
# SECTION 2 — SIDE-BY-SIDE V/S COMPANY SELECTOR
# =====================================================================
left_col, vs_col, right_col = st.columns([5, 1, 5], vertical_alignment="center")

with left_col:
    with st.container(border=True):
        st.caption("Left portfolio / stock")
        left_placeholder = st.container()
        selected_left_labels = st.multiselect(
            "Select companies for the left side",
            options=option_labels,
            default=default_left,
            placeholder="Search NSE companies (e.g. Reliance, TCS, Infosys)...",
            key="left_companies_select",
            label_visibility="collapsed",
        )
        selected_left = [label_to_company[lbl] for lbl in selected_left_labels]
        with left_placeholder:
            _render_selected_badges(
                selected_left,
                "Choose one or more companies below to start comparing.",
            )

with vs_col:
    with st.container(horizontal_alignment="center"):
        st.image(VS_BADGE_SVG, width=56, alt="Versus comparison badge")

with right_col:
    with st.container(border=True):
        st.caption("Right portfolio / benchmark")
        right_placeholder = st.container()
        selected_right_labels = st.multiselect(
            "Select companies or benchmark for the right side",
            options=option_labels,
            default=default_right,
            placeholder="Search NSE companies or Nifty 50 benchmark...",
            key="right_companies_select",
            label_visibility="collapsed",
        )
        selected_right = [label_to_company[lbl] for lbl in selected_right_labels]
        with right_placeholder:
            _render_selected_badges(
                selected_right,
                "Choose one or more companies or Nifty 50 to compare against.",
            )

# =====================================================================
# SECTION 3 — INVESTMENT AMOUNT INPUT
# =====================================================================
with st.container(border=True):
    amt_label_col, amt_input_col, amt_preset_col = st.columns(
        [3, 3, 4], vertical_alignment="center"
    )
    with amt_label_col:
        st.markdown("**Enter the amount you want to invest (₹)**")
        st.caption("Split equally across selected companies on each side.")

    with amt_preset_col:
        st.pills(
            "Quick investment presets",
            options=list(PRESET_AMOUNTS.keys()),
            selection_mode="single",
            key="investment_preset_pills",
            on_change=_apply_preset_amount,
            label_visibility="collapsed",
        )

    with amt_input_col:
        investment_amount = float(
            st.number_input(
                "Enter the amount you want to invest (₹)",
                min_value=1000,
                max_value=100000000,
                step=10000,
                key="investment_amount_input",
                label_visibility="collapsed",
            )
        )

# =====================================================================
# FETCH DATA & COMPUTE METRICS (CACHED)
# =====================================================================
if not selected_left or not selected_right:
    st.info(
        "Select at least one company on both the Left and Right sides above to "
        "see live returns in ₹ and %, interactive comparison charts, and the AI Analyst Debate.",
        icon=":material/compare_arrows:",
    )
else:
    left_series_map: dict[str, pd.Series] = {}
    right_series_map: dict[str, pd.Series] = {}
    source_notes: dict[str, str] = {}
    failed_symbols: list[str] = []

    with st.spinner("Loading live market history..."):
        for comp in selected_left:
            key_label = (
                "Nifty 50"
                if comp["symbol"] == "^NSEI"
                else f"{comp['symbol']}"
            )
            series, src = load_prices(comp["symbol"], period_code)
            if not series.empty:
                left_series_map[key_label] = series
                source_notes[key_label] = src
            else:
                failed_symbols.append(comp["symbol"])

        for comp in selected_right:
            key_label = (
                "Nifty 50"
                if comp["symbol"] == "^NSEI"
                else f"{comp['symbol']}"
            )
            series, src = load_prices(comp["symbol"], period_code)
            if not series.empty:
                right_series_map[key_label] = series
                source_notes[key_label] = src
            else:
                failed_symbols.append(comp["symbol"])

    if failed_symbols:
        st.warning(
            f"Could not retrieve historical data for: {', '.join(sorted(set(failed_symbols)))}. "
            "Showing available symbols.",
            icon=":material/warning:",
        )

    left_analysis = analyze_basket(left_series_map, investment_amount)
    right_analysis = analyze_basket(right_series_map, investment_amount)

    left_name = _short_basket_name(selected_left, "Left Basket")
    right_name = _short_basket_name(selected_right, "Right Basket")

    # Compute 1-year 20-trading-day historical win rate for the forecast baseline
    left_year_map = {}
    right_year_map = {}
    for comp in selected_left:
        s_yr, _ = load_prices(comp["symbol"], "1y")
        if not s_yr.empty:
            left_year_map[comp["symbol"]] = s_yr
    for comp in selected_right:
        s_yr, _ = load_prices(comp["symbol"], "1y")
        if not s_yr.empty:
            right_year_map[comp["symbol"]] = s_yr

    left_year_analysis = analyze_basket(left_year_map, investment_amount)
    right_year_analysis = analyze_basket(right_year_map, investment_amount)
    win_stats = compute_win_rate_20d(
        left_year_analysis["normalized_curve"],
        right_year_analysis["normalized_curve"],
    )

    # =====================================================================
    # SECTION 4 — RESULTS (₹ & %), COMPARISON GRAPHS & AI DEBATE
    # =====================================================================
    res_col, viz_col = st.columns([4, 6], vertical_alignment="top")

    with res_col:
        with st.container(border=True):
            st.subheader("Results in ₹ and %", icon=":material/payments:")
            st.caption(
                f"Based on {format_inr(investment_amount, decimals=0)} invested "
                f"over the past {period_label}"
            )

            max_abs = max(
                abs(left_analysis["return_pct"] or 0.0),
                abs(right_analysis["return_pct"] or 0.0),
                1.0,
            )

            _render_side_result_card(
                title=left_name,
                companies=selected_left,
                analysis=left_analysis,
                investment_amount=investment_amount,
                max_abs_return=max_abs,
                accent_badge_color="orange",
                side_tag="Left side",
            )
            _render_side_result_card(
                title=right_name,
                companies=selected_right,
                analysis=right_analysis,
                investment_amount=investment_amount,
                max_abs_return=max_abs,
                accent_badge_color="blue",
                side_tag="Right side",
            )

            if left_analysis["valid"] and right_analysis["valid"]:
                spread_pct = left_analysis["return_pct"] - right_analysis["return_pct"]
                spread_inr = left_analysis["gain_inr"] - right_analysis["gain_inr"]
                leader = left_name if spread_pct >= 0 else right_name
                st.success(
                    f"**{leader}** led by **{abs(spread_pct):.2f} percentage points** "
                    f"(**{format_inr(abs(spread_inr), decimals=0)}** difference on "
                    f"{format_inr(investment_amount, decimals=0)}).",
                    icon=":material/emoji_events:",
                )

            if win_stats["rate"] is not None:
                st.metric(
                    f"4-week forecast baseline ({left_name} vs {right_name})",
                    f"{win_stats['rate']:.0%}",
                    delta=f"{win_stats['wins']} of {win_stats['total']} past 20-day periods",
                    delta_color="off",
                    border=True,
                )
                st.caption(
                    "Rough baseline using the past year's 20-trading-day win rate. "
                    "The sample is small."
                )

    with viz_col:
        with st.container(border=True):
            st.subheader(
                "Comparison graph, AI debate & results",
                icon=":material/monitoring:",
            )

            tab_trend, tab_returns, tab_table = st.tabs(
                [
                    ":material/show_chart: Performance trend (%)",
                    ":material/bar_chart: Projected returns (₹)",
                    ":material/table_chart: Stock breakdown",
                ],
                on_change="rerun",
            )

            if tab_trend.open:
                with tab_trend:
                    if left_analysis["valid"] and right_analysis["valid"]:
                        chart_df = pd.DataFrame(
                            {
                                f"{left_name} (Left)": left_analysis["normalized_curve"],
                                f"{right_name} (Right)": right_analysis["normalized_curve"],
                            }
                        ).dropna()

                        if len(chart_df) >= 2:
                            plot_df = chart_df.reset_index()
                            plot_df.columns = [
                                "Date",
                                f"{left_name} (Left)",
                                f"{right_name} (Right)",
                            ]
                            plot_df["Date"] = pd.to_datetime(plot_df["Date"]).dt.strftime(
                                "%d %b %Y"
                            )
                            col_l = plot_df.columns[1]
                            col_r = plot_df.columns[2]
                            plot_df[col_l] = plot_df[col_l].round(2)
                            plot_df[col_r] = plot_df[col_r].round(2)

                            st.echarts_chart(
                                {
                                    "tooltip": {"trigger": "axis"},
                                    "legend": {"top": 0},
                                    "grid": {
                                        "left": 52,
                                        "right": 20,
                                        "top": 38,
                                        "bottom": 55,
                                    },
                                    "dataset": {"source": plot_df},
                                    "xAxis": {"type": "category", "boundaryGap": False},
                                    "yAxis": {
                                        "type": "value",
                                        "name": "Return (%)",
                                        "axisLabel": {"formatter": "{value}%"},
                                    },
                                    "dataZoom": [
                                        {"type": "inside"},
                                        {"type": "slider", "height": 18, "bottom": 6},
                                    ],
                                    "series": [
                                        {
                                            "type": "line",
                                            "name": col_l,
                                            "smooth": True,
                                            "showSymbol": False,
                                            "lineStyle": {"width": 3},
                                            "encode": {"x": "Date", "y": col_l},
                                            "markLine": {
                                                "silent": True,
                                                "symbol": "none",
                                                "data": [{"yAxis": 0}],
                                            },
                                        },
                                        {
                                            "type": "line",
                                            "name": col_r,
                                            "smooth": True,
                                            "showSymbol": False,
                                            "lineStyle": {"width": 3},
                                            "encode": {"x": "Date", "y": col_r},
                                        },
                                    ],
                                },
                                height=320,
                                key="comparison_trend_chart",
                                alt=(
                                    f"Cumulative percentage return comparing {left_name} "
                                    f"and {right_name} over the past {period_label}"
                                ),
                            )
                            st.caption(
                                "Normalized to 0% at the start of the window. Drag the "
                                "slider below the chart to zoom into any date range."
                            )
                        else:
                            st.info("At least two shared trading dates are needed to plot.")
                    else:
                        st.info("Select valid stocks on both sides to display the comparison chart.")

            if tab_returns.open:
                with tab_returns:
                    bar_rows = []
                    if left_analysis["valid"]:
                        for item in left_analysis["per_stock"]:
                            bar_rows.append(
                                {
                                    "Company": f"{item['label']} (L)",
                                    "Projected Value (₹)": round(item["projected_value_inr"], 2),
                                    "Est. Gain / Loss (₹)": round(item["gain_inr"], 2),
                                    "Return (%)": round(item["return_pct"], 2),
                                }
                            )
                    if right_analysis["valid"]:
                        for item in right_analysis["per_stock"]:
                            bar_rows.append(
                                {
                                    "Company": f"{item['label']} (R)",
                                    "Projected Value (₹)": round(item["projected_value_inr"], 2),
                                    "Est. Gain / Loss (₹)": round(item["gain_inr"], 2),
                                    "Return (%)": round(item["return_pct"], 2),
                                }
                            )

                    if bar_rows:
                        bar_df = pd.DataFrame(bar_rows)
                        st.echarts_chart(
                            {
                                "tooltip": {"trigger": "axis"},
                                "legend": {"top": 0},
                                "grid": {
                                    "left": 70,
                                    "right": 24,
                                    "top": 38,
                                    "bottom": 42,
                                },
                                "dataset": {"source": bar_df},
                                "xAxis": {"type": "category"},
                                "yAxis": {
                                    "type": "value",
                                    "name": "Rupees (₹)",
                                },
                                "series": [
                                    {
                                        "type": "bar",
                                        "name": "Est. Gain / Loss (₹)",
                                        "encode": {
                                            "x": "Company",
                                            "y": "Est. Gain / Loss (₹)",
                                        },
                                        "label": {
                                            "show": True,
                                            "position": "top",
                                        },
                                    }
                                ],
                            },
                            height=320,
                            key="projected_returns_bar_chart",
                            alt=(
                                "Estimated rupee gain or loss per selected stock for the "
                                f"chosen {period_label} window"
                            ),
                        )
                    else:
                        st.info("No return figures available to plot.")

            if tab_table.open:
                with tab_table:
                    table_rows = []
                    for side_label, analysis in (
                        ("Left", left_analysis),
                        ("Right", right_analysis),
                    ):
                        for item in analysis["per_stock"]:
                            table_rows.append(
                                {
                                    "Side": side_label,
                                    "Ticker": item["label"],
                                    "Latest Close (₹)": format_inr(item["latest_close"]),
                                    "Return (%)": f"{item['return_pct']:+.2f}%",
                                    "Allocated (₹)": format_inr(item["allocated_inr"], decimals=0),
                                    "Est. Gain/Loss (₹)": format_inr(
                                        item["gain_inr"], decimals=2, signed=True
                                    ),
                                    "Projected Value (₹)": format_inr(
                                        item["projected_value_inr"], decimals=2
                                    ),
                                    "Source": source_notes.get(item["label"], "Yahoo Finance"),
                                    "Last Date": item["trading_date"],
                                }
                            )
                    if table_rows:
                        st.dataframe(
                            pd.DataFrame(table_rows),
                            hide_index=True,
                            width="stretch",
                            alt="Per-stock latest close, percentage return, rupee gain or loss, and data source",
                        )
                    else:
                        st.info("No stock metrics available.")

            # Clickable external price history verification links
            link_parts = []
            seen_links: set[str] = set()
            for comp in selected_left + selected_right:
                yf_sym = comp["yf_symbol"]
                if yf_sym in seen_links:
                    continue
                seen_links.add(yf_sym)
                display = "Nifty 50" if yf_sym == "^NSEI" else comp["symbol"]
                url = f"https://finance.yahoo.com/quote/{quote(yf_sym, safe='')}/history/"
                link_parts.append(f"[{display} price history]({url})")
            if link_parts:
                st.caption("Verify source data: " + " · ".join(link_parts[:6]))

    # =====================================================================
    # AI ANALYST DEBATE & UNVERIFIED HEADLINE GUARDRAIL
    # =====================================================================
    with st.container(border=True):
        debate_hdr, guardrail_col = st.columns([3, 2], vertical_alignment="bottom")
        with debate_hdr:
            st.subheader("AI Analyst Debate & Judge's Conclusion", icon=":material/forum:")
            st.caption(
                "Grounded strictly in verified filings (E1, E2) and live exchange closes. "
                "Unverified headlines are excluded."
            )
        with guardrail_col:
            headline = st.text_input(
                "Add a headline to test",
                placeholder="Paste a rumor or unverified headline to test the guardrail...",
                key="unverified_headline_input",
            )
            if headline.strip():
                st.warning(
                    "Unverified. This headline is excluded from the analysis.",
                    icon=":material/gpp_bad:",
                )

        includes_reliance = any(
            c["symbol"] == "RELIANCE" for c in (selected_left + selected_right)
        )
        lead_stock = left_analysis["per_stock"][0] if left_analysis["per_stock"] else None
        debate_metrics = {
            "latest_close": lead_stock["latest_close"] if lead_stock else None,
            "trading_date": lead_stock["trading_date"] if lead_stock else None,
            "stock_return": left_analysis["return_pct"],
            "index_return": right_analysis["return_pct"],
            "difference": (
                (left_analysis["return_pct"] - right_analysis["return_pct"])
                if left_analysis["valid"] and right_analysis["valid"]
                else None
            ),
            "wins": win_stats["wins"],
            "total": win_stats["total"],
            "rate": win_stats["rate"],
            "left_label": left_name,
            "right_label": right_name,
            "period_label": period_label,
            "investment_amount": investment_amount,
            "left_gain_inr": left_analysis["gain_inr"],
            "right_gain_inr": right_analysis["gain_inr"],
            "left_volatility": left_analysis["volatility_pct"],
            "right_volatility": right_analysis["volatility_pct"],
            "left_drawdown": left_analysis["max_drawdown_pct"],
            "right_drawdown": right_analysis["max_drawdown_pct"],
            "includes_reliance": includes_reliance,
        }

        debate_cache_key = (
            debate_metrics["left_label"],
            debate_metrics["right_label"],
            debate_metrics["period_label"],
            debate_metrics["latest_close"],
            debate_metrics["trading_date"],
            round(debate_metrics["stock_return"], 4)
            if debate_metrics["stock_return"] is not None
            else None,
            round(debate_metrics["index_return"], 4)
            if debate_metrics["index_return"] is not None
            else None,
            debate_metrics["wins"],
            debate_metrics["total"],
        )

        if st.session_state.get("debate_cache_key") != debate_cache_key:
            with st.spinner("Running AI analyst debate..."):
                st.session_state["debate_result"] = generate_ai_debate(debate_metrics)
                st.session_state["debate_cache_key"] = debate_cache_key

        debate = st.session_state["debate_result"]

        if debate:
            st.info(
                debate["judge"],
                title="Judge's Conclusion",
                icon=":material/gavel:",
            )

            a1, a2, a3 = st.columns(3)
            with a1:
                with st.expander(
                    "Bullish Analyst",
                    expanded=True,
                    icon=":material/trending_up:",
                ):
                    st.markdown(debate["bullish"])
            with a2:
                with st.expander(
                    "Bearish Analyst",
                    expanded=True,
                    icon=":material/trending_down:",
                ):
                    st.markdown(debate["bearish"])
            with a3:
                with st.expander(
                    "Skeptical Analyst",
                    expanded=True,
                    icon=":material/fact_check:",
                ):
                    st.markdown(debate["skeptical"])

# =====================================================================
# PAPER PORTFOLIO STRESS TEST (DYNAMICALLY LINKED TO INVESTMENT AMOUNT)
# =====================================================================
with st.container(border=True):
    st.subheader("Paper portfolio stress test", icon=":material/shield:")
    portfolio_value = float(st.session_state["investment_amount_input"])
    st.caption(
        f"Simulated portfolio: {format_inr(portfolio_value, decimals=0)}. "
        "The remaining balance stays in cash."
    )

    s_col1, s_col2, s_col3, s_col4 = st.columns([3, 3, 2, 2], vertical_alignment="center")
    with s_col1:
        weight = st.slider(
            "Portfolio invested in selected stock (%)",
            min_value=0,
            max_value=50,
            value=10,
            key="stress_weight_slider",
        )
    with s_col2:
        drop = st.slider(
            "Simulated fall in stock price (%)",
            min_value=0,
            max_value=50,
            value=10,
            key="stress_drop_slider",
        )

    invested = portfolio_value * weight / 100.0
    loss = invested * drop / 100.0
    loss_percent = (loss / portfolio_value * 100.0) if portfolio_value > 0 else 0.0

    with s_col3:
        st.metric("Simulated portfolio loss", format_inr(loss))
    with s_col4:
        st.metric("Portfolio value after fall", format_inr(portfolio_value - loss))

    if loss_percent >= 5.0:
        st.warning(
            f"Risk limit reached. The portfolio would lose {loss_percent:.1f}% "
            f"({format_inr(loss)}).",
            icon=":material/warning:",
        )
    else:
        st.success(
            f"Within the 5% risk limit. Simulated loss: {loss_percent:.1f}% "
            f"({format_inr(loss)}).",
            icon=":material/check_circle:",
        )

# =====================================================================
# SECTION 5 — THANK-YOU NOTE & DISCLAIMER FOOTER
# =====================================================================
with st.container(border=True):
    st.markdown(
        "**Thank you for exploring StockStage AI!**  \n"
        "We hope this side-by-side comparison makes researching Indian stocks calmer, "
        "clearer, and easier to understand. Explore the **Evidence** and **Price Check** "
        "pages in the sidebar to inspect verified filings and live NSE quotes.",
        text_alignment="center",
    )
    st.caption(
        "Educational & simulated-data disclaimer: StockStage AI is built for learning, "
        "research, and paper portfolio stress testing only. Historical returns do not "
        "guarantee future performance, and no real trades or financial advice are provided.",
        text_alignment="center",
    )
