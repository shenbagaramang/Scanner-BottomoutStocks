"""
scheduler.py
------------
Standalone script to run the scanner on a daily schedule
and optionally send email/Telegram alerts.

Usage:
    python scheduler.py
    python scheduler.py --time 09:15 --email you@gmail.com --market NSE

It runs indefinitely. Use cron or Task Scheduler for system-level scheduling.
"""

import schedule
import time
import argparse
import logging
from datetime import datetime

from data_fetcher import get_all_symbols, fetch_stock_data
from scanner import scan_stocks
from alerts import send_email_alert, send_telegram_alert

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("scanner_log.txt"),
    ],
)
log = logging.getLogger(__name__)


def run_daily_scan(args):
    log.info("═" * 60)
    log.info(f"Starting scheduled scan – {datetime.now().strftime('%d %b %Y %H:%M')}")

    syms = get_all_symbols(args.market)
    if args.limit:
        syms = syms[: args.limit]

    log.info(f"Fetching data for {len(syms)} symbols…")
    stock_data = fetch_stock_data(syms, period="1y")
    log.info(f"Received data for {len(stock_data)} symbols. Scanning…")

    results = scan_stocks(stock_data, min_score=args.min_score)
    log.info(f"Scan complete. {len(results)} candidates found.")

    top = results[results["Score"] >= 7]
    log.info(f"  Stocks with Score ≥ 7: {len(top)}")

    if not top.empty:
        log.info("\n" + top[["Name", "Exchange", "Score", "Signal"]].to_string())

    # Alerts
    if args.email and args.email_from and args.email_pass:
        ok, msg = send_email_alert(
            results, args.email, args.email_from, args.email_pass
        )
        log.info(f"Email alert: {msg}")

    if args.tg_token and args.tg_chat:
        ok, msg = send_telegram_alert(results, args.tg_token, args.tg_chat)
        log.info(f"Telegram alert: {msg}")

    # Save to CSV
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    fname = f"scan_{ts}.csv"
    results.to_csv(fname, index=False)
    log.info(f"Results saved to {fname}")
    log.info("═" * 60)


def main():
    parser = argparse.ArgumentParser(description="Bottom Stock Scanner Scheduler")
    parser.add_argument("--time", default="09:15",
                        help="Daily scan time in HH:MM format (default: 09:15)")
    parser.add_argument("--market", default="NSE", choices=["NSE", "BSE", "Both"])
    parser.add_argument("--limit", type=int, default=150,
                        help="Max stocks to scan (default: 150)")
    parser.add_argument("--min-score", type=int, default=4)
    parser.add_argument("--email", default="", help="Alert recipient email")
    parser.add_argument("--email-from", default="")
    parser.add_argument("--email-pass", default="")
    parser.add_argument("--tg-token", default="")
    parser.add_argument("--tg-chat", default="")
    parser.add_argument("--run-now", action="store_true",
                        help="Run immediately and then schedule")
    args = parser.parse_args()

    log.info(f"Scheduler started. Daily scan at {args.time}.")

    if args.run_now:
        run_daily_scan(args)

    schedule.every().day.at(args.time).do(run_daily_scan, args)

    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    main()
