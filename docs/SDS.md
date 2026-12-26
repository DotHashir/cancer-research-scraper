# Software Design Specification (SDS)
## Smart Web Automation for Cancer Research Data Collection

**Course:** Software Engineering – BESE-16 A&B  
**Assignment:** Assignment 3 – Software Design Specification (Due: 16-12-2026)  
**NSTP Company:** Victreat Health Tech — Contact: Abdullah Waqar (`info@victreat.com`)  
**Document Version:** 1.0  
**Format:** IEEE Std 1016-2009 Software Design Description (SDD)

### Group Members

| Sr. # | Name | CMS ID |
| --- | --- | --- |
| 1 | Aisha Naeem | 540800 |
| 2 | Aiza Azad | 547267 |
| 3 | Shanzeh Ayub | 542888 |
| 4 | Hashir Saleem | 549261 |

### NSTP Company / Client Contact

| Field | Details |
| --- | --- |
| Company Name | Victreat Health Tech (NSTP) |
| Contact Person | Abdullah Waqar |
| Contact Email | `info@victreat.com` |

### Revision History

| Version | Date | Prepared By | Description |
| --- | --- | --- | --- |
| 1.0 | 16-12-2026 | BESE-16 Project Group | Initial Software Design Specification prepared for Victreat Health Tech (Assignment 3). |

### Table of Contents

| Section | Title |
| --- | --- |
| 1 | Introduction (1.1 Purpose, 1.2 Scope, 1.3 Definitions & Acronyms, 1.4 References) |
| 2 | System Overview (2.1 System Description, 2.2 Major Features, 2.3 Intended Users, 2.4 Operating Environment) |
| 3 | Architectural Design (3.1 High-Level Architecture, 3.2 Subsystem Descriptions, 3.3 Component Responsibilities, 3.4 Technology Stack Overview) |
| 4 | Detailed Design (4.1 Component/Class Design, 4.2 Interface Design, 4.3 Data Design, 4.4 Behavior Modeling, 4.5 Algorithm Design) |
| 5 | User Interface Design (5.1 Screens and Wireframes, 5.2 Navigation Flow, 5.3 UI Behavior Specification) |
| 6 | External Interface Design (6.1 Hardware Interfaces, 6.2 Software/API Interfaces, 6.3 Communication Protocols) |
| 7 | Non-Functional Requirements (7.1 Performance, 7.2 Security, 7.3 Reliability, 7.4 Scalability, 7.5 Maintainability) |
| 8 | Design Constraints (8.1 Hardware Limitations, 8.2 Technology Restrictions, 8.3 Standards & Compliance Requirements) |
| 9 | Assumptions and Dependencies (9.1 System Assumptions, 9.2 External Systems & Services) |
| 10 | Appendices (10.1 Glossary, 10.2 Additional Diagrams, 10.3 Supporting Documentation & Traceability) |

---

## 1. Introduction

### 1.1 Purpose

This Software Design Specification (SDS) translates the functional (`FR-01`–`FR-18`) and non-functional (`NFR-01`–`NFR-10`) requirements established in the Software Requirements Specification (SRS, Assignment 2) into a complete architectural and detailed software design for the **Smart Web Automation for Cancer Research Data Collection** platform developed for **Victreat Health Tech** at NSTP.

The document specifies the system's layered architecture, component responsibilities, class hierarchies, internal and external interfaces, SQLite relational schema, behavioral models (sequence, state machine, and activity flows), core algorithms in pseudocode, user interface wireframes, and non-functional design realizations. Its intended audience includes the course instructor/evaluators, the NSTP client contact (Mr. Abdullah Waqar), and the BESE-16 development and QA team.

### 1.2 Scope

Oncology clinical trial registries, peer-reviewed biomedical literature, and approved cancer drug records are fragmented across heterogeneous websites and public databases. Conventional web scrapers routinely fail on modern single-page applications (SPAs), rate-limited portals, or Cloudflare-protected hosts.

The designed system automates oncology research data collection using an ethical, observable **three-tier access pipeline**:

1. **Tier 1 — Standard HTTP Access (`HttpFetcher`):** Performs polite, bounded-timeout HTTP GET requests with an honest `User-Agent` header after verifying `robots.txt` compliance (`RobotsChecker`) and per-domain circuit-breaker eligibility (`FailureTracker`).
2. **Tier 2 — Headless Browser Evaluation (`BrowserFetcher`):** When Tier 1 detects a JavaScript-rendered shell (`needs_javascript`) or an initial challenge/block, the pipeline performs at most one headless Chromium load via Playwright to evaluate whether ordinary browser rendering succeeds.
3. **Tier 3 — Official Biomedical API Fallback & Enrichment (`AlternativeSource`):** Whenever a web page remains inaccessible, disallowed, rate-limited, or missing—or when biomedical identifiers (`NCT`, `PMID`, `DOI`, INN drug stems) are extracted from an accessible page—the system retrieves structured records from five official public APIs: **ClinicalTrials.gov v2**, **NCBI PubMed** (with automatic fail-over to **Europe PMC**), and **EMBL-EBI ChEMBL** (merged with **US FDA OpenFDA** drug labels).

All collected records and access telemetry are persisted in a deduplicated local **SQLite 3** database (`data/research.db`) and exposed through both a **Command-Line Interface (`cancer_scraper`)** and a **Starlette + Uvicorn Web Application (`web/server.py`)** with interactive filtering, cross-entity dossier linking, empirical access-method evaluation charts, and CSV/JSON exports.

**Design Boundary:** Consistent with SRS `NFR-03`, anti-bot handling is strictly limited to *detection, classification, telemetry logging, and polite fallback*. The design deliberately excludes CAPTCHA solvers, browser fingerprint spoofing, stealth plugins, or access-control circumvention.

### 1.3 Definitions & Acronyms

| Term / Acronym | Definition |
| --- | --- |
| **SDS / SDD** | Software Design Specification / Software Design Description (IEEE Std 1016). |
| **SRS** | Software Requirements Specification (IEEE Std 830, Assignment 2 baseline). |
| **ASGI** | Asynchronous Server Gateway Interface used by Starlette and Uvicorn. |
| **CLI** | Command-Line Interface (`python -m cancer_scraper`). |
| **NCT ID** | National Clinical Trial identifier on ClinicalTrials.gov (e.g., `NCT02819518`). |
| **PMID / PMCID** | PubMed Identifier / PubMed Central Identifier for biomedical articles. |
| **DOI** | Digital Object Identifier (e.g., `10.1056/NEJMoa1910962`). |
| **INN** | International Nonproprietary Name; oncology drug stems such as `-mab`, `-tinib`, `-parib`. |
| **ChEMBL** | EMBL-EBI open bioactivity and drug pharmacology database. |
| **OpenFDA** | US Food and Drug Administration public API for prescription drug labeling. |
| **Europe PMC** | Open-access biomedical literature REST API used as automatic fail-over for PubMed. |
| **Circuit Breaker** | Per-domain resilience pattern (`FailureTracker`) that skips failing/blocking hosts during a cooldown window. |
| **WAL** | Write-Ahead Logging mode in SQLite (`PRAGMA journal_mode=WAL`) for concurrent reads/writes. |
| **SPA** | Single-Page Application whose visible content is rendered client-side via JavaScript. |
| **robots.txt** | Robots Exclusion Protocol file (RFC 9309) declaring permitted crawl paths. |

### 1.4 References

1. **IEEE Std 1016-2009**, *IEEE Standard for Information Technology—Systems Design—Software Design Descriptions*.
2. **IEEE Std 830-1998**, *IEEE Recommended Practice for Software Requirements Specifications*.
3. **BESE-16 Project Group**, *Assignment 2: Software Requirements Specification (SRS)*, `docs/SRS.md` & `docs/deliverables/Assignment_2_SRS_Document.pdf`, Nov 2026.
4. **BESE-16 Project Group**, *Software Engineering Project Proposal*, `docs/deliverables/SE_Project_Proposal.docx`, Nov 2026.
5. **BESE-16 Project Group**, *UML Design Models & Test Plan*, `docs/Design_UML.md` & `docs/Test_Plan.md`, Dec 2026.
6. **IETF RFC 9309**, *Robots Exclusion Protocol*, Sept 2022.
7. **IETF RFC 9110**, *HTTP Semantics (Section 10.2.3 Retry-After)*, June 2022.
8. **ClinicalTrials.gov REST API v2**, https://clinicaltrials.gov/data-api/api
9. **NCBI Entrez E-utilities**, https://www.ncbi.nlm.nih.gov/books/NBK25501/
10. **Europe PMC RESTful Web Service**, https://europepmc.org/RestfulWebService
11. **EMBL-EBI ChEMBL Web Services**, https://www.ebi.ac.uk/chembl/api/data/docs
12. **US FDA OpenFDA Drug Label API**, https://open.fda.gov/apis/drug/label/

---

## 2. System Overview

### 2.1 System Description

The **Smart Web Automation for Cancer Research Data Collection** system is a self-contained, cross-platform Python application that collects, normalizes, cross-links, and exports oncology research data. Users interact with the platform either through an interactive browser-based Research Workspace served locally by Starlette/Uvicorn (`http://127.0.0.1:8080`) or through a scriptable CLI (`python -m cancer_scraper`).

