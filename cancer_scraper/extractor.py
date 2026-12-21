"""Extract research information from accessible HTML pages with Beautiful Soup."""

from __future__ import annotations

import re
from collections import Counter
from urllib.parse import unquote, urlparse

from bs4 import BeautifulSoup

from .detection import visible_text_from_soup
from .models import PageData

NCT_RE = re.compile(r"\bNCT\d{8}\b", re.IGNORECASE)
PMID_RE = re.compile(r"(?:pubmed\.ncbi\.nlm\.nih\.gov/|ncbi\.nlm\.nih\.gov/pubmed/|\bPMID:?\s*)(\d{6,9})\b", re.IGNORECASE)
DOI_RE = re.compile(r"\b10\.\d{4,9}/[^\s\"'<>()\[\]{}]+", re.IGNORECASE)
# Oncology drug name stems (INN suffixes): -mab antibodies, -nib kinase inhibitors, platins, taxanes, ...
DRUG_RE = re.compile(
    r"\b[a-z]{3,}(?:mab|tinib|rafenib|ciclib|parib|lisib|rasib|clax|zomib|platin|taxel|rubicin|"
    r"citabine|citidine|domide|uracil|fosfamide|tecan|lutamide|strozole|trozole|xifene|xifen|"
    r"mustine|trexate|relix|degib)\b",
    re.IGNORECASE,
)

CANCER_TERMS = {
    "cancer", "carcinoma", "tumor", "tumour", "oncology", "leukemia", "leukaemia", "lymphoma",
    "melanoma", "sarcoma", "myeloma", "glioma", "glioblastoma", "neoplasm", "metastatic",
    "chemotherapy", "immunotherapy", "radiotherapy", "breast", "lung", "prostate", "colorectal",
    "pancreatic", "ovarian", "cervical", "gastric", "liver", "hepatocellular", "bladder", "kidney",
    "renal", "thyroid", "brain", "skin", "blood", "nsclc", "sclc", "her2", "egfr", "pd-1", "pd-l1",
    "car-t", "kinase", "inhibitor", "antibody", "trial", "phase",
}
STOPWORDS = {"the", "and", "for", "with", "www", "com", "org", "html", "htm", "index", "php", "aspx", "study", "page"}


def find_nct_ids(*texts: str) -> list[str]:
    found: dict[str, None] = {}
    for t in texts:
        for m in NCT_RE.findall(t or ""):
            found[m.upper()] = None
    return list(found)


def find_pmids(*texts: str) -> list[str]:
    return list(dict.fromkeys(m for t in texts for m in PMID_RE.findall(t or "")))


def find_dois(*texts: str) -> list[str]:
    out: dict[str, None] = {}
    for t in texts:
        for m in DOI_RE.findall(unquote(t or "")):
            out[m.rstrip(".,;:").lower()] = None
    return list(out)


def find_drug_names(*texts: str, top: int = 5) -> list[str]:
    counts = Counter(m.lower() for t in texts for m in DRUG_RE.findall(t or ""))
    return [w for w, _ in counts.most_common(top)]


def keywords_from_url(url: str) -> list[str]:
    p = urlparse(url)
    raw = unquote(p.path + " " + p.query).lower()
    tokens = [t for t in re.split(r"[^a-z0-9\-]+", raw) if len(t) > 2 and t not in STOPWORDS and not t.isdigit()]
    return list(dict.fromkeys(tokens))


def cancer_keywords(text: str, top: int = 6) -> list[str]:
    words = re.findall(r"[a-z][a-z0-9\-]+", (text or "").lower())
    counts = Counter(w for w in words if w in CANCER_TERMS)
    return [w for w, _ in counts.most_common(top)]


def build_query(url: str, page: PageData | None = None) -> str:
    """Build a search query for an alternative source from whatever we know."""
    terms: list[str] = []
    if page:
        terms += cancer_keywords(f"{page.title} {page.description} {' '.join(page.headings)}", top=4)
    url_words = [w for tok in keywords_from_url(url) for w in tok.split("-")]
    terms += [w for w in url_words if w in CANCER_TERMS]
    # "cancer"/"trial" add nothing to a ClinicalTrials.gov query already scoped to cancer.
    terms = [t for t in dict.fromkeys(terms) if t not in {"trial", "phase", "cancer"}]
    if not terms:
        # No medical vocabulary found: fall back to the last meaningful path segment
        # (e.g. ".../wiki/KEYNOTE-355" -> "keynote 355", ".../drugs/pembrolizumab" -> "pembrolizumab").
        segments = [s for s in urlparse(url).path.split("/") if s]
        if segments:
            slug = re.sub(r"\.\w{2,5}$", "", unquote(segments[-1]).lower())
            terms = [w for w in re.split(r"[^a-z0-9]+", slug) if w and w not in STOPWORDS and len(w) > 1]
    return " ".join(terms[:5])


def extract_page(html: str, url: str, method: str = "") -> PageData:
    soup = BeautifulSoup(html or "", "lxml")
    title = (soup.title.get_text(strip=True) if soup.title else "") or ""
    og_title = soup.find("meta", property="og:title")
    if not title and og_title:
        title = (og_title.get("content") or "").strip()
    desc_tag = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", property="og:description")
    description = ((desc_tag.get("content") or "") if desc_tag else "").strip()

    headings = []
    for h in soup.find_all(["h1", "h2", "h3"]):
        txt = re.sub(r"\s+", " ", h.get_text(" ", strip=True))
        if txt and txt not in headings:
            headings.append(txt)
        if len(headings) >= 25:
            break

    links = " ".join(str(a.get("href") or "") for a in soup.find_all("a", href=True))
    text = visible_text_from_soup(soup)
    return PageData(
        url=url,
        title=title[:500],
        description=description[:1000],
        headings=headings,
        text_excerpt=text[:3000],
        nct_ids=find_nct_ids(url, text, links),
        pmids=find_pmids(url, text, links),
        dois=find_dois(url, text, links)[:20],
        drug_names=find_drug_names(title, description, text),
        keywords=cancer_keywords(f"{title} {description} {text}"),
        method=method,
    )
