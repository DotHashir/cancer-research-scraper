import json

from cancer_scraper.models import AccessMethod, AccessStatus, ClinicalTrial, FetchResult, PageData


def _trial(nct="NCT00000001", **kw):
    return ClinicalTrial(nct_id=nct, title=kw.get("title", "Lung cancer study"), status=kw.get("status", "RECRUITING"),
                         conditions=["Lung Cancer"], phases=["PHASE2"])


def test_save_and_query_trials(storage):
    storage.save_trials([_trial(), _trial("NCT00000002", title="Breast study", status="COMPLETED")])
    assert storage.counts()["trials"] == 2
    assert [t["nct_id"] for t in storage.get_trials(search="Breast")] == ["NCT00000002"]
    assert len(storage.get_trials(status="recruiting")) == 1
    assert storage.get_trials()[0]["conditions"] == ["Lung Cancer"]


def test_upsert_does_not_duplicate(storage):
    storage.save_trials([_trial()])
    storage.save_trials([_trial(title="Updated")])
    rows = storage.get_trials()
    assert len(rows) == 1 and rows[0]["title"] == "Updated"


def test_access_stats(storage):
    for status in (AccessStatus.OK, AccessStatus.CLOUDFLARE_CHALLENGE):
        storage.log_attempt(FetchResult("https://a.org/x", AccessMethod.HTTP, status, elapsed_ms=100))
    storage.log_attempt(FetchResult("https://a.org/x", AccessMethod.BROWSER, AccessStatus.OK, elapsed_ms=300))
    stats = {s["method"]: s for s in storage.access_stats()}
    assert stats["http"]["success_rate"] == 50.0
    assert stats["http"]["challenges"] == 1
    assert stats["browser"]["success_rate"] == 100.0


def test_save_page(storage):
    storage.save_page(PageData(url="https://a.org", title="T", nct_ids=["NCT00000001"]))
    assert storage.get_pages()[0]["nct_ids"] == ["NCT00000001"]


def test_export_csv_and_json(storage, tmp_path):
    storage.save_trials([_trial()])
    csv_path = storage.export("trials", "csv", tmp_path)
    json_path = storage.export("trials", "json", tmp_path)
    assert "NCT00000001" in csv_path.read_text()
    assert "Lung Cancer" in csv_path.read_text()
    assert json.loads(json_path.read_text())[0]["phases"] == ["PHASE2"]


def test_export_rejects_bad_input(storage, tmp_path):
    import pytest

    with pytest.raises(ValueError):
        storage.export("nope", "csv", tmp_path)
    with pytest.raises(ValueError):
        storage.export("trials", "xml", tmp_path)


def test_papers_and_drugs_roundtrip(storage, tmp_path):
    from cancer_scraper.models import CancerDrug, ResearchPaper

    storage.save([
        ResearchPaper(paper_id="PMID:1", pmid="1", title="Immunotherapy review", authors=["Doe J"], is_open_access=True, cited_by=5),
        CancerDrug(name="OSIMERTINIB", max_phase=4.0, mechanisms=["EGFR inhibitor"], sources=["chembl"]),
    ])
    [p] = storage.get_papers(search="immunotherapy")
    assert p["authors"] == ["Doe J"] and p["is_open_access"] == 1 and p["cited_by"] == 5
    [d] = storage.get_drugs(search="EGFR")
    assert d["max_phase"] == 4.0 and d["mechanisms"] == ["EGFR inhibitor"]
    assert storage.counts()["papers"] == 1 and storage.counts()["drugs"] == 1
    assert "OSIMERTINIB" in storage.export("drugs", "csv", tmp_path).read_text()


def test_schema_migration_adds_missing_columns(tmp_path):
    import sqlite3

    from cancer_scraper.storage import Storage

    db = tmp_path / "old.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE pages (url TEXT PRIMARY KEY, title TEXT)")   # old, partial schema
    con.commit()
    con.close()
    s = Storage(db)
    cols = {r[1] for r in s.conn.execute("PRAGMA table_info(pages)")}
    s.close()
    assert {"pmids", "dois", "drug_names"} <= cols


def test_export_empty_table_writes_csv_header(storage, tmp_path):
    csv_path = storage.export("papers", "csv", tmp_path)
    header = csv_path.read_text(encoding="utf-8").splitlines()[0]
    assert "paper_id" in header and "title" in header
    log_path = storage.export("access_log", "csv", tmp_path)
    assert log_path.read_text(encoding="utf-8").splitlines()[0].startswith("id,url,domain")
