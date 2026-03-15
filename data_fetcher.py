"""
data_fetcher.py
---------------
Handles fetching of NSE and BSE stock lists and historical OHLCV data
using yfinance. Includes caching to avoid redundant API calls.
"""

import yfinance as yf
import pandas as pd
import numpy as np
import requests
import time
import os
import json
from datetime import datetime, timedelta

# ── Cache directory ───────────────────────────────────────────────────────────
CACHE_DIR = os.path.join(os.path.dirname(__file__), ".cache")
os.makedirs(CACHE_DIR, exist_ok=True)

# ── Known NSE large/mid-cap symbols (curated list for reliability) ────────────
NSE_SYMBOLS_CORE = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "HINDUNILVR", "ITC",
    "SBIN", "BHARTIARTL", "KOTAKBANK", "LT", "AXISBANK", "ASIANPAINT", "MARUTI",
    "TITAN", "SUNPHARMA", "ULTRACEMCO", "BAJFINANCE", "NESTLEIND", "WIPRO",
    "HCLTECH", "POWERGRID", "NTPC", "ONGC", "COALINDIA", "TECHM", "TATAMOTORS",
    "TATASTEEL", "ADANIENT", "ADANIPORTS", "JSWSTEEL", "HINDALCO", "GRASIM",
    "BAJAJFINSV", "DIVISLAB", "DRREDDY", "CIPLA", "APOLLOHOSP", "EICHERMOT",
    "BPCL", "SHREECEM", "SBILIFE", "HDFCLIFE", "INDUSINDBK", "M&M",
    "BRITANNIA", "TATACONSUM", "HEROMOTOCO", "BAJAJ-AUTO", "UPL",
    # Mid-cap additions
    "MUTHOOTFIN", "CHOLAFIN", "PAGEIND", "TORNTPHARM", "LUPIN", "AUROPHARMA",
    "BIOCON", "IPCALAB", "ALKEM", "CADILAHC", "GLENMARK", "ABBOTINDIA",
    "PFC", "RECLTD", "IRFC", "HUDCO", "CANBK", "BANKBARODA", "PNB", "UNIONBANK",
    "FEDERALBNK", "IDFCFIRSTB", "BANDHANBNK", "AUBANK", "CUB",
    "TATAPOWER", "ADANITRANS", "TORNTPOWER", "CESC", "NHPC", "SJVN",
    "VEDL", "NMDC", "SAIL", "JINDALSTEL", "TATACHEM", "PIDILITIND",
    "BERGEPAINT", "KANSAINER", "AKZOINDIA", "ASTRAL", "POLYPLEX",
    "VOLTAS", "WHIRLPOOL", "HAVELLS", "CROMPTON", "ORIENTELEC",
    "ZOMATO", "NYKAA", "PAYTM", "POLICYBZR", "IRCTC", "RAILTEL",
    "DMART", "TRENT", "SHOPERSTOP", "VMART", "ABFRL",
    "JUBLFOOD", "DEVYANI", "WESTLIFE", "SAPPHIRE", "BARBEQUE",
    "AAPL", "INDIGOPNTS", "INDIGO", "SPICEJET", "IRBE",
    "PIIND", "RALLIS", "BAYER", "SUMICHEM",
    "CGPOWER", "ABB", "SIEMENS", "BHEL", "THERMAX", "GRINDWELL",
    "MCDOWELL-N", "RADICO", "GLOBUSSPR", "VBL", "VARUNBEV",
    "METROPOLIS", "DRLALUPATH", "VIJAYADIAG", "KRSNAA",
    "COFORGE", "MPHASIS", "LTIM", "PERSISTENT", "KPITTECH", "TATAELXSI",
    "ZENSARTECH", "MASTEK", "SONATSOFTW",
    "SUNTV", "ZEEL", "PVR", "INOXLEISUR",
    "OBEROIRLTY", "DLF", "GODREJPROP", "PRESTIGE", "BRIGADE",
    "ATUL", "DEEPAKNTR", "TATACHEM", "GNFC", "COROMANDEL",
    "MARICO", "DABUR", "EMAMILTD", "JYOTHYLAB", "GILLETTE",
    "ESCORTS", "TIINDIA", "MOTHERSON", "BOSCHLTD", "EXIDEIND",
    "HDFCAMC", "NIPPONLIFE", "ICICIGI", "NIACL", "GODIGIT",
]

BSE_SYMBOLS_CORE = [
    "RPOWER", "SUZLON", "IDEA", "YESBANK", "DHFL", "JPASSOCIAT",
    "GMRINFRA", "JPPOWER", "IBULHSGFIN", "SAREGAMA", "MTNL",
    "RTNPOWER", "GTPL", "HFCL", "SMSPHARMA", "PENIND",
    "QUICKHEAL", "NAZARA", "TANLA", "ROUTE", "LATENTVIEW",
    "HAPPYFORGE", "WELCORP", "RATNAMANI", "IFCI", "MMTC",
]

