#!/usr/bin/env python3
# Minimal BTC -> email notifier (Yahoo Finance + SMTP)
# pip install yfinance
import os
from datetime import datetime, timezone
from email.mime.text import MIMEText
from typing import Optional

import pandas as pd
import smtplib
import ssl
import yfinance as yf

# --- EDIT THESE ---
SYMBOL = "BTC-USD"

SMTP_HOST  = os.getenv("SMTP_HOST") or "smtp.gmail.com"
SMTP_PORT  = int(os.getenv("SMTP_PORT") or 587)   # handles '' safely
SMTP_USER  = os.getenv("SMTP_USER")
SMTP_PASS  = os.getenv("SMTP_PASS")
EMAIL_FROM = os.getenv("EMAIL_FROM") or SMTP_USER
EMAIL_TO   = os.getenv("EMAIL_TO") or SMTP_USER

# ------------------

def get_price(symbol: str = SYMBOL) -> float:
    """Return the latest traded price for ``symbol`` (float)."""

    # ``fast_info`` can be delayed for crypto tickers, so always fetch
    # explicit intraday data and use the freshest close that Yahoo Finance
    # exposes.
    history = (
        yf.Ticker(symbol)
        .history(period="2d", interval="1m")["Close"]
        .dropna()
    )
    if history.empty:
        raise RuntimeError(f"No intraday price data returned for {symbol}")
    return float(history.iloc[-1])


def _normalize_timestamp_to_utc(ts):
    dt = ts.to_pydatetime()
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_rsi(period: int = 14, *, price: Optional[float] = None, symbol: str = SYMBOL) -> float:
    """Return an up-to-date ``period``-day RSI for ``symbol``."""

    closes = (
        yf.Ticker(symbol)
        .history(period="120d", interval="1d")["Close"]
        .dropna()
    )
    if closes.empty:
        raise RuntimeError(f"No daily close data returned for {symbol}")

    latest_price = price if price is not None else get_price(symbol)
    values = list(map(float, closes))

    now_utc = datetime.now(timezone.utc)
    last_dt_utc = _normalize_timestamp_to_utc(closes.index[-1])
    if last_dt_utc.date() == now_utc.date():
        values[-1] = latest_price
    else:
        values.append(latest_price)

    data = pd.Series(values)
    if len(data) < period + 1:
        raise RuntimeError(
            f"Not enough data points ({len(data)}) to compute RSI with period {period}"
        )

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
    rsi = get_rsi(price=price)
    lines = [
        f"BTC-USD: ${price:,.2f}",
        f"RSI(14Day): {rsi:.1f}",
        "",
        "https://finance.yahoo.com/quote/BTC-USD/"
    ]
    return "\n".join(lines), price, rsi

def send_email(subject, body):
    if not (SMTP_USER and SMTP_PASS and EMAIL_FROM and EMAIL_TO):
        raise RuntimeError("Missing SMTP_USER/SMTP_PASS/EMAIL_FROM/EMAIL_TO")

    msg = MIMEText(body, "plain")
    msg["Subject"] = subject
    msg["From"] = EMAIL_FROM
    msg["To"] = EMAIL_TO

    ctx = ssl.create_default_context()

    # Port 465 uses implicit TLS; 587 uses STARTTLS
    if SMTP_PORT == 465:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=30, context=ctx) as s:
            s.login(SMTP_USER, SMTP_PASS)
            s.send_message(msg)
    else:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as s:
            s.ehlo()
            s.starttls(context=ctx)
            s.ehlo()
            s.login(SMTP_USER, SMTP_PASS)
            s.send_message(msg)

if __name__ == "__main__":
    body, price, rsi = build_report()
    subject = f"BTC ${price:,.2f} | RSI {rsi:.1f}"
    send_email(subject, body)
    print("Email sent.")
