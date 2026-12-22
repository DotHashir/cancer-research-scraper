import json

import responses

from cancer_scraper.extractor import find_dois, find_drug_names, find_pmids
from cancer_scraper.models import CancerDrug
from cancer_scraper.sources.drugs import (CHEMBL, OPENFDA, ChEMBLSource, OpenFDASource, chembl_condition_filter,
                                          format_indications, parse_chembl_molecule, parse_fda_label)
from cancer_scraper.sources.papers import (EPMC, EUTILS, EuropePMCSource, PubMedSource, combine_terms,
                                           parse_epmc_result, parse_pubmed_xml, split_paper_ids)


# ------------------------------------------------------------------ identifiers
def test_find_pmids_and_dois():
    text = "See https://pubmed.ncbi.nlm.nih.gov/32101663/ and PMID: 31562797; doi 10.1056/NEJMoa1910549."
    assert find_pmids(text) == ["32101663", "31562797"]
    assert find_dois(text) == ["10.1056/nejmoa1910549"]


def test_find_drug_names_ranks_by_frequency():
    text = "Pembrolizumab plus paclitaxel. Pembrolizumab was well tolerated; osimertinib and cisplatin were not used."
    names = find_drug_names(text)
    assert names[0] == "pembrolizumab"
    assert {"paclitaxel", "osimertinib", "cisplatin"} <= set(names)


def test_split_paper_ids_and_terms():
    assert split_paper_ids(["PMID:1234567", "7654321", "DOI:10.1/AB", "10.2/cd", "junk"]) == (
        ["1234567", "7654321"], ["10.1/ab", "10.2/cd"])
    assert combine_terms("", "") == "cancer"
    assert combine_terms("pembrolizumab", "breast cancer") == "(pembrolizumab) AND (breast cancer)"


# ------------------------------------------------------------------ PubMed
def test_parse_pubmed_xml(fixture_text):
    [p] = parse_pubmed_xml(fixture_text("pubmed_efetch.xml"))
    assert p.paper_id == "PMID:32101663"
    assert p.title == "Pembrolizumab for Early Triple-Negative Breast Cancer."
    assert p.doi == "10.1056/nejmoa1910549"
    assert p.journal.lower().startswith("the new england journal")
    assert p.pub_date.startswith("2020")
    assert p.abstract.startswith("BACKGROUND:")
    assert p.authors and p.authors[0].startswith("Schmid")
    assert "Triple Negative Breast Neoplasms" in p.mesh_terms
    assert p.source_url == "https://pubmed.ncbi.nlm.nih.gov/32101663/"


def test_parse_pubmed_empty():
    assert parse_pubmed_xml("") == []


@responses.activate
def test_pubmed_search_uses_esearch_then_efetch(fixture_text, monkeypatch):
    monkeypatch.setattr("cancer_scraper.sources.api_client.time.sleep", lambda s: None)
    responses.add(responses.GET, f"{EUTILS}/esearch.fcgi", json={"esearchresult": {"idlist": ["32101663"]}})
    responses.add(responses.GET, f"{EUTILS}/efetch.fcgi", body=fixture_text("pubmed_efetch.xml"))
    papers = PubMedSource("ua").search("pembrolizumab", "breast cancer", limit=5, year_from=2019, open_access=True)
    assert [p.pmid for p in papers] == ["32101663"]
    q = responses.calls[0].request.url
    assert "mindate=2019" in q and "free+full+text" in q and "tool=CancerResearchCollector" in q


# ------------------------------------------------------------------ Europe PMC
def test_parse_epmc_result(fixture_text):
    r = json.loads(fixture_text("epmc_search.json"))["resultList"]["result"][0]
    p = parse_epmc_result(r)
    assert p.paper_id == "PMID:32101663"
    assert p.cited_by and p.cited_by > 1000
    assert "<h4>" not in p.abstract
    assert p.source == "europepmc"


def test_parse_epmc_without_pmid_uses_fallback_id():
    p = parse_epmc_result({"id": "PPR123", "source": "PPR", "title": "Preprint", "isOpenAccess": "Y"})
    assert p.paper_id == "EPMC:PPR:PPR123" and p.is_open_access is True


