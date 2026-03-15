"""
app.py
------
NSE / BSE Bottom Stock Scanner – Streamlit Dashboard
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import io
import time
from datetime import datetime

# ── Local modules ─────────────────────────────────────────────────────────────
from data_fetcher import (
    get_all_symbols, fetch_stock_data, fetch_single_stock,
    get_ticker_info, market_cap_label, SECTOR_MAP,
)
from scanner import scan_stocks, apply_filters
from indicators import compute_rsi, compute_ema, compute_sma
from alerts import send_email_alert, send_telegram_alert
from backtest import backtest_single, backtest_summary

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Bottom Stock Scanner",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  /* Main background */
  .stApp { background: #0d0d1a; color: #e0e0f0; }

  /* Sidebar */
  [data-testid="stSidebar"] { background: #11112a; border-right: 1px solid #1e1e4a; }

  /* Headers */
  h1, h2, h3 { color: #7eb8f7 !important; }

  /* Metric cards */
  [data-testid="stMetric"] {
    background: #16163a;
    border: 1px solid #2a2a5a;
    border-radius: 8px;
    padding: 12px;
  }

  /* Score badge */
  .score-badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 20px;
    font-weight: bold;
    font-size: 13px;
  }
  .badge-strong   { background: #ff4d4d22; color: #ff6b6b; border: 1px solid #ff4d4d; }
  .badge-reversal { background: #ffd70022; color: #ffd700; border: 1px solid #ffd700; }
  .badge-watch    { background: #00bcd422; color: #00bcd4; border: 1px solid #00bcd4; }
  .badge-neutral  { background: #55555522; color: #888;    border: 1px solid #555; }

  /* Data table */
  .dataframe thead tr th {
    background: #1a1a3e !important;
    color: #7eb8f7 !important;
  }
  .dataframe tbody tr:hover { background: #1e1e4a !important; }

  /* Buttons */
  .stButton > button {
    background: linear-gradient(135deg, #1e3a5f, #0d6efd);
    color: white;
    border: none;
    border-radius: 6px;
    font-weight: bold;
  }
  .stButton > button:hover {
    background: linear-gradient(135deg, #0d6efd, #1e3a5f);
    transform: translateY(-1px);
    box-shadow: 0 4px 15px rgba(13, 110, 253, 0.4);
  }

  /* Progress bar */
  .stProgress > div > div { background: #0d6efd; }
</style>
""", unsafe_allow_html=True)


# ── Session state ─────────────────────────────────────────────────────────────
if "scan_results" not in st.session_state:
    st.session_state.scan_results = pd.DataFrame()
if "raw_data" not in st.session_state:
    st.session_state.raw_data = {}
if "last_scan_time" not in st.session_state:
    st.session_state.last_scan_time = None


# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════

with st.sidebar:
    st.markdown("## ⚙️ Scanner Settings")
    st.markdown("---")

    # Market selection
    market = st.selectbox("📊 Market", ["NSE", "BSE", "Both"])

    # Score threshold
    min_score = st.slider("Minimum Score", 0, 10, 4, 1)

    # Price range
    st.markdown("**💰 Price Range (₹)**")
    col1, col2 = st.columns(2)
    with col1:
        price_min = st.number_input("Min", value=0, min_value=0, step=10)
    with col2:
        price_max = st.number_input("Max", value=50000, min_value=1, step=100)

    # Sector filter
    all_sectors = sorted(set(SECTOR_MAP.values()))
    selected_sectors = st.multiselect(
        "🏭 Sectors (blank = all)", all_sectors, default=[]
    )

    # Limit for faster scanning
    max_stocks = st.selectbox(
        "Max Stocks to Scan",
        [50, 100, 150, 200, "All"],
        index=1,
    )

    st.markdown("---")
    st.markdown("## 🔔 Alerts")
    enable_email = st.checkbox("Email Alerts")
    if enable_email:
        email_to = st.text_input("To Email")
        email_from = st.text_input("From Email (Gmail)")
        email_pass = st.text_input("App Password", type="password")

    enable_tg = st.checkbox("Telegram Alerts")
    if enable_tg:
        tg_token = st.text_input("Bot Token", type="password")
        tg_chat = st.text_input("Chat ID")

    st.markdown("---")
    if st.session_state.last_scan_time:
        st.caption(f"Last scan: {st.session_state.last_scan_time.strftime('%d %b %Y %H:%M')}")


