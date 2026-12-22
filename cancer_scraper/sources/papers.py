"""Research-paper sources: PubMed (NCBI E-utilities) and Europe PMC REST API."""

from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from typing import Any

from ..models import ResearchPaper
from .api_client import ApiClient
from .base import AlternativeSource

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
MONTHS = {m: f"{i:02d}" for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
TAG_RE = re.compile(r"<[^>]+>")


def _clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", TAG_RE.sub(" ", text or "")).strip()


def split_paper_ids(ids: list[str]) -> tuple[list[str], list[str]]:
    """Split identifiers into (pmids, dois). Accepts '123', 'PMID:123', 'DOI:10.x/y', '10.x/y'."""
    pmids, dois = [], []
    for raw in ids:
        i = raw.strip()
        if i.upper().startswith("PMID:"):
            i = i[5:]
        if i.upper().startswith("DOI:"):
            dois.append(i[4:].lower())
        elif i.isdigit():
            pmids.append(i)
        elif i.startswith("10."):
            dois.append(i.lower())
    return list(dict.fromkeys(pmids)), list(dict.fromkeys(dois))


def combine_terms(query: str, condition: str) -> str:
    parts = [p for p in (query.strip(), condition.strip()) if p]
    if not parts:
        return "cancer"
    return " AND ".join(f"({p})" for p in parts)


# --------------------------------------------------------------------------- PubMed
def _pubmed_date(art: ET.Element) -> str:
    pd = art.find(".//Journal/JournalIssue/PubDate")
    if pd is None:
        return ""
    if pd.findtext("MedlineDate"):
        return pd.findtext("MedlineDate", "")
    y, m, d = pd.findtext("Year", ""), pd.findtext("Month", ""), pd.findtext("Day", "")
    m = MONTHS.get(m[:3], m) if m else ""
    return "-".join(p.zfill(2) if i else p for i, p in enumerate([y, m, d]) if p)


def parse_pubmed_xml(xml_text: str) -> list[ResearchPaper]:
    if not xml_text.strip():
        return []
    root = ET.fromstring(xml_text)
    papers = []
    for pa in root.iter("PubmedArticle"):
        cit = pa.find("MedlineCitation")
        art = cit.find("Article") if cit is not None else None
        if cit is None or art is None:
            continue
        pmid = cit.findtext("PMID", "")
        abstract_parts = []
        for at in art.findall("./Abstract/AbstractText"):
            text = _clean("".join(at.itertext()))
            label = at.get("Label")
            abstract_parts.append(f"{label}: {text}" if label else text)
        authors = []
        for au in art.findall("./AuthorList/Author"):
            if au.findtext("CollectiveName"):
                authors.append(au.findtext("CollectiveName"))
            elif au.findtext("LastName"):
                authors.append(f"{au.findtext('LastName')} {au.findtext('Initials', '')}".strip())
        ids = {a.get("IdType"): (a.text or "") for a in pa.findall("./PubmedData/ArticleIdList/ArticleId")}
        doi = (ids.get("doi") or next((e.text for e in art.findall("ELocationID") if e.get("EIdType") == "doi"), "") or "").lower()
        papers.append(ResearchPaper(
            paper_id=ResearchPaper.make_id(pmid=pmid, doi=doi),
            pmid=pmid,
            pmcid=ids.get("pmc", ""),
            doi=doi,
            title=_clean("".join(art.find("ArticleTitle").itertext())) if art.find("ArticleTitle") is not None else "",
            authors=authors,
            journal=art.findtext("./Journal/Title", ""),
            pub_date=_pubmed_date(art),
            abstract=" ".join(abstract_parts),
            mesh_terms=[m.text for m in cit.findall("./MeshHeadingList/MeshHeading/DescriptorName") if m.text],
            keywords=[k for k in (_clean("".join(k.itertext())) for k in cit.findall("./KeywordList/Keyword")) if k],
            pub_types=[p.text for p in art.findall("./PublicationTypeList/PublicationType") if p.text],
            is_open_access=bool(ids.get("pmc")) or None,
            source="pubmed",
            source_url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else "",
        ))
    return papers


class PubMedSource(AlternativeSource):
    name = "pubmed"
    data_type = "papers"

    def __init__(self, user_agent: str, email: str = "info@victreat.com", api_key: str | None = None, **kw):
        self.api_key = api_key or os.environ.get("NCBI_API_KEY")
        # NCBI policy: max 3 requests/second without an API key (10 with one).
        self.client = ApiClient(user_agent, min_interval=0.11 if self.api_key else 0.34, **kw)
        self.base_params = {"tool": "CancerResearchCollector", "email": email}
        if self.api_key:
            self.base_params["api_key"] = self.api_key

    def _esearch(self, term: str, limit: int, **extra) -> list[str]:
        params = {**self.base_params, "db": "pubmed", "term": term, "retmax": min(limit, 10000),
                  "retmode": "json", "sort": "relevance", **extra}
        data = self.client.get_json(f"{EUTILS}/esearch.fcgi", params)
        return data.get("esearchresult", {}).get("idlist", [])

    def _efetch(self, pmids: list[str]) -> list[ResearchPaper]:
        out: list[ResearchPaper] = []
        for i in range(0, len(pmids), 200):
            xml_text = self.client.get_text(f"{EUTILS}/efetch.fcgi", {
                **self.base_params, "db": "pubmed", "id": ",".join(pmids[i:i + 200]), "retmode": "xml"})
            out.extend(parse_pubmed_xml(xml_text))
        return out

    def search(self, query: str = "", condition: str = "", limit: int = 20, **filters) -> list[ResearchPaper]:
        extra: dict[str, Any] = {}
        if filters.get("year_from") or filters.get("year_to"):
            extra.update(datetype="pdat", mindate=str(filters.get("year_from") or 1800), maxdate=str(filters.get("year_to") or 3000))
        term = combine_terms(query, condition)
        if filters.get("open_access"):
            term += " AND free full text[sb]"
        ids = self._esearch(term, limit, **extra)
        return self._efetch(ids) if ids else []

    def get_by_ids(self, ids: list[str]) -> list[ResearchPaper]:
        pmids, dois = split_paper_ids(ids)
        if dois:
            # Resolve all DOIs in a single esearch query instead of one throttled call per DOI.
            doi_query = " OR ".join(f"{doi}[doi]" for doi in dois)
            pmids += self._esearch(doi_query, max(len(dois) * 2, 10))
        return self._efetch(list(dict.fromkeys(pmids))) if pmids else []

    def close(self) -> None:
        self.client.close()


# --------------------------------------------------------------------------- Europe PMC
def parse_epmc_result(r: dict[str, Any]) -> ResearchPaper:
    pmid, doi = str(r.get("pmid") or ""), str(r.get("doi") or "").lower()
    journal = ((r.get("journalInfo") or {}).get("journal") or {}).get("title", "")
    authors = [
        a.get("fullName") or a.get("collectiveName") or ""
        for a in (r.get("authorList") or {}).get("author", [])
    ] or ([r["authorString"]] if r.get("authorString") else [])
    if pmid:
        url = f"https://europepmc.org/article/MED/{pmid}"
    else:
        url = f"https://europepmc.org/article/{r.get('source', '')}/{r.get('id', '')}"
    return ResearchPaper(
        paper_id=ResearchPaper.make_id(pmid=pmid, doi=doi, fallback=f"{r.get('source', '')}:{r.get('id', '')}"),
        pmid=pmid,
        pmcid=r.get("pmcid", "") or "",
        doi=doi,
        title=_clean(r.get("title")),
        authors=[a for a in authors if a],
        journal=journal,
        pub_date=r.get("firstPublicationDate") or r.get("pubYear", ""),
        abstract=_clean(r.get("abstractText")),
        mesh_terms=[m["descriptorName"] for m in (r.get("meshHeadingList") or {}).get("meshHeading", []) if m.get("descriptorName")],
        keywords=(r.get("keywordList") or {}).get("keyword", []),
        pub_types=(r.get("pubTypeList") or {}).get("pubType", []),
        is_open_access=(r.get("isOpenAccess") == "Y") if r.get("isOpenAccess") else None,
        cited_by=int(r["citedByCount"]) if str(r.get("citedByCount", "")).isdigit() else None,
        source="europepmc",
        source_url=url,
    )


class EuropePMCSource(AlternativeSource):
    name = "europepmc"
    data_type = "papers"

    def __init__(self, user_agent: str, **kw):
        self.client = ApiClient(user_agent, min_interval=0.1, **kw)

    def _query(self, q: str, limit: int) -> list[ResearchPaper]:
        out: list[ResearchPaper] = []
        cursor = "*"
        while len(out) < limit:
            data = self.client.get_json(EPMC, {"query": q, "format": "json", "resultType": "core",
                                              "pageSize": min(1000, limit - len(out)), "cursorMark": cursor})
            results = (data.get("resultList") or {}).get("result", [])
            out.extend(parse_epmc_result(r) for r in results)
            nxt = data.get("nextCursorMark")
            if not results or not nxt or nxt == cursor:
                break
            cursor = nxt
        return out[:limit]

    def search(self, query: str = "", condition: str = "", limit: int = 20, **filters) -> list[ResearchPaper]:
        q = combine_terms(query, condition)
        if filters.get("year_from") or filters.get("year_to"):
            q += f" AND PUB_YEAR:[{filters.get('year_from') or 1800} TO {filters.get('year_to') or 3000}]"
        if filters.get("open_access"):
            q += " AND OPEN_ACCESS:y"
        return self._query(q, limit)

    def get_by_ids(self, ids: list[str]) -> list[ResearchPaper]:
        pmids, dois = split_paper_ids(ids)
        clauses = [f"(EXT_ID:{p} AND SRC:MED)" for p in pmids] + [f'DOI:"{d.replace(chr(34), "")}"' for d in dois]
        if not clauses:
            return []
        return self._query(" OR ".join(clauses), len(clauses))

    def close(self) -> None:
        self.client.close()
