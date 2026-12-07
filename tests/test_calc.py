import unittest
from datetime import date

from wb_stock_monitor.calc import days_of_cover
from wb_stock_monitor.notify import _chunks, format_report

TODAY = date(2026, 12, 7)


def stock(art, qty, wh="Коледино"):
    return {"supplierArticle": art, "nmId": 1, "warehouseName": wh, "quantity": qty, "inWayToClient": 0}


def order(art, day, cancel=False):
    return {"supplierArticle": art, "nmId": 1, "date": f"{day}T10:00:00", "isCancel": cancel, "srid": f"{art}{day}{cancel}"}


class DaysOfCoverTest(unittest.TestCase):
    def test_sums_warehouses_and_divides_by_daily_rate(self):
        stocks = [stock("A", 20, "Коледино"), stock("A", 8, "Казань")]
        orders = [order("A", f"2026-12-0{d}") for d in range(1, 7)] * 2  # 12 заказов за 14 дней
        [c] = days_of_cover(stocks, orders, TODAY, window_days=14)
        self.assertEqual(c.stock, 28)
        self.assertEqual(c.orders, 12)
        self.assertAlmostEqual(c.days_left, round(28 / (12 / 14), 1))

    def test_ignores_cancelled_and_todays_orders(self):
        orders = [order("A", "2026-12-06"), order("A", "2026-12-06", cancel=True), order("A", "2026-12-07")]
        [c] = days_of_cover([stock("A", 10)], orders, TODAY, window_days=1)
        self.assertEqual(c.orders, 1)
        self.assertEqual(c.days_left, 10.0)

    def test_ignores_orders_outside_window(self):
        [c] = days_of_cover([stock("A", 10)], [order("A", "2026-11-01")], TODAY, window_days=14)
        self.assertEqual(c.orders, 0)
        self.assertIsNone(c.days_left)
        self.assertEqual(c.status, "no_sales")

    def test_out_of_stock_first_then_by_days(self):
        stocks = [stock("SLOW", 100), stock("FAST", 5), stock("NONE", 0)]
        orders = [order(a, "2026-12-06") for a in ("SLOW", "FAST", "NONE")]
        report = days_of_cover(stocks, orders, TODAY, window_days=1)
        self.assertEqual([c.article for c in report], ["NONE", "FAST", "SLOW"])

    def test_priority_article_missing_everywhere_is_out(self):
        [c] = days_of_cover([], [], TODAY, articles=["GHOST"])
        self.assertEqual(c.stock, 0)
        self.assertEqual(c.status, "out")


class ReportTest(unittest.TestCase):
    def test_report_lists_only_critical(self):
        stocks = [stock("OK", 100), stock("LOW", 2)]
        orders = [order("OK", "2026-12-06"), order("LOW", "2026-12-06")]
        text = format_report(days_of_cover(stocks, orders, TODAY, window_days=1), TODAY, 14, 1)
        self.assertIn("LOW", text)
        self.assertNotIn("OK —", text)

    def test_long_message_split_for_telegram(self):
        parts = _chunks("x" * 100 + "\n" + ("строка\n" * 1000), limit=4096)
        self.assertTrue(all(len(p) <= 4096 for p in parts))
        self.assertEqual("".join(parts), "x" * 100 + "\n" + "строка\n" * 1000)


if __name__ == "__main__":
    unittest.main()
