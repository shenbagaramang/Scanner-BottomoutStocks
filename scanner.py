"""
scanner.py
----------
Core scanning engine. Applies all technical filters to a universe of stocks
and returns a DataFrame of candidates ranked by Potential Score.
"""

import pandas as pd
import numpy as np
from typing import Optional

from indicators import (
    compute_rsi, rsi_trending_up,
    compute_ema, ema_trending_up,
    volume_spike_pct, week52_stats,
    compute_score, score_label,
)
from patterns import detect_patterns
from data_fetcher import get_ticker_info, market_cap_label, SECTOR_MAP


# ── Per-stock analysis ────────────────────────────────────────────────────────

def analyze_stock(symbol: str, df: pd.DataFrame) -> Optional[dict]:
    """
    Apply all technical filters to one stock.

    Parameters
    ----------
    symbol : yfinance ticker string (e.g. "RELIANCE.NS")
    df     : OHLCV DataFrame (1 year of daily data)

    Returns
    -------
    dict of metrics if stock passes any meaningful filter, else None.
    """
    if df is None or len(df) < 60:
        return None

    close = df["Close"]
    high = df["High"]
    low = df["Low"]
    volume = df["Volume"]

    try:
        # ── Price & 52-week stats ─────────────────────────────────────────────
        current_price = close.iloc[-1]
        stats52 = week52_stats(close)
        pct_above_low = stats52["pct_above_low"]

        # ── RSI ───────────────────────────────────────────────────────────────
        rsi_series = compute_rsi(close, 14)
        current_rsi = rsi_series.iloc[-1]
        rsi_up = rsi_trending_up(rsi_series, 5)

        # ── EMA ───────────────────────────────────────────────────────────────
        ema20 = compute_ema(close, 20)
        ema50 = compute_ema(close, 50)
        current_ema20 = ema20.iloc[-1]
        current_ema50 = ema50.iloc[-1]
        ema20_up = ema_trending_up(ema20, 5)

        # ── Volume ────────────────────────────────────────────────────────────
        vol_spike = volume_spike_pct(volume, 20)
        avg_vol_20 = volume.iloc[-21:-1].mean()

        # ── Price reversal (current > 5 days ago) ─────────────────────────────
        price_5d_ago = close.iloc[-6] if len(close) >= 6 else close.iloc[0]
        price_rev = current_price > price_5d_ago

        # ── Pattern detection ─────────────────────────────────────────────────
        patterns = detect_patterns(close)

        # ── Condition flags ───────────────────────────────────────────────────
        near_52w_low = pct_above_low <= 15.0
        rsi_reversal = (current_rsi < 35) and rsi_up
        vol_spike_flag = vol_spike > 100  # today's vol > 2× avg
        ema_crossover = (current_price > current_ema20) and ema20_up
        price_reversal = price_rev

        # ── Score ─────────────────────────────────────────────────────────────
        condition_dict = {
            "near_52w_low": near_52w_low,
            "rsi_reversal": rsi_reversal,
            "volume_spike": vol_spike_flag,
            "ema_crossover": ema_crossover,
            "price_reversal": price_reversal,
        }
        score = compute_score(condition_dict)

        # ── Metadata ──────────────────────────────────────────────────────────
        base = symbol.replace(".NS", "").replace(".BO", "")
        exchange = "NSE" if symbol.endswith(".NS") else "BSE"
        sector = SECTOR_MAP.get(base, "Unknown")

        # Pattern bonus string
        detected_patterns = []
        if patterns["double_bottom"]:
            detected_patterns.append("Double Bottom")
        if patterns["rounded_bottom"]:
            detected_patterns.append("Rounded Bottom")
        if patterns["inv_head_shoulders"]:
            detected_patterns.append("Inv H&S")
        pattern_str = ", ".join(detected_patterns) if detected_patterns else "—"

        return {
            "Symbol": symbol,
            "Name": base,
            "Exchange": exchange,
            "Sector": sector,
            "Current Price": round(current_price, 2),
            "52W Low": stats52["low_52w"],
            "52W High": stats52["high_52w"],
            "% From 52W Low": pct_above_low,
            "RSI(14)": round(current_rsi, 1),
            "RSI Trending Up": rsi_up,
            "Volume Spike %": round(vol_spike, 1),
            "Avg Volume (20D)": int(avg_vol_20),
            "EMA 20": round(current_ema20, 2),
            "EMA 50": round(current_ema50, 2),
            "EMA 20 Trending Up": ema20_up,
            "Price Reversal": price_reversal,
            "Near 52W Low": near_52w_low,
            "RSI Reversal": rsi_reversal,
            "Volume Spike": vol_spike_flag,
            "EMA Crossover": ema_crossover,
            "Patterns": pattern_str,
            "Score": score,
            "Signal": score_label(score),
        }

    except Exception as e:
        return None


# ── Batch scanner ─────────────────────────────────────────────────────────────

def scan_stocks(
    stock_data: dict[str, pd.DataFrame],
    min_score: int = 0,
    progress_callback=None,
) -> pd.DataFrame:
    """
    Scan all stocks in stock_data and return filtered results.

    Parameters
    ----------
    stock_data       : dict of {ticker: DataFrame}
    min_score        : minimum score to include in results
    progress_callback: optional callable(done, total)

    Returns
    -------
    pd.DataFrame of results sorted by Score descending
    """
    results = []
    total = len(stock_data)

    for i, (sym, df) in enumerate(stock_data.items()):
        record = analyze_stock(sym, df)
        if record and record["Score"] >= min_score:
            results.append(record)

        if progress_callback:
            progress_callback(i + 1, total)

    if not results:
        return pd.DataFrame()

    out = pd.DataFrame(results)
    out.sort_values("Score", ascending=False, inplace=True)
    out.reset_index(drop=True, inplace=True)
    return out


# ── Filters ───────────────────────────────────────────────────────────────────

def apply_filters(
    df: pd.DataFrame,
    sectors: Optional[list] = None,
    price_min: float = 0,
    price_max: float = float("inf"),
    min_score: int = 0,
) -> pd.DataFrame:
    """Apply UI filters to already-scanned result DataFrame."""
    filtered = df.copy()

    if sectors:
        filtered = filtered[filtered["Sector"].isin(sectors)]

    filtered = filtered[
        (filtered["Current Price"] >= price_min)
        & (filtered["Current Price"] <= price_max)
    ]

    filtered = filtered[filtered["Score"] >= min_score]

    return filtered.reset_index(drop=True)
