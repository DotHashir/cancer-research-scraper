"""Level 1: plain automated HTTP requests."""

from __future__ import annotations

import time

import requests

from ..detection import classify_response, parse_retry_after
from ..models import AccessMethod, AccessStatus, FetchResult
from .base import Fetcher


class HttpFetcher(Fetcher):
    def __init__(self, user_agent: str, timeout: float = 20.0, min_content_chars: int = 400, session: requests.Session | None = None):
        self.timeout = timeout
        self.min_content_chars = min_content_chars
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "User-Agent": user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en;q=0.9",
            }
        )

    def fetch(self, url: str) -> FetchResult:
        start = time.perf_counter()
        try:
            resp = self.session.get(url, timeout=self.timeout, allow_redirects=True)
        except requests.Timeout:
            return FetchResult(url, AccessMethod.HTTP, AccessStatus.TIMEOUT,
                               elapsed_ms=int((time.perf_counter() - start) * 1000), detail="Request timed out")
        except requests.RequestException as exc:
            return FetchResult(url, AccessMethod.HTTP, AccessStatus.ERROR,
                               elapsed_ms=int((time.perf_counter() - start) * 1000), detail=f"{type(exc).__name__}: {exc}")

        elapsed = int((time.perf_counter() - start) * 1000)
        headers = dict(resp.headers)
        html = resp.text
        status, reason = classify_response(resp.status_code, html, headers, self.min_content_chars)
        return FetchResult(
            url=url,
            method=AccessMethod.HTTP,
            status=status,
            http_status=resp.status_code,
            html=html,
            final_url=resp.url,
            elapsed_ms=elapsed,
            detail=reason,
            retry_after=parse_retry_after(resp.headers.get("Retry-After")),
            headers=headers,
        )

    def close(self) -> None:
        self.session.close()
