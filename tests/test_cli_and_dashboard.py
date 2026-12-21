"""Offline tests for the CLI and Starlette web application smoke tests."""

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


def _asgi_request(app, method: str, path: str, query: str = "", body: bytes = b""):
    """Invoke a Starlette ASGI app directly without requiring httpx."""
    import asyncio

    async def _run():
        status_code = 0
        headers: list[tuple[bytes, bytes]] = []
        chunks: list[bytes] = []
        sent = False
        done = asyncio.Event()

        async def receive():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            await done.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            nonlocal status_code, headers
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = message.get("headers", [])
            elif message["type"] == "http.response.body":
                chunks.append(message.get("body", b""))
                if not message.get("more_body", False):
                    done.set()

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": method,
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("ascii"),
            "query_string": query.encode("ascii"),
            "headers": [(b"content-type", b"application/json")] if body else [],
            "server": ("testserver", 80),
            "client": ("127.0.0.1", 12345),
        }
        await app(scope, receive, send)
        return status_code, dict(headers), b"".join(chunks)

    return asyncio.run(_run())


def test_web_app_smoke(tmp_path, monkeypatch):
    import json
    from web import server

    db = tmp_path / "web.db"
    _seed_db(db)
    monkeypatch.setattr(server, "settings", Settings(db_path=db, export_dir=tmp_path / "exp"))

    # Landing and workspace HTML pages serve cleanly
    for route in ("/", "/workspace"):
        status, _, body = _asgi_request(server.app, "GET", route)
        assert status == 200 and b"<html" in body.lower()

    # Summary endpoint returns seeded counts and access stats
    status, _, body = _asgi_request(server.app, "GET", "/api/summary")
    assert status == 200
    summary = json.loads(body)
    assert summary["counts"] == {"trials": 1, "papers": 1, "drugs": 1, "pages": 1, "access_log": 4}
    assert sum(row["attempts"] for row in summary["stats"]) == 4

    # Dataset endpoints return seeded records for every data type
    for dtype, expected in (("trials", "NCT02819518"), ("papers", "PMID:32101663"), ("drugs", "OSIMERTINIB")):
        status, _, body = _asgi_request(server.app, "GET", f"/api/records/{dtype}")
        assert status == 200
        payload = json.loads(body)
        assert payload["count"] == 1 and expected in body.decode("utf-8")

    # Export endpoint returns CSV with header and data
    status, _, body = _asgi_request(server.app, "GET", "/api/export/drugs", query="format=csv")
    assert status == 200 and "OSIMERTINIB" in body.decode("utf-8")

    # Empty URL list returns a friendly 400 error
    status, _, body = _asgi_request(server.app, "POST", "/api/scrape", body=b'{"urls": ""}')
    assert status == 400 and "at least one URL" in json.loads(body)["error"]


def test_load_dotenv_and_wal_mode(tmp_path, monkeypatch):
    import os
    from cancer_scraper.config import load_dotenv

    env_file = tmp_path / ".env"
    env_file.write_text(
        '# comment\nCRS_TEST_KEY="hello world"\nCRS_TEST_EXISTING=\'from_file\'\nINVALID_LINE\n',
        encoding="utf-8",
    )
    monkeypatch.delenv("CRS_TEST_KEY", raising=False)
    monkeypatch.setenv("CRS_TEST_EXISTING", "from_env")

    load_dotenv(env_file)
    assert os.environ["CRS_TEST_KEY"] == "hello world"
    assert os.environ["CRS_TEST_EXISTING"] == "from_env"

    db = tmp_path / "wal.db"
    with Storage(db) as s:
        mode = s.conn.execute("PRAGMA journal_mode").fetchone()[0]
        assert str(mode).lower() == "wal"


