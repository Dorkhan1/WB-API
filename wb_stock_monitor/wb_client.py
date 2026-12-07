"""Минимальный клиент Statistics API Wildberries (только стандартная библиотека).

Методы:
  GET https://statistics-api.wildberries.ru/api/v1/supplier/stocks
  GET https://statistics-api.wildberries.ru/api/v1/supplier/orders

Нужен токен категории «Статистика». Лимит WB: 1 запрос в минуту на аккаунт,
поэтому при ответе 429 клиент ждёт и повторяет запрос.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date

log = logging.getLogger(__name__)

BASE_URL = "https://statistics-api.wildberries.ru"
# Дата из документации WB: при таком dateFrom метод stocks отдаёт полный остаток.
FULL_STOCK_DATE_FROM = "2019-06-20"


class WBApiError(RuntimeError):
    pass


class WBClient:
    def __init__(
        self,
        token: str,
        base_url: str = BASE_URL,
        timeout: float = 60.0,
        max_retries: int = 3,
        rate_limit_pause: float = 61.0,
    ) -> None:
        if not token:
            raise ValueError("Не задан WB_API_TOKEN")
        self._token = token
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._max_retries = max_retries
        self._pause = rate_limit_pause

    def _get(self, path: str, params: dict) -> list[dict]:
        url = f"{self._base_url}{path}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"Authorization": self._token})

        for attempt in range(1, self._max_retries + 1):
            try:
                with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                    body = resp.read().decode("utf-8")
                    return json.loads(body) if body.strip() else []
            except urllib.error.HTTPError as e:
                # 429 — превышен лимит, 5xx — временная ошибка WB: ждём и повторяем.
                if e.code == 429 or e.code >= 500:
                    log.warning("WB %s вернул %s, попытка %s/%s, ждём %.0f с",
                                path, e.code, attempt, self._max_retries, self._pause)
                    time.sleep(self._pause)
                    continue
                # 401/403 и прочие 4xx повторять бессмысленно.
                raise WBApiError(f"{path}: HTTP {e.code} {e.read()[:300]!r}") from e
            except urllib.error.URLError as e:
                log.warning("Сетевая ошибка %s: %s, попытка %s/%s", path, e, attempt, self._max_retries)
                time.sleep(5)
        raise WBApiError(f"{path}: не удалось получить данные за {self._max_retries} попыток")

    def _paginated(self, path: str, date_from: str, extra: dict | None = None) -> list[dict]:
        """WB отдаёт до ~60–80 тыс. строк за раз. Следующую страницу берём,
        передавая lastChangeDate последней строки как новый dateFrom."""
        rows: list[dict] = []
        cursor = date_from
        while True:
            page = self._get(path, {"dateFrom": cursor, **(extra or {})})
            if not page:
                break
            rows.extend(page)
            last = page[-1].get("lastChangeDate")
            if not last or last == cursor:
                break
            cursor = last
            time.sleep(self._pause)  # соблюдаем лимит 1 запрос/мин
        return rows

    def get_stocks(self) -> list[dict]:
        return self._paginated("/api/v1/supplier/stocks", FULL_STOCK_DATE_FROM)

    def get_orders(self, since: date) -> list[dict]:
        rows = self._paginated("/api/v1/supplier/orders", since.isoformat(), {"flag": 0})
        # При пагинации по lastChangeDate строки могут повторяться — убираем дубли по srid.
        unique: dict[str, dict] = {}
        for r in rows:
            unique[r.get("srid") or json.dumps(r, sort_keys=True)] = r
        return list(unique.values())