@responses.activate
def test_epmc_get_by_ids_builds_query(fixture_text):
    responses.add(responses.GET, EPMC, json=json.loads(fixture_text("epmc_search.json")))
    EuropePMCSource("ua").get_by_ids(["PMID:32101663", "DOI:10.1/x"])
    url = responses.calls[0].request.url
    assert "EXT_ID%3A32101663" in url and "DOI%3A%2210.1%2Fx%22" in url


# ------------------------------------------------------------------ ChEMBL
def test_parse_chembl_molecule(fixture_text):
    m = json.loads(fixture_text("chembl_mol.json"))["molecules"][0]
    d = parse_chembl_molecule(m)
    assert d.name == "PEMBROLIZUMAB" and d.chembl_id == "CHEMBL3137343"
    assert d.max_phase == 4.0 and d.first_approval == "2014"
    assert "Keytruda" in d.brand_names
    assert d.atc_codes == ["L01FF02"]


def test_format_indications_orders_by_phase(fixture_text):
    items = json.loads(fixture_text("chembl_ind.json"))["drug_indications"]
    out = format_indications(items + [{"efo_term": "zzz", "max_phase_for_ind": "1.0"}])
    assert out[0].endswith("(phase 4)")
    assert out[-1] == "zzz (phase 1)"


def test_chembl_condition_filter():
    assert chembl_condition_filter("Breast Cancer") == {"efo_term__icontains": "breast"}
    assert chembl_condition_filter("cancer") == {"mesh_heading__icontains": "neoplasm"}


@responses.activate
def test_chembl_get_by_name_enriches(fixture_text):
    responses.add(responses.GET, f"{CHEMBL}/molecule.json", json=json.loads(fixture_text("chembl_mol.json")))
    responses.add(responses.GET, f"{CHEMBL}/mechanism.json", json=json.loads(fixture_text("chembl_mech.json")))
    responses.add(responses.GET, f"{CHEMBL}/drug_indication.json", json=json.loads(fixture_text("chembl_ind.json")))
    [d] = ChEMBLSource("ua").get_by_ids(["pembrolizumab"])
    assert d.mechanisms == ["Programmed cell death protein 1 inhibitor"]
    assert d.indications
    assert "pref_name__iexact=pembrolizumab" in responses.calls[0].request.url
    assert "parent_molecule_chembl_id=CHEMBL3137343" in responses.calls[1].request.url


@responses.activate
def test_chembl_search_prefers_exact_name(fixture_text):
    responses.add(responses.GET, f"{CHEMBL}/molecule.json", json=json.loads(fixture_text("chembl_mol.json")))
    responses.add(responses.GET, f"{CHEMBL}/mechanism.json", json=json.loads(fixture_text("chembl_mech.json")))
    responses.add(responses.GET, f"{CHEMBL}/drug_indication.json", json=json.loads(fixture_text("chembl_ind.json")))
    out = ChEMBLSource("ua").search("Pembrolizumab")
    assert [d.name for d in out] == ["PEMBROLIZUMAB"]
    assert not any("molecule/search" in c.request.url for c in responses.calls)


# ------------------------------------------------------------------ OpenFDA
def test_parse_fda_label(fixture_text):
    d = parse_fda_label(json.loads(fixture_text("fda_label.json"))["results"][0])
    assert d.manufacturer.startswith("Merck")
    assert d.routes == ["Subcutaneous"]
    assert d.fda_indications.startswith("1 INDICATIONS AND USAGE")
    assert d.source_url.startswith("https://dailymed.nlm.nih.gov/")


@responses.activate
def test_openfda_get_by_ids_keeps_requested_name_and_skips_404(fixture_text):
    responses.add(responses.GET, OPENFDA, json=json.loads(fixture_text("fda_label.json")))
    responses.add(responses.GET, OPENFDA, status=404, json={"error": {"code": "NOT_FOUND"}})
    out = OpenFDASource("ua").get_by_ids(["pembrolizumab", "notadrug"])
    assert [d.name for d in out] == ["PEMBROLIZUMAB"]


def test_drug_merge_combines_sources():
    a = CancerDrug(name="X", chembl_id="CHEMBL1", brand_names=["A"], sources=["chembl"])
    b = CancerDrug(name="X", manufacturer="Pharma", brand_names=["A", "B"], sources=["openfda"])
    a.merge(b)
    assert a.manufacturer == "Pharma" and a.chembl_id == "CHEMBL1"
    assert a.brand_names == ["A", "B"] and a.sources == ["chembl", "openfda"]


