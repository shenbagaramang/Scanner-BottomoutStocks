# 📈 NSE / BSE Bottom Stock Scanner

Identify **bottom-reversal stocks** on NSE and BSE using a multi-factor technical scoring system. Built with Python + Streamlit.

---

## 🗂️ Project Structure

```
bottom_stock_scanner/
├── app.py            ← Streamlit dashboard (main entry point)
├── scanner.py        ← Core multi-factor scanning engine
├── indicators.py     ← RSI, EMA, volume, scoring functions
├── patterns.py       ← Double Bottom, Rounded Bottom, Inv H&S detection
├── data_fetcher.py   ← yfinance data fetching + stock universe
├── alerts.py         ← Email (SMTP) and Telegram alert system
├── backtest.py       ← Walk-forward backtesting module
├── scheduler.py      ← Daily auto-scan CLI scheduler
└── requirements.txt  ← Python dependencies
```

---

## 🚀 Installation

### 1. Prerequisites

- Python 3.10 or higher  
- pip

### 2. Clone / copy the project

```bash
# If using git
git clone <your-repo-url>
cd bottom_stock_scanner

# Or just cd into the folder you copied
cd bottom_stock_scanner
```

### 3. Create a virtual environment (recommended)

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python -m venv venv
source venv/bin/activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

> **Note for scipy**: if the install fails, try:
> ```bash
> pip install scipy --only-binary :all:
> ```

---

## ▶️ Run the App

```bash
streamlit run app.py
```

The dashboard will open automatically in your browser at `http://localhost:8501`

---

## 🖥️ Using the Dashboard

### Scanner Tab
1. Choose **Market** (NSE / BSE / Both) in the sidebar
2. Set **Max Stocks** (50–200; lower = faster first run)
3. Click **🚀 Scan Market**
4. The app will fetch 1 year of price data and apply all 5 filters
5. Results appear in a colour-coded table sorted by Score
6. Use **Download CSV** to export results

### Filters (Sidebar)
| Filter | Description |
|---|---|
| Min Score | Only show stocks above this score (0–10) |
| Price Range | Filter by current stock price |
| Sectors | Filter by industry sector |

### Chart View Tab
- Select any scanned stock from the dropdown, **or**
- Type a ticker manually (e.g. `RELIANCE.NS`, `TCS.NS`, `INFY.BO`)
- See: Candlestick + EMA20 + EMA50 + 52W Low line + Volume + RSI

### Backtest Tab
- Enter a ticker and period (2y / 3y / 5y)
- See historical win rates and average returns at 1M, 3M, 6M horizons

---

## ⏰ Schedule Daily Scans

### Option A – Python Scheduler (simplest)

```bash
# Run once and then daily at 09:15 IST
python scheduler.py --run-now --time 09:15 --market NSE

# With email alerts (Gmail App Password required)
python scheduler.py --time 09:15 \
  --email you@gmail.com \
  --email-from sender@gmail.com \
  --email-pass YOUR_APP_PASSWORD

# With Telegram alerts
python scheduler.py --time 09:15 \
  --tg-token YOUR_BOT_TOKEN \
  --tg-chat YOUR_CHAT_ID
```

Keep the terminal open. Use `screen` or `tmux` on Linux to run in background:
```bash
screen -S scanner
python scheduler.py --time 09:15
# Ctrl+A, D to detach
```

### Option B – Windows Task Scheduler

1. Open **Task Scheduler** → Create Basic Task
2. Trigger: **Daily** at 09:15
3. Action: **Start a program**
   - Program: `C:\path\to\venv\Scripts\python.exe`
   - Arguments: `C:\path\to\bottom_stock_scanner\scheduler.py --run-now`
4. Click Finish

### Option C – Linux/macOS Cron

```bash
# Edit crontab
crontab -e

# Add line (runs at 9:15 AM Mon–Fri)
15 9 * * 1-5 /path/to/venv/bin/python /path/to/bottom_stock_scanner/scheduler.py --run-now >> /path/to/scanner_log.txt 2>&1
```

---

## 🔔 Setting Up Alerts

### Gmail Email Alerts
1. Enable **2-Step Verification** on your Google account
2. Go to Google Account → Security → **App Passwords**
3. Generate a password for "Mail"
4. Use that 16-character password in the app or scheduler

### Telegram Alerts
1. Message [@BotFather](https://t.me/BotFather) on Telegram → `/newbot`
2. Copy the **Bot Token**
3. Start your bot, then visit:
   `https://api.telegram.org/bot<TOKEN>/getUpdates`
4. Copy your **Chat ID** from the response

---

## 📐 Scoring Logic

| Condition | Criteria | Points |
|---|---|---|
| Near 52W Low | Price ≤ 15% above 52-week low | +2 |
| RSI Reversal | RSI(14) < 35 AND trending up | +2 |
| Volume Spike | Today's volume > 2× 20-day avg | +2 |
| EMA Crossover | Price > EMA20 AND EMA20 trending up | +2 |
| Price Reversal | Current price > price 5 days ago | +2 |

**Score ≥ 8** → 🔥 STRONG BUY  
**Score 6–7** → ⚡ POTENTIAL BOTTOM REVERSAL  
**Score 4–5** → 👀 WATCH  
**Score 0–3** → ⬜ NEUTRAL

---

## ⚠️ Disclaimer

This software is provided for **educational and research purposes only**.
It does **not** constitute financial advice. Past performance is not indicative
of future results. Always conduct your own due diligence and consult a
SEBI-registered investment advisor before making any investment decisions.

---

## 🛠️ Troubleshooting

| Problem | Solution |
|---|---|
| `ModuleNotFoundError` | Run `pip install -r requirements.txt` again |
| Slow scan | Reduce Max Stocks to 50–100 |
| No data returned | yfinance may be rate-limited; wait 60s and retry |
| Chart not loading | Ensure the ticker format is correct (e.g. `TCS.NS`) |
| Email fails | Use Gmail App Password, not your regular password |
# Scanner-BottomoutStocks
