"""
backtest.py
-----------
Simple backtesting module.
Simulates applying the scanner criteria on historical data and measures
forward returns at 1M, 3M, and 6M horizons.
"""

import pandas as pd
import numpy as np
from indicators import (
    compute_rsi, rsi_trending_up,
    compute_ema, ema_trending_up,
    volume_spike_pct, week52_stats,
    compute_score,
)


def _check_conditions_at(df: pd.DataFrame, idx: int) -> dict:
    """Apply scanner conditions to df up to row `idx` (walk-forward)."""
    window = df.iloc[: idx + 1]
    if len(window) < 60:
        return {}

    close = window["Close"]
    volume = window["Volume"]

    rsi_s = compute_rsi(close, 14)
    ema20 = compute_ema(close, 20)

    stats52 = week52_stats(close)
    current_rsi = rsi_s.iloc[-1]
    vol_spike = volume_spike_pct(volume, 20)
    current_price = close.iloc[-1]
    price_5d_ago = close.iloc[-6] if len(close) >= 6 else close.iloc[0]

    return {
        "near_52w_low": stats52["pct_above_low"] <= 15.0,
        "rsi_reversal": (current_rsi < 35) and rsi_trending_up(rsi_s, 5),
        "volume_spike": vol_spike > 100,
        "ema_crossover": (current_price > ema20.iloc[-1]) and ema_trending_up(ema20, 5),
        "price_reversal": current_price > price_5d_ago,
    }


def backtest_single(df: pd.DataFrame, min_score: int = 6) -> pd.DataFrame:
    """
    Walk forward through `df` and record entry signals + forward returns.

    Returns a DataFrame with columns:
        Entry Date, Entry Price, Score,
        Return_1M%, Return_3M%, Return_6M%
    """
    records = []
    n = len(df)

    step = 5  # check every 5 days to save time
    for idx in range(60, n - 126, step):
        conds = _check_conditions_at(df, idx)
        if not conds:
            continue
        score = compute_score(conds)
        if score < min_score:
            continue

        entry_price = df["Close"].iloc[idx]
        entry_date = df.index[idx]

        def fwd_ret(days):
            target_idx = idx + days
            if target_idx >= n:
                return np.nan
            return round(
                (df["Close"].iloc[target_idx] - entry_price) / entry_price * 100, 2
            )

        records.append(
            {
                "Entry Date": entry_date,
                "Entry Price": round(entry_price, 2),
                "Score": score,
                "Return_1M%": fwd_ret(21),
                "Return_3M%": fwd_ret(63),
                "Return_6M%": fwd_ret(126),
            }
        )

    return pd.DataFrame(records)


def backtest_summary(bt_df: pd.DataFrame) -> dict:
    """Compute aggregate statistics from backtest results."""
    if bt_df.empty:
        return {}

    def stats(col):
        s = bt_df[col].dropna()
        if s.empty:
            return {}
        return {
            "mean": round(s.mean(), 2),
            "median": round(s.median(), 2),
            "win_rate": round((s > 0).mean() * 100, 1),
            "best": round(s.max(), 2),
            "worst": round(s.min(), 2),
            "count": len(s),
        }

    return {
        "total_signals": len(bt_df),
        "1M": stats("Return_1M%"),
        "3M": stats("Return_3M%"),
        "6M": stats("Return_6M%"),
    }
