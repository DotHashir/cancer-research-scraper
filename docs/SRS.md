# Software Requirements Specification (SRS)
## Smart Web Automation for Cancer Research Data Collection

**Course:** Software Engineering – BESE-16 A&B  
**Assignment:** Assignment 2 – SRS Document (Due: 30-11-2026)  
**NSTP Company:** Victreat Health Tech — Contact: Abdullah Waqar (`info@victreat.com`)  
**Version:** 1.0

### Group Members

| Sr. # | Name | CMS ID |
| --- | --- | --- |
| 1 | Aisha Naeem | 540800 |
| 2 | Aiza Azad | 547267 |
| 3 | Shanzeh Ayub | 542888 |
| 4 | Hashir Saleem | 549261 |

| Field | Details |
| --- | --- |
| Company Name | Victreat Health Tech (NSTP) |
| Contact Person | Abdullah Waqar |
| Contact Email | info@victreat.com |

| Version | Date | Prepared By | Description |
| --- | --- | --- | --- |
| 1.0 | 29-11-2026 | BESE-16 Project Group | Initial SRS prepared for Victreat Health Tech (Assignment 2). |

| Section | Title |
| --- | --- |
| 1 | Introduction (1.1 Purpose, 1.2 Conventions, 1.3 Audience, 1.4 Scope, 1.5 Definitions, 1.6 References) |
| 2 | Overall Description (2.1 Perspective, 2.2 Functions, 2.3 User Classes, 2.4 Environment, 2.5 Constraints, 2.6 Assumptions) |
| 3 | System Features and Functional Requirements (FR-01 to FR-18) |
| 4 | External Interface Requirements (4.1 User, 4.2 Hardware, 4.3 Software APIs, 4.4 Communications) |
| 5 | Use Case Specifications (5.1 Use Case Diagram, 5.2 UC-1 through 5.6 UC-5) |
| 6 | Non-Functional Requirements (NFR-01 to NFR-10) |
| 7 | Logical Database Requirements |


## 1. Introduction


### 1.1 Purpose

This Software Requirements Specification (SRS) describes the functional and non-functional requirements for the 'Smart Web Automation for Cancer Research Data Collection' project, developed for Victreat Health Tech at NSTP. Its purpose is to establish a clear, shared understanding of system capabilities and boundaries between our NSTP client contact (Mr. Abdullah Waqar), the course instructor, and the development team before final system evaluation.


### 1.2 Document Conventions

This document follows the IEEE Std 830 SRS structure. Mandatory requirements use the word 'shall' and are labeled sequentially as FR-01 through FR-18 (functional) and NFR-01 through NFR-10 (non-functional). Priority is rated as High, Medium, or Low based on project goals agreed in the proposal.


### 1.3 Intended Audience

- **NSTP Client (Victreat Health Tech):** Reviews scope, supported research sources, data fields, and export formats.
- **Course Instructor / Evaluators:** Assesses completeness, consistency, and verifiability of the specification.
- **Project Team Members:** Uses the requirements as the baseline for design, coding, and testing.


### 1.4 Project Scope

Information on cancer clinical trials, research articles, and oncology drugs is scattered across many websites. Collecting this data manually takes substantial effort, while simple web scrapers often fail when pages rely on client-side JavaScript, impose rate limits, or use anti-bot protection such as Cloudflare.

This system automates cancer research collection using a three-step approach: (1) it first tries a normal HTTP request; (2) if the page requires JavaScript or blocks plain requests, it tests whether ordinary headless browser automation can load the content; and (3) if the page remains inaccessible, it stops retrying that domain and retrieves equivalent structured data from official public APIs (ClinicalTrials.gov, PubMed, Europe PMC, ChEMBL, and OpenFDA). Results are stored locally in SQLite and can be searched or exported through both a command-line tool and a web dashboard.

Scope Boundary: Studying anti-bot behavior in this project means detecting blocks and measuring whether standard browser rendering succeeds. The system does not solve CAPTCHAs, spoof browser fingerprints, or bypass security controls.


### 1.5 Definitions, Acronyms, and Abbreviations