SECTOR_MAP = {
    "RELIANCE": "Energy", "ONGC": "Energy", "BPCL": "Energy", "TATAPOWER": "Energy",
    "NTPC": "Energy", "POWERGRID": "Energy", "ADANITRANS": "Energy",
    "TCS": "IT", "INFY": "IT", "WIPRO": "IT", "HCLTECH": "IT", "TECHM": "IT",
    "COFORGE": "IT", "MPHASIS": "IT", "LTIM": "IT", "PERSISTENT": "IT",
    "KPITTECH": "IT", "TATAELXSI": "IT",
    "HDFCBANK": "Banking", "ICICIBANK": "Banking", "SBIN": "Banking",
    "KOTAKBANK": "Banking", "AXISBANK": "Banking", "INDUSINDBK": "Banking",
    "BAJFINANCE": "NBFC", "BAJAJFINSV": "NBFC", "MUTHOOTFIN": "NBFC",
    "CHOLAFIN": "NBFC", "PFC": "NBFC", "RECLTD": "NBFC",
    "SUNPHARMA": "Pharma", "DRREDDY": "Pharma", "CIPLA": "Pharma",
    "DIVISLAB": "Pharma", "LUPIN": "Pharma", "AUROPHARMA": "Pharma",
    "MARUTI": "Auto", "TATAMOTORS": "Auto", "M&M": "Auto",
    "BAJAJ-AUTO": "Auto", "HEROMOTOCO": "Auto", "EICHERMOT": "Auto",
    "HINDUNILVR": "FMCG", "ITC": "FMCG", "NESTLEIND": "FMCG",
    "BRITANNIA": "FMCG", "MARICO": "FMCG", "DABUR": "FMCG",
    "ASIANPAINT": "Paints", "BERGEPAINT": "Paints", "KANSAINER": "Paints",
    "TATASTEEL": "Metals", "JSWSTEEL": "Metals", "HINDALCO": "Metals",
    "SAIL": "Metals", "VEDL": "Metals", "NMDC": "Metals",
    "LT": "Capital Goods", "SIEMENS": "Capital Goods", "ABB": "Capital Goods",
    "BHEL": "Capital Goods", "CGPOWER": "Capital Goods",
    "ULTRACEMCO": "Cement", "SHREECEM": "Cement", "GRASIM": "Cement",
    "DLF": "Real Estate", "OBEROIRLTY": "Real Estate", "GODREJPROP": "Real Estate",
    "TITAN": "Consumer", "TATACONSUM": "Consumer", "VOLTAS": "Consumer",
    "ZOMATO": "Internet", "NYKAA": "Internet", "PAYTM": "Internet",
    "IRCTC": "Travel", "INDIGO": "Travel",
    "APOLLOHOSP": "Healthcare", "METROPOLIS": "Healthcare",
}


def _cache_path(key: str) -> str:
    return os.path.join(CACHE_DIR, f"{key}.json")


def _is_cache_valid(path: str, max_age_hours: int = 6) -> bool:
    if not os.path.exists(path):
        return False
    mtime = datetime.fromtimestamp(os.path.getmtime(path))
    return datetime.now() - mtime < timedelta(hours=max_age_hours)


def get_nse_symbols() -> list[str]:
    """Return list of NSE ticker symbols (yfinance format: SYMBOL.NS)."""
    return [f"{s}.NS" for s in NSE_SYMBOLS_CORE]


def get_bse_symbols() -> list[str]:
    """Return list of BSE ticker symbols (yfinance format: SYMBOL.BO)."""
    return [f"{s}.BO" for s in BSE_SYMBOLS_CORE]


def get_all_symbols(market: str = "NSE") -> list[str]:
    """Get combined symbol list based on market selection."""
    if market == "NSE":
        return get_nse_symbols()
    elif market == "BSE":
        return get_bse_symbols()
    else:  # Both
        return get_nse_symbols() + get_bse_symbols()


def fetch_stock_data(
    symbols: list[str],
    period: str = "1y",
    progress_callback=None,
) -> dict[str, pd.DataFrame]:
    """
    Fetch OHLCV data for a list of yfinance ticker symbols.

    Parameters
    ----------
    symbols      : list of yfinance tickers, e.g. ["RELIANCE.NS", "TCS.NS"]
    period       : yfinance period string ("1y", "2y", etc.)
    progress_callback : optional callable(done, total) for UI progress

    Returns
    -------
    dict mapping ticker -> DataFrame with columns [Open,High,Low,Close,Volume]
    """
    results: dict[str, pd.DataFrame] = {}
    total = len(symbols)

    for i, sym in enumerate(symbols):
        try:
            ticker = yf.Ticker(sym)
            df = ticker.history(period=period, auto_adjust=True)
            if df.empty or len(df) < 60:
                continue
            df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
            df.index = pd.to_datetime(df.index)
            df.dropna(inplace=True)
            results[sym] = df
        except Exception:
            pass

        if progress_callback:
            progress_callback(i + 1, total)

        # polite rate-limiting
        if i % 10 == 9:
            time.sleep(0.3)

    return results


def fetch_single_stock(symbol: str, period: str = "1y") -> pd.DataFrame | None:
    """Fetch data for a single ticker; returns None on failure."""
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period, auto_adjust=True)
        if df.empty:
            return None
        return df[["Open", "High", "Low", "Close", "Volume"]].copy()
    except Exception:
        return None


def get_ticker_info(symbol: str) -> dict:
    """Return basic info dict for a ticker (market cap, sector, etc.)."""
    try:
        info = yf.Ticker(symbol).fast_info
        base = symbol.replace(".NS", "").replace(".BO", "")
        return {
            "sector": SECTOR_MAP.get(base, info.get("sector", "Unknown") if hasattr(info, "get") else "Unknown"),
            "market_cap": getattr(info, "market_cap", None),
        }
    except Exception:
        base = symbol.replace(".NS", "").replace(".BO", "")
        return {"sector": SECTOR_MAP.get(base, "Unknown"), "market_cap": None}


def market_cap_label(cap: float | None) -> str:
    """Convert market cap float to human label."""
    if cap is None:
        return "Unknown"
    if cap >= 2e12:
        return "Large Cap"
    if cap >= 5e11:
        return "Mid Cap"
    return "Small Cap"