Both presentation surfaces delegate business operations to a shared `AccessPipeline` orchestrator backed by a local SQLite 3 database. Every web access attempt is classified into one of eleven `AccessStatus` outcomes, recorded in `access_log`, and used to drive both the per-domain circuit breaker and empirical success-rate comparisons across HTTP, Browser, and Official API tiers.

> **Architectural Evolution Note (SRS → SDS):** The initial SRS (Section 2.1, 4.1) proposed a 4-tab Streamlit dashboard. During detailed design and implementation, the web presentation layer was engineered as a standalone **Starlette + Uvicorn ASGI web application** (`web/server.py`) with a custom responsive HTML/CSS/JS frontend (`web/static/`) and Chart.js visualizations. This preserves all four SRS views (Repository, Live API Search, Scrape URLs, Access Evaluation) while adding a structured REST API, non-blocking threadpool execution, slide-over cross-entity dossiers, and zero Streamlit rerun overhead.

### 2.2 Major Features

- **Three-Tier Ethical Web Access Pipeline:** Escalates gracefully from `HttpFetcher` (Requests) to at most one `BrowserFetcher` (Playwright Chromium) evaluation and finally to official biomedical APIs (`AlternativeSource`).
- **Deterministic Anti-Bot & Failure Classification:** Distinguishes `ok`, `needs_javascript`, `cloudflare_challenge`, `captcha`, `blocked`, `rate_limited`, `not_found`, `timeout`, `robots_disallowed`, `skipped_failing_domain`, and `error` without any evasion logic.
- **Per-Domain Politeness & Circuit Breaker:** Enforces a configurable inter-request delay (default `2.0 s`), honors HTTP `Retry-After` headers, and opens a domain circuit for `900 s` (15 minutes) upon hard blocks or consecutive transient failures.
- **HTML & Oncology Entity Extraction:** Parses accessible pages with BeautifulSoup4 (`lxml`) to extract titles, meta descriptions, `H1`–`H3` headings, cancer keywords, NCT IDs, PMIDs, DOIs, and INN oncology drug stems, then automatically enriches them from official registries.
- **Multi-Source Biomedical Search, Fail-Over & Merging:** Queries ClinicalTrials.gov v2 for trials, PubMed with automatic Europe PMC fail-over for papers, and merges ChEMBL pharmacology with OpenFDA US drug labels for oncology drugs.
- **Deduplicated SQLite Storage & Cross-Linked Export:** Persists all five tables (`trials`, `papers`, `drugs`, `pages`, `access_log`) via dataclass-driven schema migration with `INSERT OR REPLACE` upserts, local cross-entity linking (`/api/related`), and UTF-8 CSV/JSON exports.
- **Empirical Access-Method Evaluation:** Aggregates `access_log` telemetry by tier (`http`, `browser`, `api`) to compute attempt counts, success percentages, challenge/block/rate-limit tallies, and average response latency.

### 2.3 Intended Users

| User Class | Profile & Technical Background | Primary Interactions |
| --- | --- | --- |
| **Oncology Researcher (Victreat Health Tech)** | Clinical or health-tech domain specialist; prefers a graphical web workspace. | Runs live API searches, submits URL batches, inspects cross-linked trial/paper/drug dossiers, and downloads CSV/JSON datasets from the web UI. |
| **Data Analyst / Research Engineer** | Proficient with CLI workflows, SQLite, JSON/CSV pipelines, and scripting. | Executes batch `scrape-file` jobs, inspects `stats` telemetry, queries/exports SQLite tables from the CLI, and integrates exported datasets into analytics pipelines. |
| **Software Evaluator / Maintainer** | Course instructor or developer verifying requirements, architecture, and tests. | Runs the 99 offline automated `pytest` tests, reviews empirical tier evaluation charts, and extends fetchers or API sources via abstract base classes. |

### 2.4 Operating Environment

- **Operating Systems:** 64-bit Linux, Windows 10/11, or macOS.
- **Hardware:** Standard developer workstation or laptop (minimum 2 CPU cores, 4 GB RAM—8 GB recommended when Playwright Chromium is active—and 500 MB free disk space for Python packages, Chromium binary, SQLite DB, and exports).
- **Runtime:** Python 3.10+ (verified on Python 3.14) with isolated virtual environment (`.venv`).
- **Network:** Outbound HTTPS (TCP port 443) internet connectivity to reach target websites and the five public biomedical APIs; local loopback (`127.0.0.1:8080`) for the Starlette web server.
- **Operational Constraints:** Optional headless Chromium binary installed via `python -m playwright install chromium`; when absent or disabled (`CRS_ENABLE_BROWSER=0`), the system degrades cleanly to Tier 1 HTTP + Tier 3 Official APIs.

---

## 3. Architectural Design

### 3.1 High-Level Architecture Diagram

The system adopts a **four-layer architecture** (Presentation → Application Orchestration → Domain Services & Policy → Infrastructure, Adapters & Persistence) reinforced by Strategy, Chain of Responsibility, Circuit Breaker, Repository, and Dependency Injection design patterns.

![Figure 1: Layered Software Architecture](diagrams/layered_architecture.png)

*Figure 1: Layered Software Architecture of the `cancer_scraper` package and presentation clients. (Note: The web presentation component depicted as `dashboard/app.py` in the initial architecture diagram is realized in the production codebase by the Starlette + Uvicorn ASGI server in `web/server.py` and static frontend in `web/static/`.)*

### 3.2 Subsystem Descriptions

1. **Presentation Layer (`cancer_scraper/cli.py`, `web/server.py`, `web/static/`):**
   Provides two independent frontends—a CLI built on `argparse` and a Starlette ASGI web server with a responsive vanilla JavaScript/Chart.js frontend. Neither frontend embeds scraping or API parsing logic; both validate user input, instantiate `AccessPipeline` or `Storage`, and render results.
2. **Application Orchestration Layer (`cancer_scraper/pipeline.py`):**
   Houses `AccessPipeline`, the central coordinator implementing the three-tier escalation workflow (`collect_url`), direct registry searches (`search`, `search_trials`, `search_papers`, `search_drugs`), concurrent multi-type API fan-out via `ThreadPoolExecutor`, drug record enrichment (`_enrich_drugs`), and event streaming (`on_event`).
3. **Domain Services & Policy Layer (`robots.py`, `failure_tracker.py`, `detection.py`, `extractor.py`, `models.py`, `config.py`):**
   Encapsulates pure domain rules and ethical guardrails: `robots.txt` parsing/caching, per-domain circuit breaking and politeness throttling, HTTP/HTML anti-bot classification, HTML/biomedical entity extraction, strongly-typed domain dataclasses, and `.env`-driven `Settings`.
4. **Infrastructure, Adapters & Persistence Layer (`fetchers/`, `sources/`, `storage.py`):**
   Isolates all external I/O behind abstract interfaces (`Fetcher`, `AlternativeSource`) and a `Storage` repository. Includes `HttpFetcher`, `BrowserFetcher`, `ApiClient`, five biomedical API adapters (`ClinicalTrialsGovSource`, `PubMedSource`, `EuropePMCSource`, `ChEMBLSource`, `OpenFDASource`), and SQLite 3 WAL persistence + CSV/JSON export.

### 3.3 Component Responsibilities

| Layer | Module / File | Primary Responsibility |
| --- | --- | --- |
| Presentation | `cancer_scraper/cli.py` | CLI parser (`trials`, `papers`, `drugs`, `scrape`, `scrape-file`, `list`, `stats`, `export`), argument validation, formatted stdout printers. |
| Presentation | `web/server.py` | Starlette ASGI routes (`/`, `/workspace`, `/api/*`), JSON/CSV response formatting, `run_in_threadpool` offloading, cross-entity linking (`/api/related`). |
| Presentation | `web/static/` | Landing overview (`index.html`, `landing.js`), 4-view Workspace (`workspace.html`, `workspace.js`), design tokens (`styles.css`), Chart.js graphs. |
| Presentation | `web/demo_data.py` | Curated oncology presentation dataset and 3-tier specimen scenarios (`PIPELINE_SCENARIOS`). |
| Orchestration | `cancer_scraper/pipeline.py` | `AccessPipeline`: 3-tier fetch escalation, bounded retries, concurrent API enrichment/fallback, fail-over, telemetry recording. |
| Domain / Policy | `cancer_scraper/config.py` | `.env` loader (`load_dotenv`) and immutable-friendly `Settings` dataclass with environment overrides. |
| Domain / Policy | `cancer_scraper/models.py` | `AccessMethod`, `AccessStatus`, `FetchResult`, `PageData`, `ClinicalTrial`, `ResearchPaper`, `CancerDrug` (with `merge()`), `CollectionReport`. |
| Domain / Policy | `cancer_scraper/robots.py` | `RobotsChecker`: thread-safe per-host `robots.txt` fetching and `RobotFileParser` caching. |
| Domain / Policy | `cancer_scraper/failure_tracker.py` | `FailureTracker` & `DomainState`: thread-safe circuit breaker (`can_attempt`, `record`) and politeness throttling (`wait_turn`). |
| Domain / Policy | `cancer_scraper/detection.py` | `classify_response`, `parse_retry_after`, `is_cloudflare`, `visible_text`: deterministic anti-bot/JS/rate-limit classifier. |
| Domain / Policy | `cancer_scraper/extractor.py` | `extract_page`, `build_query`, `find_nct_ids`, `find_pmids`, `find_dois`, `find_drug_names`, `cancer_keywords`. |
| Infrastructure | `cancer_scraper/fetchers/` | Abstract `Fetcher`, `HttpFetcher` (Requests), `BrowserFetcher` (Playwright Chromium with non-text asset blocking & post-wait re-check). |
| Infrastructure | `cancer_scraper/sources/` | Abstract `AlternativeSource`, shared `ApiClient` (rate-limit/backoff), `ClinicalTrialsGovSource`, `PubMedSource`, `EuropePMCSource`, `ChEMBLSource`, `OpenFDASource`. |
| Persistence | `cancer_scraper/storage.py` | `Storage` & `TableSpec`: dataclass-to-SQLite DDL generation, automatic column migration, thread-safe WAL upserts, search, stats aggregation, CSV/JSON export. |