| Term | Meaning |
| --- | --- |
| NCT ID | ClinicalTrials.gov study identifier (e.g., NCT02819518). |
| PMID / DOI | PubMed Identifier and Digital Object Identifier used to reference research papers. |
| ChEMBL | EMBL-EBI database providing drug approval phases, mechanisms of action, and indications. |
| OpenFDA | US FDA public API providing official prescription drug labeling information. |
| Europe PMC | Open-access biomedical literature API used alongside PubMed. |
| Cloudflare Challenge | An interstitial check served before granting access to a protected website. |
| Cooldown / Circuit Breaker | Temporarily skipping a domain after repeated failures or blocks to avoid hammering it. |
| robots.txt | Standard file used by websites to declare crawling permissions (RFC 9309). |


### 1.6 References

- IEEE Std 830-1998, IEEE Recommended Practice for Software Requirements Specifications.
- I. Sommerville, Software Engineering, 10th ed., Pearson.
- BESE-16 Semester Project Proposal, 'Smart Web Automation for Cancer Research Data Collection', Nov 2026.
- ClinicalTrials.gov REST API v2 Documentation – https://clinicaltrials.gov/data-api/api
- NCBI Entrez E-utilities Documentation – https://www.ncbi.nlm.nih.gov/books/NBK25501/
- Europe PMC RESTful Web Service – https://europepmc.org/RestfulWebService
- EMBL-EBI ChEMBL Web Services – https://www.ebi.ac.uk/chembl/api/data/docs
- US FDA openFDA Drug Label API – https://open.fda.gov/apis/drug/label/


## 2. Overall Description


### 2.1 Product Perspective

The system is a standalone Python application operated via a Command-Line Interface (CLI) or a local Streamlit web dashboard. It connects outward to user-specified websites and five public biomedical APIs, and stores collected records and access logs in a local SQLite database. Figure 1 shows the system boundaries and external data flows.

![Figure 1: System Context Diagram](diagrams/srs_context.png)

*Figure 1: System Context Diagram*


### 2.2 Product Functions

- **Website Access & Browser Fallback:** Fetches web pages via standard HTTP requests and falls back to a headless Chromium browser when pages require JavaScript rendering.
- **Block & Rate-Limit Handling:** Detects Cloudflare challenges, CAPTCHAs, HTTP 403 blocks, and HTTP 429 rate limits, and places failing domains on cooldown instead of retrying endlessly.
- **Page Extraction & ID Lookup:** Extracts titles, headings, cancer keywords, trial IDs (NCT), paper IDs (PMID/DOI), and drug names from accessible HTML pages and looks up matching registry records.
- **Official API Search & Fallback:** Collects clinical trials (ClinicalTrials.gov), research papers (PubMed with Europe PMC backup), and cancer drugs (ChEMBL combined with OpenFDA labels).
- **Storage, Export & Evaluation:** Saves deduplicated records in SQLite, exports tables to CSV or JSON, and reports success rates for each access method.


### 2.3 User Classes and Characteristics

| User Class | Characteristics | Typical Tasks |
| --- | --- | --- |
| Cancer Researcher (Victreat) | Domain background in oncology or health tech; prefers graphical interface. | Search trials, papers, and drugs via the dashboard; paste URLs to collect data; download CSV files. |
| Data Analyst | Comfortable with command-line tools, spreadsheets, and JSON/CSV processing. | Run batch URL files from the CLI, inspect access success rates, and export datasets for analysis. |


### 2.4 Operating Environment

- Operating System: Windows 10/11, Linux, or macOS (64-bit).
- Runtime: Python 3.10 or newer with Requests, Beautiful Soup 4, Playwright (Chromium), Streamlit, and SQLite 3.
- Network: Active HTTPS internet connection to reach target websites and public research APIs.


### 2.5 Design and Implementation Constraints

- Respect robots.txt rules by default before scraping any web page.
- Do not attempt CAPTCHA solving, browser fingerprint spoofing, or access-control circumvention.
- Stay within public API rate limits (3 requests/sec on PubMed without an API key; 240 requests/min on OpenFDA).
- Use a local file-based database (SQLite) so the client does not need to set up a separate database server.


### 2.6 Assumptions and Dependencies

- The five external public APIs remain available without paid subscriptions.
- Playwright's Chromium browser binary is installed on machines where JavaScript page rendering is needed; otherwise the tool operates using HTTP and API sources only.


