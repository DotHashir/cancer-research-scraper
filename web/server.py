"""Standalone Starlette/Uvicorn web server for the stage presentation frontend.

Run with:
    .venv/bin/python -m web.server
"""

from __future__ import annotations

import argparse
from dataclasses import replace
import csv
import io
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from cancer_scraper.config import settings
from cancer_scraper.failure_tracker import domain_of
from cancer_scraper.models import DATA_TYPES
from cancer_scraper.pipeline import AccessPipeline
from cancer_scraper.robots import RobotsChecker
from cancer_scraper.storage import ACCESS_LOG_COLUMNS, TABLES, Storage
from web.demo_data import PIPELINE_SCENARIOS, load_presentation_dataset

STATIC_DIR = Path(__file__).resolve().parent / "static"
NO_CACHE_HEADERS = {"Cache-Control": "no-store, max-age=0"}
_REAL_PIPELINE = AccessPipeline
_ROBOTS_CACHE: dict[str, RobotsChecker] = {}


def _robots_for(user_agent: str) -> RobotsChecker:
    rc = _ROBOTS_CACHE.get(user_agent)
    if rc is None:
        rc = RobotsChecker(user_agent)
        _ROBOTS_CACHE[user_agent] = rc
    return rc


def _storage() -> Storage:
    return Storage(settings.db_path)


def _json(data: Any, status_code: int = 200) -> JSONResponse:
    return JSONResponse(data, status_code=status_code, headers=NO_CACHE_HEADERS)


async def _read_json_object(request: Request) -> tuple[dict[str, Any] | None, JSONResponse | None]:
    try:
        body = await request.json()
    except (json.JSONDecodeError, ValueError):
        return None, _json({"error": "Invalid JSON request body."}, status_code=400)
    if not isinstance(body, dict):
        return None, _json({"error": "JSON request body must be an object."}, status_code=400)
    return body, None


def _parse_int(
    raw: Any,
    default: int,
    *,
    field: str,
    min_value: int | None = None,
    max_value: int | None = None,
) -> int:
    if raw is None or raw == "":
        val = default
    elif isinstance(raw, bool):
        raise ValueError(f"Invalid integer for '{field}'.")
    else:
        try:
            val = int(raw)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid integer for '{field}': {raw!r}.") from exc
    if min_value is not None and val < min_value:
        val = min_value
    if max_value is not None and val > max_value:
        val = max_value
    return val


def _enrich_page(p: dict[str, Any]) -> dict[str, Any]:
    out = dict(p)
    out["domain"] = out.get("domain") or domain_of(str(out.get("url", "")))
    out["fetch_method"] = out.get("method") or out.get("fetch_method") or "http"
    out["fetched_at"] = out.get("retrieved_at") or out.get("fetched_at") or ""
    excerpt = str(out.get("text_excerpt") or out.get("description") or "")
    out["text_length"] = len(excerpt)
    return out


async def index(request: Request):
    return FileResponse(STATIC_DIR / "index.html")


async def workspace(request: Request):
    return FileResponse(STATIC_DIR / "workspace.html")


async def api_pages(request: Request):
    q = request.query_params.get("q", "").strip().lower()
    with _storage() as s:
        pages = [_enrich_page(p) for p in s.get_pages()]
    if q:
        pages = [
            p for p in pages
            if q in str(p.get("title", "")).lower()
            or q in str(p.get("url", "")).lower()
            or q in str(p.get("domain", "")).lower()
            or q in str(p.get("description", "")).lower()
            or q in str(p.get("text_excerpt", "")).lower()
        ]
    return _json({"type": "pages", "count": len(pages), "records": pages})


