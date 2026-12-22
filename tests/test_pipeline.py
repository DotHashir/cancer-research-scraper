"""Pipeline tests use fake fetchers/sources so they run offline and deterministically."""

from cancer_scraper.failure_tracker import FailureTracker
from cancer_scraper.fetchers.base import Fetcher
from cancer_scraper.models import AccessMethod, AccessStatus, ClinicalTrial, FetchResult
from cancer_scraper.pipeline import AccessPipeline
from cancer_scraper.sources.base import AlternativeSource


class FakeFetcher(Fetcher):
    def __init__(self, method, outcomes):
        self.method, self.outcomes, self.calls = method, list(outcomes), []

    def fetch(self, url):
        self.calls.append(url)
        status, html = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        return FetchResult(url, self.method, status, http_status=200 if status is AccessStatus.OK else 403, html=html, final_url=url)


class FakeSource(AlternativeSource):
    name = "fake"
    data_type = "trials"

    def __init__(self, fail=False):
        self.fail, self.searches, self.id_lookups = fail, [], []

    def search(self, query="", condition="", limit=20, **filters):
        if self.fail:
            raise RuntimeError("API down")
        self.searches.append((query, condition, limit))
        return [ClinicalTrial(nct_id="NCT11111111", title=f"{condition} trial")]

    def get_by_ids(self, ids):
        self.id_lookups.append(list(ids))
        return [ClinicalTrial(nct_id=i, title="by id") for i in ids]


def build(cfg, storage, http, browser=None, source=None):
    src = source or FakeSource()
    p = AccessPipeline(cfg, storage=storage, http_fetcher=http, browser_fetcher=browser, sources=[src],
                       robots=None, tracker=FailureTracker(2, 900, 0), on_event=lambda m: None)
    return p, src


def test_http_success_extracts_and_enriches(cfg, storage, fixture_text):
    http = FakeFetcher(AccessMethod.HTTP, [(AccessStatus.OK, fixture_text("article.html"))])
    browser = FakeFetcher(AccessMethod.BROWSER, [(AccessStatus.OK, "")])
    p, src = build(cfg, storage, http, browser)
    r = p.collect_url("https://news.example.org/a")
    assert r.final_method is AccessMethod.HTTP
    assert r.page and r.page.nct_ids
    assert browser.calls == []                         # browser not needed
    assert src.id_lookups == [["NCT02819518", "NCT03036488"]]
    assert storage.counts() == {"trials": 2, "papers": 0, "drugs": 0, "pages": 1, "access_log": 2}


def test_js_page_falls_back_to_browser(cfg, storage, fixture_text):
    http = FakeFetcher(AccessMethod.HTTP, [(AccessStatus.NEEDS_JAVASCRIPT, "<div id=root></div>")])
    browser = FakeFetcher(AccessMethod.BROWSER, [(AccessStatus.OK, fixture_text("article.html"))])
    p, _ = build(cfg, storage, http, browser)
    r = p.collect_url("https://spa.example.org/")
    assert r.final_method is AccessMethod.BROWSER and not r.used_alternative_source


def test_challenge_everywhere_uses_alternative_source_without_retrying(cfg, storage):
    http = FakeFetcher(AccessMethod.HTTP, [(AccessStatus.CLOUDFLARE_CHALLENGE, "")])
    browser = FakeFetcher(AccessMethod.BROWSER, [(AccessStatus.CLOUDFLARE_CHALLENGE, "")])
    p, src = build(cfg, storage, http, browser)
    r = p.collect_url("https://protected.example.org/breast-cancer-trials", condition="breast cancer")
    assert len(http.calls) == 1 and len(browser.calls) == 1   # no hammering
    assert r.used_alternative_source and r.final_method is AccessMethod.API
    assert src.searches and src.searches[0][1] == "breast cancer"
    assert "breast" in src.searches[0][0]
    assert any("not retrying" in n for n in r.notes)

    # Second request to the same domain is skipped entirely (circuit open).
    r2 = p.collect_url("https://protected.example.org/other")
    assert len(http.calls) == 1
    assert r2.attempts[0].status is AccessStatus.SKIPPED_FAILING_DOMAIN


def test_url_nct_id_takes_priority_over_page_links(cfg, storage, fixture_text):
    http = FakeFetcher(AccessMethod.HTTP, [(AccessStatus.OK, fixture_text("article.html"))])
    p, src = build(cfg, storage, http)
    p.collect_url("https://registry.example.org/study/NCT02819518")
    assert src.id_lookups == [["NCT02819518"]]