## 3. System Features and Functional Requirements

Figure 2 summarizes how a URL moves through the system from initial checks to extraction or API fallback. The subsections below list the specific functional requirements.

![Figure 2: Multi-Step Website Access and API Fallback Flow](diagrams/srs_flow.png)

*Figure 2: Multi-Step Website Access and API Fallback Flow*


### 3.1 Website Access and Browser Automation

| ID | Requirement Description | Priority |
| --- | --- | --- |
| FR-01 | The system shall check the target site's robots.txt file (when enabled) before requesting a URL and skip disallowed pages directly to alternative sources. | High |
| FR-02 | The system shall first attempt to retrieve a permitted URL using a standard HTTP GET request with an identifiable User-Agent string and a bounded timeout. | High |
| FR-03 | If the HTTP response contains insufficient visible text due to client-side JavaScript or returns an initial block/challenge, the system shall attempt at most one headless browser load using Playwright. | High |
| FR-04 | During browser loading, the system shall wait for page content and scroll to load dynamic sections, without interacting with or attempting to solve CAPTCHAs. | High |


### 3.2 Anti-Bot Detection and Failure Handling

| ID | Requirement Description | Priority |
| --- | --- | --- |
| FR-05 | The system shall classify every web response as OK, needs-JavaScript, Cloudflare challenge, CAPTCHA, blocked (HTTP 401/403), rate-limited (HTTP 429), not-found (HTTP 404), timeout, or error. | High |
| FR-06 | The system shall enforce a minimum delay (default 2 seconds) between consecutive requests to the same website domain. | High |
| FR-07 | When a request receives HTTP 429 (rate-limited), the system shall respect any Retry-After header and shall not escalate that URL to the headless browser. | High |
| FR-08 | Only transient network timeouts or connection errors shall be retried (default 1 retry); blocked, CAPTCHA, and Cloudflare-challenged requests shall not be retried. | High |
| FR-09 | After a hard block/challenge or repeated failures on a domain, the system shall place that domain in cooldown (default 15 minutes) and skip further requests to it during that window. | High |


### 3.3 Page Data Extraction

| ID | Requirement Description | Priority |
| --- | --- | --- |
| FR-10 | From accessible HTML pages, the system shall extract the page title, meta description, section headings (H1–H3), visible text excerpt, and relevant cancer keywords. | High |
| FR-11 | The system shall detect clinical trial IDs (NCT), PubMed IDs, DOIs, and standard cancer drug names mentioned on accessible pages and fetch their full records from official APIs. | Medium |


### 3.4 Official API Search and Fallback Sources

| ID | Requirement Description | Priority |
| --- | --- | --- |
| FR-12 | When a web page cannot be accessed, the system shall query official APIs using identifiers found in the URL or keywords extracted from the URL path and user-provided condition. | High |
| FR-13 | The system shall search and retrieve clinical trials from ClinicalTrials.gov by condition, keyword, intervention, location, and recruitment status. | High |
| FR-14 | The system shall search and retrieve cancer research papers (title, authors, journal, date, abstract, MeSH terms, DOI/PMID) from PubMed, and automatically fall back to Europe PMC if PubMed fails or returns no matches. | High |
| FR-15 | The system shall search and retrieve cancer drug information by drug name or cancer condition, combining ChEMBL data (approval phase, mechanism of action, indications) with OpenFDA label data (brand names, manufacturer, usage, warnings). | High |


### 3.5 Storage, Export, and Access Evaluation

| ID | Requirement Description | Priority |
| --- | --- | --- |
| FR-16 | The system shall save collected trials, papers, drugs, scraped pages, and access attempts in a local SQLite database without creating duplicate records when the same item is fetched again. | High |
| FR-17 | The system shall allow users to filter stored datasets by keyword and export trials, papers, drugs, pages, or access logs to CSV and JSON files. | High |
| FR-18 | The system shall log every access attempt and calculate per-method statistics (total attempts, successes, success rate, challenges/blocks, rate limits, and average response time). | Medium |


## 4. External Interface Requirements


### 4.1 User Interfaces