### 3.4 Technology Stack Overview

| Category | Technology / Library | Role in System |
| --- | --- | --- |
| Core Language | Python 3.10+ | Cross-platform runtime, `dataclasses`, `typing`, `concurrent.futures`, `sqlite3`, `xml.etree.ElementTree`. |
| HTTP & API Client | `requests >= 2.31` | Connection-pooled HTTP/HTTPS transport for `HttpFetcher`, `RobotsChecker`, and `ApiClient`. |
| HTML Parsing | `beautifulsoup4 >= 4.12`, `lxml >= 4.9` | Fast DOM parsing, script/style stripping, visible text extraction, and metadata scraping. |
| Browser Automation | `playwright >= 1.44` (Chromium) | Optional Tier-2 headless browser rendering for JavaScript SPAs and challenge evaluation. |
| Web Backend | `starlette >= 0.37`, `uvicorn >= 0.29` | Lightweight ASGI web server exposing static assets and JSON/CSV REST endpoints. |
| Web Frontend | HTML5, CSS3, Vanilla ES6 JS, Chart.js 4.4.7, GSAP 3.12.7 | Editorial landing page, 4-view interactive workspace, slide-over dossier drawer, empirical bar charts. |
| Database | SQLite 3 (WAL mode) | Embedded zero-configuration relational database (`data/research.db`). |
| Testing & CI | `pytest >= 8.0`, `responses >= 0.25`, `httpx >= 0.27`, GitHub Actions | 99 fully offline unit, integration, CLI, and ASGI web API tests. |

---

## 4. Detailed Design

### 4.1 Component / Class Design

#### Major Classes, Attributes, and Methods

```mermaid
classDiagram
    class AccessPipeline {
        +Settings cfg
        +Storage storage
        +Fetcher http
        +Fetcher browser
        +list~AlternativeSource~ sources
        +RobotsChecker robots
        +FailureTracker tracker
        +Callable on_event
        -Lock _lock
        +collect_url(url, condition, alt_limit, data_types) CollectionReport
        +search(data_type, query, condition, limit, **filters) list~Record~
        +search_trials(query, condition, limit, **filters) list~ClinicalTrial~
        +search_papers(query, condition, limit, **filters) list~ResearchPaper~
        +search_drugs(query, condition, limit, **filters) list~CancerDrug~
        +sources_for(data_type) list~AlternativeSource~
        +close() None
    }

    class Fetcher {
        <<abstract>>
        +fetch(url) FetchResult
        +close() None
    }
    class HttpFetcher {
        +float timeout
        +int min_content_chars
        +Session session
        +fetch(url) FetchResult
        +close() None
    }
    class BrowserFetcher {
        +int timeout_ms
        +int min_content_chars
        +bool headless
        +float challenge_wait_s
        +fetch(url) FetchResult
        +close() None
    }
    Fetcher <|-- HttpFetcher
    Fetcher <|-- BrowserFetcher

    class AlternativeSource {
        <<abstract>>
        +str name
        +str data_type
        +search(query, condition, limit, **filters) list~Record~
        +get_by_ids(ids) list~Record~
        +close() None
    }
    class ClinicalTrialsGovSource
    class PubMedSource
    class EuropePMCSource
    class ChEMBLSource
    class OpenFDASource
    AlternativeSource <|-- ClinicalTrialsGovSource
    AlternativeSource <|-- PubMedSource
    AlternativeSource <|-- EuropePMCSource
    AlternativeSource <|-- ChEMBLSource
    AlternativeSource <|-- OpenFDASource

    class ApiClient {
        +float timeout
        +int max_retries
        +float min_interval
        +Session session
        +get(url, params) Response
        +get_json(url, params) dict
        +get_text(url, params) str
        +close() None
    }
    ClinicalTrialsGovSource *-- ApiClient
    PubMedSource *-- ApiClient
    EuropePMCSource *-- ApiClient
    ChEMBLSource *-- ApiClient
    OpenFDASource *-- ApiClient

    class RobotsChecker {
        +str user_agent
        +float timeout
        -dict _cache
        -Lock _lock
        +allowed(url) bool
        +close() None
    }

    class FailureTracker {
        +int threshold
        +float cooldown
        +float min_interval
        -dict~str,DomainState~ _states
        -Lock _lock
        +can_attempt(url) bool
        +seconds_until_allowed(url) float
        +record(url, status, retry_after) None
        +wait_turn(url) None
        +reset(url) None
        +snapshot() dict
    }

    class DomainState {
        +int consecutive_failures
        +float blocked_until
        +AccessStatus last_status
        +float last_request_at
    }
    FailureTracker *-- DomainState

    class Storage {
        +str db_path
        +Connection conn
        -RLock _lock
        +save(records) int
        +save_page(page) None
        +log_attempt(r) None
        +get_records(table, search, limit, **equals) list
        +get_access_log(limit) list
        +access_stats() list
        +counts() dict
        +clear() None
        +export(table, fmt, out_dir) Path
        +close() None
    }

    AccessPipeline o-- Fetcher
    AccessPipeline o-- AlternativeSource
    AccessPipeline o-- Storage
    AccessPipeline o-- RobotsChecker
    AccessPipeline o-- FailureTracker
```

| Class / Component | Key Attributes | Key Methods |
| --- | --- | --- |
| `AccessPipeline` | `cfg: Settings`, `storage: Storage`, `http: Fetcher`, `browser: Fetcher \| None`, `sources: list[AlternativeSource]`, `robots: RobotsChecker \| None`, `tracker: FailureTracker`, `on_event: Callable` | `collect_url()`, `search()`, `search_trials()`, `search_papers()`, `search_drugs()`, `sources_for()`, `_attempt()`, `_from_sources()`, `_enrich_drugs()`, `_enrich_from_page()`, `_alternative()`, `close()` |
| `HttpFetcher` | `timeout: float`, `min_content_chars: int`, `session: requests.Session` | `fetch(url) -> FetchResult`, `close()` |
| `BrowserFetcher` | `timeout_ms: int`, `min_content_chars: int`, `headless: bool`, `challenge_wait_s: float`, `_pw`, `_browser` | `_ensure_browser()`, `fetch(url) -> FetchResult`, `close()` |
| `ApiClient` | `timeout: float`, `max_retries: int`, `min_interval: float`, `_last_call: float \| None`, `session: requests.Session` | `_throttle()`, `get(url, params)`, `get_json(url, params)`, `get_text(url, params)`, `close()` |
| `ClinicalTrialsGovSource` | `name="clinicaltrials.gov"`, `data_type="trials"`, `client: ApiClient` | `search()`, `get_by_ids()` (parallel `ThreadPoolExecutor` up to 5 workers), `close()` |
| `PubMedSource` | `name="pubmed"`, `data_type="papers"`, `api_key`, `client: ApiClient`, `base_params` | `_esearch()`, `_efetch()` (200-ID batches), `search()`, `get_by_ids()`, `close()` |
| `EuropePMCSource` | `name="europepmc"`, `data_type="papers"`, `client: ApiClient` | `_query()` (cursorMark pagination), `search()`, `get_by_ids()`, `close()` |
| `ChEMBLSource` | `name="chembl"`, `data_type="drugs"`, `client: ApiClient`, `_parents: dict[str, str]` | `_enrich()`, `_enrich_many()` (2 batch API calls), `search()`, `get_by_ids()`, `close()` |
| `OpenFDASource` | `name="openfda"`, `data_type="drugs"`, `api_key`, `client: ApiClient` | `_search()`, `search()`, `get_by_ids()`, `close()` |
| `RobotsChecker` | `user_agent: str`, `timeout: float`, `session`, `_cache: dict`, `_lock` | `_load(base)`, `allowed(url) -> bool`, `close()` |
| `FailureTracker` | `threshold: int`, `cooldown: float`, `min_interval: float`, `_states: dict[str, DomainState]`, `_lock` | `can_attempt(url)`, `seconds_until_allowed(url)`, `record(url, status, retry_after)`, `wait_turn(url)`, `reset(url)`, `snapshot()` |
| `Storage` | `db_path: str`, `conn: sqlite3.Connection`, `_lock: threading.RLock` | `_create_schema()`, `save()`, `save_page()`, `log_attempt()`, `get_records()`, `get_access_log()`, `access_stats()`, `counts()`, `clear()`, `export()`, `close()` |
| `CancerDrug` | `name`, `chembl_id`, `brand_names`, `synonyms`, `molecule_type`, `max_phase`, `mechanisms`, `indications`, `fda_indications`, `boxed_warning`, `manufacturer`, `routes`, `pharm_classes`, `sources` | `normalise(name)`, `merge(other) -> CancerDrug`, `to_dict()`, `record_id` |

