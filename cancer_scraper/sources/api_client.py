"""Shared JSON/XML API client with polite retry behaviour for official APIs."""

from __future__ import annotations

import time
from typing import Any

import requests

from ..detection import parse_retry_after


class ApiError(RuntimeError):
    pass


class ApiClient:
    """Small wrapper around ``requests`` used by every alternative source.

    * honours HTTP 429 / Retry-After (both delta-seconds and HTTP-date, capped at 60 s),
    * retries connection errors and 5xx responses with linear back-off,
    * treats 404 as "no data" (returns ``None``),
    * enforces a minimum interval between calls (API politeness / rate limits).
    """

    def __init__(self, user_agent: str, timeout: float = 30.0, max_retries: int = 2,
                 min_interval: float = 0.0, session: requests.Session | None = None, accept: str = "application/json"):
        self.timeout = timeout
        self.max_retries = max_retries
        self.min_interval = min_interval
        self._last_call: float | None = None
        self.session = session or requests.Session()
        self._owns_session = session is None
        self.session.headers.update({"User-Agent": user_agent, "Accept": accept})

    def _throttle(self) -> None:
        if self.min_interval > 0:
            now = time.monotonic()
            if self._last_call is not None:
                wait = self._last_call + self.min_interval - now
                if wait > 0:
                    time.sleep(wait)
            self._last_call = time.monotonic()

    def get(self, url: str, params: dict[str, Any] | None = None) -> requests.Response | None:
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            self._throttle()
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    time.sleep(1.5 * (attempt + 1))
                continue
            if resp.status_code == 429:
                parsed = parse_retry_after(resp.headers.get("Retry-After"))
                wait = parsed if parsed is not None else 5.0 * (attempt + 1)
                last_exc = ApiError("HTTP 429 rate limited")
                if attempt < self.max_retries:
                    time.sleep(min(wait, 60.0))
                continue
            if resp.status_code == 404:
                return None
            if resp.status_code >= 500 and attempt < self.max_retries:
                last_exc = ApiError(f"HTTP {resp.status_code}")
                time.sleep(1.5 * (attempt + 1))
                continue
            if resp.status_code >= 400:
                raise ApiError(f"HTTP {resp.status_code}: {resp.text[:200]}")
            return resp
        raise ApiError(f"API request failed after retries: {last_exc}")

    def get_json(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        resp = self.get(url, params)
        if resp is None:
            return {}
        try:
            return resp.json()
        except ValueError as exc:
            raise ApiError(f"Invalid JSON from {url}: {exc}") from exc

    def get_text(self, url: str, params: dict[str, Any] | None = None) -> str:
        resp = self.get(url, params)
        return resp.text if resp is not None else ""

    def close(self) -> None:
        if self._owns_session:
            self.session.close()
