"""
patterns.py
-----------
Basic chart pattern detection for reversal signals:
  - Double Bottom
  - Rounded Bottom
  - Inverse Head & Shoulders
"""

import numpy as np
import pandas as pd
from scipy.signal import argrelextrema


def _local_minima(close: np.ndarray, order: int = 10) -> np.ndarray:
    """Return indices of local minima."""
    return argrelextrema(close, np.less_equal, order=order)[0]


def _local_maxima(close: np.ndarray, order: int = 10) -> np.ndarray:
    """Return indices of local maxima."""
    return argrelextrema(close, np.greater_equal, order=order)[0]


# ── Double Bottom ─────────────────────────────────────────────────────────────

def detect_double_bottom(
    close: pd.Series,
    tolerance: float = 0.04,
    min_gap: int = 10,
    lookback: int = 120,
) -> bool:
    """
    Detect a Double Bottom pattern in the last `lookback` bars.

    Conditions:
      1. Two local minima at similar price levels (within `tolerance`).
      2. At least `min_gap` bars apart.
      3. Second bottom is within the last 30 bars (recent).
    """
    arr = close.iloc[-lookback:].values
    minima = _local_minima(arr, order=5)

    if len(minima) < 2:
        return False

    for i in range(len(minima) - 1):
        for j in range(i + 1, len(minima)):
            idx1, idx2 = minima[i], minima[j]
            if idx2 - idx1 < min_gap:
                continue
            p1, p2 = arr[idx1], arr[idx2]
            if p1 == 0:
                continue
            diff = abs(p1 - p2) / p1
            # second bottom must be recent
            if diff <= tolerance and (len(arr) - idx2) <= 30:
                return True
    return False


# ── Rounded Bottom ────────────────────────────────────────────────────────────

def detect_rounded_bottom(
    close: pd.Series,
    lookback: int = 90,
    poly_degree: int = 2,
    r2_threshold: float = 0.80,
) -> bool:
    """
    Detect a Rounded Bottom (saucer) pattern.

    Fits a degree-2 polynomial to the last `lookback` bars.
    A concave-up fit (positive leading coefficient) with high R²
    suggests a rounded bottom formation.
    """
    arr = close.iloc[-lookback:].values
    x = np.arange(len(arr))

    coeffs = np.polyfit(x, arr, poly_degree)
    fitted = np.polyval(coeffs, x)

    # R² of the polynomial fit
    ss_res = np.sum((arr - fitted) ** 2)
    ss_tot = np.sum((arr - arr.mean()) ** 2)
    r2 = 1 - ss_res / ss_tot if ss_tot != 0 else 0

    # Concave-up: positive leading coefficient
    return coeffs[0] > 0 and r2 >= r2_threshold


# ── Inverse Head & Shoulders ──────────────────────────────────────────────────

def detect_inverse_head_and_shoulders(
    close: pd.Series,
    tolerance: float = 0.05,
    lookback: int = 150,
) -> bool:
    """
    Detect an Inverse Head & Shoulders pattern.

    Looks for three local minima where:
      - The middle one (Head) is lower than the two Shoulders.
      - The two Shoulders are at similar levels (within tolerance).
      - The pattern is within the last `lookback` bars.
      - Recent price is above the "neckline" (avg of the two peaks between troughs).
    """
    arr = close.iloc[-lookback:].values
    minima = _local_minima(arr, order=5)
    maxima = _local_maxima(arr, order=5)

    if len(minima) < 3:
        return False

    # Try all combinations of 3 consecutive minima
    for i in range(len(minima) - 2):
        ls_idx = minima[i]
        h_idx = minima[i + 1]
        rs_idx = minima[i + 2]

        ls, head, rs = arr[ls_idx], arr[h_idx], arr[rs_idx]

        # Head must be lower than both shoulders
        if not (head < ls and head < rs):
            continue

        # Shoulders at similar level
        shoulder_diff = abs(ls - rs) / ((ls + rs) / 2) if (ls + rs) > 0 else 1
        if shoulder_diff > tolerance:
            continue

        # Find neckline: peaks between ls-h and h-rs
        peaks_between = maxima[(maxima > ls_idx) & (maxima < rs_idx)]
        if len(peaks_between) < 2:
            continue

        neckline = arr[peaks_between].mean()
        current_price = arr[-1]

        # Price has broken above neckline recently
        if current_price > neckline and (len(arr) - rs_idx) <= 25:
            return True

    return False


# ── Combined pattern scan ─────────────────────────────────────────────────────

def detect_patterns(close: pd.Series) -> dict:
    """
    Run all pattern detectors on the given close series.

    Returns a dict:
      {
        "double_bottom": bool,
        "rounded_bottom": bool,
        "inv_head_shoulders": bool,
        "any_pattern": bool,
      }
    """
    if len(close) < 60:
        return {
            "double_bottom": False,
            "rounded_bottom": False,
            "inv_head_shoulders": False,
            "any_pattern": False,
        }

    db = detect_double_bottom(close)
    rb = detect_rounded_bottom(close)
    ihs = detect_inverse_head_and_shoulders(close)

    return {
        "double_bottom": db,
        "rounded_bottom": rb,
        "inv_head_shoulders": ihs,
        "any_pattern": db or rb or ihs,
    }
