"""
indicators.py
-------------
Pure-Python / NumPy / pandas implementations of all technical indicators
used by the scanner. No external TA library required.
"""

import numpy as np
import pandas as pd


# ── RSI ───────────────────────────────────────────────────────────────────────

def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's RSI."""
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi


def rsi_trending_up(rsi: pd.Series, lookback: int = 5) -> bool:
    """True if RSI slope over last `lookback` bars is positive."""
    if len(rsi.dropna()) < lookback:
        return False
    recent = rsi.dropna().iloc[-lookback:]
    slope = np.polyfit(range(len(recent)), recent.values, 1)[0]
    return slope > 0


# ── EMA ───────────────────────────────────────────────────────────────────────

def compute_ema(close: pd.Series, period: int) -> pd.Series:
    """Exponential Moving Average."""
    return close.ewm(span=period, adjust=False).mean()


def ema_trending_up(ema: pd.Series, lookback: int = 5) -> bool:
    """True if EMA slope over last `lookback` bars is positive."""
    if len(ema.dropna()) < lookback:
        return False
    recent = ema.dropna().iloc[-lookback:]
    slope = np.polyfit(range(len(recent)), recent.values, 1)[0]
    return slope > 0


# ── SMA ───────────────────────────────────────────────────────────────────────

def compute_sma(close: pd.Series, period: int) -> pd.Series:
    return close.rolling(window=period).mean()


# ── Volume ────────────────────────────────────────────────────────────────────

def volume_spike_pct(volume: pd.Series, avg_window: int = 20) -> float:
    """
    Returns % spike of today's volume vs 20-day average.
    Positive means today's volume is above average.
    """
    avg = volume.iloc[-avg_window - 1 : -1].mean()
    if avg == 0 or np.isnan(avg):
        return 0.0
    today_vol = volume.iloc[-1]
    return ((today_vol - avg) / avg) * 100


# ── 52-Week metrics ───────────────────────────────────────────────────────────

def week52_stats(close: pd.Series) -> dict:
    """Returns 52-week high, low, and % above low for the latest close."""
    window = close.iloc[-252:] if len(close) >= 252 else close
    high52 = window.max()
    low52 = window.min()
    current = close.iloc[-1]
    pct_above_low = ((current - low52) / low52) * 100 if low52 > 0 else 0
    pct_below_high = ((high52 - current) / high52) * 100 if high52 > 0 else 0
    return {
        "high_52w": round(high52, 2),
        "low_52w": round(low52, 2),
        "pct_above_low": round(pct_above_low, 2),
        "pct_below_high": round(pct_below_high, 2),
    }


# ── MACD ─────────────────────────────────────────────────────────────────────

def compute_macd(close: pd.Series, fast=12, slow=26, signal=9):
    """Returns (macd_line, signal_line, histogram) as pd.Series."""
    ema_fast = compute_ema(close, fast)
    ema_slow = compute_ema(close, slow)
    macd_line = ema_fast - ema_slow
    signal_line = compute_ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


# ── Bollinger Bands ───────────────────────────────────────────────────────────

def compute_bollinger(close: pd.Series, period=20, std_dev=2):
    """Returns (upper, middle, lower) bands."""
    middle = compute_sma(close, period)
    std = close.rolling(window=period).std()
    upper = middle + std_dev * std
    lower = middle - std_dev * std
    return upper, middle, lower


# ── ATR ───────────────────────────────────────────────────────────────────────

def compute_atr(high: pd.Series, low: pd.Series, close: pd.Series, period=14) -> pd.Series:
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False).mean()


# ── Scoring engine ────────────────────────────────────────────────────────────

def compute_score(row: dict) -> int:
    """
    Compute a 0-10 score based on 5 conditions (each worth 2 points).
    row must have keys: near_52w_low, rsi_reversal, volume_spike,
                        ema_crossover, price_reversal
    """
    score = 0
    if row.get("near_52w_low"):
        score += 2
    if row.get("rsi_reversal"):
        score += 2
    if row.get("volume_spike"):
        score += 2
    if row.get("ema_crossover"):
        score += 2
    if row.get("price_reversal"):
        score += 2
    return score


def score_label(score: int) -> str:
    if score >= 8:
        return "🔥 STRONG BUY"
    if score >= 6:
        return "⚡ POTENTIAL BOTTOM REVERSAL"
    if score >= 4:
        return "👀 WATCH"
    return "⬜ NEUTRAL"
