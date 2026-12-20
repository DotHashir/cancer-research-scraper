"""Domain models shared across the system."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class AccessMethod(str, Enum):
    HTTP = "http"
    BROWSER = "browser"
    API = "api"


class AccessStatus(str, Enum):
    OK = "ok"
    NEEDS_JAVASCRIPT = "needs_javascript"      # page loaded but content is rendered client-side
    CLOUDFLARE_CHALLENGE = "cloudflare_challenge"
    CAPTCHA = "captcha"
    BLOCKED = "blocked"                         # 401/403/451 or explicit "access denied"
    RATE_LIMITED = "rate_limited"               # 429 (or 503 + Retry-After)
    NOT_FOUND = "not_found"
    TIMEOUT = "timeout"
    ROBOTS_DISALLOWED = "robots_disallowed"
    SKIPPED_FAILING_DOMAIN = "skipped_failing_domain"
    ERROR = "error"

    @property
    def is_success(self) -> bool:
        return self is AccessStatus.OK

    @property
    def is_transient(self) -> bool:
        """Only these are worth a (single) retry."""
        return self in (AccessStatus.TIMEOUT, AccessStatus.ERROR)

    @property
    def is_access_denial(self) -> bool:
        """Site is actively refusing automated access – never hammer it."""
        return self in (
            AccessStatus.CLOUDFLARE_CHALLENGE,
            AccessStatus.CAPTCHA,
            AccessStatus.BLOCKED,
            AccessStatus.RATE_LIMITED,
        )


@dataclass
class FetchResult:
    url: str
    method: AccessMethod
    status: AccessStatus
    http_status: int | None = None
    html: str = ""
    final_url: str | None = None
    elapsed_ms: int = 0
    detail: str = ""
    retry_after: float | None = None
    headers: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status.is_success


@dataclass
class PageData:
    """Generic information extracted from an accessible web page."""

    url: str
    title: str = ""
    description: str = ""
    headings: list[str] = field(default_factory=list)
    text_excerpt: str = ""
    nct_ids: list[str] = field(default_factory=list)
    pmids: list[str] = field(default_factory=list)
    dois: list[str] = field(default_factory=list)
    drug_names: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    method: str = ""
    retrieved_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ClinicalTrial:
    nct_id: str
    title: str = ""
    official_title: str = ""
    status: str = ""
    phases: list[str] = field(default_factory=list)
    study_type: str = ""
    conditions: list[str] = field(default_factory=list)
    interventions: list[str] = field(default_factory=list)
    sponsor: str = ""
    start_date: str = ""
    completion_date: str = ""
    enrollment: int | None = None
    countries: list[str] = field(default_factory=list)
    summary: str = ""
    source: str = "clinicaltrials.gov"
    source_url: str = ""
    retrieved_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def record_id(self) -> str:
        return self.nct_id


@dataclass
class ResearchPaper:
    """A research article (PubMed / Europe PMC)."""

    paper_id: str                      # "PMID:123", "DOI:10.x/y" or "EPMC:..." – primary key
    pmid: str = ""
    pmcid: str = ""
    doi: str = ""
    title: str = ""
    authors: list[str] = field(default_factory=list)
    journal: str = ""
    pub_date: str = ""
    abstract: str = ""
    mesh_terms: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    pub_types: list[str] = field(default_factory=list)
    is_open_access: bool | None = None
    cited_by: int | None = None
    source: str = ""
    source_url: str = ""
    retrieved_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def record_id(self) -> str:
        return self.paper_id

    @staticmethod
    def make_id(pmid: str = "", doi: str = "", fallback: str = "") -> str:
        if pmid:
            return f"PMID:{pmid}"
        if doi:
            return f"DOI:{doi.lower()}"
        return f"EPMC:{fallback}"


@dataclass
class CancerDrug:
    """A cancer drug, merged from ChEMBL (pharmacology) and OpenFDA (US label)."""

    name: str                          # normalised upper-case preferred name – primary key
    chembl_id: str = ""
    brand_names: list[str] = field(default_factory=list)
    synonyms: list[str] = field(default_factory=list)
    molecule_type: str = ""
    max_phase: float | None = None     # 4 = approved
    first_approval: str = ""
    mechanisms: list[str] = field(default_factory=list)
    indications: list[str] = field(default_factory=list)       # ChEMBL indications (approved first)
    atc_codes: list[str] = field(default_factory=list)
    fda_indications: str = ""                                    # OpenFDA label text (truncated)
    boxed_warning: str = ""
    manufacturer: str = ""
    routes: list[str] = field(default_factory=list)
    pharm_classes: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    source_url: str = ""
    retrieved_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def record_id(self) -> str:
        return self.name

    @staticmethod
    def normalise(name: str) -> str:
        return " ".join((name or "").upper().split())

    def merge(self, other: "CancerDrug") -> "CancerDrug":
        """Combine two records for the same drug (e.g. ChEMBL + OpenFDA). Non-empty values win."""
        for f in self.__dataclass_fields__:
            mine, theirs = getattr(self, f), getattr(other, f)
            if isinstance(mine, list):
                setattr(self, f, list(dict.fromkeys(mine + [x for x in theirs if x])))
            elif mine in ("", None) and theirs not in ("", None):
                setattr(self, f, theirs)
        return self


Record = ClinicalTrial | ResearchPaper | CancerDrug

DATA_TYPES = ("trials", "papers", "drugs")


@dataclass
class CollectionReport:
    """Outcome of one `collect_url` run through the access pipeline."""

    url: str
    attempts: list[FetchResult] = field(default_factory=list)
    page: PageData | None = None
    trials: list[ClinicalTrial] = field(default_factory=list)
    papers: list[ResearchPaper] = field(default_factory=list)
    drugs: list[CancerDrug] = field(default_factory=list)
    used_alternative_source: bool = False
    final_method: AccessMethod | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def records(self) -> list[Record]:
        return [*self.trials, *self.papers, *self.drugs]

    @property
    def success(self) -> bool:
        return self.page is not None or bool(self.records)