def test_web_api_endpoints_and_validation(tmp_path, monkeypatch):
    import json
    from web import server

    db = tmp_path / "web_full.db"
    _seed_db(db)
    monkeypatch.setattr(server, "settings", Settings(db_path=db, export_dir=tmp_path / "exp"))

    # /api/pages with and without query filter
    status, _, body = _asgi_request(server.app, "GET", "/api/pages", query="q=tnbc")
    assert status == 200 and json.loads(body)["count"] == 1
    status, _, body = _asgi_request(server.app, "GET", "/api/pages", query="q=nonexistent")
    assert status == 200 and json.loads(body)["count"] == 0

    # /api/logs valid and invalid limit
    status, _, body = _asgi_request(server.app, "GET", "/api/logs", query="limit=2")
    assert status == 200 and len(json.loads(body)["logs"]) == 2
    status, _, body = _asgi_request(server.app, "GET", "/api/logs", query="limit=abc")
    assert status == 400 and "Invalid integer" in json.loads(body)["error"]

    # /api/related cross-links trial <-> page
    status, _, body = _asgi_request(server.app, "GET", "/api/related", query="type=trials&id=NCT02819518")
    assert status == 200
    related = json.loads(body)
    assert len(related["pages"]) == 1 and related["pages"][0]["url"] == "https://example.org/tnbc"

    # /api/export invalid format & empty table CSV preserves header row
    status, _, body = _asgi_request(server.app, "GET", "/api/export/trials", query="format=xml")
    assert status == 400
    with Storage(db) as s:
        s.clear()
    status, _, body = _asgi_request(server.app, "GET", "/api/export/trials", query="format=csv")
    assert status == 200 and body.decode("utf-8").splitlines()[0].startswith("nct_id,")

    # /api/demo/load populates dataset cleanly
    status, _, body = _asgi_request(server.app, "POST", "/api/demo/load")
    assert status == 200
    demo = json.loads(body)
    assert demo["ok"] is True and demo["counts"]["trials"] > 0

    # /api/search validation errors
    status, _, _ = _asgi_request(server.app, "POST", "/api/search", body=b"{not-json")
    assert status == 400
    status, _, _ = _asgi_request(server.app, "POST", "/api/search", body=b'{"type": "papers", "year_from": 2025, "year_to": 2020}')
    assert status == 400
    status, _, _ = _asgi_request(server.app, "POST", "/api/search", body=b'{"type": "trials", "limit": "bad"}')
    assert status == 400


def test_web_api_search_and_scrape_with_mock_pipeline(tmp_path, monkeypatch):
    import json
    from cancer_scraper.models import CollectionReport
    from web import server

    db = tmp_path / "web_mock.db"
    monkeypatch.setattr(server, "settings", Settings(db_path=db, export_dir=tmp_path / "exp"))

    class DummyPipeline:
        def __init__(self, cfg, storage=None, on_event=None):
            self.on_event = on_event or (lambda _: None)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def search(self, dtype, query="", condition="", limit=20, **filters):
            self.on_event(f"mock search {dtype}")
            return [ClinicalTrial(nct_id="NCT99999999", title="Mock Trial", status="RECRUITING")]

        def collect_url(self, url, condition="", data_types=()):
            self.on_event(f"mock collect {url}")
            return CollectionReport(url=url, final_method=AccessMethod.API, used_alternative_source=True)

    monkeypatch.setattr(server, "AccessPipeline", DummyPipeline)

    status, _, body = _asgi_request(
        server.app, "POST", "/api/search", body=b'{"type": "trials", "query": "mock", "limit": 5}'
    )
    assert status == 200
    data = json.loads(body)
    assert data["count"] == 1 and data["records"][0]["nct_id"] == "NCT99999999"

    # Submitting 12 URLs truncates at 10 with an explicit warning
    twelve_urls = "\n".join(f"https://example.org/{i}" for i in range(12))
    payload = json.dumps({"urls": twelve_urls}).encode("utf-8")
    status, _, body = _asgi_request(server.app, "POST", "/api/scrape", body=payload)
    assert status == 200
    scraped = json.loads(body)
    assert len(scraped["results"]) == 10
    assert scraped["truncated"] is True and "10 of 12" in scraped["warning"]
