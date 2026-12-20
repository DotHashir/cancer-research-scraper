"""Offline tests for the CLI and headless Streamlit dashboard smoke tests."""

from pathlib import Path

import pytest

from cancer_scraper import cli
from cancer_scraper.config import Settings
from cancer_scraper.models import (AccessMethod, AccessStatus, CancerDrug, ClinicalTrial, FetchResult, PageData,
                                   ResearchPaper)
from cancer_scraper.storage import Storage


def _seed_db(db_path: Path) -> None:
    with Storage(db_path) as s:
        s.save([
            ClinicalTrial(nct_id="NCT02819518", title="KEYNOTE-355 Breast Cancer Trial", status="COMPLETED",
                          phases=["PHASE3"], conditions=["Breast Cancer"], interventions=["Drug: Pembrolizumab"]),
            ResearchPaper(paper_id="PMID:32101663", pmid="32101663", title="Pembrolizumab for Early TNBC",
                          authors=["Schmid P", "Cortes J"], journal="NEJM", pub_date="2020-02-27",
                          abstract="Significant improvement in pathological complete response.", source="pubmed",
                          source_url="https://pubmed.ncbi.nlm.nih.gov/32101663/"),
            CancerDrug(name="OSIMERTINIB", chembl_id="CHEMBL3353410", brand_names=["Tagrisso"],
                       molecule_type="Small molecule", max_phase=4.0, first_approval="2015",
                       mechanisms=["EGFR inhibitor"], indications=["Non-small cell lung carcinoma (phase 4)"],
                       sources=["chembl", "openfda"]),
            PageData(url="https://example.org/tnbc", title="TNBC Overview", keywords=["breast", "immunotherapy"],
                     nct_ids=["NCT02819518"], method="http"),
        ])
        s.log_attempt(FetchResult("https://example.org/tnbc", AccessMethod.HTTP, AccessStatus.OK, 200, elapsed_ms=120))
        s.log_attempt(FetchResult("https://cf.example.org/a", AccessMethod.HTTP, AccessStatus.CLOUDFLARE_CHALLENGE, 403, elapsed_ms=90))
        s.log_attempt(FetchResult("https://cf.example.org/a", AccessMethod.BROWSER, AccessStatus.OK, 200, elapsed_ms=1500))
        s.log_attempt(FetchResult("api://pubmed", AccessMethod.API, AccessStatus.OK, elapsed_ms=300))


def test_cli_list_stats_and_export(tmp_path, monkeypatch, capsys):
    db = tmp_path / "cli.db"
    out = tmp_path / "exp"
    _seed_db(db)
    monkeypatch.setattr(cli, "settings", Settings(db_path=db, export_dir=out))

    assert cli.main(["stats"]) == 0
    stats_out = capsys.readouterr().out
    assert "browser" in stats_out and "http" in stats_out and "api" in stats_out

    for table, expected in (
        ("trials", "NCT02819518"),
        ("papers", "PMID:32101663"),
        ("drugs", "OSIMERTINIB"),
        ("pages", "https://example.org/tnbc"),
    ):
        assert cli.main(["list", table]) == 0
        assert expected in capsys.readouterr().out

    assert cli.main(["export", "drugs", "--format", "json", "--out", str(out)]) == 0
    exported = list(out.glob("drugs_*.json"))
    assert len(exported) == 1 and "OSIMERTINIB" in exported[0].read_text(encoding="utf-8")


def test_cli_scrape_file_missing_and_empty(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "settings", Settings(db_path=tmp_path / "x.db", export_dir=tmp_path / "e"))
    assert cli.main(["scrape-file", str(tmp_path / "does_not_exist.txt")]) == 1
    assert "not found" in capsys.readouterr().err.lower()

    empty_file = tmp_path / "urls.txt"
    empty_file.write_text("# comment only\n   \n", encoding="utf-8")
    assert cli.main(["scrape-file", str(empty_file)]) == 0
    assert "No URLs found" in capsys.readouterr().out


def test_cli_validation_and_non_mutating_settings(tmp_path, monkeypatch):
    cfg = Settings(db_path=tmp_path / "s.db", export_dir=tmp_path / "e", enable_browser=True, respect_robots_txt=True)
    monkeypatch.setattr(cli, "settings", cfg)
    parser = cli.build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["trials", "--limit", "0"])
    with pytest.raises(SystemExit):
        parser.parse_args(["scrape", "https://example.org", "--types", "invalid"])

    args = parser.parse_args(["scrape", "https://example.org", "--no-browser", "--ignore-robots"])
    p = cli._pipeline(args)
    try:
        assert p.browser is None and p.robots is None
        # Global settings singleton must stay untouched
        assert cfg.enable_browser is True and cfg.respect_robots_txt is True
    finally:
        p.close()


def test_streamlit_dashboard_smoke(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    db = tmp_path / "dash.db"
    _seed_db(db)
    monkeypatch.setenv("CRS_DB_PATH", str(db))

    import cancer_scraper.config as config_mod
    monkeypatch.setattr(config_mod.settings, "db_path", db)

    import streamlit as st
    st.cache_resource.clear()

    app_path = Path(__file__).resolve().parent.parent / "dashboard" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=20)
    at.run()
    assert not at.exception
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Clinical trials"] == "1"
    assert metrics["Research papers"] == "1"
    assert metrics["Cancer drugs"] == "1"
    assert metrics["Pages scraped"] == "1"
    assert metrics["Access attempts"] == "4"

    # Switch dataset views in Stored Data tab
    for view in ("papers", "drugs", "trials"):
        at.radio(key="data_type_view").set_value(view).run()
        assert not at.exception

    # Clicking "Run pipeline" with empty URL box shows a friendly warning
    run_btn = next(b for b in at.button if b.label == "Run pipeline")
    run_btn.click().run()
    assert not at.exception
    assert any("at least one URL" in w.value for w in at.warning)

    st.cache_resource.clear()
