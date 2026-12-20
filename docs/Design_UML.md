# Software Design Document & UML Models
## Smart Web Automation for Cancer Research Data Collection

**Course:** Software Engineering – BESE-16 A&B · **Client:** Victreat Health Tech  
Rendered high-DPI PNG diagrams are stored in `docs/diagrams/` alongside the editable Mermaid definitions below.

---

## 1. System Context Diagram (Level-0 DFD)

![System Context Diagram](diagrams/system_context.png)

```mermaid
flowchart LR
    U["Oncology Researcher / Victreat Analyst"]
    SYS["Smart Web Automation & Cancer Research Collection System"]
    DB[("SQLite Repository")]
    WEB["Target Cancer Websites"]
    CTG["ClinicalTrials.gov API v2"]
    PM["PubMed & Europe PMC APIs"]
    DRG["ChEMBL & OpenFDA APIs"]

    U <-->|"Queries, URLs / Reports, CSV, UI"| SYS
    SYS <-->|"Upsert / Query & Stats"| DB
    SYS -->|"HTTP / Playwright Browser"| WEB
    SYS <-->|"Clinical Trials JSON"| CTG
    SYS <-->|"Research Papers XML/JSON"| PM
    SYS <-->|"Drug Pharmacology & Labels"| DRG
```

---

## 2. Layered Software Architecture

![Layered Architecture](diagrams/layered_architecture.png)

```mermaid
flowchart TD
    subgraph Presentation["Presentation Layer"]
        CLI["CLI (cancer_scraper/cli.py)"]
        UI["Streamlit Dashboard (dashboard/app.py)"]
    end
    subgraph Application["Application Layer"]
        P["AccessPipeline Orchestrator (pipeline.py)"]
    end
    subgraph Domain["Domain Services & Policy Layer"]
        RB["RobotsChecker (robots.py)"]
        FT["FailureTracker Circuit Breaker (failure_tracker.py)"]
        CL["Response Classifier (detection.py)"]
        EX["HTML & Entity Extractor (extractor.py)"]
    end
    subgraph Infra["Infrastructure, Adapters & Persistence Layer"]
        HF["HttpFetcher (Requests)"]
        BF["BrowserFetcher (Playwright)"]
        CTG["ClinicalTrialsGovSource"]
        PMS["PubMedSource & EuropePMCSource"]
        DRS["ChEMBLSource & OpenFDASource"]
        DB[("Storage Repository - SQLite3")]
    end

    CLI --> P
    UI --> P
    UI --> DB
    P --> RB
    P --> FT
    P --> HF
    P --> BF
    P --> CTG
    P --> PMS
    P --> DRS
    P --> EX
    P --> DB
    HF --> CL
    BF --> CL
```

**Design Patterns Applied:**
- **Strategy Pattern:** `Fetcher` (`HttpFetcher`, `BrowserFetcher`) and `AlternativeSource` (`ClinicalTrialsGovSource`, `PubMedSource`, `EuropePMCSource`, `ChEMBLSource`, `OpenFDASource`) encapsulate interchangeable retrieval mechanisms.
- **Chain of Responsibility:** `AccessPipeline` cascades from Tier-1 HTTP → Tier-2 Headless Browser → Tier-3 Official APIs, with secondary fail-over (`PubMed` → `Europe PMC`) and multi-source record enrichment (`ChEMBL` + `OpenFDA`).
- **Circuit Breaker:** `FailureTracker` tracks per-domain consecutive failures and hard blocks, preventing repeated requests during cooldown.
- **Repository Pattern:** `Storage` auto-generates and migrates SQLite tables from dataclass schemas and exposes clean query/export methods.
- **Dependency Injection:** Every collaborator is injected into `AccessPipeline`, enabling fast, deterministic, 100% offline testing.

---

## 3. UML Use Case Diagram

![UML Use Case Diagram](diagrams/use_case_diagram.png)

---

## 4. UML Class Diagram

```mermaid
classDiagram
    class AccessPipeline {
        +Settings cfg
        +Storage storage
        +Fetcher http
        +Fetcher browser
        +List~AlternativeSource~ sources
        +RobotsChecker robots
        +FailureTracker tracker
        +collect_url(url, condition, alt_limit, data_types) CollectionReport
        +search(data_type, query, condition, limit, filters) List~Record~
        +search_trials(query, condition, limit) List~ClinicalTrial~
        +search_papers(query, condition, limit) List~ResearchPaper~
        +search_drugs(query, condition, limit) List~CancerDrug~
        +close()
    }

    class Fetcher {
        <<abstract>>
        +fetch(url) FetchResult
        +close()
    }
    class HttpFetcher
    class BrowserFetcher
    Fetcher <|-- HttpFetcher
    Fetcher <|-- BrowserFetcher

    class AlternativeSource {
        <<abstract>>
        +String name
        +String data_type
        +search(query, condition, limit, filters) List~Record~
        +get_by_ids(ids) List~Record~
        +close()
    }
    AlternativeSource <|-- ClinicalTrialsGovSource
    AlternativeSource <|-- PubMedSource
    AlternativeSource <|-- EuropePMCSource
    AlternativeSource <|-- ChEMBLSource
    AlternativeSource <|-- OpenFDASource

    class ApiClient {
        +get_json(url, params) dict
        +get_text(url, params) str
        +close()
    }
    ClinicalTrialsGovSource *-- ApiClient
    PubMedSource *-- ApiClient
    EuropePMCSource *-- ApiClient
    ChEMBLSource *-- ApiClient
    OpenFDASource *-- ApiClient

    class Storage {
        +save(records) int
        +get_records(table, search, limit) list
        +access_stats() list
        +export(table, fmt, out_dir) Path
        +close()
    }

    class ClinicalTrial {
        +String nct_id
        +String title
        +String status
        +List phases
        +List conditions
        +List interventions
    }
    class ResearchPaper {
        +String paper_id
        +String pmid
        +String doi
        +String title
        +List authors
        +String journal
        +String abstract
    }
    class CancerDrug {
        +String name
        +String chembl_id
        +List brand_names
        +Float max_phase
        +List mechanisms
        +List indications
        +merge(other) CancerDrug
    }

    AccessPipeline o-- Fetcher
    AccessPipeline o-- AlternativeSource
    AccessPipeline o-- Storage
```

---

## 5. UML Activity Diagram — Multi-Tier Access & Fallback

![Pipeline Activity Diagram](diagrams/pipeline_activity.png)

---

## 6. UML Sequence Diagram — Cloudflare Detection & Official API Fallback

![Sequence Diagram](diagrams/sequence_fallback.png)

---

## 7. UML State Machine Diagram — Domain Circuit Breaker

![Circuit Breaker State Diagram](diagrams/circuit_breaker_state.png)

---

## 8. Entity-Relationship (ER) Data Model

![ER Diagram](diagrams/er_diagram.png)