#### Class Relationships

- **Inheritance (Generalization):**
  - `HttpFetcher` and `BrowserFetcher` inherit from abstract `Fetcher`.
  - `ClinicalTrialsGovSource`, `PubMedSource`, `EuropePMCSource`, `ChEMBLSource`, and `OpenFDASource` inherit from abstract `AlternativeSource`.
  - `ClinicalTrialsApiError` inherits from `ApiError` (which inherits from `RuntimeError`).
  - `AccessMethod` and `AccessStatus` inherit from `(str, Enum)`.
- **Composition (Strong Lifecycle Ownership):**
  - Each `AlternativeSource` subclass *composes* an `ApiClient` instance (`self.client`), closing it when `source.close()` is called.
  - `FailureTracker` *composes* `DomainState` entries inside `_states: dict[str, DomainState]`.
  - `CollectionReport` *composes* its `attempts: list[FetchResult]`, `page: PageData | None`, `trials`, `papers`, and `drugs`.
- **Aggregation (Dependency Injection):**
  - `AccessPipeline` *aggregates* `Settings`, `Storage`, `HttpFetcher`, `BrowserFetcher`, `list[AlternativeSource]`, `RobotsChecker`, and `FailureTracker`. Collaborators may be injected externally (for example, in offline tests or shared `RobotsChecker` instances in `web/server.py`); ownership flags (`_owns_storage`, `_owns_robots`) ensure `close()` only tears down resources created internally.
- **Association (Usage):**
  - `HttpFetcher` and `BrowserFetcher` use `detection.classify_response()` and `detection.parse_retry_after()`.
  - `AccessPipeline` uses `extractor.extract_page()`, `extractor.build_query()`, and identifier finders (`find_nct_ids`, `find_pmids`, `find_dois`, `find_drug_names`).
  - `Storage` maps model classes to `TableSpec` metadata via `TABLES` and `MODEL_TABLE`.

---

### 4.2 Interface Design

#### REST API Endpoints (`web/server.py`)

All JSON endpoints return `Cache-Control: no-store, max-age=0`. Validation errors return HTTP `400 Bad Request` with `{"error": "<message>"}`.

| Method & Endpoint | Request Inputs (Path / Query / JSON Body) | Response Format & Status Codes |
| --- | --- | --- |
| `GET /` | None | `200 OK` — `text/html` (`web/static/index.html`, Landing Overview). |
| `GET /workspace` | Optional `?tab=repo\|search\|scrape\|eval` | `200 OK` — `text/html` (`web/static/workspace.html`, Research Workspace). |
| `GET /static/{path}` | Static asset path | `200 OK` — Static CSS, JS, fonts, assets. |
| `GET /api/summary` | None | `200 OK` — JSON `{counts, stats, pages (top 20), scenarios, config}`. |
| `GET /api/records/{dtype}` | Path `dtype` ∈ `{trials, papers, drugs}`; Query `q`, `status` (trials only) | `200 OK` — JSON `{type, count, records[]}`; `400` on invalid `dtype`. |
| `GET /api/pages` | Optional Query `q` (case-insensitive filter across title/url/domain/excerpt) | `200 OK` — JSON `{type: "pages", count, records[]}` (enriched with `domain`, `text_length`). |
| `GET /api/related` | Query `type` ∈ `{trials, papers, drugs, pages}`, `id` (primary key) | `200 OK` — JSON `{trials[], papers[], drugs[], pages[]}` (up to 6 related records per category). |
| `GET /api/logs` | Optional Query `limit` (int, default `200`, clamped `1..2000`) | `200 OK` — JSON `{logs[], stats[]}`; `400` on invalid integer. |
| `GET /api/export/{table}` | Path `table` ∈ `{trials, papers, drugs, pages, access_log}`; Query `format` ∈ `{csv, json}` | `200 OK` — `text/csv` or `application/json` attachment (`victreat_{table}.{fmt}`); `400` on invalid table/format. |
| `POST /api/demo/load` | Empty body | `200 OK` — Resets DB and loads curated presentation dataset; returns `{ok: true, counts, stats}`. |
| `POST /api/search` | JSON `{type, query, condition, limit (1..100), status?, open_access?, year_from?, year_to?, approved_only?, enable_browser?, respect_robots?}` | `200 OK` — JSON `{type, count, records[], events[], counts, stats}`; `400` on invalid JSON, type, or `year_from > year_to`. |
| `POST /api/scrape` | JSON `{urls: string \| string[], condition?, types?, alt_limit (1..20), enable_browser?, respect_robots?}` (capped at `MAX_BATCH_URLS = 10`) | `200 OK` — JSON `{results[], events[], counts, stats, truncated, warning?}`; `400` on empty/invalid `urls`. |

#### Input / Output Data Formats

- **JSON Payloads:** UTF-8 encoded objects (`ensure_ascii=False`). List attributes (`phases`, `conditions`, `authors`, `mesh_terms`, `mechanisms`, `indications`, `sources`) are serialized as JSON arrays in API responses and SQLite `TEXT` columns.
- **CSV Exports:** UTF-8 `csv.DictWriter` with header row; multi-valued list fields are flattened using `"; ".join(map(str, v))` so spreadsheets open cleanly without nested brackets.
- **XML Input (PubMed `efetch`):** Parsed via standard-library `xml.etree.ElementTree` (`parse_pubmed_xml`), stripping inline markup tags and extracting structured labeled abstract sections (`BACKGROUND:`, `METHODS:`, `RESULTS:`).
- **CLI Subcommands (`python -m cancer_scraper`):** Exposes `trials` (alias `search`), `papers`, `drugs`, `scrape`, `scrape-file`, `list`, `stats`, and `export`, returning exit code `0` on success and `1` on failed scrape or missing file.

#### Core Method Signatures

```python
# AccessPipeline (cancer_scraper/pipeline.py)
def collect_url(self, url: str, condition: str = "", alt_limit: int = 10,
                data_types: Iterable[str] = DATA_TYPES) -> CollectionReport
def search(self, data_type: str, query: str = "", condition: str = "",
           limit: int = 20, **filters) -> list[Record]

# Fetcher & AlternativeSource Strategies
def fetch(self, url: str) -> FetchResult
def search(self, query: str = "", condition: str = "", limit: int = 20, **filters) -> list[Record]
def get_by_ids(self, ids: list[str]) -> list[Record]

# Policy, Detection & Extraction
def allowed(self, url: str) -> bool
def can_attempt(self, url: str) -> bool
def record(self, url: str, status: AccessStatus, retry_after: float | None = None) -> None
def wait_turn(self, url: str) -> None
def classify_response(http_status: int | None, html: str,
                      headers: Mapping[str, str] | None = None,
                      min_content_chars: int = 400) -> tuple[AccessStatus, str]
def extract_page(html: str, url: str, method: str = "") -> PageData

# Persistence (cancer_scraper/storage.py)
def save(self, records: Iterable[Any]) -> int
def log_attempt(self, r: FetchResult) -> None
def get_records(self, table: str, search: str = "", limit: int | None = None,
                **equals: Any) -> list[dict[str, Any]]
def access_stats(self) -> list[dict[str, Any]]
def export(self, table: str, fmt: str, out_dir: str | Path) -> Path
```

---

### 4.3 Data Design

#### Entity-Relationship Diagram (ERD)

![Figure 2: Entity-Relationship Diagram](diagrams/er_diagram.png)

*Figure 2: Entity-Relationship (ER) Data Model for the local SQLite 3 database (`data/research.db`).*

#### Database Schema (SQLite 3)

The database runs with `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=NORMAL`, and `PRAGMA busy_timeout=15000`. Tables for the four domain entities are auto-generated from dataclass type annotations via `TableSpec`, with non-destructive `ALTER TABLE ... ADD COLUMN` migration on startup. Upserts use `INSERT OR REPLACE` to guarantee zero duplicate primary keys (`NFR-07`).

