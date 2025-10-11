#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Multi-asset price + 14-day RSI emailer (RSI in subject, per-ticker Yahoo links)
import yfinance as yf
import pandas as pd
import smtplib, ssl
from email.message import EmailMessage

# --- Email config ---
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_USER = "lijungeometry@gmail.com"
SMTP_PASS = "pobz rnzp pvpa bams"
TO_EMAIL  = "jun.li@csun.edu"
# --------------------

def get_price(ticker: str) -> float:
    """Return current price for ticker (float)."""
    t = yf.Ticker(ticker)
    fi = getattr(t, "fast_info", None)
    if fi and getattr(fi, "last_price", None):
        return float(fi.last_price)
    data = t.history(period="1d", interval="1m")["Close"]
    return float(data.dropna().iloc[-1])

def get_rsi(ticker: str, period: int = 14) -> float:
    """Return 14-day RSI for a ticker computed from daily closes."""
    t = yf.Ticker(ticker)
    data = t.history(period="90d", interval="1d")["Close"]
    delta = data.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    roll_up = gain.rolling(period).mean()
    roll_down = loss.rolling(period).mean()
    rs = roll_up / roll_down
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return float(rsi.dropna().iloc[-1])

def build_report(tickers):
    """Collect indicators for all tickers and return (body_text, results_dict)."""
    lines = []
    results = {}
    for tk in tickers:
        try:
            price = get_price(tk)
            rsi = get_rsi(tk)
            url = f"https://finance.yahoo.com/quote/{tk.replace('-', '')}/"
            lines.append(f"{tk:7s}  ${price:,.2f}   RSI(14d): {rsi:5.1f}   {url}")
            results[tk] = (price, rsi)
        except Exception as e:
            lines.append(f"{tk:7s}  ERROR: {e}")
    lines.append("\nhttps://finance.yahoo.com/")
    return "\n".join(lines), results

def send_email(subject: str, body: str):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = SMTP_USER
    msg["To"] = TO_EMAIL
    msg.set_content(body)
    ctx = ssl.create_default_context()
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as s:
        s.starttls(context=ctx)
        s.login(SMTP_USER, SMTP_PASS)
        s.send_message(msg)

if __name__ == "__main__":
    watchlist = ["SPY", "GLD", "SLV", "BTC-USD", "ETH-USD"]
    body, results = build_report(watchlist)
    subj_parts = [f"{tk} {rsi:.0f}" for tk, (_, rsi) in results.items()]
    subj = "RSI: " + ", ".join(subj_parts)
    send_email(subj, body)
    print("Email sent.\nSubject:", subj, "\n", body)
