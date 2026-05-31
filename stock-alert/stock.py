"""GitHub Actions based stock alert script.

This script checks stock prices regularly and sends Discord alerts when
predefined conditions are met.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests
import yfinance as yf


WATCHLIST = [
    "5108.T",
    "8473.T",
    "6474.T",
    "4088.T",
    "7203.T",
]

COOLDOWN_MINUTES = 30
COOLDOWN_FILE = Path(__file__).with_name("cooldown.json")
DISCORD_WEBHOOK_ENV = "DISCORD_WEBHOOK"
JST = timezone(timedelta(hours=9))


def load_cooldown() -> Dict[str, str]:
    """Load cooldown timestamps from JSON file."""
    if not COOLDOWN_FILE.exists():
        return {}

    try:
        with COOLDOWN_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        print(f"[WARN] cooldown load failed: {exc}")
        return {}


def save_cooldown(cooldown_map: Dict[str, str]) -> None:
    """Save cooldown timestamps to JSON file."""
    try:
        with COOLDOWN_FILE.open("w", encoding="utf-8") as f:
            json.dump(cooldown_map, f, ensure_ascii=False, indent=2)
    except Exception as exc:
        print(f"[WARN] cooldown save failed: {exc}")


def get_stock_data(symbol: str) -> Optional[Dict[str, float]]:
    """Fetch current price, previous close, and volume data."""
    ticker = yf.Ticker(symbol)

    hist = ticker.history(period="7d", interval="1d", auto_adjust=False)
    if hist.empty or len(hist) < 2:
        return None

    latest = hist.iloc[-1]
    prev = hist.iloc[-2]

    current_price = float(latest["Close"])
    prev_close = float(prev["Close"])
    current_volume = float(latest["Volume"])
    avg_volume = float(hist["Volume"].iloc[:-1].mean()) if len(hist) > 1 else 0.0

    return {
        "current_price": current_price,
        "prev_close": prev_close,
        "current_volume": current_volume,
        "avg_volume": avg_volume,
    }


def check_conditions(data: Dict[str, float]) -> Tuple[float, List[str]]:
    """Check alert conditions and return change percentage and matched reasons."""
    prev_close = data["prev_close"]
    current_price = data["current_price"]
    change_pct = ((current_price - prev_close) / prev_close) * 100 if prev_close else 0.0

    reasons: List[str] = []
    if change_pct <= -3.0:
        reasons.append("急落検知（前日比 -3% 以下）")
    if change_pct >= 5.0:
        reasons.append("急騰検知（前日比 +5% 以上）")

    avg_volume = data["avg_volume"]
    current_volume = data["current_volume"]
    if avg_volume > 0 and current_volume >= avg_volume * 2:
        reasons.append("出来高急増（前日平均比 2倍以上）")

    return change_pct, reasons


def send_discord(webhook_url: str, symbol: str, price: float, change_pct: float, reasons: List[str]) -> bool:
    """Send alert message to Discord via webhook."""
    message = (
        "⚠ 株価アラート\n\n"
        f"銘柄: {symbol}\n"
        f"現在値: {price:.2f}\n"
        f"前日比: {change_pct:+.2f}%\n\n"
        "条件:\n"
        + "\n".join(f"- {reason}" for reason in reasons)
    )

    payload = {"content": message}
    response = requests.post(webhook_url, json=payload, timeout=15)
    response.raise_for_status()
    return True


def in_cooldown(symbol: str, cooldown_map: Dict[str, str], now: datetime) -> bool:
    """Return True if symbol is still in cooldown window."""
    last_sent_str = cooldown_map.get(symbol)
    if not last_sent_str:
        return False

    try:
        last_sent = datetime.fromisoformat(last_sent_str)
    except ValueError:
        return False

    return now - last_sent < timedelta(minutes=COOLDOWN_MINUTES)


def main() -> None:
    """Main monitoring process."""
    webhook_url = os.environ.get(DISCORD_WEBHOOK_ENV)
    if not webhook_url:
        print(f"[WARN] {DISCORD_WEBHOOK_ENV} is not set. Discord通知はスキップします。")

    cooldown_map = load_cooldown()
    now = datetime.now(tz=JST)

    for symbol in WATCHLIST:
        try:
            data = get_stock_data(symbol)
            if not data:
                print(f"[INFO] {symbol}: データ不足のためスキップ")
                continue

            change_pct, reasons = check_conditions(data)
            result = "アラートなし" if not reasons else " / ".join(reasons)
            print(
                f"[LOG] {symbol} | 現在値={data['current_price']:.2f} "
                f"| 前日比={change_pct:+.2f}% | 判定={result}"
            )

            if not reasons:
                continue

            if in_cooldown(symbol, cooldown_map, now):
                print(f"[INFO] {symbol}: クールダウン中のため通知スキップ")
                continue

            if webhook_url:
                send_discord(
                    webhook_url=webhook_url,
                    symbol=symbol,
                    price=data["current_price"],
                    change_pct=change_pct,
                    reasons=reasons,
                )
                cooldown_map[symbol] = now.isoformat()
                print(f"[INFO] {symbol}: Discord通知を送信")
            else:
                print(f"[INFO] {symbol}: Webhook未設定のため通知スキップ")

        except Exception as exc:
            print(f"[ERROR] {symbol}: {exc}")
            continue

    save_cooldown(cooldown_map)


if __name__ == "__main__":
    main()
