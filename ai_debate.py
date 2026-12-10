from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent
load_dotenv(APP_DIR / ".env")

E1_URL = "https://www.ril.com/sites/default/files/2025-07/SE_MR.pdf#page=2"
E2_URL = (
    "https://www.reuters.com/world/india/"
    "indias-reliance-quarterly-profit-surges-78-tops-view-2025-07-18/"
)
RELIANCE_HISTORY_URL = "https://finance.yahoo.com/quote/RELIANCE.NS/history/"
NIFTY_HISTORY_URL = "https://finance.yahoo.com/quote/%5ENSEI/history/"

E1_LINK = f"[E1: Reliance filing, 18 July 2025]({E1_URL})"
E2_LINK = f"[E2: Reuters report, 18 July 2025]({E2_URL})"
RELIANCE_LINK = f"[Reliance price history]({RELIANCE_HISTORY_URL})"
NIFTY_LINK = f"[Nifty 50 price history]({NIFTY_HISTORY_URL})"

ALLOWED_METRIC_KEYS = (
    "latest_close",
    "trading_date",
    "stock_return",
    "index_return",
    "difference",
    "wins",
    "total",
    "rate",
    "left_label",
    "right_label",
    "period_label",
    "investment_amount",
    "left_gain_inr",
    "right_gain_inr",
    "left_volatility",
    "right_volatility",
    "left_drawdown",
    "right_drawdown",
    "includes_reliance",
)


def _get_gemini_api_key() -> str | None:
    load_dotenv(APP_DIR / ".env")
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if api_key:
        return api_key

    try:
        import streamlit as st

        secret_key = st.secrets.get("GEMINI_API_KEY", "")
        if isinstance(secret_key, str) and secret_key.strip():
            return secret_key.strip()
    except Exception:
        pass

    return None


def _sanitize_metrics(metrics: dict | None) -> dict:
    """Extract only approved market metrics; never accept unverified inputs."""
    source = metrics if isinstance(metrics, dict) else {}
    return {key: source.get(key) for key in ALLOWED_METRIC_KEYS}


def _format_metrics_summary(m: dict) -> str:
    left_name = m.get("left_label") or "Reliance"
    right_name = m.get("right_label") or "Nifty 50"
    period_label = m.get("period_label") or "1-month"

    lines = []
    if m["latest_close"] is not None and m["trading_date"]:
        lines.append(
            f"- Latest {left_name} daily close: ₹{m['latest_close']:,.2f} "
            f"(trading date: {m['trading_date']}) [{RELIANCE_HISTORY_URL}]"
        )
    if (
        m["stock_return"] is not None
        and m["index_return"] is not None
        and m["difference"] is not None
    ):
        lines.append(
            f"- {period_label} {left_name} return: {m['stock_return']:+.2f}% "
            f"[{RELIANCE_HISTORY_URL}]"
        )
        lines.append(
            f"- {period_label} {right_name} return: {m['index_return']:+.2f}% "
            f"[{NIFTY_HISTORY_URL}]"
        )
        lines.append(
            f"- {period_label} spread ({left_name} minus {right_name}): "
            f"{m['difference']:+.2f} percentage points"
        )
    else:
        lines.append(f"- {period_label} {left_name} vs {right_name} comparison: unavailable")

    if m.get("investment_amount") and m.get("left_gain_inr") is not None:
        lines.append(
            f"- Simulated ₹{m['investment_amount']:,.0f} investment gain/loss: "
            f"{left_name} {m['left_gain_inr']:+,.2f} vs "
            f"{right_name} {m.get('right_gain_inr') or 0.0:+,.2f}"
        )

    if (
        m["wins"] is not None
        and m["total"] is not None
        and m["rate"] is not None
    ):
        lines.append(
            f"- 1-year 20-trading-day historical win rate: "
            f"{m['rate']:.0%} ({m['wins']} of {m['total']} periods where "
            f"{left_name} beat {right_name}) [{RELIANCE_HISTORY_URL}, {NIFTY_HISTORY_URL}]"
        )
    else:
        lines.append(
            "- 1-year 20-trading-day historical win rate: unavailable "
            "(too few complete periods)"
        )
    return "\n".join(lines)


