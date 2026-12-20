"""Level 2: real browser automation with Playwright.

Used for dynamic (JavaScript-rendered) pages and to *evaluate* whether ordinary
browser-based access succeeds where plain requests did not. The browser behaves
like a normal user session (renders JS, waits for the page, scrolls to load lazy
content). It intentionally does **not** spoof fingerprints, hide automation
flags, or solve CAPTCHAs/challenges – if a challenge is shown, it is recorded
and the pipeline moves on to an alternative source.
"""

from __future__ import annotations

import random
import time

from ..detection import classify_response, is_cloudflare, parse_retry_after
from ..models import AccessMethod, AccessStatus, FetchResult
from .base import Fetcher


class BrowserFetcher(Fetcher):
    def __init__(self, timeout_ms: int = 30000, min_content_chars: int = 400, headless: bool = True, challenge_wait_s: float = 6.0):
        self.timeout_ms = timeout_ms
        self.min_content_chars = min_content_chars
        self.headless = headless
        self.challenge_wait_s = challenge_wait_s
        self._pw = None
        self._browser = None

    def _ensure_browser(self):
        if self._browser is None:
            from playwright.sync_api import sync_playwright  # imported lazily: optional dependency

            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(headless=self.headless)
        return self._browser

    def fetch(self, url: str) -> FetchResult:
        start = time.perf_counter()
        try:
            browser = self._ensure_browser()
        except Exception as exc:  # playwright missing / browser not installed
            return FetchResult(url, AccessMethod.BROWSER, AccessStatus.ERROR,
                               detail=f"Browser unavailable: {exc}")

        context = browser.new_context(viewport={"width": 1366, "height": 850}, locale="en-US")
        page = context.new_page()
        try:
            response = page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
            try:
                page.wait_for_load_state("networkidle", timeout=min(10000, self.timeout_ms))
            except Exception:
                pass  # some sites never go idle; content is usually present anyway

            # Normal reading behaviour: pause and scroll so lazy-loaded content renders.
            for _ in range(3):
                page.mouse.wheel(0, random.randint(500, 900))
                page.wait_for_timeout(random.randint(300, 700))

            http_status = response.status if response else None
            headers = dict(response.headers) if response else {}
            html = page.content()
            status, reason = classify_response(http_status, html, headers, self.min_content_chars)

            # Some interstitials auto-forward after a few seconds for normal browsers.
            # We wait once (no interaction, no solving) and re-check.
            if status in (AccessStatus.CLOUDFLARE_CHALLENGE, AccessStatus.NEEDS_JAVASCRIPT):
                was_cloudflare = status is AccessStatus.CLOUDFLARE_CHALLENGE or is_cloudflare(headers)
                page.wait_for_timeout(int(self.challenge_wait_s * 1000))
                html = page.content()
                # Preserve Cloudflare vendor context (without stale cf-mitigated) so
                # persistent challenge HTML is still classified as CLOUDFLARE_CHALLENGE,
                # while a successfully auto-forwarded real page classifies as OK.
                recheck_headers = {"server": "cloudflare"} if was_cloudflare else {}
                status, reason = classify_response(200, html, recheck_headers, self.min_content_chars)
                if status is AccessStatus.NEEDS_JAVASCRIPT:
                    status, reason = AccessStatus.ERROR, "Page rendered with too little content"

            retry_header = next((v for k, v in headers.items() if k.lower() == "retry-after"), None)
            return FetchResult(
                url=url, method=AccessMethod.BROWSER, status=status, http_status=http_status,
                html=html, final_url=page.url, elapsed_ms=int((time.perf_counter() - start) * 1000),
                detail=reason, retry_after=parse_retry_after(retry_header), headers=headers,
            )
        except Exception as exc:
            name = type(exc).__name__
            st = AccessStatus.TIMEOUT if "Timeout" in name else AccessStatus.ERROR
            return FetchResult(url, AccessMethod.BROWSER, st,
                               elapsed_ms=int((time.perf_counter() - start) * 1000), detail=f"{name}: {exc}"[:300])
        finally:
            context.close()

    def close(self) -> None:
        if self._browser is not None:
            self._browser.close()
            self._browser = None
        if self._pw is not None:
            self._pw.stop()
            self._pw = None
