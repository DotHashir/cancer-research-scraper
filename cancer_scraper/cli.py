"""Command-line interface.

Examples:
    python -m cancer_scraper trials --condition "breast cancer" --status RECRUITING --limit 25
    python -m cancer_scraper papers "pembrolizumab triple negative" --from-year 2020 --limit 10
    python -m cancer_scraper drugs --condition "lung cancer" --approved --limit 10
    python -m cancer_scraper drugs osimertinib
    python -m cancer_scraper scrape https://example.org/some-page --types trials,papers,drugs
    python -m cancer_scraper scrape-file examples/urls.txt
    python -m cancer_scraper list papers --search immunotherapy
    python -m cancer_scraper stats
    python -m cancer_scraper export drugs --format json
"""

from __future__ import annotations

import argparse
from dataclasses import replace
import logging
import sys
from pathlib import Path

from .config import settings
from .models import DATA_TYPES


def _positive_int(value: str) -> int:
    try:
        n = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Invalid integer: {value!r}") from exc
    if n < 1:
        raise argparse.ArgumentTypeError("Must be at least 1")
    return n


def _pipeline(args):
    from .pipeline import AccessPipeline

    cfg = replace(
        settings,
        enable_browser=False if getattr(args, "no_browser", False) else settings.enable_browser,
        respect_robots_txt=False if getattr(args, "ignore_robots", False) else settings.respect_robots_txt,
    )
    return AccessPipeline(cfg, on_event=lambda m: print(f"  · {m}"))


def _d(rec):
    return rec if isinstance(rec, dict) else rec.to_dict()


def print_trials(trials, limit: int = 50) -> None:
    for t in map(_d, trials[:limit]):
        print(f"  {t['nct_id']}  [{t['status']}]  {', '.join(t['phases']) or 'N/A'}")
        print(f"     {t['title'][:110]}")
        if t["conditions"]:
            print(f"     Conditions: {', '.join(t['conditions'][:4])}")
    if len(trials) > limit:
        print(f"  ... and {len(trials) - limit} more")


def print_papers(papers, limit: int = 50) -> None:
    for p in map(_d, papers[:limit]):
        authors = ", ".join(p["authors"][:3]) + (" et al." if len(p["authors"]) > 3 else "")
        print(f"  {p['paper_id']}  ({p['pub_date'][:10] or 'n.d.'})  [{p['source']}]")
        print(f"     {p['title'][:110]}")
        print(f"     {authors[:80]} — {p['journal'][:60]}")
    if len(papers) > limit:
        print(f"  ... and {len(papers) - limit} more")


def print_drugs(drugs, limit: int = 50) -> None:
    for d in map(_d, drugs[:limit]):
        phase = d.get("max_phase")
        status = "approved" if phase and phase >= 4 else (f"phase {int(phase)}" if phase else "n/a")
        brands = f" ({', '.join(d['brand_names'][:3])})" if d["brand_names"] else ""
        print(f"  {d['name']}{brands}  [{status}]  {d['molecule_type'] or ''}  sources: {', '.join(d['sources'])}")
        if d["mechanisms"]:
            print(f"     Mechanism: {'; '.join(d['mechanisms'][:2])}")
        if d["indications"]:
            print(f"     Indications: {', '.join(d['indications'][:4])}")
    if len(drugs) > limit:
        print(f"  ... and {len(drugs) - limit} more")


def print_pages(pages, limit: int = 50) -> None:
    for pg in map(_d, pages[:limit]):
        print(f"  [{pg['method'] or '-'}]  {pg['url']}")
        if pg["title"]:
            print(f"     {pg['title'][:110]}")
        if pg["keywords"]:
            print(f"     Keywords: {', '.join(pg['keywords'][:6])}")
    if len(pages) > limit:
        print(f"  ... and {len(pages) - limit} more")


PRINTERS = {"trials": print_trials, "papers": print_papers, "drugs": print_drugs, "pages": print_pages}


def _print_table(rows: list[dict], cols: list[str]) -> None:
    if not rows:
        print("  (no data)")
        return
    widths = {c: max(len(c), *(len(str(r.get(c, ""))) for r in rows)) for c in cols}
    print("  " + "  ".join(c.ljust(widths[c]) for c in cols))
    print("  " + "  ".join("-" * widths[c] for c in cols))
    for r in rows:
        print("  " + "  ".join(str(r.get(c, "")).ljust(widths[c]) for c in cols))


def _run_search(args, data_type: str, **filters) -> int:
    p = _pipeline(args)
    try:
        records = p.search(data_type, query=args.query or "", condition=args.condition or "", limit=args.limit, **filters)
    finally:
        p.close()
    print(f"\nRetrieved and stored {len(records)} {data_type[:-1]} record(s):\n")
    PRINTERS[data_type](records)
    return 0


def cmd_trials(args) -> int:
    return _run_search(args, "trials", status=args.status, intervention=args.intervention, location=args.location)


def cmd_papers(args) -> int:
    return _run_search(args, "papers", year_from=args.from_year, year_to=args.to_year, open_access=args.open_access)


def cmd_drugs(args) -> int:
    return _run_search(args, "drugs", approved_only=args.approved)


def _parse_types(value: str) -> list[str]:
    types = [t.strip() for t in value.split(",") if t.strip()]
    bad = [t for t in types if t not in DATA_TYPES]
    if bad:
        raise argparse.ArgumentTypeError(f"Unknown data type(s): {', '.join(bad)}. Use {', '.join(DATA_TYPES)}")
    return types


