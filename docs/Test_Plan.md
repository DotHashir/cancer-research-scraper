# Software Test Plan & Verification Report
## Smart Web Automation for Cancer Research Data Collection

**Course:** Software Engineering – BESE-16 A&B · **Client:** Victreat Health Tech  
**Test Suite Status:** **99 / 99 Automated Tests Passing (`python -m pytest -v`)**

---

## 1. Verification Objectives
Verify that every functional requirement (`FR-01` – `FR-18`) and non-functional quality requirement (`NFR-01` – `NFR-10`) defined in `docs/SRS.md` (and `docs/deliverables/Assignment_2_SRS_Document.docx`) is satisfied, with emphasis on:
1. Accurate classification of HTTP and browser responses (Cloudflare challenges, CAPTCHAs, HTTP 429 rate limits, JS-rendered shells, and blocks), including post-wait browser re-checks.
2. Strict politeness (`robots.txt`, minimum per-domain delay) and per-domain circuit-breaker cooldowns (with automatic recovery on Tier-2 browser success and no false penalties on pre-flight skips).
3. Multi-source retrieval, fail-over (`PubMed` → `Europe PMC`), and record merging (`ChEMBL` + `OpenFDA`) across Clinical Trials, Research Papers, and Cancer Drugs.
4. Lossless SQLite persistence, parameterized queries, automatic schema migration, CSV/JSON export, CLI validation, and Starlette web application stability.

## 2. Testing Levels & Tools

| Level | Scope | Tools & Approach |
|---|---|---|
| **Unit Testing** | Classifiers, `robots.txt` checker, HTTP/Browser fetchers, `ApiClient`, parsers, circuit breaker, entity extractors, storage | `pytest`, `responses` HTTP mocking, lightweight browser doubles, trimmed real API fixtures (`tests/fixtures/`) |
| **Integration Testing** | Full `AccessPipeline` orchestration across HTTP, Browser, and multi-type APIs | `pytest` with injected `FakeFetcher` & `FakeSource` doubles (100% offline & deterministic) |
| **CLI & UI Smoke Testing** | Argument parsing, list/stats/export/scrape-file commands, and ASGI execution of web frontend & REST API endpoints | `cancer_scraper.cli.main` + Starlette ASGI test harness |
| **System / Live Testing** | End-to-end CLI runs against live websites and all 5 public APIs | `cancer_scraper` CLI + SQLite inspection |

---

## 3. Automated Test Suite Summary (99 Test Cases)

