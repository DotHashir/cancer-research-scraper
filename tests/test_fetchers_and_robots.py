"""Offline tests for RobotsChecker, HttpFetcher, BrowserFetcher, and ApiClient."""

from email.utils import format_datetime
from datetime import datetime, timedelta, timezone

import pytest
import requests
import responses

from cancer_scraper.fetchers.browser_fetcher import BrowserFetcher
from cancer_scraper.fetchers.http_fetcher import HttpFetcher
from cancer_scraper.models import AccessMethod, AccessStatus
from cancer_scraper.robots import RobotsChecker
from cancer_scraper.sources.api_client import ApiClient, ApiError

LONG_HTML = "<html><body><p>" + "Oncology clinical trial findings. " * 40 + "</p></body></html>"


# ------------------------------------------------------------------ RobotsChecker
@responses.activate
def test_robots_respects_rules_and_caches_per_host():
    responses.add(
        responses.GET,
        "https://example.org/robots.txt",
        body="User-agent: *\nAllow: /private/open\nDisallow: /private/\n",
        status=200,
    )
    rc = RobotsChecker("CancerResearchCollector/1.0")
    try:
        assert rc.allowed("https://example.org/public/page") is True
        assert rc.allowed("https://example.org/private/secret") is False
        assert rc.allowed("https://example.org/private/open") is True
        assert len(responses.calls) == 1  # cached after first lookup
    finally:
        rc.close()


@responses.activate
def test_robots_allows_on_404_or_network_error():
    responses.add(responses.GET, "https://missing.example.org/robots.txt", status=404)
    responses.add(responses.GET, "https://down.example.org/robots.txt", body=requests.ConnectionError("boom"))
    rc = RobotsChecker("CancerResearchCollector/1.0")
    try:
        assert rc.allowed("https://missing.example.org/any") is True
        assert rc.allowed("https://down.example.org/any") is True
    finally:
        rc.close()


def test_robots_rejects_non_http_schemes():
    rc = RobotsChecker("CancerResearchCollector/1.0")
    try:
        assert rc.allowed("file:///etc/passwd") is False
        assert rc.allowed("ftp://example.org/data") is False
    finally:
        rc.close()


# ------------------------------------------------------------------ HttpFetcher
@responses.activate
def test_http_fetcher_ok_and_lowercase_retry_after():
    responses.add(responses.GET, "https://ok.example.org/a", body=LONG_HTML, status=200)
    responses.add(
        responses.GET,
        "https://busy.example.org/b",
        body="Too many requests",
        status=429,
        headers={"retry-after": "45"},
    )
    f = HttpFetcher("test-agent")
    try:
        r_ok = f.fetch("https://ok.example.org/a")
        assert r_ok.ok and r_ok.method is AccessMethod.HTTP and r_ok.http_status == 200
        r_429 = f.fetch("https://busy.example.org/b")
        assert r_429.status is AccessStatus.RATE_LIMITED and r_429.retry_after == 45.0
    finally:
        f.close()


@responses.activate
def test_http_fetcher_timeout_and_connection_error():
    responses.add(responses.GET, "https://slow.example.org/", body=requests.Timeout("timed out"))
    responses.add(responses.GET, "https://err.example.org/", body=requests.ConnectionError("refused"))
    f = HttpFetcher("test-agent")
    try:
        assert f.fetch("https://slow.example.org/").status is AccessStatus.TIMEOUT
        assert f.fetch("https://err.example.org/").status is AccessStatus.ERROR
    finally:
        f.close()


# ------------------------------------------------------------------ BrowserFetcher
class _FakeResponse:
    def __init__(self, status: int, headers: dict[str, str]):
        self.status = status
        self.headers = headers


class _FakeMouse:
    def wheel(self, dx: int, dy: int) -> None:
        pass


class _FakePage:
    def __init__(self, resp: _FakeResponse, htmls: list[str], url: str = "https://site.example.org/"):
        self._resp = resp
        self._htmls = list(htmls)
        self.url = url
        self.mouse = _FakeMouse()
        self.waits: list[int] = []

    def goto(self, url: str, wait_until: str = "domcontentloaded", timeout: int = 30000):
        return self._resp

    def wait_for_load_state(self, state: str, timeout: int = 10000) -> None:
        pass

    def wait_for_timeout(self, ms: int) -> None:
        self.waits.append(ms)

    def content(self) -> str:
        return self._htmls.pop(0) if len(self._htmls) > 1 else self._htmls[0]


class _FakeContext:
    def __init__(self, page: _FakePage):
        self._page = page
        self.closed = False

    def new_page(self) -> _FakePage:
        return self._page

    def close(self) -> None:
        self.closed = True