| Table | Primary Key | Columns & SQLite Types | Searchable Columns & Indexes |
| --- | --- | --- | --- |
| **`trials`** | `nct_id TEXT` | `nct_id TEXT PK`, `title TEXT`, `official_title TEXT`, `status TEXT`, `phases TEXT (JSON)`, `study_type TEXT`, `conditions TEXT (JSON)`, `interventions TEXT (JSON)`, `sponsor TEXT`, `start_date TEXT`, `completion_date TEXT`, `enrollment INTEGER`, `countries TEXT (JSON)`, `summary TEXT`, `source TEXT`, `source_url TEXT`, `retrieved_at TEXT` | Search: `title`, `conditions`, `interventions`, `nct_id`, `sponsor`. Order: `retrieved_at DESC`. |
| **`papers`** | `paper_id TEXT` | `paper_id TEXT PK` (`PMID:…` / `DOI:…` / `EPMC:…`), `pmid TEXT`, `pmcid TEXT`, `doi TEXT`, `title TEXT`, `authors TEXT (JSON)`, `journal TEXT`, `pub_date TEXT`, `abstract TEXT`, `mesh_terms TEXT (JSON)`, `keywords TEXT (JSON)`, `pub_types TEXT (JSON)`, `is_open_access INTEGER`, `cited_by INTEGER`, `source TEXT`, `source_url TEXT`, `retrieved_at TEXT` | Search: `title`, `abstract`, `journal`, `mesh_terms`, `keywords`, `paper_id`, `authors`. Order: `retrieved_at DESC`. |
| **`drugs`** | `name TEXT` | `name TEXT PK` (normalised UPPERCASE INN), `chembl_id TEXT`, `brand_names TEXT (JSON)`, `synonyms TEXT (JSON)`, `molecule_type TEXT`, `max_phase REAL`, `first_approval TEXT`, `mechanisms TEXT (JSON)`, `indications TEXT (JSON)`, `atc_codes TEXT (JSON)`, `fda_indications TEXT`, `boxed_warning TEXT`, `manufacturer TEXT`, `routes TEXT (JSON)`, `pharm_classes TEXT (JSON)`, `sources TEXT (JSON)`, `source_url TEXT`, `retrieved_at TEXT` | Search: `name`, `brand_names`, `synonyms`, `mechanisms`, `indications`, `fda_indications`. Order: `retrieved_at DESC`. |
| **`pages`** | `url TEXT` | `url TEXT PK`, `title TEXT`, `description TEXT`, `headings TEXT (JSON)`, `text_excerpt TEXT`, `nct_ids TEXT (JSON)`, `pmids TEXT (JSON)`, `dois TEXT (JSON)`, `drug_names TEXT (JSON)`, `keywords TEXT (JSON)`, `method TEXT`, `retrieved_at TEXT` | Search: `url`, `title`, `description`, `keywords`. Logical enrichment links to `trials`, `papers`, `drugs`. |
| **`access_log`** | `id INTEGER AUTOINCREMENT` | `id INTEGER PK`, `url TEXT`, `domain TEXT`, `method TEXT` (`http`\|`browser`\|`api`), `status TEXT`, `http_status INTEGER`, `elapsed_ms INTEGER`, `detail TEXT` (≤500 chars), `created_at TEXT` | Index: `idx_access_domain ON access_log(domain)`. Order: `id DESC`. |

#### Internal Data Structures

- **Domain Dataclasses (`models.py`):** `FetchResult`, `PageData`, `ClinicalTrial`, `ResearchPaper`, `CancerDrug`, `CollectionReport`, and `Settings` provide typed, self-documenting records convertible to dictionaries via `asdict()`.
- **Domain Circuit-Breaker Map (`FailureTracker._states`):** `dict[str, DomainState]` keyed by lowercase `netloc` (`domain_of(url)`), protected by `threading.Lock`, storing `consecutive_failures`, monotonic `blocked_until`, `last_status`, and `last_request_at`.
- **Per-Host `robots.txt` Cache (`RobotsChecker._cache`):** `dict[str, RobotFileParser | None]` keyed by `{scheme}://{netloc}` (shared across web requests in `web/server.py` via `_ROBOTS_CACHE`), avoiding repeated `robots.txt` round-trips.
- **ChEMBL Salt-to-Parent Map (`ChEMBLSource._parents`):** `dict[str, str]` mapping salt `molecule_chembl_id` values (e.g., osimertinib mesylate) to `parent_chembl_id` so mechanisms and indications are resolved once per parent compound.
- **Schema Reflection Registry (`storage.py`):** Frozen `TableSpec` objects (`TABLES`, `MODEL_TABLE`) introspect dataclass `fields()` to derive SQLite column types and JSON-encoded list fields dynamically.

---

### 4.4 Behavior Modeling

#### Sequence Diagram — Cloudflare Detection & Official API Fallback

![Figure 3: Sequence Diagram — Cloudflare Detection & Official API Fallback](diagrams/sequence_fallback.png)

*Figure 3: UML Sequence Diagram illustrating Tier-1 Cloudflare challenge detection, domain circuit opening, single Tier-2 browser evaluation without evasion, and automatic Tier-3 official API fallback.*

**Interaction Walkthrough:**
1. The researcher invokes `collect_url(url)` via CLI or `POST /api/scrape`.
2. `AccessPipeline` validates `robots.allowed(url)` and `tracker.can_attempt(url)`.
3. Tier 1 (`HttpFetcher.fetch`) returns `FetchResult(CLOUDFLARE_CHALLENGE, 403)`.
4. `AccessPipeline` records the hard denial in `FailureTracker` (immediately opening the domain circuit for `900 s`) and persists the attempt in `Storage.log_attempt`.
5. Because `CLOUDFLARE_CHALLENGE` is in `BROWSER_ELIGIBLE`, Tier 2 (`BrowserFetcher.fetch`) executes **at most one** evaluation load (`max_retries=0`) to test whether ordinary browser rendering auto-forwards.
6. When Tier 2 still detects a challenge, the pipeline does not interact with or solve it; it logs the browser outcome and transitions to Tier 3 (`_alternative`).
7. Tier 3 extracts IDs or URL path keywords and queries ClinicalTrials.gov, PubMed (failing over to Europe PMC if needed), and ChEMBL + OpenFDA in parallel via `ThreadPoolExecutor`, saves deduplicated records, and returns `CollectionReport`.

#### State Machine Diagram — Per-Domain Politeness & Circuit Breaker

![Figure 4: State Machine Diagram — Domain Circuit Breaker](diagrams/circuit_breaker_state.png)

*Figure 4: UML State Machine Diagram for per-domain `DomainState` transitions managed by `FailureTracker`.*

| Current State | Trigger / Event | Guard Condition | Actions | Next State |
| --- | --- | --- | --- | --- |
| **CLOSED** | `wait_turn(url)` | `now < last_request_at + min_interval` | Sleep remaining delta (`default 2.0 s`), update `last_request_at`. | **CLOSED** |
| **CLOSED** | `record(OK)` or `record(NOT_FOUND)` or `record(NEEDS_JAVASCRIPT)` | — | Reset `consecutive_failures = 0`; on `OK` clear `blocked_until = 0`. | **CLOSED** |
| **CLOSED** | `record(TIMEOUT \| ERROR)` | `consecutive_failures + 1 < threshold` | Increment `consecutive_failures`. | **CLOSED** |
| **CLOSED** | `record(CLOUDFLARE_CHALLENGE \| CAPTCHA \| BLOCKED)` | — | Increment `consecutive_failures`; set `blocked_until = max(blocked_until, now + cooldown)`. | **OPEN** |
| **CLOSED** | `record(RATE_LIMITED)` | `retry_after` present or `consecutive_failures >= threshold` | Set `blocked_until = max(blocked_until, now + retry_after)` (and `+ cooldown` if threshold reached). | **OPEN** |
| **OPEN** | `can_attempt(url)` | `clock() < blocked_until` | Return `False`; pipeline logs `SKIPPED_FAILING_DOMAIN` and routes to Tier 3 APIs. | **OPEN** |
| **OPEN** | `can_attempt(url)` | `clock() >= blocked_until` | Return `True`; domain re-enters active evaluation on next request. | **CLOSED** |

---

### 4.5 Algorithm Design

#### Algorithm 1: Multi-Tier URL Collection & Fallback (`AccessPipeline.collect_url`)

```text
ALGORITHM collect_url(url, condition, alt_limit, data_types):
    report ← CollectionReport(url)
    page_result ← NULL

    IF robots IS NOT NULL AND NOT robots.allowed(url):
        log_skip(report, HTTP, ROBOTS_DISALLOWED)
    ELSE IF NOT tracker.can_attempt(url):
        log_skip(report, HTTP, SKIPPED_FAILING_DOMAIN)
    ELSE:
        // Tier 1: Plain HTTP with bounded transient retries
        r ← attempt_with_backoff(http_fetcher, url, max_retries=cfg.max_retries, throttle=TRUE)
        IF r.ok:
            page_result ← r
        ELSE IF r.status IN {NEEDS_JAVASCRIPT, CLOUDFLARE_CHALLENGE, BLOCKED, ERROR, TIMEOUT}
                AND browser_fetcher IS NOT NULL:
            // Tier 2: Single headless browser evaluation (SRS FR-03, no retries)
            throttle_flag ← (r.status != NEEDS_JAVASCRIPT)
            b ← attempt_with_backoff(browser_fetcher, url, max_retries=0, throttle=throttle_flag)
            IF b.ok:
                page_result ← b
        // Note: RATE_LIMITED (429) and NOT_FOUND (404) never escalate to browser

    IF page_result IS NOT NULL:
        page ← extract_page(page_result.html, page_result.final_url OR url, page_result.method)
        storage.save_page(page)
        report.page ← page
        report.final_method ← page_result.method
        enrich_from_page_parallel(report, url, page, data_types, alt_limit)
    ELSE:
        // Tier 3: Official Biomedical API Fallback
        report.used_alternative_source ← TRUE
        query ← build_query(url)
        PARALLEL FOR t IN data_types:
            ids ← extract_ids_from_url(url, t)
            records ← (fetch_by_ids(t, ids) IF ids ELSE [])
            IF records IS EMPTY:
                records ← search_sources_with_failover(t, query, condition OR "cancer", alt_limit)
            assign(report, t, records)
        IF report.records IS NOT EMPTY:
            report.final_method ← API

    IF report.records IS NOT EMPTY:
        storage.save(report.records)
    RETURN report
```

