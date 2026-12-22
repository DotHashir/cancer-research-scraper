"""The access pipeline – the heart of the system.

    URL ──► robots.txt / circuit-breaker check
        ──► Level 1: HTTP request ── ok ──────────────► extract + enrich identifiers
        │        │ needs JS / blocked / challenge
        ──► Level 2: browser automation ── ok ────────► extract + enrich identifiers
        │        │ still denied / rate limited / failed
        ──► Level 3: alternative official sources
                 trials → ClinicalTrials.gov
                 papers → PubMed, fail-over Europe PMC
                 drugs  → ChEMBL, enriched with OpenFDA labels

Each attempt is classified, logged to the database (for evaluation), and fed to
the failure tracker so failing domains are not retried repeatedly.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor

from .config import Settings, settings as default_settings
from .extractor import build_query, extract_page, find_dois, find_drug_names, find_nct_ids, find_pmids
from .failure_tracker import FailureTracker
from .fetchers import BrowserFetcher, Fetcher, HttpFetcher
from .models import (DATA_TYPES, AccessMethod, AccessStatus, CancerDrug, ClinicalTrial, CollectionReport,
                     FetchResult, Record, ResearchPaper)
from .robots import RobotsChecker
from .sources import AlternativeSource, default_sources
from .storage import Storage

log = logging.getLogger(__name__)

# Statuses for which trying a real browser is worthwhile. Rate limiting is
# excluded on purpose: the right response to a 429 is to back off, not to switch tools.
BROWSER_ELIGIBLE = {
    AccessStatus.NEEDS_JAVASCRIPT,
    AccessStatus.CLOUDFLARE_CHALLENGE,
    AccessStatus.BLOCKED,
    AccessStatus.ERROR,
    AccessStatus.TIMEOUT,
}
REPORT_FIELD = {"trials": "trials", "papers": "papers", "drugs": "drugs"}


class AccessPipeline:
    def __init__(
        self,
        cfg: Settings | None = None,
        storage: Storage | None = None,
        http_fetcher: Fetcher | None = None,
        browser_fetcher: Fetcher | None = None,
        sources: list[AlternativeSource] | None = None,
        robots: RobotsChecker | None = None,
        tracker: FailureTracker | None = None,
        on_event: Callable[[str], None] | None = None,
    ):
        self.cfg = cfg or default_settings
        self._owns_storage = storage is None
        self.storage = storage or Storage(self.cfg.db_path)
        self.http = http_fetcher or HttpFetcher(self.cfg.user_agent, self.cfg.request_timeout, self.cfg.min_content_chars)
        self.browser = browser_fetcher if browser_fetcher is not None else (
            BrowserFetcher(self.cfg.browser_timeout_ms, self.cfg.min_content_chars) if self.cfg.enable_browser else None
        )
        self.sources = sources if sources is not None else default_sources(self.cfg.user_agent)
        self._owns_robots = robots is None and self.cfg.respect_robots_txt
        self.robots = robots if robots is not None else (RobotsChecker(self.cfg.user_agent) if self.cfg.respect_robots_txt else None)
        self.tracker = tracker or FailureTracker(
            self.cfg.failure_threshold, self.cfg.failure_cooldown, self.cfg.min_domain_interval
        )
        self.on_event = on_event or (lambda msg: log.info(msg))
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ helpers
    def _record(self, report: CollectionReport, result: FetchResult) -> FetchResult:
        with self._lock:
            report.attempts.append(result)
            self.storage.log_attempt(result)
            if result.method is not AccessMethod.API:
                self.tracker.record(result.url, result.status, result.retry_after)
            self.on_event(f"[{result.method.value}] {result.status.value} ({result.http_status or '-'}) – {result.detail}")
        return result

    def _attempt(self, report: CollectionReport, fetcher: Fetcher, url: str,
                 max_retries: int | None = None, throttle: bool = True) -> FetchResult:
        retries = self.cfg.max_retries if max_retries is None else max_retries
        result = None
        for attempt in range(retries + 1):
            if throttle or attempt > 0:
                self.tracker.wait_turn(url)
            result = self._record(report, fetcher.fetch(url))
            if not result.status.is_transient or attempt == retries:
                break
            backoff = 2 ** attempt
            self.on_event(f"Transient failure, retrying ({attempt + 1}/{retries}) in {backoff}s")
            time.sleep(backoff)
        return result  # type: ignore[return-value]

    def _skip(self, report: CollectionReport, url: str, method: AccessMethod, status: AccessStatus, detail: str) -> None:
        self._record(report, FetchResult(url, method, status, detail=detail))

    def sources_for(self, data_type: str) -> list[AlternativeSource]:
        return [s for s in self.sources if s.data_type == data_type]

    def _call_source(self, src: AlternativeSource, call: Callable[[AlternativeSource], list[Record]],
                     report: CollectionReport) -> list[Record]:
        start = time.perf_counter()
        try:
            records = call(src)
            status, detail = AccessStatus.OK, f"{len(records)} record(s) from {src.name}"
        except Exception as exc:  # keep going with the next source
            records, status, detail = [], AccessStatus.ERROR, f"{src.name}: {exc}"
        self._record(report, FetchResult(
            url=f"api://{src.name}", method=AccessMethod.API, status=status,
            elapsed_ms=int((time.perf_counter() - start) * 1000), detail=detail[:300],
        ))
        return records

    def _from_sources(self, data_type: str, call: Callable[[AlternativeSource], list[Record]],
                      report: CollectionReport) -> list[Record]:
        """Fail-over across sources of one data type; drugs are additionally enriched/merged."""
        srcs = self.sources_for(data_type)
        for i, src in enumerate(srcs):
            records = self._call_source(src, call, report)
            if not records:
                continue
            if data_type == "drugs":
                records = self._enrich_drugs(records, srcs[i + 1:], report)  # type: ignore[arg-type]
            return records
        return []

    def _enrich_drugs(self, drugs: list[CancerDrug], others: list[AlternativeSource], report: CollectionReport) -> list[CancerDrug]:
        merged = {d.name: d for d in drugs}
        names = list(merged)
        for src in others:
            for extra in self._call_source(src, lambda s: s.get_by_ids(names), report):
                if extra.name in merged:
                    merged[extra.name].merge(extra)
        return list(merged.values())

    def _set(self, report: CollectionReport, data_type: str, records: Iterable[Record]) -> None:
        setattr(report, REPORT_FIELD[data_type], list(records))

    # ------------------------------------------------------------------ main flow
    def collect_url(self, url: str, condition: str = "", alt_limit: int = 10,
                    data_types: Iterable[str] = DATA_TYPES) -> CollectionReport:
        data_types = list(dict.fromkeys(t for t in data_types if t in DATA_TYPES))
        report = CollectionReport(url=url)
        page_result: FetchResult | None = None

        if self.robots is not None and not self.robots.allowed(url):
            self._skip(report, url, AccessMethod.HTTP, AccessStatus.ROBOTS_DISALLOWED, "Disallowed by robots.txt")
            report.notes.append("robots.txt disallows this URL; using alternative sources.")
        elif not self.tracker.can_attempt(url):
            wait = self.tracker.seconds_until_allowed(url)
            self._skip(report, url, AccessMethod.HTTP, AccessStatus.SKIPPED_FAILING_DOMAIN,
                       f"Domain recently failed; cooling down for {wait:.0f}s")
            report.notes.append("Domain is in cooldown after recent failures; not retrying.")
        else:
            # Level 1 – HTTP
            r = self._attempt(report, self.http, url)
            if r.ok:
                page_result = r
            elif r.status in BROWSER_ELIGIBLE and self.browser is not None:
                # Level 2 – browser: at most one evaluation attempt (SRS FR-03).
                # Skip the inter-request sleep when escalating immediately from an empty JS shell.
                self.on_event("Plain request insufficient – evaluating browser automation")
                b = self._attempt(
                    report, self.browser, url, max_retries=0,
                    throttle=r.status is not AccessStatus.NEEDS_JAVASCRIPT,
                )
                if b.ok:
                    page_result = b
                elif b.status.is_access_denial:
                    report.notes.append(f"Browser access also denied ({b.status.value}); not retrying.")
            elif r.status is AccessStatus.RATE_LIMITED:
                report.notes.append(
                    f"Rate limited; backing off{f' for {r.retry_after:.0f}s' if r.retry_after else ''} – not retrying."
                )

        if page_result is not None:
            page = extract_page(page_result.html, page_result.final_url or url, page_result.method.value)
            self.storage.save_page(page)
            report.page = page
            report.final_method = page_result.method
            self._enrich_from_page(report, url, page, data_types, alt_limit)
        else:
            self._alternative(report, url, condition, data_types, alt_limit)
        if report.records:
            self.storage.save(report.records)
        return report

    def _ids_in_url(self, url: str) -> dict[str, list[str]]:
        return {
            "trials": find_nct_ids(url),
            "papers": find_pmids(url) + [f"DOI:{d}" for d in find_dois(url)],
            "drugs": find_drug_names(url),
        }

    def _enrich_from_page(self, report, url, page, data_types, alt_limit) -> None:
        """Look up identifiers found on an accessible page in the official registries.

        If the URL itself names a record, only that one is used (pages often link to unrelated items).
        """
        url_ids = self._ids_in_url(url)
        page_ids = {
            "trials": page.nct_ids,
            "papers": page.pmids + [f"DOI:{d}" for d in page.dois],
            "drugs": page.drug_names,
        }
        caps = {"trials": alt_limit, "papers": alt_limit, "drugs": min(alt_limit, 5)}
        tasks = [
            (t, (url_ids[t] or page_ids[t])[: caps[t]])
            for t in data_types
        ]
        tasks = [(t, ids) for t, ids in tasks if ids]
        if len(tasks) <= 1:
            for t, ids in tasks:
                self._set(report, t, self._from_sources(t, lambda s, ids=ids: s.get_by_ids(ids), report))
            return

        with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
            futures = {
                t: pool.submit(self._from_sources, t, lambda s, ids=ids: s.get_by_ids(ids), report)
                for t, ids in tasks
            }
            for t, fut in futures.items():
                self._set(report, t, fut.result())

    def _alternative(self, report, url, condition, data_types, alt_limit) -> None:
        self.on_event("Page inaccessible – searching alternative official sources")
        report.used_alternative_source = True
        url_ids = self._ids_in_url(url)
        query = build_query(url)
        cond = condition or "cancer"
        self.on_event(f"Alternative-source query: term='{query}' condition='{cond}'")

        def _fetch_type(t: str) -> list[Record]:
            records: list[Record] = []
            if url_ids[t]:
                records = self._from_sources(t, lambda s, ids=url_ids[t]: s.get_by_ids(ids), report)
            if not records:
                limit = min(alt_limit, 5) if t == "drugs" else alt_limit
                if t == "drugs":
                    # ChEMBL searches drugs by name; without a drug name, search by condition.
                    call = lambda s, lim=limit: s.search(query="", condition=condition or query or "cancer", limit=lim)
                else:
                    call = lambda s, lim=limit: s.search(query=query, condition=cond, limit=lim)
                records = self._from_sources(t, call, report)
            return records

        if len(data_types) <= 1:
            for t in data_types:
                self._set(report, t, _fetch_type(t))
        else:
            with ThreadPoolExecutor(max_workers=len(data_types)) as pool:
                futures = {t: pool.submit(_fetch_type, t) for t in data_types}
                for t, fut in futures.items():
                    self._set(report, t, fut.result())
        if report.records:
            report.final_method = AccessMethod.API

    # ------------------------------------------------------------------ direct API search
    def search(self, data_type: str, query: str = "", condition: str = "", limit: int = 20, **filters) -> list[Record]:
        if data_type not in DATA_TYPES:
            raise ValueError(f"data_type must be one of {DATA_TYPES}")
        report = CollectionReport(url=f"api-search:{data_type}")
        records = self._from_sources(
            data_type, lambda s: s.search(query=query, condition=condition, limit=limit, **filters), report)
        self.storage.save(records)
        return records

    def search_trials(self, query: str = "", condition: str = "cancer", limit: int = 20, **filters) -> list[ClinicalTrial]:
        return self.search("trials", query, condition, limit, **filters)  # type: ignore[return-value]

    def search_papers(self, query: str = "", condition: str = "", limit: int = 20, **filters) -> list[ResearchPaper]:
        return self.search("papers", query, condition, limit, **filters)  # type: ignore[return-value]

    def search_drugs(self, query: str = "", condition: str = "", limit: int = 10, **filters) -> list[CancerDrug]:
        return self.search("drugs", query, condition, limit, **filters)  # type: ignore[return-value]

    def close(self) -> None:
        for f in (self.http, self.browser):
            if f is not None:
                f.close()
        for src in self.sources:
            src.close()
        if self._owns_robots and self.robots is not None and hasattr(self.robots, "close"):
            self.robots.close()
        if self._owns_storage:
            self.storage.close()

    def __enter__(self) -> "AccessPipeline":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