def _build_prompt(m: dict) -> str:
    left_name = m.get("left_label") or "Reliance Industries (RELIANCE.NS)"
    right_name = m.get("right_label") or "Nifty 50 (^NSEI)"
    includes_reliance = m.get("includes_reliance")
    if includes_reliance is None:
        includes_reliance = "reliance" in left_name.lower() or "reliance" in right_name.lower()

    metrics_block = _format_metrics_summary(m)
    evidence_section = (
        f"""VERIFIED EVIDENCE:
- E1 (Reliance filing, 18 July 2025): "Highest-Ever Consolidated Quarterly EBITDA And Net Profit"
  URL: {E1_URL}
- E2 (Reuters report, 18 July 2025): "Consolidated profit soared 78.3% to 269.94 billion rupees"
  URL: {E2_URL}"""
        if includes_reliance
        else f"""VERIFIED EVIDENCE:
- Live daily market closes from Twelve Data / Yahoo Finance.
- Reference Reliance filings on the Evidence page ({E1_URL}, {E2_URL}) apply specifically to Reliance Industries."""
    )

    return f"""You are running a 4-agent stock research debate comparing {left_name} vs {right_name} over the next 20 trading days.

Use ONLY the verified evidence and live market metrics below. Do NOT invent any other facts, news, numbers, targets, or URLs.

{evidence_section}

LIVE MARKET DATA:
{metrics_block}

REQUIREMENTS FOR EACH JSON FIELD (return valid Markdown strings):
1. "bullish" (Bullish Analyst):
   - Explain what supports a positive outlook for {left_name}.
   - Cite verified evidence (E1, E2 if Reliance is included) and supportive live market metrics honestly without misstating weak numbers.
   - Attach clickable Markdown links behind factual claims using ONLY the URLs above.
2. "bearish" (Bearish Analyst):
   - Explain key risks: short-term underperformance or pullback risk, volatility/drawdown, small sample size in the 1-year 20-trading-day win rate, and concentration risk vs {right_name}.
   - Attach clickable Markdown links behind factual claims using ONLY the URLs above.
3. "skeptical" (Skeptical Analyst):
   - Fact-check which claims from the Bullish and Bearish analysts are directly supported by the verified filings and price data.
   - Clearly flag limitations (historical filings and short windows do not guarantee future 20-day moves; small sample size).
   - Attach clickable Markdown links using ONLY the URLs above.
4. "judge" (Judge):
   - Weigh all three analysts' arguments and explain in simple, beginner-friendly words how likely {left_name} is to outperform {right_name} over the next 20 trading days and why.
   - MUST start explicitly from the historical 20-day win rate baseline (exact wins out of total periods and percentage, if available) and explain why the outlook stays close to, slightly above, or slightly below that baseline.
   - Include clickable Markdown links to the verified sources.

Keep each response concise (3-5 bullet points or 1-2 short paragraphs), clear, and free of hype or financial advice."""