class _FakeBrowser:
    def __init__(self, page: _FakePage):
        self.context = _FakeContext(page)

    def new_context(self, **kwargs) -> _FakeContext:
        return self.context


def test_browser_fetcher_preserves_persistent_cloudflare_challenge(fixture_text):
    cf_html = fixture_text("cloudflare_challenge.html")
    page = _FakePage(_FakeResponse(403, {"server": "cloudflare", "cf-ray": "123"}), [cf_html, cf_html])
    bf = BrowserFetcher(challenge_wait_s=0.1)
    bf._browser = _FakeBrowser(page)
    res = bf.fetch("https://protected.example.org/")
    assert res.status is AccessStatus.CLOUDFLARE_CHALLENGE
    assert bf._browser.context.closed


def test_browser_fetcher_detects_cleared_cloudflare_interstitial(fixture_text):
    cf_html = fixture_text("cloudflare_challenge.html")
    page = _FakePage(
        _FakeResponse(403, {"server": "cloudflare", "cf-mitigated": "challenge"}),
        [cf_html, LONG_HTML],
    )
    bf = BrowserFetcher(challenge_wait_s=0.1)
    bf._browser = _FakeBrowser(page)
    res = bf.fetch("https://protected.example.org/")
    assert res.status is AccessStatus.OK


def test_browser_fetcher_empty_js_shell_becomes_error():
    shell = '<html><body><div id="root"></div><script src="a.js"></script><script src="b.js"></script><script></script></body></html>'
    page = _FakePage(_FakeResponse(200, {}), [shell, shell])
    bf = BrowserFetcher(challenge_wait_s=0.1)
    bf._browser = _FakeBrowser(page)
    res = bf.fetch("https://spa.example.org/")
    assert res.status is AccessStatus.ERROR
    assert "too little content" in res.detail


def test_browser_fetcher_handles_unavailable_playwright(monkeypatch):
    bf = BrowserFetcher()
    monkeypatch.setattr(bf, "_ensure_browser", lambda: (_ for _ in ()).throw(RuntimeError("chromium missing")))
    res = bf.fetch("https://example.org/")
    assert res.status is AccessStatus.ERROR
    assert "Browser unavailable" in res.detail


def test_browser_fetcher_skips_networkidle_when_content_renders():
    class _FastPage(_FakePage):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.networkidle_called = False
            self.wait_fn_called = False

        def wait_for_function(self, expr: str, arg=None, timeout: int = 5000) -> None:
            self.wait_fn_called = True

        def wait_for_load_state(self, state: str, timeout: int = 10000) -> None:
            self.networkidle_called = True

    page = _FastPage(_FakeResponse(200, {}), [LONG_HTML])
    bf = BrowserFetcher(challenge_wait_s=0.1)
    bf._browser = _FakeBrowser(page)
    res = bf.fetch("https://spa.example.org/")
    assert res.status is AccessStatus.OK
    assert page.wait_fn_called is True
    assert page.networkidle_called is False


# ------------------------------------------------------------------ ApiClient
@responses.activate
def test_api_client_retries_429_http_date_and_500(monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr("cancer_scraper.sources.api_client.time.sleep", sleeps.append)
    future_date = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=12), usegmt=True)
    responses.add(responses.GET, "https://api.example.org/x", status=429, headers={"Retry-After": future_date})
    responses.add(responses.GET, "https://api.example.org/x", status=503)
    responses.add(responses.GET, "https://api.example.org/x", json={"ok": True}, status=200)
    client = ApiClient("ua", max_retries=2)
    try:
        assert client.get_json("https://api.example.org/x") == {"ok": True}
        assert len(sleeps) == 2
        assert 0.0 <= sleeps[0] <= 15.0
    finally:
        client.close()


@responses.activate
def test_api_client_does_not_sleep_after_final_failure_and_wraps_bad_json(monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr("cancer_scraper.sources.api_client.time.sleep", sleeps.append)
    responses.add(responses.GET, "https://api.example.org/fail", status=429, headers={"Retry-After": "5"})
    responses.add(responses.GET, "https://api.example.org/fail", status=429, headers={"Retry-After": "5"})
    responses.add(responses.GET, "https://api.example.org/badjson", body="<html>not json</html>", status=200)
    client = ApiClient("ua", max_retries=1)
    try:
        with pytest.raises(ApiError, match="429"):
            client.get_json("https://api.example.org/fail")
        assert sleeps == [5.0]  # slept once between attempts, not after the final failure
        with pytest.raises(ApiError, match="Invalid JSON"):
            client.get_json("https://api.example.org/badjson")
    finally:
        client.close()