- **Command-Line Interface (CLI):** Supports commands for searching trials, papers, and drugs; scraping a single URL or a text file of URLs; listing stored records; viewing access statistics; and exporting tables to CSV or JSON.
- **Web Dashboard (Streamlit):** Provides four browser tabs: (1) Search for trials, papers, and drugs; (2) Scrape URLs with a live status log; (3) Stored Data with text filters, summary charts, and CSV/JSON download buttons; and (4) Access Evaluation showing success rates across HTTP, Browser, and API methods.


### 4.2 Hardware Interfaces

No special hardware interfaces are required beyond standard workstation storage for the SQLite database and network interface access for HTTPS traffic.


### 4.3 Software Interfaces

| External Service | Base Endpoint | Format & Purpose |
| --- | --- | --- |
| ClinicalTrials.gov v2 | https://clinicaltrials.gov/api/v2/studies | JSON – clinical trial study records and status filters. |
| NCBI PubMed | https://eutils.ncbi.nlm.nih.gov/entrez/eutils | JSON & XML – biomedical paper search and abstracts. |
| Europe PMC | https://www.ebi.ac.uk/europepmc/webservices/rest/search | JSON – backup literature search and citation counts. |
| EMBL-EBI ChEMBL | https://www.ebi.ac.uk/chembl/api/data | JSON – drug phases, mechanisms, and cancer indications. |
| US FDA OpenFDA | https://api.fda.gov/drug/label.json | JSON – prescription drug labels, brands, and warnings. |
| SQLite 3 | Local file (data/research.db) | Embedded relational storage for all collected tables. |


### 4.4 Communications Interfaces

All external web and API requests use HTTPS over port 443. Automated HTTP requests include a descriptive User-Agent header containing the project contact address (info@victreat.com), honour standard HTTP redirect codes, and parse Retry-After headers when rate-limited.


## 5. Use Case Specifications


### 5.1 Use Case Diagram

![Figure 3: Use Case Diagram](diagrams/srs_usecase.png)

*Figure 3: Use Case Diagram*


### 5.2 UC-1: Collect Research Data from URL(s)

| Field | Description |
| --- | --- |
| Actor | Researcher or Data Analyst |
| Preconditions | User provides one URL or a file of URLs; internet connection is active. |
| Main Flow | 1. User submits URL(s) and optional cancer condition.<br>2. System checks robots.txt and verifies the domain is not in cooldown.<br>3. System sends an HTTP GET request and classifies the response.<br>4. If accessible, system extracts page metadata and cancer keywords, looks up any trial/paper/drug IDs found on the page, saves everything to SQLite, and shows the summary. |
| Alternative Flows | 3a. Page needs JavaScript or returns an initial block: System tries one Playwright browser load; if successful, continues at Step 4.<br>3b. Page remains blocked, disallowed, not found, or rate-limited: Triggers UC-2 (Fallback to Official APIs). |
| Postconditions | Extracted records and attempt logs are saved in SQLite. |


### 5.3 UC-2: Fallback to Official APIs

| Field | Description |
| --- | --- |
| Actor | System (triggered automatically from UC-1) and Official APIs |
| Preconditions | Target URL could not be accessed via HTTP or browser automation. |
| Main Flow | 1. System records the failure reason and places the domain on cooldown if blocked.<br>2. System checks the URL for known IDs (NCT ID, PMID, DOI, or drug name); if none are present, it extracts search terms from the URL path.<br>3. System queries ClinicalTrials.gov, PubMed (or Europe PMC on failure), and ChEMBL/OpenFDA for matching records.<br>4. System saves the returned records and marks the report as fulfilled via alternative sources. |
| Alternative Flows | 3a. Primary paper API (PubMed) fails or returns empty: System automatically queries Europe PMC. |
| Postconditions | Equivalent research data is stored without retrying the blocked website. |


### 5.4 UC-3: Search Trials, Papers, and Drugs Directly

| Field | Description |
| --- | --- |
| Actor | Researcher |
| Preconditions | Internet connection is active. |
| Main Flow | 1. User selects data type (trials, papers, or drugs) in the CLI or dashboard and enters search filters (e.g., condition, drug name, status, or publication year).<br>2. System queries the corresponding official API(s) and merges ChEMBL and OpenFDA data when searching drugs.<br>3. System stores results in SQLite and displays them to the user. |
| Alternative Flows | 2a. Upstream API returns HTTP 429: System waits for the specified backoff interval and retries once. |
| Postconditions | Matching trials, papers, or drugs are saved locally and displayed. |


