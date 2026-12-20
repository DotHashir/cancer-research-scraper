"""Multi-data-type pipeline behaviour (papers and drugs) with fake sources."""

from cancer_scraper.failure_tracker import FailureTracker
from cancer_scraper.models import AccessMethod, AccessStatus, CancerDrug, ResearchPaper
from cancer_scraper.pipeline import AccessPipeline
from cancer_scraper.sources.base import AlternativeSource

from test_pipeline import FakeFetcher, FakeSource


class FakePaperSource(AlternativeSource):
    data_type = "papers"

    def __init__(self, name, fail=False):
        self.name, self.fail, self.calls = name, fail, []

    def search(self, query="", condition="", limit=20, **f):
        self.calls.append(("search", query, condition))
        if self.fail:
            raise RuntimeError("down")
        return [ResearchPaper(paper_id="PMID:1", pmid="1", title=f"{self.name} paper", source=self.name)]

    def get_by_ids(self, ids):
        self.calls.append(("ids", list(ids)))
        if self.fail:
            raise RuntimeError("down")
        return [ResearchPaper(paper_id=f"PMID:{i}", pmid=i, source=self.name) for i in ids if i.isdigit()]


class FakeDrugSource(AlternativeSource):
    data_type = "drugs"

    def __init__(self, name, field, value):
        self.name, self.field, self.value, self.calls = name, field, value, []

    def _drug(self, n):
        d = CancerDrug(name=CancerDrug.normalise(n), sources=[self.name])
        setattr(d, self.field, self.value)
        return d

    def search(self, query="", condition="", limit=10, **f):
        self.calls.append(("search", query, condition))
        return [self._drug("osimertinib")]

    def get_by_ids(self, ids):
        self.calls.append(("ids", list(ids)))
        return [self._drug(i) for i in ids]


def build(cfg, storage, http, sources):
    return AccessPipeline(cfg, storage=storage, http_fetcher=http, browser_fetcher=None, sources=sources,
                          robots=None, tracker=FailureTracker(2, 900, 0), on_event=lambda m: None)


def test_papers_fail_over_to_second_source(cfg, storage):
    pm, ep = FakePaperSource("pubmed", fail=True), FakePaperSource("europepmc")
    p = build(cfg, storage, FakeFetcher(AccessMethod.HTTP, [(AccessStatus.OK, "")]), [pm, ep])
    papers = p.search_papers("immunotherapy", "melanoma", limit=3)
    assert papers[0].source == "europepmc" and pm.calls and ep.calls
    assert storage.counts()["papers"] == 1
    statuses = [r["status"] for r in storage.get_access_log()]
    assert statuses.count("error") == 1 and statuses.count("ok") == 1


def test_drugs_are_merged_across_sources(cfg, storage):
    chembl = FakeDrugSource("chembl", "chembl_id", "CHEMBL3353410")
    fda = FakeDrugSource("openfda", "manufacturer", "AstraZeneca")
    p = build(cfg, storage, FakeFetcher(AccessMethod.HTTP, [(AccessStatus.OK, "")]), [chembl, fda])
    [d] = p.search_drugs(condition="lung cancer")
    assert d.chembl_id == "CHEMBL3353410" and d.manufacturer == "AstraZeneca"
    assert d.sources == ["chembl", "openfda"]
    assert fda.calls == [("ids", ["OSIMERTINIB"])]          # enrichment by name, not a second search
    assert storage.get_drugs()[0]["manufacturer"] == "AstraZeneca"


def test_accessible_page_enriches_all_types(cfg, storage):
    html = ("<html><head><title>Osimertinib in EGFR lung cancer</title></head><body>"
            + "<p>Osimertinib improved survival (NCT02296125). See PMID: 29151359.</p>" * 30 + "</body></html>")
    trials, papers = FakeSource(), FakePaperSource("pubmed")
    drugs = FakeDrugSource("chembl", "chembl_id", "CHEMBL3353410")
    p = build(cfg, storage, FakeFetcher(AccessMethod.HTTP, [(AccessStatus.OK, html)]), [trials, papers, drugs])
    r = p.collect_url("https://news.example.org/osimertinib")
    assert trials.id_lookups == [["NCT02296125"]]
    assert papers.calls == [("ids", ["29151359"])]
    assert drugs.calls == [("ids", ["osimertinib"])]
    assert len(r.trials) == 1 and len(r.papers) == 1 and len(r.drugs) == 1
    assert r.page.drug_names == ["osimertinib"]


def test_blocked_page_falls_back_for_every_type(cfg, storage):
    trials, papers = FakeSource(), FakePaperSource("pubmed")
    drugs = FakeDrugSource("chembl", "chembl_id", "C1")
    p = build(cfg, storage, FakeFetcher(AccessMethod.HTTP, [(AccessStatus.BLOCKED, "")]), [trials, papers, drugs])
    r = p.collect_url("https://blocked.example.org/lung-cancer-news", condition="lung cancer")
    assert r.used_alternative_source and r.trials and r.papers and r.drugs
    assert papers.calls[0][0] == "search" and drugs.calls[0] == ("search", "", "lung cancer")


def test_data_types_can_be_restricted(cfg, storage):
    trials, papers = FakeSource(), FakePaperSource("pubmed")
    p = build(cfg, storage, FakeFetcher(AccessMethod.HTTP, [(AccessStatus.BLOCKED, "")]), [trials, papers])
    r = p.collect_url("https://blocked.example.org/x", data_types=["papers"])
    assert r.papers and not r.trials and trials.searches == []


def test_search_rejects_unknown_type(cfg, storage):
    import pytest

    p = build(cfg, storage, FakeFetcher(AccessMethod.HTTP, [(AccessStatus.OK, "")]), [])
    with pytest.raises(ValueError):
        p.search("genes")
