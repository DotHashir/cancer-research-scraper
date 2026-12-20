"""Streamlit dashboard — Editorial clinical UI.  Run with:  streamlit run dashboard/app.py"""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from cancer_scraper.config import settings
from cancer_scraper.models import DATA_TYPES
from cancer_scraper.pipeline import AccessPipeline
from cancer_scraper.storage import Storage
from dashboard.charts import (
    bar_distribution,
    domain_status_heatmap,
    donut_chart,
    latency_comparison_chart,
    method_comparison_chart,
    timeline_area_chart,
)
from dashboard.demo_data import PIPELINE_SCENARIOS, load_presentation_dataset
from dashboard.styles import (
    clean_html,
    get_global_css,
    render_architecture_flow,
    render_attempt_timeline,
    render_drug_card,
    render_hero,
    render_kpi_strip,
    render_paper_card,
    render_terminal_log,
    render_trial_card,
)

st.set_page_config(
    page_title="Victreat · Cancer Research Data Collector",
    page_icon="V",
    layout="wide",
    initial_sidebar_state="expanded",
)

LABELS = {"trials": "Clinical trials", "papers": "Research papers", "drugs": "Cancer drugs"}
COLUMNS = {
    "trials": [
        "nct_id", "title", "status", "phases", "conditions", "interventions", "sponsor",
        "start_date", "completion_date", "enrollment", "countries", "source_url",
    ],
    "papers": [
        "paper_id", "title", "authors", "journal", "pub_date", "pub_types", "mesh_terms",
        "cited_by", "is_open_access", "doi", "source", "source_url",
    ],
    "drugs": [
        "name", "brand_names", "max_phase", "first_approval", "molecule_type", "mechanisms",
        "indications", "pharm_classes", "manufacturer", "routes", "sources", "source_url",
    ],
    "pages": ["url", "title", "method", "keywords", "nct_ids", "pmids", "dois", "drug_names", "retrieved_at"],
}

DEMO_URLS = "\n".join([
    "https://www.cancer.gov/about-cancer/treatment/clinical-trials/what-are-trials",
    "https://clinicaltrials.gov/study/NCT02819518",
    "https://en.wikipedia.org/wiki/Pembrolizumab",
    "https://www.example.org/research/KEYNOTE-355",
])


@st.cache_resource
def get_storage() -> Storage:
    return Storage(settings.db_path)


storage = get_storage()


def to_df(data_type: str, rows: list) -> pd.DataFrame:
    rows = [r if isinstance(r, dict) else r.to_dict() for r in rows]
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    for col in df.columns:
        df[col] = df[col].apply(lambda v: ", ".join(map(str, v)) if isinstance(v, list) else v)
    return df[[c for c in COLUMNS[data_type] if c in df]]


def render_cards(data_type: str, rows: list, limit: int = 12) -> None:
    """Render editorial dossier cards for trials, papers, or drugs."""
    items = [r if isinstance(r, dict) else r.to_dict() for r in rows[:limit]]
    for rec in items:
        if data_type == "trials":
            st.markdown(render_trial_card(rec), unsafe_allow_html=True)
        elif data_type == "papers":
            st.markdown(render_paper_card(rec), unsafe_allow_html=True)
        else:
            st.markdown(render_drug_card(rec), unsafe_allow_html=True)


# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        clean_html("""
        <div class="sidebar-brand">
            <div class="sidebar-brand-title">Victreat Research Collector</div>
            <div class="sidebar-brand-sub">BESE-16 A&amp;B &middot; NSTP Partner</div>
        </div>
        """),
        unsafe_allow_html=True,
    )

    stage_mode = st.toggle("Projector Mode", value=False, help="Increases type scale and spacing for stage screens")
    st.markdown(get_global_css(stage_mode=stage_mode), unsafe_allow_html=True)

    st.caption("DATABASE SUMMARY")
    c = storage.counts()
    for t in DATA_TYPES:
        st.metric(LABELS[t], c[t])
    st.metric("Pages scraped", c["pages"])
    st.metric("Access attempts", c["access_log"])

    st.divider()
    st.caption("PIPELINE CONTROLS")
    enable_browser = st.toggle("Browser fallback (Playwright)", value=settings.enable_browser)
    respect_robots = st.toggle("Respect robots.txt", value=settings.respect_robots_txt)

    st.divider()
    st.caption("PRESENTATION DATA")
    if st.button("Load Demo Dataset", width="stretch", type="primary"):
        load_presentation_dataset(storage)
        st.toast("Loaded clinical trials, papers, drugs, and access logs.")
        st.rerun()

    st.markdown(
        clean_html("""
        <div style="margin-top:0.85rem; padding-top:0.75rem; border-top:1px solid #E5E3DC; font-size:0.75rem; color:#6B7280; line-height:1.55;">
            <strong style="color:#111827;">Team</strong><br>
            Aisha Naeem &middot; Aiza Azad<br>
            Shanzeh Ayub &middot; Hashir Saleem
        </div>
        """),
        unsafe_allow_html=True,
    )


# ── Masthead ─────────────────────────────────────────────────────────────────
total_bio_records = c["trials"] + c["papers"] + c["drugs"]
st.markdown(
    render_hero(total_bio_records, enable_browser=enable_browser, respect_robots=respect_robots),
    unsafe_allow_html=True,
)


def make_pipeline(log_area) -> AccessPipeline:
    run_cfg = replace(settings, enable_browser=enable_browser, respect_robots_txt=respect_robots)
    lines: list[str] = []

    def on_event(msg: str) -> None:
        lines.append(msg)
        log_area.markdown(render_terminal_log(lines[-24:], title="Pipeline Log"), unsafe_allow_html=True)

    return AccessPipeline(run_cfg, storage=storage, on_event=on_event)


# ── Main Navigation Tabs ─────────────────────────────────────────────────────
tab_overview, tab_search, tab_scrape, tab_data, tab_eval = st.tabs([
    "Overview",
    "Live Search",
    "Scrape URLs",
    "Stored Data",
    "Access Evaluation",
])


# ── TAB 0: OVERVIEW ──────────────────────────────────────────────────────────
with tab_overview:
    stats_now = storage.access_stats()
    by_m = {s["method"]: s for s in stats_now}
    api_rate = f"{by_m['api']['success_rate']:.0f}%" if "api" in by_m else "100%"
    total_attempts_now = sum(s["attempts"] for s in stats_now)
    overall_ok = (
        f"{(sum(s['successes'] for s in stats_now) / total_attempts_now * 100):.0f}% overall"
        if total_attempts_now
        else "Ready"
    )

    st.markdown(
        render_kpi_strip([
            {
                "label": "Clinical Trials",
                "value": f"{c['trials']:,}",
                "sub": "ClinicalTrials.gov API v2",
                "color": "#0F766E",
                "pct": min(100, max(16, c["trials"] * 10)),
            },
            {
                "label": "Research Papers",
                "value": f"{c['papers']:,}",
                "sub": "PubMed & Europe PMC",
                "color": "#1D4ED8",
                "pct": min(100, max(16, c["papers"] * 14)),
            },
            {
                "label": "Cancer Drugs",
                "value": f"{c['drugs']:,}",
                "sub": "ChEMBL + OpenFDA Labels",
                "color": "#047857",
                "pct": min(100, max(16, c["drugs"] * 16)),
            },
            {
                "label": "API Tier Reliability",
                "value": api_rate,
                "sub": f"{total_attempts_now} attempts · {overall_ok}",
                "color": "#D97706",
                "pct": int(by_m["api"]["success_rate"]) if "api" in by_m else 98,
            },
        ]),
        unsafe_allow_html=True,
    )

    st.subheader("Interactive Pipeline Walkthrough")
    st.caption(
        "Step through how the layered collector handles static pages, JavaScript SPAs, Cloudflare interstitials, "
        "and circuit-breaker cooldowns offline during a presentation."
    )

    sc_col1, sc_col2 = st.columns([3, 1])
    scenario_name = sc_col1.selectbox(
        "Scenario",
        list(PIPELINE_SCENARIOS.keys()),
        label_visibility="collapsed",
    )
    play_anim = sc_col2.button("Run Walkthrough", type="primary", width="stretch")

    scenario = PIPELINE_SCENARIOS[scenario_name]
    st.markdown(
        clean_html(f"""
        <div class="info-card" style="margin-bottom:0.95rem; padding:0.85rem 1.15rem;">
            <span class="tag accent">TARGET</span>
            <code style="color:#111827; margin-left:0.45rem; font-size:0.83rem;">{scenario['url']}</code>
            <div style="color:#4B5563; font-size:0.86rem; margin-top:0.4rem;">{scenario['summary']}</div>
        </div>
        """),
        unsafe_allow_html=True,
    )

    arch_placeholder = st.empty()
    log_placeholder = st.empty()
    entity_placeholder = st.empty()

    if play_anim:
        streamed_logs: list[str] = []
        for idx, step in enumerate(scenario["steps"]):
            streamed_logs.append(step["log"])
            arch_placeholder.markdown(
                render_architecture_flow(
                    node_states=step["states"],
                    subtitle=f"Step {idx + 1} of {len(scenario['steps'])} · {step['metric']}",
                ),
                unsafe_allow_html=True,
            )
            log_placeholder.markdown(
                render_terminal_log(streamed_logs, title=f"Trace — {scenario['url']}"),
                unsafe_allow_html=True,
            )
            time.sleep(0.55)
        chips = "".join(f'<span class="tag ok" style="margin-right:0.4rem;">{e}</span>' for e in scenario["entities"])
        entity_placeholder.markdown(
            f'<div style="margin-top:0.75rem;"><span style="color:#6B7280; font-size:0.75rem; font-weight:600; text-transform:uppercase; letter-spacing:0.06em; margin-right:0.5rem;">Extracted</span> {chips}</div>',
            unsafe_allow_html=True,
        )
    else:
        arch_placeholder.markdown(render_architecture_flow(), unsafe_allow_html=True)
        log_placeholder.markdown(
            render_terminal_log(
                [s["log"] for s in scenario["steps"]],
                title=f"Preview — {scenario['url']}",
            ),
            unsafe_allow_html=True,
        )
        chips = "".join(f'<span class="tag accent" style="margin-right:0.4rem;">{e}</span>' for e in scenario["entities"])
        entity_placeholder.markdown(
            f'<div style="margin-top:0.75rem;"><span style="color:#6B7280; font-size:0.75rem; font-weight:600; text-transform:uppercase; letter-spacing:0.06em; margin-right:0.5rem;">Key Outputs</span> {chips}</div>',
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:1.1rem'></div>", unsafe_allow_html=True)

    p1, p2, p3 = st.columns(3)
    with p1:
        st.markdown(
            clean_html("""
            <div class="info-card">
                <div class="info-kicker">01 / Data Sources</div>
                <h4 style="margin:0 0 0.45rem 0;">Five Official Biomedical APIs</h4>
                <p style="color:#4B5563; font-size:0.85rem; line-height:1.58; margin:0;">
                    Unifies ClinicalTrials.gov v2, PubMed E-utilities with automatic Europe PMC fail-over,
                    and ChEMBL pharmacology merged with OpenFDA drug labels and boxed warnings.
                </p>
            </div>
            """),
            unsafe_allow_html=True,
        )
    with p2:
        st.markdown(
            clean_html("""
            <div class="info-card">
                <div class="info-kicker">02 / Ethics &amp; Compliance</div>
                <h4 style="margin:0 0 0.45rem 0;">No Anti-Bot or CAPTCHA Bypass</h4>
                <p style="color:#4B5563; font-size:0.85rem; line-height:1.58; margin:0;">
                    Sends an honest User-Agent, caches and enforces <code>robots.txt</code>, rate-limits per host,
                    and trips a 900-second domain circuit breaker whenever Cloudflare or blocks are encountered.
                </p>
            </div>
            """),
            unsafe_allow_html=True,
        )
    with p3:
        st.markdown(
            clean_html("""
            <div class="info-card">
                <div class="info-kicker">03 / Verification</div>
                <h4 style="margin:0 0 0.45rem 0;">96 Automated Offline Tests</h4>
                <p style="color:#4B5563; font-size:0.85rem; line-height:1.58; margin:0;">
                    Full IEEE-830 SRS traceability (<code>FR-01–FR-18</code>, <code>NFR-01–NFR-10</code>),
                    UML design documentation, SQLite audit logs, and automated CLI, pipeline, and UI smoke tests.
                </p>
            </div>
            """),
            unsafe_allow_html=True,
        )


# ── TAB 1: LIVE SEARCH ───────────────────────────────────────────────────────
with tab_search:
    st.subheader("Official Biomedical API Search")
    st.caption("Query public registries directly; retrieved records are normalized and stored in SQLite.")

    pr1, pr2, pr3, pr4 = st.columns(4)
    if pr1.button("Breast Cancer · Pembrolizumab", width="stretch"):
        st.session_state["preset_cond"] = "breast cancer"
        st.session_state["preset_term"] = "pembrolizumab"
    if pr2.button("Lung Cancer · Osimertinib", width="stretch"):
        st.session_state["preset_cond"] = "lung cancer"
        st.session_state["preset_term"] = "osimertinib"
    if pr3.button("Melanoma · Immunotherapy", width="stretch"):
        st.session_state["preset_cond"] = "melanoma"
        st.session_state["preset_term"] = "immunotherapy"
    if pr4.button("HER2-Low · Trastuzumab", width="stretch"):
        st.session_state["preset_cond"] = "breast cancer"
        st.session_state["preset_term"] = "trastuzumab deruxtecan"

    data_type = st.radio("What do you want to find?", DATA_TYPES, format_func=LABELS.get, horizontal=True)
    default_cond = st.session_state.get("preset_cond", "breast cancer" if data_type != "drugs" else "lung cancer")
    default_term = st.session_state.get("preset_term", "pembrolizumab triple negative" if data_type == "papers" else "")

    filters: dict = {}
    if data_type == "trials":
        c1, c2, c3 = st.columns(3)
        condition = c1.text_input("Condition", default_cond)
        term = c2.text_input("Keyword / drug (optional)", default_term)
        filters["intervention"] = c3.text_input("Intervention (optional)")
        c4, c5, c6 = st.columns(3)
        filters["status"] = c4.multiselect(
            "Status",
            ["RECRUITING", "NOT_YET_RECRUITING", "ACTIVE_NOT_RECRUITING", "COMPLETED", "TERMINATED"],
        ) or None
        filters["location"] = c5.text_input("Location (optional)")
        limit = c6.number_input("Max results", 1, 500, 25)
    elif data_type == "papers":
        c1, c2 = st.columns(2)
        term = c1.text_input("Search terms", default_term or "pembrolizumab triple negative")
        condition = c2.text_input("Condition", default_cond)
        c3, c4, c5, c6 = st.columns(4)
        filters["year_from"] = c3.number_input("From year", 1900, 2100, 2018)
        filters["year_to"] = c4.number_input("To year", 1900, 2100, 2026)
        filters["open_access"] = c5.checkbox("Open access only")
        limit = c6.number_input("Max results", 1, 200, 20)
    else:
        c1, c2 = st.columns(2)
        term = c1.text_input("Drug name (leave empty to search by condition)", default_term)
        condition = c2.text_input("Condition", default_cond)
        c3, c4 = st.columns(2)
        filters["approved_only"] = c3.checkbox("Approved drugs only", value=True)
        limit = c4.number_input("Max results", 1, 50, 10)

    v_col, b_col = st.columns([3, 1])
    search_view = v_col.radio("Display", ["Dossier Cards", "Data Table"], horizontal=True, key="search_view_mode")
    do_search = b_col.button("Search", type="primary", width="stretch")

    if do_search:
        if data_type == "papers" and filters["year_from"] > filters["year_to"]:
            st.warning("'From year' must be less than or equal to 'To year'.")
        else:
            log_area = st.empty()
            with make_pipeline(log_area) as p:
                with st.spinner("Querying official APIs..."):
                    records = p.search(data_type, query=term, condition=condition, limit=int(limit), **filters)
            if records:
                st.success(f"Retrieved and stored {len(records)} record(s).")
                if search_view == "Dossier Cards":
                    render_cards(data_type, records, limit=15)
                else:
                    st.dataframe(to_df(data_type, records), width="stretch", hide_index=True)
            else:
                st.info("No matching records found.")
            if data_type == "papers" and records:
                with st.expander("Full Abstracts"):
                    for r in records[:20]:
                        st.markdown(f"**{r.title}** — *{r.journal}* ({r.pub_date})  \n[{r.paper_id}]({r.source_url})")
                        st.caption(r.abstract[:1200] or "No abstract available.")
            elif data_type == "drugs" and records:
                with st.expander("FDA label indications & warnings"):
                    for r in records[:20]:
                        st.markdown(f"**{r.name}** ({', '.join(r.brand_names[:3]) or 'generic'}) — sources: `{', '.join(r.sources)}`")
                        if r.boxed_warning:
                            st.warning(f"Boxed warning: {r.boxed_warning[:500]}")
                        st.caption(r.fda_indications[:1000] or "No OpenFDA label summary available.")


# ── TAB 2: SCRAPE URLS ───────────────────────────────────────────────────────
with tab_scrape:
    h1, h2 = st.columns([3, 1])
    h1.subheader("Collect from Web Pages")
    if h2.button("Load Sample URLs", width="stretch"):
        st.session_state["scrape_urls_box"] = DEMO_URLS

    st.caption(
        "Enter one URL per line. Each URL runs through robots.txt, HTTP, Playwright fallback, and official API enrichment."
    )

    urls_text = st.text_area(
        "URLs",
        height=130,
        key="scrape_urls_box",
        placeholder="https://www.cancer.gov/research/participate/clinical-trials-search",
    )
    c1, c2 = st.columns(2)
    alt_condition = c1.text_input("Fallback condition (used if a page is inaccessible)", "cancer")
    types = c2.multiselect("Data types", DATA_TYPES, default=list(DATA_TYPES), format_func=LABELS.get)

    if st.button("Run pipeline", type="primary"):
        urls = [u.strip() for u in urls_text.splitlines() if u.strip() and not u.strip().startswith("#")]
        if not urls:
            st.warning("Please enter at least one URL.")
        elif not types:
            st.warning("Please select at least one data type.")
        else:
            log_area = st.empty()
            progress = st.progress(0, text="Starting access pipeline...")
            with make_pipeline(log_area) as p:
                for i, u in enumerate(urls):
                    progress.progress(int((i / len(urls)) * 100), text=f"Processing {u}...")
                    with st.spinner(f"Processing {u}"):
                        r = p.collect_url(u, condition=alt_condition, data_types=types)
                    label_prefix = "OK" if r.success else "FAILED"
                    with st.expander(f"[{label_prefix}] {u}", expanded=True):
                        st.markdown(render_attempt_timeline(r.attempts), unsafe_allow_html=True)
                        for n in r.notes:
                            st.warning(n)
                        if r.page:
                            st.markdown(f"**Accessed via `{r.final_method.value}`** — {r.page.title}")
                            if r.page.description:
                                st.caption(r.page.description)
                            id_tags = []
                            for nid in r.page.nct_ids[:6]:
                                id_tags.append(f'<span class="tag accent">{nid}</span>')
                            for pid in r.page.pmids[:6]:
                                id_tags.append(f'<span class="tag info">PMID:{pid}</span>')
                            for dname in r.page.drug_names[:6]:
                                id_tags.append(f'<span class="tag ok">{dname}</span>')
                            if id_tags:
                                st.markdown(
                                    f'<div style="margin:0.45rem 0 0.7rem 0;">{" ".join(id_tags)}</div>',
                                    unsafe_allow_html=True,
                                )
                        if r.used_alternative_source:
                            st.info("Page inaccessible — retrieved structured records from official APIs.")
                        for t in types:
                            recs = getattr(r, t)
                            if recs:
                                st.markdown(f"**{LABELS[t]} ({len(recs)})**")
                                st.dataframe(to_df(t, recs), width="stretch", hide_index=True)
            progress.progress(100, text="Batch complete.")


# ── TAB 3: STORED DATA ───────────────────────────────────────────────────────
with tab_data:
    st.subheader("Stored Biomedical Records")
    top_l, top_r = st.columns([2, 1])
    dtype = top_l.radio("Dataset", DATA_TYPES, format_func=LABELS.get, horizontal=True, key="data_type_view")
    stored_view = top_r.radio("View", ["Dossier Cards", "Full Table"], horizontal=True, key="stored_view_mode")

    c1, c2 = st.columns([3, 1])
    q = c1.text_input("Filter (free text)", placeholder="Filter by title, drug, mutation, journal...")
    extra = {}
    if dtype == "trials":
        extra["status"] = c2.selectbox(
            "Status",
            ["", "RECRUITING", "NOT_YET_RECRUITING", "ACTIVE_NOT_RECRUITING", "COMPLETED", "TERMINATED", "UNKNOWN"],
        )

    rows = storage.get_records(dtype, search=q, **extra)
    df = to_df(dtype, rows)

    if df.empty:
        st.info("No records match this filter. Use 'Load Demo Dataset' in the sidebar to populate sample oncology records.")
    else:
        if stored_view == "Dossier Cards":
            render_cards(dtype, rows, limit=12)
            with st.expander(f"Inspect full table ({len(df)} rows)"):
                st.dataframe(df, width="stretch", hide_index=True)
        else:
            st.dataframe(df, width="stretch", hide_index=True)

        d1, d2 = st.columns(2)
        d1.download_button("Download CSV", df.to_csv(index=False), f"{dtype}.csv", "text/csv", width="stretch")
        d2.download_button(
            "Download JSON",
            json.dumps(rows, indent=2, ensure_ascii=False),
            f"{dtype}.json",
            "application/json",
            width="stretch",
        )

        st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
        ch1, ch2 = st.columns(2)
        if dtype == "trials":
            ch1.markdown("#### Trials by Status")
            ch1.altair_chart(donut_chart(df["status"], "Status"), width="stretch")
            ch2.markdown("#### Clinical Phases")
            ch2.altair_chart(bar_distribution(df["phases"], "Phase"), width="stretch")
        elif dtype == "papers":
            ch1.markdown("#### Publications Over Time")
            ch1.altair_chart(timeline_area_chart(df["pub_date"]), width="stretch")
            ch2.markdown("#### Source Distribution")
            ch2.altair_chart(donut_chart(df["source"], "Source"), width="stretch")
        else:
            ch1.markdown("#### Molecule Classes")
            ch1.altair_chart(donut_chart(df["molecule_type"], "Molecule Type"), width="stretch")
            ch2.markdown("#### Manufacturers")
            ch2.altair_chart(bar_distribution(df["manufacturer"], "Manufacturer"), width="stretch")

    st.divider()
    st.markdown("#### Scraped Pages")
    pages = storage.get_pages()
    if pages:
        pdf = to_df("pages", pages)
        st.dataframe(pdf, width="stretch", hide_index=True)
        p1, p2 = st.columns(2)
        p1.download_button("Download pages CSV", pdf.to_csv(index=False), "pages.csv", "text/csv", width="stretch")
        p2.download_button(
            "Download pages JSON",
            json.dumps(pages, indent=2, ensure_ascii=False),
            "pages.json",
            "application/json",
            width="stretch",
        )
    else:
        st.caption("No pages scraped yet.")


# ── TAB 4: ACCESS EVALUATION ─────────────────────────────────────────────────
with tab_eval:
    st.subheader("Empirical Access Evaluation")
    st.markdown(
        clean_html("""
        <div class="info-card" style="margin-bottom:1.15rem; border-left:3px solid #0F766E;">
            <div class="info-kicker">Research Question</div>
            <div style="color:#111827; font-size:0.98rem; line-height:1.5;">
                Does headless browser automation (Playwright) measurably improve access to oncology web portals over plain HTTP,
                and when should the system ethically fail over to official APIs?
            </div>
        </div>
        """),
        unsafe_allow_html=True,
    )

    stats = storage.access_stats()
    if stats:
        by_method = {s["method"]: s for s in stats}
        total_att = sum(s["attempts"] for s in stats)
        st.markdown(
            render_kpi_strip([
                {
                    "label": "Total Attempts",
                    "value": f"{total_att:,}",
                    "sub": "Logged across all tiers",
                    "color": "#475569",
                    "pct": 100,
                },
                {
                    "label": "Tier 1 · HTTP",
                    "value": f"{by_method['http']['success_rate']:.1f}%" if "http" in by_method else "–",
                    "sub": f"{by_method['http']['avg_ms']} ms avg latency" if "http" in by_method else "No data",
                    "color": "#475569",
                    "pct": int(by_method["http"]["success_rate"]) if "http" in by_method else 10,
                },
                {
                    "label": "Tier 2 · Browser",
                    "value": f"{by_method['browser']['success_rate']:.1f}%" if "browser" in by_method else "–",
                    "sub": f"{by_method['browser']['avg_ms']} ms avg latency" if "browser" in by_method else "No data",
                    "color": "#1D4ED8",
                    "pct": int(by_method["browser"]["success_rate"]) if "browser" in by_method else 10,
                },
                {
                    "label": "Tier 3 · Official API",
                    "value": f"{by_method['api']['success_rate']:.1f}%" if "api" in by_method else "–",
                    "sub": f"{by_method['api']['avg_ms']} ms avg latency" if "api" in by_method else "No data",
                    "color": "#0F766E",
                    "pct": int(by_method["api"]["success_rate"]) if "api" in by_method else 10,
                },
            ]),
            unsafe_allow_html=True,
        )

        sdf = pd.DataFrame(stats).set_index("method")
        e1, e2 = st.columns(2)
        e1.markdown("#### Success Rate by Tier (%)")
        e1.altair_chart(method_comparison_chart(sdf), width="stretch")
        e2.markdown("#### Average Response Latency (ms)")
        e2.altair_chart(latency_comparison_chart(sdf), width="stretch")

        with st.expander("Tier benchmark summary", expanded=False):
            st.dataframe(sdf, width="stretch")

    log = storage.get_access_log(500)
    if log:
        ldf = pd.DataFrame(log)
        st.markdown("#### Domain by Access Outcome")
        st.altair_chart(domain_status_heatmap(ldf), width="stretch")

        with st.expander("Domain outcome matrix & access audit log"):
            pivot = ldf.pivot_table(index="domain", columns="status", values="id", aggfunc="count", fill_value=0)
            st.dataframe(pivot, width="stretch")
            st.dataframe(ldf, width="stretch", hide_index=True)

        a1, a2 = st.columns(2)
        a1.download_button("Download access log CSV", ldf.to_csv(index=False), "access_log.csv", "text/csv", width="stretch")
        a2.download_button(
            "Download access log JSON",
            json.dumps(log, indent=2, ensure_ascii=False),
            "access_log.json",
            "application/json",
            width="stretch",
        )
    else:
        st.caption("No access attempts logged yet. Load the Demo Dataset or run a search/scrape to view telemetry.")