# ══════════════════════════════════════════════════════════════════════════════
# MAIN CONTENT
# ══════════════════════════════════════════════════════════════════════════════

st.markdown("""
<div style="text-align:center;padding:10px 0 20px">
  <h1 style="font-size:2.4rem;margin-bottom:4px">
    📈 NSE / BSE Bottom Stock Scanner
  </h1>
  <p style="color:#7eb8f7;font-size:1rem">
    Identify potential bottom-reversal stocks using multi-factor technical analysis
  </p>
</div>
""", unsafe_allow_html=True)

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab_scan, tab_chart, tab_backtest, tab_about = st.tabs(
    ["🔍 Scanner", "📊 Chart View", "🧪 Backtest", "ℹ️ About"]
)

# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 – SCANNER
# ══════════════════════════════════════════════════════════════════════════════

with tab_scan:
    col_btn, col_status = st.columns([2, 5])

    with col_btn:
        scan_clicked = st.button("🚀 Scan Market", use_container_width=True)

    with col_status:
        status_placeholder = st.empty()

    progress_bar = st.empty()

    if scan_clicked:
        # ── Fetch symbols ──────────────────────────────────────────────────────
        all_syms = get_all_symbols(market)
        if max_stocks != "All":
            all_syms = all_syms[:int(max_stocks)]

        status_placeholder.info(f"⏳ Fetching data for {len(all_syms)} stocks…")
        progress = progress_bar.progress(0)

        raw_data = {}

        def fetch_cb(done, total):
            progress.progress(done / total)

        raw_data = fetch_stock_data(all_syms, period="1y", progress_callback=fetch_cb)
        status_placeholder.info(f"🔬 Analyzing {len(raw_data)} stocks with valid data…")

        def scan_cb(done, total):
            progress.progress(done / total)

        results = scan_stocks(raw_data, min_score=0, progress_callback=scan_cb)

        st.session_state.raw_data = raw_data
        st.session_state.scan_results = results
        st.session_state.last_scan_time = datetime.now()

        progress_bar.empty()
        status_placeholder.success(
            f"✅ Scan complete! {len(results)} candidates found from {len(raw_data)} stocks."
        )

        # ── Send alerts ────────────────────────────────────────────────────────
        if enable_email and email_to and email_from and email_pass:
            ok, msg = send_email_alert(
                results, email_to, email_from, email_pass, min_score=7
            )
            if ok:
                st.success(f"📧 {msg}")
            else:
                st.warning(f"📧 {msg}")

        if enable_tg and tg_token and tg_chat:
            ok, msg = send_telegram_alert(results, tg_token, tg_chat, min_score=7)
            if ok:
                st.success(f"✈️ {msg}")
            else:
                st.warning(f"✈️ {msg}")

    # ── Apply filters & display ────────────────────────────────────────────────
    if not st.session_state.scan_results.empty:
        df = st.session_state.scan_results.copy()

        filtered = apply_filters(
            df,
            sectors=selected_sectors if selected_sectors else None,
            price_min=price_min,
            price_max=price_max,
            min_score=min_score,
        )

        # ── Summary KPIs ───────────────────────────────────────────────────────
        st.markdown("### 📊 Scan Summary")
        total_scanned = len(df)
        strong_buy = len(df[df["Score"] >= 8])
        potential = len(df[(df["Score"] >= 6) & (df["Score"] < 8)])
        watch = len(df[(df["Score"] >= 4) & (df["Score"] < 6)])

        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Total Scanned", total_scanned)
        k2.metric("🔥 Strong Buy", strong_buy)
        k3.metric("⚡ Potential Reversal", potential)
        k4.metric("👀 Watch", watch)
        k5.metric("Filtered Results", len(filtered))

        st.markdown("---")

        if filtered.empty:
            st.warning("No stocks match the current filters. Try lowering the minimum score or broadening filters.")
        else:
            st.markdown(f"### 🏆 Top Candidates ({len(filtered)} stocks)")

            # Sort control
            sort_col = st.selectbox(
                "Sort by",
                ["Score", "% From 52W Low", "RSI(14)", "Volume Spike %", "Current Price"],
                index=0,
            )
            sort_asc = st.checkbox("Ascending", value=False)
            filtered = filtered.sort_values(sort_col, ascending=sort_asc).reset_index(drop=True)

            # ── Display columns ────────────────────────────────────────────────
            display_cols = [
                "Name", "Exchange", "Sector", "Current Price",
                "% From 52W Low", "RSI(14)", "Volume Spike %",
                "EMA 20", "Score", "Signal", "Patterns",
            ]
            show_df = filtered[display_cols].copy()

            # Color-code Signal column
            def color_signal(val):
                if "STRONG" in str(val):
                    return "background-color:#ff4d4d22;color:#ff6b6b;font-weight:bold"
                if "POTENTIAL" in str(val):
                    return "background-color:#ffd70022;color:#ffd700;font-weight:bold"
                if "WATCH" in str(val):
                    return "background-color:#00bcd422;color:#00bcd4"
                return ""

            styled = show_df.style.applymap(color_signal, subset=["Signal"])
            styled = styled.format({
                "Current Price": "₹{:.2f}",
                "% From 52W Low": "{:.1f}%",
                "Volume Spike %": "{:.0f}%",
                "EMA 20": "₹{:.2f}",
            })
            st.dataframe(styled, use_container_width=True, height=450)

            # ── Download ───────────────────────────────────────────────────────
            csv_buf = io.StringIO()
            filtered.to_csv(csv_buf, index=False)
            st.download_button(
                "⬇️ Download CSV",
                data=csv_buf.getvalue(),
                file_name=f"bottom_stocks_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
                mime="text/csv",
            )

            # ── Stock selector for chart tab ───────────────────────────────────
            st.markdown("---")
            st.markdown("**👆 Select a stock to view its chart in the Chart View tab:**")
            stock_names = filtered["Symbol"].tolist()
            selected_sym = st.selectbox("Choose Stock", stock_names)
            if selected_sym:
                st.session_state["selected_stock"] = selected_sym


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 – CHART VIEW
# ══════════════════════════════════════════════════════════════════════════════