def _scrape_one(p, url: str, args) -> bool:
    print(f"\n▶ {url}")
    report = p.collect_url(url, condition=args.condition or "", alt_limit=args.limit, data_types=args.types)
    if report.page:
        print(f"  ✔ Page accessed via {report.final_method.value}: {report.page.title[:100]!r}")
        if report.page.keywords:
            print(f"    Keywords: {', '.join(report.page.keywords)}")
    elif report.used_alternative_source:
        print("  ↪ Page inaccessible; used alternative sources")
    for n in report.notes:
        print(f"  ! {n}")
    for t in args.types:
        recs = getattr(report, t)
        if recs:
            print(f"\n  {t.title()} ({len(recs)}):")
            PRINTERS[t](recs, limit=5)
    return report.success


def cmd_scrape(args) -> int:
    p = _pipeline(args)
    try:
        ok = _scrape_one(p, args.url, args)
    finally:
        p.close()
    return 0 if ok else 1


def cmd_scrape_file(args) -> int:
    path = Path(args.file)
    if not path.is_file():
        print(f"Error: URL file not found: {path}", file=sys.stderr)
        return 1
    urls = [l.strip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip() and not l.strip().startswith("#")]
    if not urls:
        print(f"No URLs found in {path}.")
        return 0
    ok = 0
    with _pipeline(args) as p:
        for u in urls:
            ok += _scrape_one(p, u, args)
    print(f"\nDone: {ok}/{len(urls)} URL(s) produced data.")
    return 0


def cmd_list(args) -> int:
    from .storage import Storage

    with Storage(settings.db_path) as s:
        filters = {"status": args.status.upper()} if args.status and args.type == "trials" else {}
        rows = s.get_records(args.type, search=args.search or "", limit=args.limit, **filters)
    print(f"\n{len(rows)} stored {args.type}:\n")
    PRINTERS[args.type](rows, limit=args.limit)
    return 0


def cmd_stats(args) -> int:
    from .storage import Storage

    with Storage(settings.db_path) as s:
        counts = s.counts()
        stats = s.access_stats()
    print("\nRecords:", counts)
    print("\nAccess-method evaluation:\n")
    _print_table(stats, ["method", "attempts", "successes", "success_rate", "challenges", "blocked", "rate_limited", "avg_ms"])
    return 0


def cmd_export(args) -> int:
    from .storage import Storage

    with Storage(settings.db_path) as s:
        path = s.export(args.table, args.format, args.out or settings.export_dir)
    print(f"Exported to {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="cancer_scraper", description="Smart Web Automation for Cancer Research Data Collection")
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="command", required=True)

    s = sub.add_parser("trials", aliases=["search"], help="Search clinical trials (ClinicalTrials.gov)")
    s.add_argument("query", nargs="?", help="Free-text term, e.g. a drug name")
    s.add_argument("--condition", default="cancer")
    s.add_argument("--status", help="e.g. RECRUITING, COMPLETED")
    s.add_argument("--intervention")
    s.add_argument("--location")
    s.add_argument("--limit", type=_positive_int, default=20)
    s.set_defaults(func=cmd_trials)

    pp = sub.add_parser("papers", help="Search research papers (PubMed, fail-over Europe PMC)")
    pp.add_argument("query", nargs="?", help="Search terms, e.g. 'pembrolizumab triple negative'")
    pp.add_argument("--condition", default="cancer")
    pp.add_argument("--from-year", type=int)
    pp.add_argument("--to-year", type=int)
    pp.add_argument("--open-access", action="store_true", help="Only free full-text articles")
    pp.add_argument("--limit", type=_positive_int, default=20)
    pp.set_defaults(func=cmd_papers)

    dp = sub.add_parser("drugs", help="Search cancer drugs (ChEMBL + OpenFDA)")
    dp.add_argument("query", nargs="?", help="Drug name, e.g. osimertinib (omit to search by condition)")
    dp.add_argument("--condition", default="", help="e.g. 'breast cancer' (used when no drug name given)")
    dp.add_argument("--approved", action="store_true", help="Only approved (phase 4) drugs")
    dp.add_argument("--limit", type=_positive_int, default=10)
    dp.set_defaults(func=cmd_drugs)

    for name, helptext in (("scrape", "Collect data from one URL"), ("scrape-file", "Collect data from a file of URLs")):
        c = sub.add_parser(name, help=helptext)
        if name == "scrape":
            c.add_argument("url")
            c.set_defaults(func=cmd_scrape)
        else:
            c.add_argument("file")
            c.set_defaults(func=cmd_scrape_file)
        c.add_argument("--types", type=_parse_types, default=list(DATA_TYPES),
                       help="Comma-separated data types to collect (default: trials,papers,drugs)")
        c.add_argument("--condition", help="Condition used if falling back to official sources")
        c.add_argument("--limit", type=_positive_int, default=10, help="Max records per data type from alternative sources")
        c.add_argument("--no-browser", action="store_true", help="Disable Playwright fallback")
        c.add_argument("--ignore-robots", action="store_true", help="Do not check robots.txt (only for sites you own/are permitted to crawl)")

    l = sub.add_parser("list", help="List stored records")
    l.add_argument("type", nargs="?", choices=[*DATA_TYPES, "pages"], default="trials")
    l.add_argument("--search")
    l.add_argument("--status", help="Trials only")
    l.add_argument("--limit", type=_positive_int, default=50)
    l.set_defaults(func=cmd_list)

    st = sub.add_parser("stats", help="Show access-method evaluation statistics")
    st.set_defaults(func=cmd_stats)

    e = sub.add_parser("export", help="Export a table to CSV/JSON")
    e.add_argument("table", choices=[*DATA_TYPES, "pages", "access_log"])
    e.add_argument("--format", choices=["csv", "json"], default="csv")
    e.add_argument("--out", help="Output directory")
    e.set_defaults(func=cmd_export)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
