"""
alerts.py
---------
Optional alert system: Email (SMTP) and Telegram notifications.
Configure via environment variables or the Streamlit sidebar.
"""

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import pandas as pd


# ── Email alert ───────────────────────────────────────────────────────────────

def send_email_alert(
    df_results: pd.DataFrame,
    to_email: str,
    from_email: str,
    smtp_password: str,
    smtp_host: str = "smtp.gmail.com",
    smtp_port: int = 587,
    min_score: int = 7,
) -> tuple[bool, str]:
    """
    Send an email with the top bottom-reversal stocks.

    Returns (success: bool, message: str)
    """
    if df_results.empty:
        return False, "No results to send."

    top = df_results[df_results["Score"] >= min_score]
    if top.empty:
        return False, f"No stocks with score >= {min_score} to alert."

    # Build HTML table
    rows_html = ""
    for _, row in top.iterrows():
        rows_html += f"""
        <tr>
          <td><b>{row['Name']}</b> ({row['Exchange']})</td>
          <td>₹{row['Current Price']}</td>
          <td>{row['% From 52W Low']:.1f}%</td>
          <td>{row['RSI(14)']}</td>
          <td>{row['Volume Spike %']:.0f}%</td>
          <td>{row['Score']}/10</td>
          <td>{row['Signal']}</td>
        </tr>"""

    html = f"""
    <html><body>
    <h2>🔍 Bottom Stock Scanner – Daily Alert</h2>
    <p>The following stocks have been identified as potential bottom reversals:</p>
    <table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse;font-family:monospace">
      <tr style="background:#1a1a2e;color:white">
        <th>Stock</th><th>Price</th><th>% From 52W Low</th>
        <th>RSI</th><th>Vol Spike</th><th>Score</th><th>Signal</th>
      </tr>
      {rows_html}
    </table>
    <br><p style="color:gray;font-size:11px">
      This is an automated scan. Not financial advice.
    </p>
    </body></html>"""

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"📈 Bottom Scanner Alert – {len(top)} stock(s) detected"
        msg["From"] = from_email
        msg["To"] = to_email
        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls()
            server.login(from_email, smtp_password)
            server.sendmail(from_email, to_email, msg.as_string())

        return True, f"Email sent to {to_email} with {len(top)} stocks."
    except Exception as e:
        return False, f"Email failed: {e}"


# ── Telegram alert ────────────────────────────────────────────────────────────

def send_telegram_alert(
    df_results: pd.DataFrame,
    bot_token: str,
    chat_id: str,
    min_score: int = 7,
) -> tuple[bool, str]:
    """
    Send a Telegram message with top stocks via Bot API.

    Returns (success: bool, message: str)
    """
    import urllib.request
    import json

    if df_results.empty:
        return False, "No results to send."

    top = df_results[df_results["Score"] >= min_score]
    if top.empty:
        return False, f"No stocks with score >= {min_score}."

    lines = ["🔍 *Bottom Stock Scanner Alert*\n"]
    for _, row in top.iterrows():
        lines.append(
            f"📌 *{row['Name']}* ({row['Exchange']})\n"
            f"   Price: ₹{row['Current Price']} | Score: {row['Score']}/10\n"
            f"   RSI: {row['RSI(14)']} | Vol Spike: {row['Volume Spike %']:.0f}%\n"
            f"   Signal: {row['Signal']}\n"
        )

    text = "\n".join(lines)
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}).encode()

    try:
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status == 200:
                return True, f"Telegram alert sent for {len(top)} stocks."
            return False, f"Telegram API error: status {resp.status}"
    except Exception as e:
        return False, f"Telegram failed: {e}"
