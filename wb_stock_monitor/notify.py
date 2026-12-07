"""Формирование сообщения и отправка в Telegram (Bot API, sendMessage)."""

from __future__ import annotations

import json
import urllib.request
from datetime import date

from .calc import ArticleCover

TELEGRAM_LIMIT = 4096


def format_report(items: list[ArticleCover], today: date, alert_days: float, window_days: int) -> str:
    critical = [c for c in items if c.status == "out" or (c.days_left is not None and c.days_left < alert_days)]
    lines = [f"📦 Остатки WB на {today:%d.%m.%Y}",
             f"Расход — среднее заказов за {window_days} дн. Порог: {alert_days:g} дн.", ""]

    if not critical:
        lines.append("✅ По приоритетным артикулам запаса хватает.")
    else:
        lines.append(f"⚠️ Требуют внимания: {len(critical)}")
        for c in critical:
            if c.status == "out":
                lines.append(f"🔴 {c.article} — нет на складах ({c.avg_daily:g} заказов/день)")
            else:
                lines.append(f"🟠 {c.article} — {c.stock} шт., хватит на ~{c.days_left:g} дн. "
                             f"({c.avg_daily:g} заказов/день)")

    no_sales = [c.article for c in items if c.status == "no_sales"]
    if no_sales:
        lines += ["", f"Без заказов за период: {', '.join(no_sales)}"]
    return "\n".join(lines)


def _chunks(text: str, limit: int = TELEGRAM_LIMIT) -> list[str]:
    parts, current = [], ""
    for line in text.splitlines(keepends=True):
        if len(current) + len(line) > limit:
            parts.append(current)
            current = ""
        current += line
    if current:
        parts.append(current)
    return parts


def send_telegram(bot_token: str, chat_id: str, text: str, timeout: float = 30.0) -> None:
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    for part in _chunks(text):
        payload = json.dumps({"chat_id": chat_id, "text": part}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read())
            if not data.get("ok"):
                raise RuntimeError(f"Telegram: {data}")
