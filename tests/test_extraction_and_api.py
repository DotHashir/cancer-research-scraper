import json

import responses

from cancer_scraper.extractor import build_query, extract_page, find_nct_ids, keywords_from_url
from cancer_scraper.sources.clinicaltrials import API_BASE, ClinicalTrialsGovSource, parse_study


def test_extract_page(fixture_text):
    page = extract_page(fixture_text("article.html"), "https://news.example.org/a", "http")
    assert page.title.startswith("Pembrolizumab")
    assert "phase 3" in page.description
    assert page.nct_ids == ["NCT02819518", "NCT03036488"]
    assert "breast" in page.keywords
    assert page.headings[0].startswith("Pembrolizumab Improves")


def test_find_nct_ids_dedup_and_case():
    assert find_nct_ids("nct01234567 and NCT01234567", "NCT76543210") == ["NCT01234567", "NCT76543210"]


def test_keywords_from_url():
    kws = keywords_from_url("https://site.org/news/2024/lung-cancer-immunotherapy.html?id=5")
    assert "lung-cancer-immunotherapy" in kws and "news" in kws


def test_build_query_uses_page_keywords(fixture_text):
    page = extract_page(fixture_text("article.html"), "https://x.org/a")
    q = build_query("https://x.org/a", page)
    assert "breast" in q


def test_build_query_falls_back_to_url_slug():
    assert build_query("https://en.wikipedia.org/wiki/KEYNOTE-355") == "keynote 355"
    assert build_query("https://site.org/drugs/pembrolizumab.html") == "pembrolizumab"


def test_parse_study(fixture_text):
    t = parse_study(json.loads(fixture_text("study.json")))
    assert t.nct_id == "NCT02819518"
    assert t.status == "COMPLETED"
    assert t.phases == ["PHASE3"]
    assert t.enrollment == 1372
    assert t.countries == ["Japan", "United States"]
    assert t.interventions == ["Biological: Pembrolizumab", "Drug: Paclitaxel"]
    assert t.summary == "The purpose of this study is to assess efficacy and safety."
    assert t.source_url.endswith("NCT02819518")


def test_parse_study_handles_missing_fields():
    t = parse_study({"protocolSection": {"identificationModule": {"nctId": "NCT00000001"}}})
    assert t.nct_id == "NCT00000001" and t.phases == [] and t.enrollment is None


@responses.activate
def test_search_builds_params_and_paginates(fixture_text):
    study = json.loads(fixture_text("study.json"))
    responses.add(responses.GET, f"{API_BASE}/studies", json={"studies": [study], "nextPageToken": "tok"})
    responses.add(responses.GET, f"{API_BASE}/studies", json={"studies": [study]})
    src = ClinicalTrialsGovSource("test-agent")
    trials = src.search(condition="breast cancer", limit=2, status=["recruiting", "bogus"], intervention="pembrolizumab")
    assert len(trials) == 2
    first = responses.calls[0].request.url
    assert "query.cond=breast+cancer" in first
    assert "filter.overallStatus=RECRUITING" in first
    assert "query.intr=pembrolizumab" in first
    assert "pageToken=tok" in responses.calls[1].request.url


@responses.activate
def test_search_defaults_to_cancer():
    responses.add(responses.GET, f"{API_BASE}/studies", json={"studies": []})
    ClinicalTrialsGovSource("ua").search()
    assert "query.cond=cancer" in responses.calls[0].request.url


@responses.activate
def test_get_by_ids_skips_missing(fixture_text):
    responses.add(responses.GET, f"{API_BASE}/studies/NCT02819518", json=json.loads(fixture_text("study.json")))
    responses.add(responses.GET, f"{API_BASE}/studies/NCT99999999", status=404)
    trials = ClinicalTrialsGovSource("ua").get_by_ids(["nct02819518", "NCT99999999"])
    assert [t.nct_id for t in trials] == ["NCT02819518"]


def test_extract_page_handles_missing_meta_content():
    html = '<html><head><meta property="og:title"><meta name="description"></head><body><h1>Lung Cancer</h1></body></html>'
    page = extract_page(html, "https://example.org/lung", "http")
    assert page.title == "" and page.description == "" and page.headings == ["Lung Cancer"]


@responses.activate
def test_clinicaltrials_handles_http_date_retry_after(monkeypatch):
    monkeypatch.setattr("cancer_scraper.sources.api_client.time.sleep", lambda s: None)
    responses.add(
        responses.GET,
        f"{API_BASE}/studies",
        status=429,
        headers={"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"},
    )
    responses.add(responses.GET, f"{API_BASE}/studies", json={"studies": []})
    assert ClinicalTrialsGovSource("ua").search(condition="cancer", limit=5) == []