#### Algorithm 2: Anti-Bot & Response Classification (`detection.classify_response`)

```text
ALGORITHM classify_response(http_status, html, headers, min_content_chars=400):
    h ← lowercase_keys(headers)
    head ← lowercase(html)[0 : 20000]

    IF h["cf-mitigated"] == "challenge":
        RETURN (CLOUDFLARE_CHALLENGE, "cf-mitigated header")
    IF http_status == 429 OR (http_status == 503 AND "retry-after" IN h AND NOT is_cloudflare(h)):
        RETURN (RATE_LIMITED, "Rate limit / Retry-After")
    IF (http_status IN {403, 503} OR is_cloudflare(h)) AND ANY(m IN head FOR m IN CLOUDFLARE_MARKERS):
        RETURN (CLOUDFLARE_CHALLENGE, "Cloudflare challenge page")
    IF ANY(m IN head FOR m IN CAPTCHA_MARKERS) AND (http_status IN {401,403,429,503} OR len(visible_text(html)) < 2000):
        RETURN (CAPTCHA, "CAPTCHA detected")
    IF http_status IN {404, 410}:
        RETURN (NOT_FOUND, "HTTP " + http_status)
    IF http_status IN {401, 403, 451}:
        RETURN (BLOCKED, "HTTP " + http_status)
    IF http_status >= 400:
        RETURN (ERROR, "HTTP " + http_status)

    text ← visible_text(html) // strips <script>, <style>, <noscript>, <template>, <svg>
    IF len(text) < 600 AND ANY(m IN lowercase(text) FOR m IN BLOCK_MARKERS):
        RETURN (BLOCKED, "Block page in content")
    IF len(text) < min_content_chars AND (ANY(m IN lowercase(html) FOR m IN JS_REQUIRED_MARKERS)
                                          OR count("<script", html) >= 3 OR text IS EMPTY):
        RETURN (NEEDS_JAVASCRIPT, "Likely client-rendered SPA")
    RETURN (OK, "Content retrieved")
```

#### Algorithm 3: Multi-Source Fail-Over & Drug Record Merging (`_from_sources` & `CancerDrug.merge`)

```text
ALGORITHM from_sources(data_type, api_call, report):
    sources ← [s FOR s IN pipeline.sources IF s.data_type == data_type]
    FOR index, src IN enumerate(sources):
        records ← safe_call_and_log(src, api_call, report)
        IF records IS EMPTY:
            CONTINUE  // e.g., PubMed empty/failed -> fail over to Europe PMC
        IF data_type == "drugs":
            merged_map ← {d.name : d FOR d IN records}
            FOR secondary_src IN sources[index + 1 :]:
                extras ← safe_call_and_log(secondary_src, s.get_by_ids(keys(merged_map)), report)
                FOR extra IN extras:
                    IF extra.name IN merged_map:
                        // Non-empty scalars fill blanks; lists union without duplicates
                        merged_map[extra.name].merge(extra)
            RETURN values(merged_map)
        RETURN records
    RETURN []
```

#### Control Flow Logic

![Figure 5: UML Activity Diagram — Multi-Tier Access & Fallback Control Flow](diagrams/pipeline_activity.png)

*Figure 5: UML Activity Diagram depicting the complete control flow, decision gates, retry boundaries, and Tier 1 → Tier 2 → Tier 3 transitions.*

Key control-flow invariants enforced by the implementation:
- **Strict Retry Boundary:** `_attempt()` only retries when `result.status.is_transient` (`TIMEOUT`, `ERROR`) using exponential backoff (`2^attempt` seconds, default `max_retries = 1`). Access denials (`CLOUDFLARE_CHALLENGE`, `CAPTCHA`, `BLOCKED`, `RATE_LIMITED`) break immediately.
- **No Browser Escalation on 429/404:** `BROWSER_ELIGIBLE` explicitly excludes `RATE_LIMITED` and `NOT_FOUND` so rate-limited hosts are never hit again by Playwright.
- **Zero-Wait SPA Fast-Path:** When Tier 1 returns `NEEDS_JAVASCRIPT`, Tier 2 skips the 2-second inter-request sleep (`throttle=False`) because the server already responded 200 OK with an empty SPA shell.
- **Bounded Concurrency:** Multi-type API enrichment (`_enrich_from_page`) and fallback (`_alternative`) execute across `trials`, `papers`, and `drugs` concurrently via `ThreadPoolExecutor(max_workers=len(tasks))`, while thread-safe locks protect `Storage` (`RLock`), `FailureTracker` (`Lock`), `RobotsChecker` (`Lock`), and `report.attempts` (`Lock`).

---

## 5. User Interface Design

### 5.1 Screens and Wireframes

The platform provides a **two-route Web Application** (`/` Landing Overview and `/workspace` Research Workspace) alongside a **Command-Line Interface**.

1. **Landing Overview (`/` — `web/static/index.html`):** Editorial introduction featuring live KPI metrics from `/api/summary`, an interactive **3-tier extraction specimen** (`heroScenarioSelect` + `Replay`) illustrating Tier 1 HTTP, Tier 2 Playwright, and Tier 3 API fallback traces, oncology case studies, and direct calls-to-action into `/workspace` and `/workspace?tab=eval`.
2. **Research Workspace (`/workspace` — `web/static/workspace.html`):** Two-column application shell with a persistent 260 px left sidebar (view switcher, pipeline policy toggles, demo reset, keyboard shortcuts), a 4-card KPI stat strip, and four switchable views:
   - **View 1 — Repository:** Segmented sub-tabs (`Clinical trials`, `Research papers`, `Cancer drugs`, `Scraped pages`), live keyword filter, trial status dropdown, topbar CSV/JSON export links, and clickable rows that open the **Slide-Over Record Dossier Drawer** with cross-linked records from `/api/related`.
   - **View 2 — Live API Search:** Registry selector (`trials`, `papers`, `drugs`), one-click stage presets with auto-run toggle, dynamic registry-specific filters (trial status, publication year range, open-access toggle, approved-drugs toggle), live event log, and results table.
   - **View 3 — Scrape URLs:** Multi-line URL batch input (up to 10 URLs), one-click T1/T2/T3/Full-Batch stage presets, fallback condition input, enrichment checkboxes (`Trials`, `Papers`, `Drugs`), and per-URL attempt trace cards.
   - **View 4 — Access Evaluation:** Tier summary strip, Chart.js bar chart comparing HTTP vs. Browser vs. API success rates, ranked latency & volume breakdown, and a filterable `access_log` telemetry table.

![Figure 6: Actual Web Application UI — Landing Overview](diagrams/ui_actual_landing.png)

*Figure 6: Actual Web Application UI — Landing Overview (`/`) featuring live repository metrics and the interactive 3-tier access trace specimen.*

![Figure 7: Actual Web Application UI — Research Workspace & Slide-Over Dossier Drawer](diagrams/ui_actual_workspace.png)

*Figure 7: Actual Web Application UI — Research Workspace (`/workspace`) showing the Repository table, sidebar navigation, pipeline policy toggles, and the Slide-Over Record Dossier Drawer with cross-linked records.*

![Figure 8: Actual Web Application UI — Access Evaluation Dashboard](diagrams/ui_actual_eval.png)

*Figure 8: Actual Web Application UI — Access Evaluation View (`/workspace?tab=eval`) displaying empirical success rates and latency telemetry across Tier 1 (HTTP), Tier 2 (Playwright), and Tier 3 (Official APIs).*

### 5.2 Navigation Flow

![Figure 9: UI Navigation Flow & Screen Architecture](diagrams/ui_wireframe_flow.png)

*Figure 9: End-to-end navigation flow across the Landing Overview, Research Workspace views, Slide-Over Dossier Drawer, file exports, overlays, and parallel CLI interface.*

### 5.3 Description of UI Behavior

- **Synchronized Policy Controls:** Toggling *Playwright fallback* (`#chkBrowser`) or *Respect robots.txt* (`#chkRobots`) in the sidebar updates request payloads for both `POST /api/search` and `POST /api/scrape` without requiring a server restart.
- **Cross-Linked Dossier Navigation Stack:** Clicking any row in Repository opens `#recordDrawer`, fetches `GET /api/related?type=<t>&id=<pk>`, and renders related trials, papers, drugs, and pages as interactive chips. Clicking a related chip pushes the current record onto an internal navigation stack and reveals the `← Back` button (`#recDrawerBack`).
- **Keyboard Shortcuts & Accessibility:** Supports `1`–`4` (switch views), `/` (focus Repository filter), `R` (reset & load clean demo dataset via `POST /api/demo/load`), `?` (toggle `#shortcutsModal`), and `Esc` (close drawer/modal). All interactive controls include `aria-label`, `role="tablist"`, `role="dialog"`, and a polite `aria-live` toast region (`#toast`).
- **Dynamic Form Visibility:** In Live API Search, changing `#searchType` dynamically reveals only applicable filters (e.g., `Trial status` for trials; `Published from year` and `Open access only` for papers; `Approved drugs only` for drugs).
- **Responsive Mobile Drawer:** Below desktop breakpoints, the 260 px sidebar collapses into an off-canvas drawer toggled by `#mobileMenuBtn` with a dim backdrop (`#sidebarBackdrop`).
- **CLI Interactive Feedback:** During `scrape` and `scrape-file`, `AccessPipeline.on_event` prints live indented status events (`· [http] ok (200) – Content retrieved`) followed by tabular summaries of extracted records.