def _build_fallback_debate(m: dict) -> dict:
    left_name = m.get("left_label") or "Reliance"
    right_name = m.get("right_label") or "Nifty 50"
    period_label = m.get("period_label") or "1-month"
    includes_reliance = m.get("includes_reliance")
    if includes_reliance is None:
        includes_reliance = "reliance" in left_name.lower() or "reliance" in right_name.lower()

    close_val = m["latest_close"]
    trading_date = m["trading_date"]
    stock_ret = m["stock_return"]
    index_ret = m["index_return"]
    diff = m["difference"]
    wins = m["wins"]
    total = m["total"]
    rate = m["rate"]

    has_window = (
        stock_ret is not None
        and index_ret is not None
        and diff is not None
    )
    has_win_rate = (
        wins is not None
        and total is not None
        and rate is not None
    )

    # --- 1. Bullish Analyst ---
    bullish_points = []
    if includes_reliance:
        bullish_points.extend(
            [
                (
                    f"- **Record operating profitability:** Reliance reported its "
                    f'"Highest-Ever Consolidated Quarterly EBITDA And Net Profit" '
                    f"for the June 2025 quarter ({E1_LINK})."
                ),
                (
                    f"- **Sharp earnings expansion:** Consolidated profit rose 78.3% "
                    f"to ₹269.94 billion, showing strong earnings capacity across the "
                    f"business ({E2_LINK})."
                ),
            ]
        )

    if has_window:
        if diff > 0:
            bullish_points.append(
                f"- **Relative strength:** Over the selected {period_label} window, "
                f"**{left_name}** returned {stock_ret:+.2f}% ({RELIANCE_LINK}) versus "
                f"{index_ret:+.2f}% for **{right_name}** ({NIFTY_LINK}), leading by "
                f"{diff:+.2f} percentage points."
            )
        elif stock_ret > 0:
            bullish_points.append(
                f"- **Positive price trend:** **{left_name}** gained "
                f"{stock_ret:+.2f}% over the {period_label} window ({RELIANCE_LINK}), "
                f"even while **{right_name}** moved {index_ret:+.2f}% ({NIFTY_LINK})."
            )
        else:
            close_note = (
                f" at ₹{close_val:,.2f} as of {trading_date}"
                if close_val is not None and trading_date
                else ""
            )
            bullish_points.append(
                f"- **Potential mean reversion from softer pricing:** Trading"
                f"{close_note} after a {stock_ret:+.2f}% {period_label} move "
                f"({RELIANCE_LINK}), **{left_name}** could stabilize if near-term "
                f"selling pressure eases."
            )
    elif close_val is not None and trading_date:
        bullish_points.append(
            f"- **Latest verified market reference:** **{left_name}** last closed at "
            f"₹{close_val:,.2f} on {trading_date} ({RELIANCE_LINK})."
        )

    if has_win_rate and rate >= 0.5:
        bullish_points.append(
            f"- **Constructive 1-year track record:** **{left_name}** beat "
            f"**{right_name}** in {wins} of {total} past 20-trading-day periods "
            f"({rate:.0%}) ({RELIANCE_LINK}, {NIFTY_LINK})."
        )

    if not bullish_points:
        bullish_points.append(
            f"- **Diversified comparison setup:** Comparing **{left_name}** against "
            f"**{right_name}** helps anchor expected returns to live market history "
            f"({RELIANCE_LINK}, {NIFTY_LINK})."
        )

    # --- 2. Bearish Analyst ---
    bearish_points = []
    if has_window:
        if diff < 0:
            bearish_points.append(
                f"- **Recent underperformance:** Over the {period_label} window, "
                f"**{left_name}** moved {stock_ret:+.2f}% ({RELIANCE_LINK}), lagging "
                f"**{right_name}** ({index_ret:+.2f}%, {NIFTY_LINK}) by "
                f"{abs(diff):.2f} percentage points."
            )
        elif stock_ret < 0:
            bearish_points.append(
                f"- **Negative price momentum:** **{left_name}** declined "
                f"{stock_ret:+.2f}% over the {period_label} window ({RELIANCE_LINK}) "
                f"alongside a {index_ret:+.2f}% move in **{right_name}** "
                f"({NIFTY_LINK}), highlighting downside pressure."
            )
        else:
            bearish_points.append(
                f"- **Pullback risk after gains:** **{left_name}**'s {stock_ret:+.2f}% "
                f"{period_label} move ({RELIANCE_LINK}) vs **{right_name}**'s "
                f"{index_ret:+.2f}% ({NIFTY_LINK}) reflects a short window that can "
                f"reverse quickly over the next 20 trading days."
            )
    else:
        bearish_points.append(
            f"- **Incomplete comparison window:** Without enough shared trading dates "
            f"against **{right_name}** ({NIFTY_LINK}), near-term momentum in "
            f"**{left_name}** ({RELIANCE_LINK}) is harder to confirm."
        )

    if has_win_rate:
        losses = total - wins
        bearish_points.append(
            f"- **Small sample & real miss rate:** Over the past year, "
            f"**{left_name}** trailed **{right_name}** in {losses} of {total} "
            f"20-trading-day periods (a {rate:.0%} win rate across only {total} "
            f"periods) ({RELIANCE_LINK}, {NIFTY_LINK}), leaving wide uncertainty."
        )
    else:
        bearish_points.append(
            f"- **Insufficient 1-year baseline history:** Too few complete "
            f"20-trading-day periods were available to measure a reliable win "
            f"rate ({RELIANCE_LINK}, {NIFTY_LINK})."
        )

    if m.get("left_drawdown") is not None and m["left_drawdown"] < 0:
        bearish_points.append(
            f"- **Measured drawdown exposure:** **{left_name}** experienced a "
            f"{m['left_drawdown']:.2f}% peak-to-trough drawdown during this window, "
            f"underscoring single-basket volatility risk."
        )
    elif includes_reliance:
        bearish_points.append(
            f"- **Concentration and dated catalyst:** Relying on concentrated "
            f"equity exposure carries sharper drawdown risk than holding a broad "
            f"benchmark ({NIFTY_LINK}), and the highlighted Reliance profit surge "
            f"comes from July 2025 filings ({E1_LINK}, {E2_LINK}) rather than fresh guidance."
        )

    # --- 3. Skeptical Analyst ---
    skeptical_points = []
    if includes_reliance:
        skeptical_points.append(
            f"- **Verified earnings claims — historical only:** Both Reliance's "
            f"record consolidated EBITDA/net profit ({E1_LINK}) and the 78.3% "
            f"profit surge to ₹269.94 billion ({E2_LINK}) are directly "
            f"supported, **but** they cover the quarter ended June 2025 "
            f"(published 18 July 2025) and do not guarantee outperformance in "
            f"the next 20 trading days."
        )
    else:
        skeptical_points.append(
            f"- **Price-only comparison scope:** For **{left_name}** vs "
            f"**{right_name}**, conclusions are grounded solely in verified daily "
            f"market closes—no unverified news headlines or external price targets "
            f"are admitted."
        )

    if has_window:
        skeptical_points.append(
            f"- **Verified market data — noisy short window:** The {period_label} "
            f"figures (**{left_name}** {stock_ret:+.2f}% vs **{right_name}** "
            f"{index_ret:+.2f}%, spread {diff:+.2f} percentage points) are backed "
            f"by live daily closes ({RELIANCE_LINK}, {NIFTY_LINK}), yet past "
            f"returns alone cannot predict the next four weeks."
        )
    elif close_val is not None and trading_date:
        skeptical_points.append(
            f"- **Partial price data verified:** The latest close "
            f"(₹{close_val:,.2f} on {trading_date}, {RELIANCE_LINK}) is verified, "
            f"while the full comparison spread against **{right_name}** "
            f"({NIFTY_LINK}) could not be verified."
        )
    else:
        skeptical_points.append(
            f"- **Market price comparison unavailable:** Live price figures could "
            f"not be verified ({RELIANCE_LINK}, {NIFTY_LINK})."
        )

    if has_win_rate:
        skeptical_points.append(
            f"- **Small-sample caveat on the win rate:** The {wins}-of-{total} "
            f"({rate:.0%}) 20-trading-day win rate is accurately computed from "
            f"1-year daily closes ({RELIANCE_LINK}, {NIFTY_LINK}), but "
            f"{total} observations is a small sample—neither the Bullish nor "
            f"Bearish view can treat it as a certainty."
        )
    else:
        skeptical_points.append(
            f"- **No verified 1-year win rate:** Because fewer than 6 complete "
            f"20-trading-day periods were available ({RELIANCE_LINK}, "
            f"{NIFTY_LINK}), any strong directional claim lacks a historical "
            f"base rate."
        )

    # --- 4. Judge ---
    evidence_note = (
        f"verified July 2025 filings ({E1_LINK}, {E2_LINK})"
        if includes_reliance
        else f"verified market history ({RELIANCE_LINK}, {NIFTY_LINK})"
    )

    if has_win_rate:
        base_sentence = (
            f"Starting from the app's historical baseline, **{left_name}** beat "
            f"**{right_name}** in **{wins} out of {total} past 20-trading-day "
            f"periods ({rate:.0%})** ({RELIANCE_LINK}, {NIFTY_LINK})."
        )
        if has_window and diff >= 2.0:
            stance = (
                f"Over the {period_label} window, **{left_name}** also outperformed "
                f"**{right_name}** by {diff:+.2f} percentage points ({RELIANCE_LINK}, "
                f"{NIFTY_LINK}), supported by {evidence_note}. Even so, because "
                f"{total} periods is a small sample, the most realistic outlook "
                f"stays **close to—or only slightly above—that {rate:.0%} baseline** "
                f"rather than assuming a guaranteed win."
            )
        elif has_window and diff <= -2.0:
            stance = (
                f"While {evidence_note} provides useful context, **{left_name}** "
                f"trailed **{right_name}** by {abs(diff):.2f} percentage points over "
                f"the {period_label} window ({RELIANCE_LINK}, {NIFTY_LINK}). "
                f"Weighing that recent weakness against the small {total}-period "
                f"sample, a prudent outlook stays **close to—or slightly below—that "
                f"{rate:.0%} baseline**."
            )
        else:
            stance = (
                f"Balancing {evidence_note} with the {period_label} price moves "
                f"({RELIANCE_LINK}, {NIFTY_LINK}) and the small {total}-period "
                f"sample argues against overreacting in either direction. Overall, "
                f"the outlook for **{left_name}** beating **{right_name}** over the "
                f"next 20 trading days stays **right around that {rate:.0%} "
                f"historical baseline**—treat it as an uncertain estimate, not a "
                f"guarantee."
            )
        judge_text = f"{base_sentence}\n\n{stance}"
    else:
        judge_text = (
            f"A 1-year 20-trading-day historical win rate could not be calculated "
            f"from the available price history ({RELIANCE_LINK}, {NIFTY_LINK}). "
            f"Even considering {evidence_note}, there is not enough baseline "
            f"history to estimate outperformance with confidence—so the outlook "
            f"remains **uncertain (roughly a coin flip)**."
        )

    return {
        "bullish": "\n".join(bullish_points),
        "bearish": "\n".join(bearish_points),
        "skeptical": "\n".join(skeptical_points),
        "judge": judge_text,
        "mode": "fallback",
    }