### 5.5 UC-4: Filter and Export Stored Data

| Field | Description |
| --- | --- |
| Actor | Researcher or Data Analyst |
| Preconditions | Database contains previously collected records. |
| Main Flow | 1. User enters a search keyword or selects a table to export.<br>2. System queries SQLite and displays matching rows or writes a timestamped CSV or JSON file. |
| Alternative Flows | 2a. No matching rows found: System displays an empty result message. |
| Postconditions | Exported CSV/JSON file is saved to the exports folder. |


### 5.6 UC-5: View Access Evaluation Statistics

| Field | Description |
| --- | --- |
| Actor | Data Analyst |
| Preconditions | At least one scraping or API session has been logged. |
| Main Flow | 1. User runs the stats command or opens the Access Evaluation tab.<br>2. System aggregates access_log by method (HTTP, Browser, API) and domain, displaying attempt counts, success percentages, challenge/block counts, and average response times. |
| Alternative Flows | None. |
| Postconditions | Empirical comparison of access methods is presented to the user. |


## 6. Non-Functional Requirements

| ID | Category | Requirement Description | Target Measure |
| --- | --- | --- | --- |
| NFR-01 | Performance | HTTP requests and browser page loads shall enforce strict timeouts so unresponsive sites do not hang batch collection. | Max 20 s HTTP / 30 s browser timeout |
| NFR-02 | Politeness | Consecutive requests to the same web domain shall be spaced apart to avoid overloading external servers. | At least 2 seconds between requests |
| NFR-03 | Ethics & Legal | The system shall never bypass access controls, spoof browser fingerprints, or solve CAPTCHAs. | Zero evasion or CAPTCHA-solving logic |
| NFR-04 | Compliance | API clients shall respect provider rate limits (PubMed and OpenFDA) and honour Retry-After headers. | Within published free-tier rate limits |
| NFR-05 | Reliability | Errors from one URL or external API shall be caught and logged so batch runs continue without crashing. | Batch run completes on partial failures |
| NFR-06 | Availability | Research paper searches shall automatically fall back to Europe PMC if PubMed is unavailable. | Secondary API backup enabled |
| NFR-07 | Data Integrity | Repeated collection of the same trial, paper, drug, or URL shall update existing rows instead of duplicating them. | Unique primary key per entity table |
| NFR-08 | Security | Database queries shall use parameterized SQL statements, and optional API keys shall be read only from environment variables. | No hardcoded keys or raw SQL string concatenation |
| NFR-09 | Usability | Both a CLI (with --help on every subcommand) and a browser dashboard shall be provided for technical and non-technical users. | CLI + 4-tab Streamlit dashboard |
| NFR-10 | Portability | The system shall run on Windows, Linux, and macOS using standard Python packages and UTF-8 file exports. | Cross-platform Python 3.10+ |


## 7. Logical Database Requirements

Collected data is stored in five relational tables inside a single SQLite file. Multi-valued fields (such as authors, trial phases, conditions, and drug indications) are stored as JSON lists and flattened into semicolon-separated strings when exported to CSV.

| Entity / Table | Primary Key | Stored Attributes |
| --- | --- | --- |
| trials | nct_id | title, official_title, status, phases, study_type, conditions, interventions, sponsor, start_date, completion_date, enrollment, countries, summary, source, source_url, retrieved_at |
| papers | paper_id | pmid, pmcid, doi, title, authors, journal, pub_date, abstract, mesh_terms, keywords, pub_types, is_open_access, cited_by, source, source_url, retrieved_at |
| drugs | name | chembl_id, brand_names, synonyms, molecule_type, max_phase, first_approval, mechanisms, indications, atc_codes, fda_indications, boxed_warning, manufacturer, routes, pharm_classes, sources, source_url, retrieved_at |
| pages | url | title, description, headings, text_excerpt, nct_ids, pmids, dois, drug_names, keywords, method, retrieved_at |
| access_log | id | url, domain, method (http, browser, api), status, http_status, elapsed_ms, detail, created_at |

