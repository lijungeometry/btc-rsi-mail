#!/usr/bin/env python3
# Minimal BTC -> email notifier (Yahoo Finance + SMTP)
# pip install yfinance
import os
import smtplib, ssl, yfinance as yf
from email.message import EmailMessage

# --- EDIT THESE ---
SYMBOL = "BTC-USD"

SYMBOL     = os.getenv("SYMBOL", "BTC-USD")
SMTP_HOST  = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT") or 587)
SMTP_USER  = os.getenv("SMTP_USER")
SMTP_PASS  = os.getenv("SMTP_PASS")
EMAIL_FROM = os.getenv("EMAIL_FROM", SMTP_USER)
EMAIL_TO   = os.getenv("EMAIL_TO", SMTP_USER)

# ------------------

def get_price():
    """Return current BTC-USD price (float)."""
    t = yf.Ticker("BTC-USD")
    fi = getattr(t, "fast_info", None)
    if fi and getattr(fi, "last_price", None):
        return float(fi.last_price)
    data = t.history(period="1d", interval="1m")["Close"]
    return float(data.dropna().iloc[-1])

def get_rsi(period=14):
    """Return 14-day RSI based on daily BTC-USD closes."""
    t = yf.Ticker("BTC-USD")
    data = t.history(period="90d", interval="1d")["Close"]  # 3 months gives good context
    delta = data.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    roll_up = gain.rolling(period).mean()
    roll_down = loss.rolling(period).mean()
    rs = roll_up / roll_down
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return float(rsi.dropna().iloc[-1])

def build_report():
    """Collect all indicators and return a text summary."""
    price = get_price()
    rsi = get_rsi()
    lines = [
        f"BTC-USD: ${price:,.2f}",
        f"RSI(14Day): {rsi:.1f}",
        "",
        "https://finance.yahoo.com/quote/BTC-USD/"
    ]
    return "\n".join(lines), price, rsi

def send_email(subject, body):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = SMTP_USER
    msg["To"] = EMAIL_TO
    msg.set_content(body)
    ctx = ssl.create_default_context()
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as s:
        s.starttls(context=ctx)
        s.login(SMTP_USER, SMTP_PASS)
        s.send_message(msg)


if __name__ == "__main__":
    body, price, rsi = build_report()
    subject = f"BTC ${price:,.2f} | RSI {rsi:.1f}"
    send_email(subject, body)
    print("Email sent.")