def _generate_with_gemini(m: dict, api_key: str) -> dict:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    response_schema = {
        "type": "OBJECT",
        "properties": {
            "bullish": {"type": "STRING"},
            "bearish": {"type": "STRING"},
            "skeptical": {"type": "STRING"},
            "judge": {"type": "STRING"},
        },
        "required": ["bullish", "bearish", "skeptical", "judge"],
    }

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=_build_prompt(m),
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=response_schema,
            temperature=0.2,
        ),
    )

    data = json.loads(response.text)
    required_roles = ("bullish", "bearish", "skeptical", "judge")
    if not all(
        isinstance(data.get(role), str) and data[role].strip()
        for role in required_roles
    ):
        raise ValueError("Incomplete structured debate returned by Gemini.")

    return {
        "bullish": data["bullish"].strip(),
        "bearish": data["bearish"].strip(),
        "skeptical": data["skeptical"].strip(),
        "judge": data["judge"].strip(),
        "mode": "gemini",
    }


def generate_ai_debate(metrics: dict) -> dict:
    """Build a 4-agent debate grounded strictly in verified evidence & market data.

    Never accepts or uses unverified user headlines.
    Uses Gemini 2.5 Flash when GEMINI_API_KEY is available and falls back
    deterministically on missing keys or API errors.
    """
    clean_metrics = _sanitize_metrics(metrics)
    api_key = _get_gemini_api_key()

    if api_key:
        try:
            return _generate_with_gemini(clean_metrics, api_key)
        except Exception:
            pass

    return _build_fallback_debate(clean_metrics)