@responses.activate
def test_chembl_exact_search_respects_approved_only(fixture_text):
    mol = json.loads(fixture_text("chembl_mol.json"))
    mol["molecules"][0]["max_phase"] = "2.0"
    responses.add(responses.GET, f"{CHEMBL}/molecule.json", json=mol)
    responses.add(responses.GET, f"{CHEMBL}/mechanism.json", json={"mechanisms": []})
    responses.add(responses.GET, f"{CHEMBL}/drug_indication.json", json={"drug_indications": []})
    assert ChEMBLSource("ua").search("Pembrolizumab", approved_only=True) == []


@responses.activate
def test_chembl_condition_search_skips_missing_ids(fixture_text):
    responses.add(
        responses.GET,
        f"{CHEMBL}/drug_indication.json",
        json={"drug_indications": [{"efo_term": "lung carcinoma", "max_phase_for_ind": "4.0"}]},
    )
    assert ChEMBLSource("ua").search(condition="lung cancer") == []


@responses.activate
def test_openfda_sanitizes_quotes(fixture_text):
    responses.add(responses.GET, OPENFDA, json={"results": []})
    OpenFDASource("ua").search(query='pembro"lizumab', condition='breast"cancer')
    assert "pembrolizumab" in responses.calls[0].request.url


@responses.activate
def test_pubmed_get_by_ids_batches_multiple_dois(fixture_text, monkeypatch):
    monkeypatch.setattr("cancer_scraper.sources.api_client.time.sleep", lambda s: None)
    responses.add(responses.GET, f"{EUTILS}/esearch.fcgi", json={"esearchresult": {"idlist": ["32101663"]}})
    responses.add(responses.GET, f"{EUTILS}/efetch.fcgi", body=fixture_text("pubmed_efetch.xml"))
    papers = PubMedSource("ua").get_by_ids(["DOI:10.1056/a", "DOI:10.1056/b", "DOI:10.1056/c"])
    assert [p.pmid for p in papers] == ["32101663"]
    # All 3 DOIs resolved in a single esearch request + 1 efetch request
    assert len(responses.calls) == 2
    assert "10.1056%2Fa" in responses.calls[0].request.url and "OR" in responses.calls[0].request.url


@responses.activate
def test_chembl_enrich_many_batches_multiple_drugs():
    mol1 = {"molecules": [{"molecule_chembl_id": "CHEMBL1", "pref_name": "DRUGA", "max_phase": "4.0"}]}
    mol2 = {"molecules": [{"molecule_chembl_id": "CHEMBL2", "pref_name": "DRUGB", "max_phase": "4.0"}]}
    responses.add(responses.GET, f"{CHEMBL}/molecule.json", json=mol1)
    responses.add(responses.GET, f"{CHEMBL}/molecule.json", json=mol2)
    responses.add(
        responses.GET,
        f"{CHEMBL}/mechanism.json",
        json={"mechanisms": [
            {"parent_molecule_chembl_id": "CHEMBL1", "mechanism_of_action": "MOA A"},
            {"parent_molecule_chembl_id": "CHEMBL2", "mechanism_of_action": "MOA B"},
        ]},
    )
    responses.add(
        responses.GET,
        f"{CHEMBL}/drug_indication.json",
        json={"drug_indications": [
            {"parent_molecule_chembl_id": "CHEMBL1", "efo_term": "Breast carcinoma", "max_phase_for_ind": "4.0"},
            {"parent_molecule_chembl_id": "CHEMBL2", "efo_term": "Lung carcinoma", "max_phase_for_ind": "4.0"},
        ]},
    )
    drugs = ChEMBLSource("ua").get_by_ids(["CHEMBL1", "CHEMBL2"])
    assert [d.mechanisms for d in drugs] == [["MOA A"], ["MOA B"]]
    assert [d.indications for d in drugs] == [["Breast carcinoma (phase 4)"], ["Lung carcinoma (phase 4)"]]
    # 2 molecule lookups + 1 batched mechanism + 1 batched drug_indication = 4 calls (not 6)
    assert len(responses.calls) == 4
    assert "parent_molecule_chembl_id__in=CHEMBL1%2CCHEMBL2" in responses.calls[2].request.url