def test_rate_limit_does_not_escalate_to_browser(cfg, storage):
    http = FakeFetcher(AccessMethod.HTTP, [(AccessStatus.RATE_LIMITED, "")])
    browser = FakeFetcher(AccessMethod.BROWSER, [(AccessStatus.OK, "")])
    p, _ = build(cfg, storage, http, browser)
    r = p.collect_url("https://busy.example.org/x")
    assert browser.calls == [] and r.used_alternative_source


def test_transient_error_retried_once(cfg, storage, fixture_text, monkeypatch):
    monkeypatch.setattr("cancer_scraper.pipeline.time.sleep", lambda s: None)
    http = FakeFetcher(AccessMethod.HTTP, [(AccessStatus.TIMEOUT, ""), (AccessStatus.OK, fixture_text("article.html"))])
    p, _ = build(cfg, storage, http)
    r = p.collect_url("https://slow.example.org/")
    assert len(http.calls) == 2 and r.final_method is AccessMethod.HTTP


def test_nct_id_in_url_looked_up_directly(cfg, storage):
    http = FakeFetcher(AccessMethod.HTTP, [(AccessStatus.BLOCKED, "")])
    p, src = build(cfg, storage, http, browser=None)
    r = p.collect_url("https://blocked.example.org/study/NCT04379596")
    assert src.id_lookups == [["NCT04379596"]] and src.searches == []
    assert r.trials[0].nct_id == "NCT04379596"


def test_robots_disallowed_goes_to_alternative(cfg, storage):
    class DenyAll:
        def allowed(self, url):
            return False

    http = FakeFetcher(AccessMethod.HTTP, [(AccessStatus.OK, "")])
    p, src = build(cfg, storage, http)
    p.robots = DenyAll()
    r = p.collect_url("https://private.example.org/")
    assert http.calls == [] and r.attempts[0].status is AccessStatus.ROBOTS_DISALLOWED and src.searches


def test_failing_source_is_logged_not_raised(cfg, storage):
    http = FakeFetcher(AccessMethod.HTTP, [(AccessStatus.BLOCKED, "")])
    p, _ = build(cfg, storage, http, source=FakeSource(fail=True))
    r = p.collect_url("https://blocked.example.org/x")
    assert not r.success
    assert r.attempts[-1].method is AccessMethod.API and r.attempts[-1].status is AccessStatus.ERROR


def test_search_trials_stores_results(cfg, storage):
    p, _ = build(cfg, storage, FakeFetcher(AccessMethod.HTTP, [(AccessStatus.OK, "")]))
    trials = p.search_trials(condition="lymphoma", limit=5)
    assert trials and storage.counts()["trials"] == 1


def test_browser_attempted_at_most_once_on_timeout(cfg, storage, monkeypatch):
    monkeypatch.setattr("cancer_scraper.pipeline.time.sleep", lambda s: None)
    http = FakeFetcher(AccessMethod.HTTP, [(AccessStatus.NEEDS_JAVASCRIPT, "")])
    browser = FakeFetcher(AccessMethod.BROWSER, [(AccessStatus.TIMEOUT, "")])
    p, _ = build(cfg, storage, http, browser)
    r = p.collect_url("https://slow-spa.example.org/")
    assert len(browser.calls) == 1  # SRS FR-03: at most one browser load
    assert r.used_alternative_source


def test_browser_success_recovers_domain_circuit(cfg, storage, fixture_text):
    http = FakeFetcher(AccessMethod.HTTP, [(AccessStatus.BLOCKED, "")])
    browser = FakeFetcher(AccessMethod.BROWSER, [(AccessStatus.OK, fixture_text("article.html"))])
    p, _ = build(cfg, storage, http, browser)
    r1 = p.collect_url("https://js-protected.example.org/p1")
    assert r1.final_method is AccessMethod.BROWSER
    # Next URL on the same domain should NOT be skipped because browser succeeded
    r2 = p.collect_url("https://js-protected.example.org/p2")
    assert r2.attempts[0].status is not AccessStatus.SKIPPED_FAILING_DOMAIN
    assert r2.final_method is AccessMethod.BROWSER


def test_js_escalation_skips_inter_request_sleep(cfg, storage, fixture_text):
    sleeps: list[float] = []
    tracker = FailureTracker(2, 900, min_interval=2.0, clock=lambda: 10.0, sleeper=sleeps.append)
    http = FakeFetcher(AccessMethod.HTTP, [(AccessStatus.NEEDS_JAVASCRIPT, "<div id=root></div>")])
    browser = FakeFetcher(AccessMethod.BROWSER, [(AccessStatus.OK, fixture_text("article.html"))])
    p = AccessPipeline(
        cfg, storage=storage, http_fetcher=http, browser_fetcher=browser,
        sources=[FakeSource()], robots=None, tracker=tracker, on_event=lambda m: None,
    )
    r = p.collect_url("https://spa.example.org/")
    assert r.final_method is AccessMethod.BROWSER
    assert sleeps == []
