import unittest
from datetime import date

from wb_stock_monitor.wb_client import WBClient


class FakeClient(WBClient):
    """Подменяем HTTP: страницы отдаются из списка, вызовы записываются."""

    def __init__(self, pages):
        super().__init__("test-token", rate_limit_pause=0)
        self.pages, self.calls = list(pages), []

    def _get(self, path, params):
        self.calls.append(params["dateFrom"])
        return self.pages.pop(0) if self.pages else []


class ClientTest(unittest.TestCase):
    def test_paginates_by_last_change_date_and_dedupes_by_srid(self):
        page1 = [{"srid": "1", "lastChangeDate": "2026-12-01T10:00:00"},
                 {"srid": "2", "lastChangeDate": "2026-12-02T10:00:00"}]
        page2 = [{"srid": "2", "lastChangeDate": "2026-12-02T10:00:00"},  # повтор на стыке страниц
                 {"srid": "3", "lastChangeDate": "2026-12-03T10:00:00"}]
        c = FakeClient([page1, page2])
        rows = c.get_orders(since=date(2026, 11, 22))
        self.assertEqual(sorted(r["srid"] for r in rows), ["1", "2", "3"])
        self.assertEqual(c.calls, ["2026-11-22", "2026-12-02T10:00:00", "2026-12-03T10:00:00"])

    def test_stocks_request_full_stock_date(self):
        c = FakeClient([[{"quantity": 1}]])
        c.get_stocks()
        self.assertEqual(c.calls[0], "2019-06-20")

    def test_requires_token(self):
        with self.assertRaises(ValueError):
            WBClient("")


if __name__ == "__main__":
    unittest.main()