| Test File | Count | Requirements Covered | Key Scenarios Verified |
|---|---:|---|---|
| `tests/test_detection.py` | 11 | FR-05, FR-07, NFR-03 | Normal HTML, Cloudflare JS/403 markers, `cf-mitigated` header, CF-served normal pages (no false positives), HTTP 429 & `503 + Retry-After`, CAPTCHA markers, soft 200 block pages, empty SPA shells, 5xx errors, delta-seconds & HTTP-date `Retry-After` parsing |
| `tests/test_failure_tracker.py` | 11 | FR-06, FR-07, FR-09, NFR-02 | Domain extraction, immediate circuit opening on Cloudflare/CAPTCHA/403, threshold opening on repeated timeouts, counter reset & circuit recovery on `OK`, pre-flight skip isolation (`robots_disallowed` / `skipped_failing_domain`), `Retry-After` precedence, per-domain politeness sleep (`wait_turn`) including zero-clock first call, snapshot/reset |
| `tests/test_fetchers_and_robots.py` | 11 | FR-01, FR-02, FR-03, FR-04, FR-05, FR-07, NFR-01, NFR-04, NFR-05 | `RobotsChecker` allow/disallow rules, per-host caching, 404/error permissiveness, non-HTTP scheme rejection; `HttpFetcher` OK/timeout/error and case-insensitive `retry-after`; `BrowserFetcher` persistent Cloudflare challenge preservation, auto-forwarded interstitial clearing, empty JS shell error, missing Playwright fallback; `ApiClient` HTTP-date 429 & 5xx retry, no trailing sleep, invalid JSON wrapping |
| `tests/test_extraction_and_api.py` | 12 | FR-10, FR-11, FR-12, FR-13, NFR-04 | BeautifulSoup title/meta/heading/keyword extraction, missing meta `content` safety, NCT ID normalization, URL slug query fallback (`KEYNOTE-355`), ClinicalTrials.gov v2 JSON parsing, missing-field resilience, pagination via `nextPageToken`, default `cancer` scope, 404 ID skipping, HTTP-date `Retry-After` handling |
| `tests/test_papers_and_drugs.py` | 20 | FR-11, FR-14, FR-15, NFR-04 | PMID & DOI regex extraction, INN oncology drug-stem frequency ranking, PubMed XML parsing & `esearch`→`efetch` chaining, Europe PMC JSON parsing & fallback IDs, ChEMBL molecule/indication/mechanism enrichment, exact drug-name priority with `approved_only` filtering, missing molecule ID guard, OpenFDA label parsing & quote sanitization, `CancerDrug.merge()` |
| `tests/test_storage.py` | 9 | FR-16, FR-17, FR-18, NFR-07, NFR-08, NFR-10 | Trials/Papers/Drugs/Pages SQLite CRUD, idempotent `INSERT OR REPLACE` deduplication, per-method success/challenge rate aggregation (`access_stats`), CSV & JSON export validation, header-preserving empty CSV export, input validation, automatic `ALTER TABLE` schema migration |
| `tests/test_pipeline.py` | 12 | FR-01 – FR-09, FR-11, FR-12, FR-13, NFR-05 | Tier-1 HTTP success + NCT enrichment, URL NCT priority over page links, Tier-2 Playwright fallback on JS shell, at-most-one browser load on timeout (`FR-03`), circuit recovery on browser success, Cloudflare challenge single browser check + API fallback + domain cooldown skip, 429 non-escalation, single transient HTTP retry, `robots.txt` disallow handling, graceful API error logging |
| `tests/test_pipeline_multitype.py` | 6 | FR-11, FR-12, FR-14, FR-15, NFR-06 | Automatic fail-over from PubMed failure to Europe PMC, ChEMBL + OpenFDA drug merging by normalized INN, simultaneous enrichment of NCT + PMID + drug names from one article, multi-type fallback on blocked URLs, `--types` filtering, invalid data-type rejection |
| `tests/test_cli_and_dashboard.py` | 7 | FR-17, FR-18, NFR-05, NFR-09, NFR-10 | CLI `stats`, `list` (`trials`, `papers`, `drugs`, `pages`), `export`, `scrape-file` missing/empty file handling, `--limit`/`--types` validation, non-mutating `Settings` isolation; `.env` loading & SQLite WAL mode; Starlette web app ASGI tests covering `/`, `/workspace`, `/api/summary`, `/api/records/*`, `/api/pages`, `/api/logs`, `/api/related`, `/api/demo/load`, `/api/export/*` (incl. header-preserving empty CSV), `/api/search`, and `/api/scrape` validation & batch truncation |
| **Total** | **99** | **FR-01–FR-18, NFR-01–NFR-10** | **100% passing offline suite** |

---

## 4. Requirements Traceability Matrix (RTM)

### Functional Requirements

| SRS ID | Summary | Primary Module(s) | Automated Test File(s) | Status |
|---|---|---|---|---|
| **FR-01** | Check `robots.txt` before fetching; skip disallowed URLs to APIs | `robots.py`, `pipeline.py` | `test_fetchers_and_robots.py`, `test_pipeline.py` | Verified |
| **FR-02** | Tier-1 HTTP GET with honest User-Agent and bounded timeout | `fetchers/http_fetcher.py`, `config.py` | `test_fetchers_and_robots.py`, `test_pipeline.py` | Verified |
| **FR-03** | At most one headless Playwright browser load on JS shell / block | `pipeline.py`, `fetchers/browser_fetcher.py` | `test_pipeline.py`, `test_fetchers_and_robots.py` | Verified |
| **FR-04** | Wait/scroll for dynamic content without CAPTCHA solving | `fetchers/browser_fetcher.py` | `test_fetchers_and_robots.py` | Verified |
| **FR-05** | Classify responses (OK, JS, Cloudflare, CAPTCHA, blocked, 429, 404, timeout, error) | `detection.py`, `models.py` | `test_detection.py`, `test_fetchers_and_robots.py` | Verified |
| **FR-06** | Minimum delay (default 2s) between requests to same domain | `failure_tracker.py`, `config.py` | `test_failure_tracker.py` | Verified |
| **FR-07** | Respect `Retry-After` on HTTP 429; do not escalate to browser | `detection.py`, `failure_tracker.py`, `pipeline.py` | `test_detection.py`, `test_failure_tracker.py`, `test_fetchers_and_robots.py`, `test_pipeline.py` | Verified |
| **FR-08** | Retry only transient timeout/error (default 1); never retry hard blocks | `models.py`, `pipeline.py` | `test_pipeline.py` | Verified |
| **FR-09** | Per-domain cooldown (default 15 min) after hard block or repeated failures | `failure_tracker.py`, `pipeline.py` | `test_failure_tracker.py`, `test_pipeline.py` | Verified |
| **FR-10** | Extract title, meta description, H1–H3, text excerpt, cancer keywords | `extractor.py` | `test_extraction_and_api.py` | Verified |
| **FR-11** | Detect NCT, PMID, DOI, and INN drug names; enrich via official APIs | `extractor.py`, `pipeline.py` | `test_extraction_and_api.py`, `test_papers_and_drugs.py`, `test_pipeline.py`, `test_pipeline_multitype.py` | Verified |
| **FR-12** | Fallback to official APIs using URL IDs or URL-path keywords + condition | `extractor.py`, `pipeline.py` | `test_extraction_and_api.py`, `test_pipeline.py`, `test_pipeline_multitype.py` | Verified |
| **FR-13** | Search ClinicalTrials.gov by condition, term, intervention, location, status | `sources/clinicaltrials.py` | `test_extraction_and_api.py`, `test_pipeline.py` | Verified |
| **FR-14** | Search PubMed papers with automatic fail-over to Europe PMC | `sources/papers.py`, `pipeline.py` | `test_papers_and_drugs.py`, `test_pipeline_multitype.py` | Verified |
| **FR-15** | Search cancer drugs merging ChEMBL pharmacology + OpenFDA labels | `sources/drugs.py`, `models.py`, `pipeline.py` | `test_papers_and_drugs.py`, `test_pipeline_multitype.py` | Verified |
| **FR-16** | Deduplicated SQLite persistence across all 5 tables | `storage.py` | `test_storage.py` | Verified |
| **FR-17** | Filter stored records and export any table to CSV / JSON | `storage.py`, `cli.py`, `web/server.py` | `test_storage.py`, `test_cli_and_dashboard.py` | Verified |
| **FR-18** | Log every attempt and compute per-method access statistics | `storage.py`, `cli.py`, `web/server.py` | `test_storage.py`, `test_cli_and_dashboard.py` | Verified |

