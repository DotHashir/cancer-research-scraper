# Smart Web Automation for Cancer Research Data Collection

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)
![Tests](https://img.shields.io/badge/tests-96%20passing-brightgreen.svg)
![License: MIT](https://img.shields.io/badge/license-MIT-teal.svg)

**Software Engineering – BESE-16 A&B Semester Project** · NSTP Partner: **Victreat Health Tech** (`info@victreat.com`)  
**Team:** Aisha Naeem (540800) · Aiza Azad (547267) · Shanzeh Ayub (542888) · Hashir Saleem (549261)

A layered Python web automation and biomedical research collection platform covering **clinical trials**, **research papers**, and **cancer drugs**:

```text
URL ─► robots.txt + per-domain circuit-breaker check
    ─► Tier 1  Plain HTTP request (Requests)        ──ok──► extract HTML + enrich IDs
    ─► Tier 2  Browser automation (Playwright)      ──ok──► extract HTML + enrich IDs
    ─► Tier 3  Official Biomedical APIs             ──────► structured records
                 • Clinical trials → ClinicalTrials.gov API v2
                 • Research papers → PubMed E-utilities (fail-over: Europe PMC)
                 • Cancer drugs    → ChEMBL REST API + OpenFDA Drug Label merge
```

Every access attempt is **classified** (`ok`, `needs_javascript`, `cloudflare_challenge`, `captcha`, `blocked`, `rate_limited`, `not_found`, `timeout`, `robots_disallowed`, `skipped_failing_domain`, `error`), **logged** to SQLite, and fed to a **per-domain circuit breaker** so sites refusing automated access are never hammered.

> **Ethical & Legal Scope:** The system *detects* Cloudflare/anti-bot challenges and empirically evaluates whether ordinary headless browser rendering succeeds. It does **not** spoof fingerprints, hide automation flags, or solve CAPTCHAs. When access is denied or rate-limited, it backs off and retrieves equivalent structured data from official public APIs. `robots.txt` is respected by default.

---

## Project Structure

```text
.
├── cancer_scraper/             # Core Python package (CLI, pipeline, fetchers, API sources, storage)
│   ├── fetchers/               # Tier-1 HTTP (Requests) & Tier-2 Browser (Playwright) fetchers
│   ├── sources/                # Tier-3 API clients (ClinicalTrials.gov, PubMed, Europe PMC, ChEMBL, OpenFDA)
│   ├── cli.py                  # Command-line interface
│   ├── config.py               # Environment-driven configuration
│   ├── detection.py            # Anti-bot / Cloudflare / JS-shell / rate-limit classifier
│   ├── extractor.py            # HTML & biomedical entity (NCT, PMID, DOI, drug) extraction
│   ├── failure_tracker.py      # Per-domain rate limiting & circuit breaker
│   ├── models.py               # Dataclasses & status enums
│   ├── pipeline.py             # Multi-tier orchestration pipeline
│   ├── robots.py               # robots.txt compliance & caching
│   └── storage.py              # SQLite persistence, schema migration & CSV/JSON export
├── dashboard/                  # Streamlit interactive analytics dashboard
├── web/                        # Standalone Starlette + Uvicorn web application & static frontend
├── tests/                      # 96 offline unit, integration, CLI & UI smoke tests + fixtures
├── docs/                       # SRS, Design/UML diagrams, Test Plan & academic deliverables
│   ├── deliverables/           # Proposal & IEEE 830 SRS documents (.docx / .pdf)
│   └── diagrams/               # High-DPI architecture, sequence, activity, state & ER diagrams
├── examples/                   # Sample input files (e.g., urls.txt)
├── .github/workflows/ci.yml    # GitHub Actions CI test workflow
├── pyproject.toml              # PEP 621 package metadata & pytest config
├── requirements.txt            # Full runtime & test dependencies
├── .env.example                # Documented environment variable template
├── CONTRIBUTING.md             # Development & contribution guidelines
└── LICENSE                     # MIT License
```

---

## Setup

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium
```

Or install in editable mode via `pyproject.toml`:

```bash
pip install -e ".[all]"
python -m playwright install chromium
```

Optionally copy `.env.example` to `.env` to customize timeouts, politeness intervals, or API keys.

---

## Usage

### 1. Command-Line Interface

```bash
# Search Clinical Trials (ClinicalTrials.gov API v2)
python -m cancer_scraper trials --condition "breast cancer" --status RECRUITING --limit 25
python -m cancer_scraper trials pembrolizumab --condition melanoma

# Search Research Papers (PubMed E-utilities, automatic fail-over to Europe PMC)
python -m cancer_scraper papers "pembrolizumab triple negative" --condition "breast cancer" --from-year 2020 --limit 15
python -m cancer_scraper papers "EGFR inhibitor resistance" --open-access

# Search Cancer Drugs (ChEMBL pharmacology merged with OpenFDA US labels)
python -m cancer_scraper drugs osimertinib
python -m cancer_scraper drugs --condition "lung cancer" --approved --limit 10

# Run the Multi-Tier Web Access Pipeline on URLs
python -m cancer_scraper scrape https://clinicaltrials.gov/study/NCT02819518
python -m cancer_scraper scrape https://en.wikipedia.org/wiki/Pembrolizumab --types trials,papers,drugs
python -m cancer_scraper scrape-file examples/urls.txt --condition "breast cancer"

# Browse, Evaluate Access Success Rates & Export Datasets
python -m cancer_scraper list trials --search pembrolizumab
python -m cancer_scraper list papers --search immunotherapy
python -m cancer_scraper list drugs --search EGFR
python -m cancer_scraper list pages
python -m cancer_scraper stats
python -m cancer_scraper export trials --format csv      # tables: trials, papers, drugs, pages, access_log
python -m cancer_scraper export drugs --format json
```

### 2. Standalone Web Application (Starlette + Uvicorn)

```bash
python -m web.server
```

Opens at `http://127.0.0.1:8080` with a landing overview and interactive research workspace for live search, URL scraping, dataset exploration, and export.

### 3. Streamlit Analytics Dashboard

```bash
streamlit run dashboard/app.py
```

Four interactive tabs:
1. **Search** — query ClinicalTrials.gov, PubMed/Europe PMC (with expandable abstracts), and ChEMBL/OpenFDA (with expandable FDA label indications & boxed warnings).
2. **Scrape URLs** — run batches of URLs through the pipeline with a live event trace and extracted entity tables.
3. **Stored Data** — filter trials, papers, drugs, and scraped pages; view distributions; download CSV or JSON.
4. **Access Evaluation** — compare HTTP vs. Browser vs. API success rates, latency, and per-domain outcomes, and download the raw access log (CSV/JSON).

---

## Testing

```bash
python -m pytest -v
```

**96 automated offline unit, integration, CLI & UI smoke tests** (`pytest` + `responses` + `streamlit.testing.v1.AppTest` + fake fetchers/sources) verify anti-bot/Cloudflare classification, `robots.txt` compliance & caching, HTTP/Browser fetcher behaviour (including post-wait Cloudflare re-checks), `ApiClient` backoff & `Retry-After` parsing, circuit-breaker cooldowns & recovery, HTML & entity extraction, PubMed/Europe PMC/ChEMBL/OpenFDA/ClinicalTrials.gov parsing, multi-source fail-over and drug merging, SQLite schema migration, CSV/JSON export, CLI validation, every pipeline branch, and all four dashboard tabs.

---

## Software Engineering Deliverables

- **[docs/deliverables/Assignment_2_SRS_Document.docx](docs/deliverables/Assignment_2_SRS_Document.docx)** & **[docs/deliverables/Assignment_2_SRS_Document.pdf](docs/deliverables/Assignment_2_SRS_Document.pdf)** — IEEE Std 830 Software Requirements Specification for Victreat Health Tech (Sections 1–7), with embedded system context, pipeline flow, and use-case diagrams, `FR-01`–`FR-18`, `NFR-01`–`NFR-10`, use-case tables (`UC-1`–`UC-5`), and logical database schema.
- **[docs/deliverables/SE_Project_Proposal.docx](docs/deliverables/SE_Project_Proposal.docx)** — Initial Software Engineering project proposal.
- **[docs/SRS.md](docs/SRS.md)** — Markdown edition of the SRS.
- **[docs/Design_UML.md](docs/Design_UML.md)** & **[docs/diagrams/](docs/diagrams/)** — Architecture, Use Case, Class, Sequence, Activity, State Machine, and ER diagrams (Mermaid + high-DPI PNGs).
- **[docs/Test_Plan.md](docs/Test_Plan.md)** — Test strategy, 96 automated test cases, full Requirements Traceability Matrix (`FR-01`–`FR-18` & `NFR-01`–`NFR-10`), and empirical evaluation protocol.

---

## Configuration (Environment Variables)

See [`.env.example`](.env.example) for a ready-to-copy template.

| Variable | Default | Description |
|---|---|---|
| `CRS_USER_AGENT` | `CancerResearchCollector/1.0 (...)` | Honest, identifiable HTTP `User-Agent` header |
| `CRS_TIMEOUT` | `20.0` | HTTP request timeout in seconds |
| `CRS_BROWSER_TIMEOUT_MS` | `30000` | Playwright page load timeout in milliseconds |
| `CRS_MIN_CONTENT_CHARS` | `400` | Visible-text threshold below which a page is flagged `needs_javascript` |
| `CRS_DB_PATH` | `data/research.db` | SQLite database path |
| `CRS_EXPORT_DIR` | `exports/` | Default directory for CSV/JSON exports |
| `CRS_MIN_INTERVAL` | `2.0` | Minimum seconds between requests to the same web domain |
| `CRS_FAILURE_THRESHOLD` | `2` | Consecutive transient failures before opening domain circuit |
| `CRS_FAILURE_COOLDOWN` | `900` | Cooldown seconds for blocked/failing domains |
| `CRS_MAX_RETRIES` | `1` | Retries for transient network/timeout errors |
| `CRS_ENABLE_BROWSER` | `1` | Enable Playwright Chromium fallback (`0` to disable) |
| `CRS_RESPECT_ROBOTS` | `1` | Respect `robots.txt` (`0` to bypass on permitted hosts) |
| `NCBI_API_KEY` | *(optional)* | Raises PubMed rate limit from 3 req/s to 10 req/s |
| `OPENFDA_API_KEY` | *(optional)* | Raises OpenFDA daily quota |

---

## License

This project is licensed under the [MIT License](LICENSE).
