"""Расчёт: на сколько дней хватит остатка по каждому артикулу."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta


@dataclass
class ArticleCover:
    article: str          # артикул продавца (supplierArticle)
    nm_id: int | None     # артикул WB
    stock: int            # доступно на складах WB
    in_way_to_client: int
    orders: int           # заказы за окно расчёта (без отмен)
    avg_daily: float      # среднее заказов в день
    days_left: float | None  # None — продаж не было, расход не определить

    @property
    def status(self) -> str:
        if self.stock <= 0:
            return "out"       # товара нет
        if self.days_left is None:
            return "no_sales"
        return "ok"


def _parse_date(value: str) -> date:
    # WB отдаёт даты вида 2026-12-01T10:15:00 (иногда с долями секунд).
    return datetime.fromisoformat(value[:19]).date()


def aggregate_stocks(stocks: list[dict]) -> dict[str, dict]:
    """Суммирует остатки одного артикула по всем складам и размерам."""
    result: dict[str, dict] = {}
    for row in stocks:
        art = str(row.get("supplierArticle") or row.get("nmId"))
        item = result.setdefault(art, {"nm_id": row.get("nmId"), "stock": 0, "in_way": 0})
        item["stock"] += int(row.get("quantity") or 0)
        item["in_way"] += int(row.get("inWayToClient") or 0)
    return result


def count_orders(orders: list[dict], start: date, end: date) -> dict[str, int]:
    """Считает заказы за [start, end), отменённые не учитываем."""
    result: dict[str, int] = {}
    for row in orders:
        if row.get("isCancel"):
            continue
        d = _parse_date(row["date"])
        if not (start <= d < end):
            continue
        art = str(row.get("supplierArticle") or row.get("nmId"))
        result[art] = result.get(art, 0) + 1
    return result


def days_of_cover(
    stocks: list[dict],
    orders: list[dict],
    today: date,
    window_days: int = 14,
    articles: list[str] | None = None,
) -> list[ArticleCover]:
    """Дни покрытия = остаток / среднее заказов в день за последние window_days
    полных дней (сегодняшний неполный день не учитываем)."""
    start = today - timedelta(days=window_days)
    stock_map = aggregate_stocks(stocks)
    order_map = count_orders(orders, start, today)

    keys = articles if articles else sorted(set(stock_map) | set(order_map))
    report = []
    for art in keys:
        s = stock_map.get(art, {"nm_id": None, "stock": 0, "in_way": 0})
        n = order_map.get(art, 0)
        avg = n / window_days
        days = round(s["stock"] / avg, 1) if avg > 0 else None
        report.append(ArticleCover(art, s["nm_id"], s["stock"], s["in_way"], n, round(avg, 2), days))

    # Сначала самые срочные: нет товара → меньше всего дней → без продаж.
    def sort_key(c: ArticleCover):
        if c.status == "out":
            return (0, 0.0)
        if c.days_left is None:
            return (2, 0.0)
        return (1, c.days_left)

    return sorted(report, key=sort_key)