### Non-Functional Requirements

| SRS ID | Category | Verification Basis | Status |
|---|---|---|---|
| **NFR-01** | Performance (timeouts) | Bounded `CRS_TIMEOUT` (20s) & `CRS_BROWSER_TIMEOUT_MS` (30s); `test_fetchers_and_robots.py` | Verified |
| **NFR-02** | Politeness (2s delay) | `FailureTracker.wait_turn`; `test_failure_tracker.py` | Verified |
| **NFR-03** | Ethics & Legal (no evasion) | Code inspection (`detection.py`, `browser_fetcher.py`); zero stealth/CAPTCHA-solving code | Verified |
| **NFR-04** | Compliance (API rate limits) | `ApiClient` throttling (`0.34s` PubMed / `0.26s` OpenFDA) + `Retry-After`; `test_fetchers_and_robots.py`, `test_extraction_and_api.py` | Verified |
| **NFR-05** | Reliability (fault isolation) | Per-source/per-URL error catching & logging; `test_pipeline.py`, `test_cli_and_dashboard.py` | Verified |
| **NFR-06** | Availability (PubMed fail-over) | Automatic fallback to Europe PMC; `test_pipeline_multitype.py` | Verified |
| **NFR-07** | Data Integrity (no duplicates) | Primary keys + `INSERT OR REPLACE`; `test_storage.py` | Verified |
| **NFR-08** | Security (parameterized SQL & env keys) | `?` placeholders (incl. `LIMIT ?`), `os.environ` API keys; `storage.py`, `test_storage.py` | Verified |
| **NFR-09** | Usability (CLI + Web App) | `--help` on all subcommands + Starlette web UI (`web/server.py`); `test_cli_and_dashboard.py` | Verified |
| **NFR-10** | Portability (Python 3.10+, UTF-8) | Cross-platform `pathlib`, explicit `encoding="utf-8"` I/O; `test_storage.py`, `test_cli_and_dashboard.py` | Verified |

---

## 5. Empirical Access-Evaluation Procedure (Cloudflare & Browser Research Question)

1. Curate a representative list of oncology URLs in `examples/urls.txt` (static government portals such as `cancer.gov`, JS-rendered registries such as `clinicaltrials.gov/study/...`, encyclopedia/news articles, and WAF/Cloudflare-protected publisher pages).
2. Execute `python -m cancer_scraper scrape-file examples/urls.txt --condition "breast cancer"`.
3. Inspect empirical metrics via `python -m cancer_scraper stats` or the **Access Evaluation** dashboard tab.
4. Export raw telemetry via `python -m cancer_scraper export access_log --format csv` to report attempts, success %, challenge rate, blocked rate, and mean latency (ms) per access tier without assuming evasion.