with tab_chart:
    st.markdown("### 📊 Interactive Stock Chart")

    # Stock input
    chart_sym = st.session_state.get("selected_stock", "")
    manual_sym = st.text_input(
        "Enter ticker (e.g. RELIANCE.NS or TCS.NS)",
        value=chart_sym,
        placeholder="RELIANCE.NS",
    )

    if manual_sym:
        with st.spinner(f"Loading chart for {manual_sym}…"):
            # Use cached data if available
            df_raw = st.session_state.raw_data.get(manual_sym)
            if df_raw is None:
                df_raw = fetch_single_stock(manual_sym, period="1y")

        if df_raw is None or df_raw.empty:
            st.error(f"Could not fetch data for {manual_sym}. Check the symbol.")
        else:
            close = df_raw["Close"]
            ema20 = compute_ema(close, 20)
            ema50 = compute_ema(close, 50)
            rsi = compute_rsi(close, 14)

            # Build subplot figure
            fig = make_subplots(
                rows=3, cols=1,
                shared_xaxes=True,
                vertical_spacing=0.04,
                row_heights=[0.55, 0.25, 0.20],
                subplot_titles=(
                    f"{manual_sym} – Candlestick + EMAs",
                    "Volume",
                    "RSI (14)",
                ),
            )

            # ── Candlestick ────────────────────────────────────────────────────
            fig.add_trace(
                go.Candlestick(
                    x=df_raw.index,
                    open=df_raw["Open"],
                    high=df_raw["High"],
                    low=df_raw["Low"],
                    close=df_raw["Close"],
                    name="Price",
                    increasing_line_color="#26a69a",
                    decreasing_line_color="#ef5350",
                ),
                row=1, col=1,
            )

            # EMA 20
            fig.add_trace(
                go.Scatter(x=df_raw.index, y=ema20, name="EMA 20",
                           line=dict(color="#ffd700", width=1.5)),
                row=1, col=1,
            )

            # EMA 50
            fig.add_trace(
                go.Scatter(x=df_raw.index, y=ema50, name="EMA 50",
                           line=dict(color="#7eb8f7", width=1.5)),
                row=1, col=1,
            )

            # 52W Low line
            low52 = close.iloc[-252:].min() if len(close) >= 252 else close.min()
            fig.add_hline(
                y=low52, line_dash="dash", line_color="#ff6b6b",
                annotation_text="52W Low", annotation_position="left",
                row=1, col=1,
            )

            # ── Volume bars ────────────────────────────────────────────────────
            colors = [
                "#26a69a" if df_raw["Close"].iloc[i] >= df_raw["Open"].iloc[i] else "#ef5350"
                for i in range(len(df_raw))
            ]
            fig.add_trace(
                go.Bar(
                    x=df_raw.index,
                    y=df_raw["Volume"],
                    name="Volume",
                    marker_color=colors,
                    opacity=0.7,
                ),
                row=2, col=1,
            )

            # 20-day avg volume line
            avg_vol = df_raw["Volume"].rolling(20).mean()
            fig.add_trace(
                go.Scatter(x=df_raw.index, y=avg_vol, name="Avg Vol 20D",
                           line=dict(color="#ffd700", width=1, dash="dot")),
                row=2, col=1,
            )

            # ── RSI ────────────────────────────────────────────────────────────
            fig.add_trace(
                go.Scatter(x=df_raw.index, y=rsi, name="RSI(14)",
                           line=dict(color="#ab87ff", width=1.5)),
                row=3, col=1,
            )
            fig.add_hline(y=70, line_dash="dash", line_color="#ef5350",
                          annotation_text="70", row=3, col=1)
            fig.add_hline(y=30, line_dash="dash", line_color="#26a69a",
                          annotation_text="30", row=3, col=1)

            fig.update_layout(
                height=700,
                paper_bgcolor="#0d0d1a",
                plot_bgcolor="#0d0d1a",
                font=dict(color="#e0e0f0"),
                xaxis_rangeslider_visible=False,
                legend=dict(orientation="h", y=1.02),
                margin=dict(l=40, r=40, t=60, b=30),
            )
            for i in range(1, 4):
                fig.update_xaxes(gridcolor="#1e1e4a", row=i, col=1)
                fig.update_yaxes(gridcolor="#1e1e4a", row=i, col=1)

            st.plotly_chart(fig, use_container_width=True)

            # ── Quick stats ────────────────────────────────────────────────────
            st.markdown("#### Quick Stats")
            cs1, cs2, cs3, cs4 = st.columns(4)
            cs1.metric("Current Price", f"₹{close.iloc[-1]:.2f}")
            cs2.metric("RSI(14)", f"{rsi.iloc[-1]:.1f}")
            cs3.metric("EMA 20", f"₹{ema20.iloc[-1]:.2f}")
            cs4.metric("52W Low", f"₹{low52:.2f}")


# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 – BACKTEST
# ══════════════════════════════════════════════════════════════════════════════

with tab_backtest:
    st.markdown("### 🧪 Strategy Backtest")
    st.markdown(
        "Tests how well the scanner criteria would have performed historically "
        "by measuring forward returns at 1M, 3M, and 6M after each signal."
    )

    bt_sym = st.text_input("Ticker to backtest", placeholder="TCS.NS")
    bt_period = st.selectbox("History period", ["2y", "3y", "5y"], index=1)
    bt_min_score = st.slider("Min score for signal", 4, 9, 6)

    if st.button("▶️ Run Backtest"):
        with st.spinner("Running backtest…"):
            df_bt_raw = fetch_single_stock(bt_sym, period=bt_period)

        if df_bt_raw is None or df_bt_raw.empty:
            st.error("Could not fetch data. Check ticker symbol.")
        else:
            bt_results = backtest_single(df_bt_raw, min_score=bt_min_score)
            summary = backtest_summary(bt_results)

            if bt_results.empty:
                st.warning("No signals found in this period with this score threshold.")
            else:
                st.success(f"Found **{summary['total_signals']}** signals over the backtest period.")

                # Summary metrics
                cols = st.columns(3)
                for ci, horizon in enumerate(["1M", "3M", "6M"]):
                    s = summary.get(horizon, {})
                    with cols[ci]:
                        st.markdown(f"**{horizon} Forward Return**")
                        st.metric("Avg Return", f"{s.get('mean', 0):.1f}%")
                        st.metric("Win Rate", f"{s.get('win_rate', 0):.0f}%")
                        st.metric("Best / Worst", f"{s.get('best', 0):.1f}% / {s.get('worst', 0):.1f}%")

                st.markdown("#### Signal History")
                st.dataframe(bt_results, use_container_width=True)

                # Return distribution chart
                if not bt_results["Return_3M%"].dropna().empty:
                    fig_bt = go.Figure()
                    for h, color in [("Return_1M%", "#7eb8f7"), ("Return_3M%", "#ffd700"), ("Return_6M%", "#26a69a")]:
                        fig_bt.add_trace(go.Histogram(
                            x=bt_results[h].dropna(),
                            name=h,
                            opacity=0.6,
                            marker_color=color,
                            nbinsx=20,
                        ))
                    fig_bt.update_layout(
                        barmode="overlay",
                        title="Return Distribution",
                        paper_bgcolor="#0d0d1a",
                        plot_bgcolor="#0d0d1a",
                        font=dict(color="#e0e0f0"),
                        xaxis_title="Return %",
                        yaxis_title="Count",
                        height=350,
                    )
                    st.plotly_chart(fig_bt, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 4 – ABOUT
# ══════════════════════════════════════════════════════════════════════════════

with tab_about:
    st.markdown("""
### 📖 About This Scanner

**NSE/BSE Bottom Stock Scanner** identifies stocks that may be forming a price bottom
and have a high probability of a strong recovery over the next 3–6 months.

---

#### 🔬 Scanning Criteria

| Condition | Threshold | Score |
|---|---|---|
| Price near 52-week low | Within 15% of 52W low | +2 |
| RSI Oversold Reversal | RSI < 35 **and** trending up | +2 |
| Volume Accumulation | Today > 2× 20D avg volume | +2 |
| EMA Crossover | Price > EMA20 **and** EMA20 trending up | +2 |
| Price Reversal | Close > Close 5 days ago | +2 |

**Total: 0–10 points**

---

#### 🏷️ Signal Labels

| Score | Signal |
|---|---|
| 8–10 | 🔥 STRONG BUY |
| 6–7  | ⚡ POTENTIAL BOTTOM REVERSAL |
| 4–5  | 👀 WATCH |
| 0–3  | ⬜ NEUTRAL |

---

#### 📐 Pattern Detection
- **Double Bottom** – Two similar lows with a peak in between
- **Rounded Bottom** – Gradual curve-shaped recovery (saucer)
- **Inverse Head & Shoulders** – Three troughs where the middle is deepest

---

#### ⚠️ Disclaimer
This tool is for **educational and research purposes only**.
It does **not** constitute financial advice. Always do your own research
and consult a SEBI-registered investment advisor before investing.

---

#### 🛠️ Tech Stack
`Python` · `Streamlit` · `yfinance` · `pandas` · `numpy` · `plotly` · `scipy`
    """)