async def api_export(request: Request):
    table = request.path_params["table"]
    fmt = request.query_params.get("format", "json").lower()
    allowed = {"trials", "papers", "drugs", "pages", "access_log"}
    if table not in allowed:
        return _json({"error": f"Unknown export table: {table}"}, status_code=400)
    if fmt not in ("csv", "json"):
        return _json({"error": f"Unsupported export format: {fmt}. Use 'csv' or 'json'."}, status_code=400)
    with _storage() as s:
        if table in DATA_TYPES:
            rows = s.get_records(table)
        elif table == "pages":
            rows = s.get_pages()
        else:
            rows = s.get_access_log(1000)

    if fmt == "csv":
        buf = io.StringIO()
        fieldnames = (
            list(rows[0].keys())
            if rows
            else (list(ACCESS_LOG_COLUMNS) if table == "access_log" else [c for c, _ in TABLES[table].columns])
        )
        writer = csv.DictWriter(buf, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            flat = {
                k: ("; ".join(map(str, v)) if isinstance(v, list) else v)
                for k, v in r.items()
            }
            writer.writerow(flat)
        return Response(
            content=buf.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="victreat_{table}.csv"'},
        )

    return Response(
        content=json.dumps(rows, indent=2, ensure_ascii=False),
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="victreat_{table}.json"'},
    )


async def api_summary(request: Request):
    with _storage() as s:
        counts = s.counts()
        stats = s.access_stats()
        pages = [_enrich_page(p) for p in s.get_pages()[:20]]
    return _json({
        "counts": counts,
        "stats": stats,
        "pages": pages,
        "scenarios": PIPELINE_SCENARIOS,
        "config": {
            "enable_browser": settings.enable_browser,
            "respect_robots_txt": settings.respect_robots_txt,
        },
    })


async def api_records(request: Request):
    dtype = request.path_params["dtype"]
    if dtype not in DATA_TYPES:
        return _json({"error": f"Unknown data type: {dtype}"}, status_code=400)
    q = request.query_params.get("q", "")
    status = request.query_params.get("status", "")
    extra: dict[str, Any] = {}
    if dtype == "trials" and status:
        extra["status"] = status
    with _storage() as s:
        rows = s.get_records(dtype, search=q, **extra)
    return _json({"type": dtype, "count": len(rows), "records": rows})


async def api_related(request: Request):
    """Find cross-linked trials, papers, drugs, and scraped pages in local SQLite."""
    dtype = request.query_params.get("type", "").strip().lower()
    rec_id = request.query_params.get("id", "").strip()
    if dtype not in (*DATA_TYPES, "pages") or not rec_id:
        return _json({"trials": [], "papers": [], "drugs": [], "pages": []})

    with _storage() as s:
        trials = s.get_records("trials")
        papers = s.get_records("papers")
        drugs = s.get_records("drugs")
        pages = [_enrich_page(p) for p in s.get_pages()]

    pk_map = {"trials": "nct_id", "papers": "paper_id", "drugs": "name", "pages": "url"}
    pool = {"trials": trials, "papers": papers, "drugs": drugs, "pages": pages}
    pk_col = pk_map[dtype]
    source = next((r for r in pool[dtype] if str(r.get(pk_col, "")) == rec_id), None)
    if source is None:
        return _json({"trials": [], "papers": [], "drugs": [], "pages": []})

    def _haystack(*vals: Any) -> str:
        parts: list[str] = []
        for v in vals:
            if isinstance(v, list):
                parts.extend(str(x) for x in v)
            elif v:
                parts.append(str(v))
        return " ".join(parts).lower()

    def _trial_acronyms(title: str) -> list[str]:
        # Extract parenthetical study acronyms like (KEYNOTE-355), (FLAURA), (DESTINY-Breast04)
        found = re.findall(r"\(([A-Za-z][A-Za-z0-9\- ]{2,24})\)", title or "")
        return [a.strip().lower() for a in found if len(a.strip()) >= 4]

    def _drug_terms(d: dict[str, Any]) -> list[str]:
        terms = [str(d.get("name", "")).strip().lower()]
        terms.extend(str(b).strip().lower() for b in (d.get("brand_names") or []) if len(str(b).strip()) >= 4)
        return [t for t in terms if len(t) >= 4]

    rel_trials: list[dict[str, Any]] = []
    rel_papers: list[dict[str, Any]] = []
    rel_drugs: list[dict[str, Any]] = []
    rel_pages: list[dict[str, Any]] = []

    if dtype == "drugs":
        terms = _drug_terms(source)
        for t in trials:
            h = _haystack(t.get("title"), t.get("interventions"), t.get("summary"))
            if any(term in h for term in terms):
                rel_trials.append(t)
        for p in papers:
            h = _haystack(p.get("title"), p.get("abstract"), p.get("mesh_terms"))
            if any(term in h for term in terms):
                rel_papers.append(p)
        for pg in pages:
            h = _haystack(pg.get("drug_names"), pg.get("title"), pg.get("text_excerpt"))
            if any(term in h for term in terms):
                rel_pages.append(pg)

    elif dtype == "trials":
        nct = str(source.get("nct_id", "")).lower()
        t_hay = _haystack(source.get("title"), source.get("interventions"), source.get("summary"))
        acronyms = _trial_acronyms(str(source.get("title", "")))
        matched_drug_terms: list[str] = []
        for d in drugs:
            terms = _drug_terms(d)
            if any(term in t_hay for term in terms):
                rel_drugs.append(d)
                matched_drug_terms.extend(terms)
        for p in papers:
            p_hay = _haystack(p.get("title"), p.get("abstract"), p.get("mesh_terms"))
            if (nct and nct in p_hay) or any(ac in p_hay for ac in acronyms):
                rel_papers.append(p)
        if not rel_papers and matched_drug_terms:
            for p in papers:
                p_hay = _haystack(p.get("title"), p.get("abstract"))
                if any(term in p_hay for term in matched_drug_terms):
                    rel_papers.append(p)
        for pg in pages:
            pg_ncts = [str(x).lower() for x in (pg.get("nct_ids") or [])]
            if (nct and (nct in pg_ncts or nct in str(pg.get("url", "")).lower())) or any(
                ac in _haystack(pg.get("title"), pg.get("text_excerpt")) for ac in acronyms
            ):
                rel_pages.append(pg)

    elif dtype == "papers":
        pmid = str(source.get("pmid", "")).strip().lower()
        doi = str(source.get("doi", "")).strip().lower()
        p_hay = _haystack(source.get("title"), source.get("abstract"), source.get("mesh_terms"))
        matched_drug_terms = []
        for d in drugs:
            terms = _drug_terms(d)
            if any(term in p_hay for term in terms):
                rel_drugs.append(d)
                matched_drug_terms.extend(terms)
        for t in trials:
            nct = str(t.get("nct_id", "")).lower()
            acronyms = _trial_acronyms(str(t.get("title", "")))
            if (nct and nct in p_hay) or any(ac in p_hay for ac in acronyms):
                rel_trials.append(t)
        if not rel_trials and matched_drug_terms:
            for t in trials:
                t_hay = _haystack(t.get("title"), t.get("interventions"))
                if any(term in t_hay for term in matched_drug_terms):
                    rel_trials.append(t)
        for pg in pages:
            pg_pmids = [str(x).lower() for x in (pg.get("pmids") or [])]
            pg_dois = [str(x).lower() for x in (pg.get("dois") or [])]
            if (pmid and pmid in pg_pmids) or (doi and doi in pg_dois):
                rel_pages.append(pg)

    elif dtype == "pages":
        pg_ncts = {str(x).lower() for x in (source.get("nct_ids") or [])}
        pg_pmids = {str(x).lower() for x in (source.get("pmids") or [])}
        pg_dois = {str(x).lower() for x in (source.get("dois") or [])}
        pg_drugs = [str(x).lower() for x in (source.get("drug_names") or []) if len(str(x)) >= 4]
        for t in trials:
            if str(t.get("nct_id", "")).lower() in pg_ncts:
                rel_trials.append(t)
        for p in papers:
            if (
                str(p.get("pmid", "")).lower() in pg_pmids
                or (p.get("doi") and str(p.get("doi", "")).lower() in pg_dois)
            ):
                rel_papers.append(p)
        for d in drugs:
            terms = _drug_terms(d)
            if any(dt in terms or any(term in dt for term in terms) for dt in pg_drugs):
                rel_drugs.append(d)

    return _json({
        "trials": rel_trials[:6],
        "papers": rel_papers[:6],
        "drugs": rel_drugs[:6],
        "pages": rel_pages[:6],
    })


async def api_logs(request: Request):
    try:
        limit = _parse_int(request.query_params.get("limit"), 200, field="limit", min_value=1, max_value=2000)
    except ValueError as exc:
        return _json({"error": str(exc)}, status_code=400)
    with _storage() as s:
        logs = s.get_access_log(limit)
        stats = s.access_stats()
    return _json({"logs": logs, "stats": stats})


async def api_load_demo(request: Request):
    with _storage() as s:
        counts = load_presentation_dataset(s, reset=True)
        stats = s.access_stats()
    return _json({"ok": True, "counts": counts, "stats": stats})


async def api_search(request: Request):
    body, err = await _read_json_object(request)
    if err is not None:
        return err
    assert body is not None

    dtype = body.get("type", "trials")
    if dtype not in DATA_TYPES:
        return _json({"error": "Invalid data type"}, status_code=400)
    query = str(body.get("query", "") or "")
    condition = str(body.get("condition", "") or "")
    try:
        limit = _parse_int(body.get("limit"), 15, field="limit", min_value=1, max_value=100)
        filters: dict[str, Any] = {}
        if dtype == "trials":
            if body.get("status"):
                filters["status"] = str(body["status"])
        elif dtype == "papers":
            if body.get("open_access"):
                filters["open_access"] = True
            if body.get("year_from") not in (None, ""):
                filters["year_from"] = _parse_int(body["year_from"], 0, field="year_from", min_value=1900, max_value=2100)
            if body.get("year_to") not in (None, ""):
                filters["year_to"] = _parse_int(body["year_to"], 0, field="year_to", min_value=1900, max_value=2100)
            if "year_from" in filters and "year_to" in filters and filters["year_from"] > filters["year_to"]:
                return _json({"error": "'year_from' cannot be greater than 'year_to'."}, status_code=400)
        elif dtype == "drugs":
            filters["approved_only"] = bool(body.get("approved_only", True))
    except ValueError as exc:
        return _json({"error": str(exc)}, status_code=400)

    enable_browser = bool(body.get("enable_browser", settings.enable_browser))
    respect_robots = bool(body.get("respect_robots", settings.respect_robots_txt))

    events: list[str] = []
    cfg = replace(settings, enable_browser=enable_browser, respect_robots_txt=respect_robots)

    def _run_search() -> dict[str, Any]:
        with _storage() as s:
            with AccessPipeline(cfg, storage=s, on_event=events.append) as p:
                recs = p.search(dtype, query=query, condition=condition, limit=limit, **filters)
            counts = s.counts()
            stats = s.access_stats()
        return {
            "type": dtype,
            "count": len(recs),
            "records": [r.to_dict() for r in recs],
            "events": events,
            "counts": counts,
            "stats": stats,
        }

    return _json(await run_in_threadpool(_run_search))


MAX_BATCH_URLS = 10


async def api_scrape(request: Request):
    body, err = await _read_json_object(request)
    if err is not None:
        return err
    assert body is not None

    raw_urls = body.get("urls", [])
    if isinstance(raw_urls, str):
        urls = [u.strip() for u in raw_urls.splitlines() if u.strip() and not u.strip().startswith("#")]
    elif isinstance(raw_urls, list):
        urls = [str(u).strip() for u in raw_urls if str(u).strip()]
    else:
        return _json({"error": "'urls' must be a newline-separated string or a list of URLs."}, status_code=400)
    if not urls:
        return _json({"error": "Please enter at least one URL."}, status_code=400)

    truncated = len(urls) > MAX_BATCH_URLS
    batch_urls = urls[:MAX_BATCH_URLS]
    warning = f"Batch limit is {MAX_BATCH_URLS} URLs; processed the first {MAX_BATCH_URLS} of {len(urls)}." if truncated else None

    condition = str(body.get("condition", "cancer") or "cancer")
    raw_types = body.get("types", list(DATA_TYPES))
    types = [t for t in raw_types if t in DATA_TYPES] if isinstance(raw_types, list) else list(DATA_TYPES)
    types = types or list(DATA_TYPES)
    enable_browser = bool(body.get("enable_browser", settings.enable_browser))
    respect_robots = bool(body.get("respect_robots", settings.respect_robots_txt))
    try:
        alt_limit = _parse_int(body.get("alt_limit"), 5, field="alt_limit", min_value=1, max_value=20)
    except ValueError as exc:
        return _json({"error": str(exc)}, status_code=400)

    events: list[str] = []
    if warning:
        events.append(warning)
    results: list[dict[str, Any]] = []
    cfg = replace(settings, enable_browser=enable_browser, respect_robots_txt=respect_robots)
    robots = _robots_for(cfg.user_agent) if respect_robots else None

    def _run_scrape() -> dict[str, Any]:
        is_real = AccessPipeline is _REAL_PIPELINE
        pipeline_kw: dict[str, Any] = {"storage": None, "on_event": events.append}
        if is_real and robots is not None:
            pipeline_kw["robots"] = robots
        with _storage() as s:
            pipeline_kw["storage"] = s
            with AccessPipeline(cfg, **pipeline_kw) as p:
                for u in batch_urls:
                    if is_real:
                        res = p.collect_url(u, condition=condition, alt_limit=alt_limit, data_types=types)
                    else:
                        res = p.collect_url(u, condition=condition, data_types=types)
                    results.append({
                        "url": u,
                        "success": res.success,
                        "final_method": res.final_method.value if res.final_method else None,
                        "used_alternative_source": res.used_alternative_source,
                        "notes": res.notes,
                        "attempts": [
                            {
                                "method": a.method.value,
                                "status": a.status.value,
                                "http_status": a.http_status,
                                "elapsed_ms": a.elapsed_ms,
                                "detail": a.detail,
                            }
                            for a in res.attempts
                        ],
                        "page": res.page.to_dict() if res.page else None,
                        "trials": [r.to_dict() for r in res.trials],
                        "papers": [r.to_dict() for r in res.papers],
                        "drugs": [r.to_dict() for r in res.drugs],
                    })
            counts = s.counts()
            stats = s.access_stats()
        payload: dict[str, Any] = {
            "results": results,
            "events": events,
            "counts": counts,
            "stats": stats,
            "truncated": truncated,
        }
        if warning:
            payload["warning"] = warning
        return payload

    return _json(await run_in_threadpool(_run_scrape))


routes = [
    Route("/", index),
    Route("/workspace", workspace),
    Route("/api/summary", api_summary),
    Route("/api/records/{dtype:str}", api_records),
    Route("/api/related", api_related),
    Route("/api/pages", api_pages),
    Route("/api/logs", api_logs),
    Route("/api/export/{table:str}", api_export),
    Route("/api/demo/load", api_load_demo, methods=["POST"]),
    Route("/api/search", api_search, methods=["POST"]),
    Route("/api/scrape", api_scrape, methods=["POST"]),
    Mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static"),
]

app = Starlette(debug=False, routes=routes)


def main(argv: list[str] | None = None) -> None:
    import uvicorn

    default_host = os.environ.get("CRS_HOST", "127.0.0.1")
    try:
        default_port = int(os.environ.get("CRS_PORT", "8080"))
    except ValueError:
        default_port = 8080

    parser = argparse.ArgumentParser(description="Run the Victreat Oncology Research Starlette web server.")
    parser.add_argument("--host", default=default_host, help=f"Bind host (default: {default_host})")
    parser.add_argument("--port", type=int, default=default_port, help=f"Bind port (default: {default_port})")
    parser.add_argument("--log-level", default="warning", help="Uvicorn log level (default: warning)")
    args = parser.parse_args(argv)

    print("\n  Victreat Oncology Research Platform")
    print(f"  Open in browser: http://{args.host}:{args.port}\n")
    uvicorn.run(app, host=args.host, port=args.port, log_level=args.log_level)


if __name__ == "__main__":
    main()