---

## 6. External Interface Design

### 6.1 Hardware Interfaces

The system requires no custom or proprietary hardware interfaces. It operates on standard commodity x86-64 or ARM64 workstations using:
- **Local Disk Storage:** Read/write filesystem access for the SQLite 3 database (`data/research.db`, `-wal`, `-shm`) and timestamped CSV/JSON files (`exports/`).
- **Network Interface Card (NIC):** Standard OS TCP/IP stack for outbound HTTPS connections to target websites and public APIs, plus loopback (`127.0.0.1`) binding for the local Uvicorn server.
- **CPU / Memory:** Multi-core CPU and RAM sufficient to run Python worker threads and an optional headless Chromium child process.

### 6.2 Software / API Interfaces

| External System / Service | Base Endpoint / Interface | Auth & Rate Limit | Data Format & Purpose |
| --- | --- | --- | --- |
| **ClinicalTrials.gov API v2** | `https://clinicaltrials.gov/api/v2/studies` | Public, no key required | JSON (`nextPageToken` pagination) — trial protocols, statuses, phases, interventions, sponsors, locations. |
| **NCBI PubMed E-utilities** | `https://eutils.ncbi.nlm.nih.gov/entrez/eutils` (`esearch.fcgi`, `efetch.fcgi`) | Optional `NCBI_API_KEY`; 3 req/s (`0.34 s` interval) without key, 10 req/s (`0.11 s`) with key | JSON (`esearch`) + XML (`efetch` in 200-ID batches) — biomedical abstracts, authors, MeSH terms, DOIs. |
| **Europe PMC REST API** | `https://www.ebi.ac.uk/europepmc/webservices/rest/search` | Public, `0.10 s` min interval | JSON (`cursorMark` pagination, `resultType=core`) — automatic paper search fail-over and citation counts. |
| **EMBL-EBI ChEMBL REST** | `https://www.ebi.ac.uk/chembl/api/data` (`molecule.json`, `mechanism.json`, `drug_indication.json`) | Public, `0.10 s` min interval | JSON — drug approval phases, INN synonyms, mechanisms of action, EFO/MeSH cancer indications. |
| **US FDA OpenFDA Labels** | `https://api.fda.gov/drug/label.json` | Optional `OPENFDA_API_KEY`; 240 req/min (`0.26 s` interval) | JSON — official US brand names, manufacturer, indications & usage, boxed warnings, routes, pharmacologic classes. |
| **Playwright Chromium** | Local IPC via `playwright.sync_api` | Local process (headless) | DOM rendering for JavaScript SPAs; aborts `image`, `media`, and `font` resource types to accelerate text rendering. |
| **SQLite 3** | Local file `data/research.db` via Python `sqlite3` | Local filesystem | Embedded relational storage with WAL journaling and parameterized SQL queries. |

### 6.3 Communication Protocols

- **Outbound Web & API Transport:** HTTPS (HTTP/1.1 over TLS 1.2/1.3, TCP port 443) managed through persistent `requests.Session` connection pools.
- **Polite HTTP Headers:** Every outbound request transmits an honest, identifiable `User-Agent` (`CancerResearchCollector/1.0 (academic project; contact: info@victreat.com)`), standard `Accept` / `Accept-Language` headers, and honors HTTP 3xx redirects.
- **Rate-Limit Signaling (`Retry-After`):** Both `HttpFetcher` and `ApiClient` parse RFC 9110 `Retry-After` headers in both delta-seconds (e.g., `120`) and HTTP-date formats (`parse_retry_after`), capping API retry waits at `60.0 s` and propagating backoff intervals to `FailureTracker`.
- **Robots Exclusion Protocol (RFC 9309):** `RobotsChecker` fetches `{scheme}://{netloc}/robots.txt` over HTTP/HTTPS prior to scraping and evaluates `RobotFileParser.can_fetch(user_agent, url)`.
- **Local Web UI Protocol:** HTTP/1.1 over loopback (`127.0.0.1:8080`, configurable via `CRS_HOST` / `CRS_PORT`) served by Uvicorn ASGI.

---

## 7. Non-Functional Requirements

### 7.1 Performance

- **Bounded Latency (`NFR-01`):** `HttpFetcher` enforces `CRS_TIMEOUT = 20.0 s`; `BrowserFetcher` enforces `CRS_BROWSER_TIMEOUT_MS = 30000 ms`; `ApiClient` enforces `30.0 s`.
- **Browser Optimization:** `BrowserFetcher` intercepts and aborts `image`, `media`, and `font` network requests, and uses a fast-path `page.wait_for_function(...)` (5 s budget) to exit immediately once visible text reaches `min_content_chars` (`400`) instead of waiting indefinitely on analytics connections.
- **Batch & Parallel API Execution:** `ChEMBLSource._enrich_many()` collapses `2*N` mechanism and indication calls into **2** batched `__in` requests. `ClinicalTrialsGovSource.get_by_ids()` fetches up to 5 NCT studies in parallel, and `AccessPipeline` queries `trials`, `papers`, and `drugs` concurrently via `ThreadPoolExecutor`.
- **SQLite WAL Mode:** `PRAGMA journal_mode=WAL` and `PRAGMA synchronous=NORMAL` allow concurrent web UI reads without blocking pipeline writes.

### 7.2 Security

- **SQL Injection Prevention (`NFR-08`):** Every SQLite query in `Storage` binds user inputs exclusively through parameterized `?` placeholders; dynamic column names in `get_records()` are strictly whitelisted against `TableSpec.columns` and `TABLES` keys.
- **Secret Management (`NFR-08`):** Optional API keys (`NCBI_API_KEY`, `OPENFDA_API_KEY`) are loaded solely from environment variables or a git-ignored `.env` file (`load_dotenv`), never hardcoded in source code.
- **Strict Input Validation & Cache Control:** `web/server.py` validates JSON bodies (`_read_json_object`), clamps integer bounds (`_parse_int`), whitelists table/format enums, and attaches `Cache-Control: no-store, max-age=0` to all API responses.
- **Ethical Non-Evasion (`NFR-03`):** Zero stealth plugins, fingerprint spoofing, or CAPTCHA solvers exist anywhere in the codebase.

### 7.3 Reliability

- **Domain Circuit Breaker (`FR-09`):** `FailureTracker` immediately opens a `900 s` cooldown on hard blocks (`403`, `CAPTCHA`, `CLOUDFLARE_CHALLENGE`) or after `2` consecutive transient errors, preventing infinite retry loops.
- **Fault Isolation (`NFR-05`):** `_call_source()` catches per-source exceptions, logs `AccessStatus.ERROR` to `access_log`, and allows batch runs and secondary sources to continue uninterrupted.
- **Automatic Fail-Over (`NFR-06`):** If `PubMedSource` raises an error or returns zero matches, `AccessPipeline._from_sources()` transparently fails over to `EuropePMCSource`.
- **Thread-Safe Persistence:** `Storage` guards all SQLite operations with a re-entrant lock (`threading.RLock`) and `busy_timeout=15000 ms`, while `FailureTracker` and `RobotsChecker` use dedicated `threading.Lock` instances.
- **Automated Verification:** 99 offline `pytest` unit, integration, CLI, and ASGI web tests validate every failure branch, classifier rule, and migration path.

### 7.4 Scalability

- **Non-Blocking ASGI Execution:** Blocking pipeline and database operations in `web/server.py` are offloaded via Starlette's `run_in_threadpool`, keeping the event loop responsive for concurrent UI requests.
- **Bounded Web Batches & Pagination:** `POST /api/scrape` enforces `MAX_BATCH_URLS = 10` (with clear truncation warnings) to prevent HTTP timeouts, while `ClinicalTrialsGovSource` (`nextPageToken`), `EuropePMCSource` (`cursorMark`), and `PubMedSource` (200-ID `efetch` chunks) support paginated large-volume retrieval.
- **Extensibility via Strategy Pattern:** Adding a new biomedical API requires only subclassing `AlternativeSource` and registering it in `default_sources()`; adding a new entity table requires only adding a dataclass and a `TableSpec` entry.

### 7.5 Maintainability

- **Clean Layered Separation:** Presentation (`cli.py`, `web/`), orchestration (`pipeline.py`), domain policy (`detection.py`, `failure_tracker.py`, `robots.py`, `extractor.py`), and I/O adapters (`fetchers/`, `sources/`, `storage.py`) are cleanly decoupled.
- **Dependency Injection:** `AccessPipeline.__init__` accepts optional fakes for every collaborator (`storage`, `http_fetcher`, `browser_fetcher`, `sources`, `robots`, `tracker`), enabling deterministic, sub-second offline test runs.
- **Schema Auto-Migration:** `Storage._create_schema()` inspects dataclass fields at startup and automatically appends new columns via `ALTER TABLE`, preserving backward compatibility with existing `.db` files.
- **Standardized Tooling:** Packaged with PEP 621 `pyproject.toml`, `.env.example`, `CONTRIBUTING.md`, and continuous integration via `.github/workflows/ci.yml`.

