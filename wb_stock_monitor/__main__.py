"""Запуск: python -m wb_stock_monitor [--mock] [--dry-run]

Секреты берутся только из переменных окружения, в коде и файлах их нет:
  WB_API_TOKEN, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
Настройки: ALERT_DAYS (по умолчанию 14), WINDOW_DAYS (14),
           ARTICLES_FILE (priority_articles.txt).
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from .calc import days_of_cover
from .notify import format_report, send_telegram
from .wb_client import WBClient

ROOT = Path(__file__).resolve().parent.parent


def load_articles(path: Path) -> list[str]:
    if not path.exists():
        return []
    return [l.strip() for l in path.read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.startswith("#")]


def main() -> int:
    p = argparse.ArgumentParser(description="Контроль остатков WB по приоритетным артикулам")
    p.add_argument("--mock", action="store_true", help="взять данные из sample_data/ вместо API")
    p.add_argument("--dry-run", action="store_true", help="напечатать отчёт, не отправлять в Telegram")
    p.add_argument("--today", help="дата расчёта YYYY-MM-DD (по умолчанию сегодня)")
    args = p.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    today = date.fromisoformat(args.today) if args.today else date.today()
    window = int(os.getenv("WINDOW_DAYS", "14"))
    alert = float(os.getenv("ALERT_DAYS", "14"))
    articles = load_articles(Path(os.getenv("ARTICLES_FILE", ROOT / "priority_articles.txt")))

    if args.mock:
        stocks = json.loads((ROOT / "sample_data/stocks.json").read_text(encoding="utf-8"))
        orders = json.loads((ROOT / "sample_data/orders.json").read_text(encoding="utf-8"))
    else:
        client = WBClient(os.environ.get("WB_API_TOKEN", ""))
        stocks = client.get_stocks()
        orders = client.get_orders(since=today - timedelta(days=window + 1))
    logging.info("Получено строк: остатки %s, заказы %s", len(stocks), len(orders))

    report = days_of_cover(stocks, orders, today, window, articles or None)
    text = format_report(report, today, alert, window)
    print(text)

    if not args.dry_run:
        token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
        if not token or not chat:
            logging.error("Не заданы TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID")
            return 1
        send_telegram(token, chat, text)
        logging.info("Отчёт отправлен в Telegram")
    return 0


if __name__ == "__main__":
    sys.exit(main())