---

## 8. Design Constraints

### 8.1 Hardware Limitations

- Running Playwright's headless Chromium browser (`BrowserFetcher`) consumes ~150–300 MB of RAM per browser context; therefore, `BrowserFetcher` closes every `BrowserContext` inside a `finally` block and runs sequentially per URL rather than spawning multiple parallel Chromium instances.
- Local SQLite storage is bounded by single-host disk throughput and is designed for research-team datasets (thousands to hundreds of thousands of records) rather than distributed multi-terabyte clusters.

### 8.2 Technology Restrictions

- **Python 3.10+ Syntax:** Uses PEP 604 union types (`X | None`), `from __future__ import annotations`, and standard-library `sqlite3` / `xml.etree.ElementTree`.
- **Single-File Embedded Database:** SQLite was mandated by SRS Section 2.5 so Victreat researchers do not need to provision or administer an external PostgreSQL/MySQL server.
- **Synchronous Playwright API:** `BrowserFetcher` uses `playwright.sync_api` so it works identically in both the synchronous CLI and the Starlette web server (via `run_in_threadpool`).
- **Zero Paid Dependencies:** All five biomedical APIs must operate on free public tiers without mandatory commercial licenses.

### 8.3 Standards & Compliance Requirements

- **IEEE Std 1016-2009 & IEEE Std 830-1998:** Design and requirements artifacts adhere to IEEE software engineering documentation standards.
- **RFC 9309 (`robots.txt`):** Crawl permissions are checked by default before requesting any target URL (`CRS_RESPECT_ROBOTS=1`).
- **API Provider Policies:** PubMed requests include `tool` and `email` parameters and stay within 3 req/s (`min_interval=0.34 s`, or `0.11 s` with `NCBI_API_KEY`); OpenFDA stays within 240 req/min (`min_interval=0.26 s`).
- **Ethical Scraping Boundary:** Strict prohibition against CAPTCHA bypass, Cloudflare challenge circumvention, or browser fingerprint spoofing.

---

## 9. Assumptions and Dependencies

### 9.1 System Assumptions

1. Target external biomedical APIs (ClinicalTrials.gov, PubMed, Europe PMC, ChEMBL, OpenFDA) maintain backward-compatible REST endpoints and free-tier public access.
2. Users operate the platform on a machine with active outbound HTTPS internet access when performing live searches or scraping (stored repository browsing and exports work fully offline).
3. When JavaScript SPA rendering is required, the Playwright Chromium browser binary has been installed (`python -m playwright install chromium`); otherwise, the system assumes graceful degradation to HTTP + Official APIs is acceptable.
4. The Starlette web server is intended for local workstation or trusted internal network deployment (`127.0.0.1:8080`) and therefore does not implement multi-tenant user authentication.
5. `robots.txt` files returning HTTP 4xx/5xx or network errors are interpreted per RFC 9309 convention as imposing no crawl restrictions.

### 9.2 External Systems & Services

| Dependency | Type | Criticality & Fallback Behavior |
| --- | --- | --- |
| **ClinicalTrials.gov API v2** | External REST Service | High — Primary source for clinical trials; errors are caught and logged without crashing batch runs. |
| **NCBI PubMed E-utilities** | External REST/XML Service | High — Primary source for research papers; automatically fails over to **Europe PMC** on failure or empty results. |
| **Europe PMC REST API** | External REST Service | Medium — Secondary paper fail-over and citation-count provider. |
| **EMBL-EBI ChEMBL API** | External REST Service | High — Primary source for drug approval phases, mechanisms, and indications. |
| **US FDA OpenFDA API** | External REST Service | Medium — Secondary drug enrichment source merged onto ChEMBL records; ChEMBL records remain usable if OpenFDA is unavailable. |
| **Playwright & Chromium** | Optional Local Runtime | Medium — Required only for Tier-2 JS SPA rendering; system degrades cleanly to Tier 1 + Tier 3 if missing. |
| **CDN Assets (Chart.js, GSAP, Google Fonts)** | Frontend Web Assets | Low — Loaded in the web frontend for evaluation charts and editorial typography; core tables and REST APIs remain functional if offline. |
| **Python Packages (`requests`, `bs4`, `lxml`, `starlette`, `uvicorn`)** | Core Runtime Libraries | High — Pinned in `requirements.txt` and `pyproject.toml`. |

---

## 10. Appendices

### 10.1 Glossary

| Term | Definition |
| --- | --- |
| **Anti-Bot Challenge** | Server-side interstitial check (e.g., Cloudflare JS challenge or CAPTCHA) intended to block automated clients. |
| **Circuit Breaker** | Resilience pattern that transitions a domain from `CLOSED` to `OPEN` after hard blocks or repeated failures, skipping requests until cooldown expires. |
| **Cross-Entity Linking** | Local matching performed by `/api/related` that connects trials, papers, drugs, and scraped pages using NCT IDs, study acronyms (e.g., `KEYNOTE-355`), PMIDs, DOIs, and drug generic/brand names. |
| **Enrichment** | Automatically querying official registries using biomedical identifiers discovered on an accessible web page, or merging OpenFDA label fields onto ChEMBL drug records. |
| **Fail-Over** | Automatic transition from a primary data source (PubMed) to a secondary source (Europe PMC) when the primary returns an error or zero records. |
| **Headless Browser** | Chromium instance launched via Playwright without a visible GUI window to execute client-side JavaScript. |
| **INN Stem** | Standardized pharmacological suffix (e.g., `-mab`, `-tinib`, `-parib`) used by `extractor.DRUG_RE` to recognize oncology drugs in free text. |
| **Politeness Throttling** | Enforcing a minimum time interval (`min_domain_interval = 2.0 s`) between consecutive requests to the same domain. |
| **Upsert** | Atomic `INSERT OR REPLACE` database operation that inserts a new row or updates an existing row with the same primary key, preventing duplicates. |

### 10.2 Additional Diagrams

#### System Context Diagram (Level-0 DFD)

![Figure 10: System Context Diagram](diagrams/system_context.png)

*Figure 10: System Context Diagram (Level-0 DFD) showing external actors, target websites, biomedical APIs, and local SQLite persistence.*

#### UML Use Case Diagram

![Figure 11: UML Use Case Diagram](diagrams/use_case_diagram.png)

*Figure 11: UML Use Case Diagram mapping Oncology Researcher and Victreat Analyst interactions across UC-01 through UC-07.*

### 10.3 Supporting Documentation & Requirements Traceability

#### SRS-to-SDS Traceability Matrix

| SRS Requirement(s) | Realizing SDS Component(s) | Verification Basis |
| --- | --- | --- |
| `FR-01` (`robots.txt` check) | `RobotsChecker.allowed()`, `AccessPipeline.collect_url()` | `tests/test_fetchers_and_robots.py` |
| `FR-02`, `FR-03`, `FR-04` (HTTP & Playwright) | `HttpFetcher`, `BrowserFetcher`, `AccessPipeline` | `tests/test_fetchers_and_robots.py`, `tests/test_pipeline.py` |
| `FR-05` (Response classification) | `detection.classify_response()`, `AccessStatus` | `tests/test_detection.py` |
| `FR-06`, `FR-07`, `FR-08`, `FR-09` (Throttling, 429, retries, cooldown) | `FailureTracker`, `AccessPipeline._attempt()`, `parse_retry_after()` | `tests/test_failure_tracker.py`, `tests/test_pipeline.py` |
| `FR-10`, `FR-11` (HTML & entity extraction + lookup) | `extractor.extract_page()`, `AccessPipeline._enrich_from_page()` | `tests/test_extraction_and_api.py`, `tests/test_pipeline_multitype.py` |
| `FR-12`, `FR-13`, `FR-14`, `FR-15` (Official APIs, fail-over, drug merge) | `ClinicalTrialsGovSource`, `PubMedSource`, `EuropePMCSource`, `ChEMBLSource`, `OpenFDASource`, `CancerDrug.merge()` | `tests/test_extraction_and_api.py`, `tests/test_papers_and_drugs.py` |
| `FR-16`, `FR-17`, `FR-18` (Storage, filter/export, stats) | `Storage`, `cancer_scraper/cli.py`, `web/server.py` | `tests/test_storage.py`, `tests/test_cli_and_dashboard.py` |
| `NFR-01`–`NFR-10` (Performance, security, reliability, portability) | `Settings`, `ApiClient`, `Storage` WAL/parameterized SQL, Starlette ASGI, `pyproject.toml` | Full 99-test `pytest` suite & CI workflow |

#### Project Supporting Artifacts

- **Software Requirements Specification:** `docs/SRS.md` & `docs/deliverables/Assignment_2_SRS_Document.pdf`
- **UML Models & Editable Diagrams:** `docs/Design_UML.md` & `docs/diagrams/*.png`
- **Test Plan & Traceability Matrix:** `docs/Test_Plan.md` (99 automated offline tests)
- **Configuration Template:** `.env.example` (16 documented environment variables)
- **Project Proposal:** `docs/deliverables/SE_Project_Proposal.docx`
