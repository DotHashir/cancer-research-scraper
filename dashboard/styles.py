"""Editorial clinical design system — refined typography, Swiss grid, and subtle motion."""

from __future__ import annotations

import html
from typing import Any


def _esc(val: Any) -> str:
    return html.escape(str(val or ""))


def clean_html(markup: str) -> str:
    """Strip leading indentation on every line so Markdown never treats HTML as a code block."""
    return "\n".join(line.lstrip() for line in markup.splitlines() if line.strip())


def get_global_css(stage_mode: bool = False) -> str:
    """Return stylesheet with editorial serif/sans pairing, hairline surfaces, and tasteful motion."""
    scale_css = """
    .block-container { max-width: 1440px !important; padding-top: 1.5rem !important; }
    p, li, label, .stMarkdown { font-size: 1.06rem !important; }
    .masthead-title { font-size: 2.95rem !important; }
    .kpi-value { font-size: 2.35rem !important; }
    """ if stage_mode else """
    .block-container { max-width: 1320px !important; padding-top: 1.6rem !important; }
    """

    return clean_html(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Newsreader:ital,opsz,wght@0,6..72,500;0,6..72,600;1,6..72,400&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

:root {{
    --bg-canvas: #F8F7F4;
    --bg-surface: #FFFFFF;
    --bg-subtle: #F2F0EA;
    --ink-primary: #111827;
    --ink-secondary: #4B5563;
    --ink-muted: #6B7280;
    --border: #E5E3DC;
    --border-strong: #D1CEC4;
    --accent: #0F766E;
    --accent-soft: #F0FDFA;
    --accent-border: #99F6E4;
    --ok: #047857;
    --ok-bg: #ECFDF5;
    --warn: #B45309;
    --warn-bg: #FFFBEB;
    --danger: #B91C1C;
    --danger-bg: #FEF2F2;
    --info: #1D4ED8;
    --info-bg: #EFF6FF;
}}

.stApp {{
    background-color: var(--bg-canvas) !important;
    color: var(--ink-primary) !important;
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
}}

h1, h2, h3 {{
    font-family: 'Newsreader', Georgia, serif !important;
    color: var(--ink-primary) !important;
    letter-spacing: -0.02em;
    font-weight: 600 !important;
}}

h4 {{
    font-family: 'Plus Jakarta Sans', sans-serif !important;
    color: var(--ink-primary) !important;
    font-weight: 600 !important;
    letter-spacing: -0.01em;
}}

code, pre, .mono {{
    font-family: 'IBM Plex Mono', monospace !important;
}}

{scale_css}

/* Subtle, purposeful motion */
@keyframes slideReveal {{
    from {{ opacity: 0; transform: translateY(10px); }}
    to {{ opacity: 1; transform: translateY(0); }}
}}

@keyframes fillWidth {{
    from {{ width: 0%; }}
}}

@keyframes activeRing {{
    0% {{ box-shadow: 0 0 0 0 rgba(15, 118, 110, 0.28); }}
    70% {{ box-shadow: 0 0 0 8px rgba(15, 118, 110, 0); }}
    100% {{ box-shadow: 0 0 0 0 rgba(15, 118, 110, 0); }}
}}

@keyframes drawLine {{
    0% {{ transform: scaleX(0); transform-origin: left; }}
    100% {{ transform: scaleX(1); transform-origin: left; }}
}}

/* Sidebar */
section[data-testid="stSidebar"] {{
    background-color: #FFFFFF !important;
    border-right: 1px solid var(--border) !important;
}}

section[data-testid="stSidebar"] div[data-testid="stMetric"] {{
    background: var(--bg-canvas);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 0.6rem 0.85rem;
    margin-bottom: 0.45rem;
    transition: border-color 0.18s ease, transform 0.18s ease;
}}

section[data-testid="stSidebar"] div[data-testid="stMetric"]:hover {{
    border-color: var(--border-strong);
    transform: translateX(2px);
}}

div[data-testid="stMetricLabel"] {{
    color: var(--ink-muted) !important;
    font-size: 0.72rem !important;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    font-weight: 600 !important;
}}

div[data-testid="stMetricValue"] {{
    font-family: 'Plus Jakarta Sans', sans-serif !important;
    color: var(--ink-primary) !important;
    font-size: 1.45rem !important;
    font-weight: 700 !important;
}}

/* Clean underline tabs */
.stTabs [data-baseweb="tab-list"] {{
    gap: 1.5rem;
    border-bottom: 1px solid var(--border);
    background: transparent;
    padding-bottom: 0;
    margin-bottom: 1.5rem;
}}

.stTabs [data-baseweb="tab"] {{
    background: transparent !important;
    border: none !important;
    border-bottom: 2px solid transparent !important;
    border-radius: 0 !important;
    padding: 0.65rem 0.15rem !important;
    color: var(--ink-muted) !important;
    font-weight: 500 !important;
    font-size: 0.92rem !important;
    transition: color 0.16s ease, border-color 0.16s ease !important;
}}

.stTabs [data-baseweb="tab"]:hover {{
    color: var(--ink-primary) !important;
}}

.stTabs [aria-selected="true"] {{
    color: var(--accent) !important;
    font-weight: 600 !important;
    border-bottom: 2px solid var(--accent) !important;
}}

.stTabs [data-baseweb="tab-highlight"] {{
    display: none !important;
}}

/* Tactile buttons */
.stButton > button[kind="primary"] {{
    background-color: var(--accent) !important;
    color: #FFFFFF !important;
    border: 1px solid #0D645D !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    padding: 0.5rem 1.2rem !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08) !important;
    transition: background-color 0.16s ease, transform 0.16s ease, box-shadow 0.16s ease !important;
}}

.stButton > button[kind="primary"]:hover {{
    background-color: #115E59 !important;
    transform: translateY(-1px) !important;
    box-shadow: 0 4px 12px rgba(15, 118, 110, 0.18) !important;
}}

.stButton > button[kind="secondary"] {{
    background-color: #FFFFFF !important;
    color: var(--ink-primary) !important;
    border: 1px solid var(--border-strong) !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
    transition: border-color 0.16s ease, background-color 0.16s ease !important;
}}

.stButton > button[kind="secondary"]:hover {{
    border-color: var(--accent) !important;
    color: var(--accent) !important;
    background-color: var(--accent-soft) !important;
}}

/* Editorial Masthead */
.masthead {{
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.75rem 2rem;
    margin-bottom: 1.5rem;
    box-shadow: 0 1px 3px rgba(17, 24, 39, 0.03), 0 10px 28px -18px rgba(17, 24, 39, 0.12);
    animation: slideReveal 0.4s cubic-bezier(0.16, 1, 0.3, 1);
}}

.masthead-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.75rem;
    padding-bottom: 0.9rem;
    margin-bottom: 1rem;
    border-bottom: 1px solid var(--border);
}}

.masthead-org {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.74rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--accent);
}}

.status-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.9rem;
    align-items: center;
}}

.status-item {{
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.74rem;
    color: var(--ink-secondary);
}}

.dot {{
    width: 7px;
    height: 7px;
    border-radius: 50%;
    display: inline-block;
}}

.dot.ok {{ background: var(--ok); }}
.dot.warn {{ background: var(--warn); }}
.dot.accent {{ background: var(--accent); }}

.masthead-title {{
    font-family: 'Newsreader', Georgia, serif;
    font-size: 2.35rem;
    font-weight: 600;
    color: var(--ink-primary);
    line-height: 1.15;
    margin: 0 0 0.5rem 0;
    letter-spacing: -0.025em;
}}

.masthead-sub {{
    color: var(--ink-secondary);
    font-size: 0.96rem;
    line-height: 1.58;
    max-width: 780px;
    margin: 0;
}}

/* KPI Strip */
.kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 1rem;
    margin-bottom: 1.6rem;
}}

@media (max-width: 900px) {{
    .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}

.kpi-card {{
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1.15rem 1.25rem;
    box-shadow: 0 1px 2px rgba(17, 24, 39, 0.03);
    animation: slideReveal 0.42s cubic-bezier(0.16, 1, 0.3, 1) backwards;
    transition: border-color 0.18s ease, transform 0.18s ease, box-shadow 0.18s ease;
}}

.kpi-card:nth-child(2) {{ animation-delay: 0.05s; }}
.kpi-card:nth-child(3) {{ animation-delay: 0.10s; }}
.kpi-card:nth-child(4) {{ animation-delay: 0.15s; }}

.kpi-card:hover {{
    border-color: var(--border-strong);
    transform: translateY(-2px);
    box-shadow: 0 8px 20px -12px rgba(17, 24, 39, 0.15);
}}

.kpi-label {{
    font-size: 0.74rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--ink-muted);
    margin-bottom: 0.4rem;
}}

.kpi-value {{
    font-family: 'Newsreader', Georgia, serif;
    font-size: 2.05rem;
    font-weight: 600;
    color: var(--ink-primary);
    line-height: 1.1;
    margin-bottom: 0.3rem;
}}

.kpi-sub {{
    font-size: 0.8rem;
    color: var(--ink-secondary);
}}

.kpi-meter {{
    height: 4px;
    background: var(--bg-subtle);
    border-radius: 99px;
    margin-top: 0.75rem;
    overflow: hidden;
}}

.kpi-meter-fill {{
    height: 100%;
    border-radius: 99px;
    background: var(--accent-color, var(--accent));
    animation: fillWidth 0.85s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}}

/* Architectural Pipeline Flow */
.arch-frame {{
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.35rem 1.5rem;
    margin-bottom: 1.25rem;
    box-shadow: 0 1px 2px rgba(17, 24, 39, 0.03);
}}

.arch-head {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-bottom: 1.15rem;
}}

.arch-title {{
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 0.92rem;
    font-weight: 700;
    color: var(--ink-primary);
    letter-spacing: -0.01em;
}}

.arch-meta {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.75rem;
    color: var(--ink-muted);
}}

.arch-row {{
    display: flex;
    align-items: stretch;
    gap: 0.55rem;
    overflow-x: auto;
    padding-bottom: 0.25rem;
}}

.arch-step {{
    flex: 1 1 0;
    min-width: 155px;
    background: var(--bg-canvas);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 0.85rem 0.95rem;
    transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1);
}}

.arch-step.active {{
    background: var(--accent-soft);
    border-color: var(--accent);
    animation: activeRing 1.6s infinite;
}}

.arch-step.success {{
    background: var(--ok-bg);
    border-color: #6EE7B7;
}}

.arch-step.warn {{
    background: var(--warn-bg);
    border-color: #FCD34D;
}}

.arch-step.blocked {{
    background: var(--danger-bg);
    border-color: #FCA5A5;
}}

.arch-num {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.68rem;
    font-weight: 600;
    color: var(--ink-muted);
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin-bottom: 0.28rem;
}}

.arch-step.active .arch-num {{ color: var(--accent); }}
.arch-step.success .arch-num {{ color: var(--ok); }}
.arch-step.warn .arch-num {{ color: var(--warn); }}
.arch-step.blocked .arch-num {{ color: var(--danger); }}

.arch-name {{
    font-size: 0.9rem;
    font-weight: 700;
    color: var(--ink-primary);
    margin-bottom: 0.22rem;
}}

.arch-desc {{
    font-size: 0.76rem;
    color: var(--ink-secondary);
    line-height: 1.4;
}}

.arch-arrow {{
    display: flex;
    align-items: center;
    color: var(--border-strong);
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.85rem;
    user-select: none;
}}

/* Clean Monospace Trace Log */
.trace-log {{
    background: #18181B;
    color: #E4E4E7;
    border-radius: 10px;
    padding: 0.95rem 1.15rem;
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.79rem;
    line-height: 1.65;
    border: 1px solid #27272A;
}}

.trace-log-head {{
    font-size: 0.69rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #A1A1AA;
    border-bottom: 1px solid #27272A;
    padding-bottom: 0.45rem;
    margin-bottom: 0.55rem;
}}

/* Entity Dossier Cards */
.dossier {{
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1.1rem 1.25rem;
    margin-bottom: 0.8rem;
    animation: slideReveal 0.35s cubic-bezier(0.16, 1, 0.3, 1) backwards;
    transition: border-color 0.16s ease, box-shadow 0.16s ease;
}}

.dossier:hover {{
    border-color: var(--border-strong);
    box-shadow: 0 6px 18px -12px rgba(17, 24, 39, 0.14);
}}

.dossier-head {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 1rem;
    margin-bottom: 0.45rem;
}}

.dossier-title {{
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 0.98rem;
    font-weight: 700;
    color: var(--ink-primary);
    line-height: 1.38;
}}

.dossier-tags {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
    margin: 0.45rem 0 0.55rem 0;
}}

.tag {{
    display: inline-block;
    padding: 0.16rem 0.52rem;
    border-radius: 6px;
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.72rem;
    font-weight: 500;
    background: var(--bg-subtle);
    color: var(--ink-secondary);
    border: 1px solid var(--border);
}}

.tag.ok {{ background: var(--ok-bg); color: var(--ok); border-color: #A7F3D0; }}
.tag.warn {{ background: var(--warn-bg); color: var(--warn); border-color: #FDE68A; }}
.tag.danger {{ background: var(--danger-bg); color: var(--danger); border-color: #FECACA; }}
.tag.accent {{ background: var(--accent-soft); color: var(--accent); border-color: var(--accent-border); }}
.tag.info {{ background: var(--info-bg); color: var(--info); border-color: #BFDBFE; }}

.dossier-body {{
    font-size: 0.86rem;
    color: var(--ink-secondary);
    line-height: 1.55;
}}

.dossier-link {{
    color: var(--accent);
    text-decoration: none;
    font-weight: 600;
    font-size: 0.82rem;
}}

.dossier-link:hover {{
    text-decoration: underline;
}}

.boxed-warn {{
    margin-top: 0.6rem;
    padding: 0.55rem 0.75rem;
    border-radius: 8px;
    background: var(--danger-bg);
    border-left: 3px solid var(--danger);
    color: #991B1B;
    font-size: 0.8rem;
    line-height: 1.45;
}}

/* Editorial Info Card */
.info-card {{
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1.15rem 1.3rem;
    height: 100%;
    box-shadow: 0 1px 2px rgba(17, 24, 39, 0.02);
}}

.info-kicker {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.69rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--accent);
    margin-bottom: 0.35rem;
}}

.sidebar-brand {{
    padding-bottom: 0.85rem;
    margin-bottom: 0.85rem;
    border-bottom: 1px solid var(--border);
}}

.sidebar-brand-title {{
    font-family: 'Newsreader', Georgia, serif;
    font-size: 1.25rem;
    font-weight: 600;
    color: var(--ink-primary);
    line-height: 1.2;
}}

.sidebar-brand-sub {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.7rem;
    color: var(--ink-muted);
    margin-top: 0.25rem;
    letter-spacing: 0.03em;
}}
</style>
""")


def render_hero(total_records: int, enable_browser: bool, respect_robots: bool) -> str:
    """Clean editorial masthead with understated system telemetry."""
    browser_dot = "ok" if enable_browser else "warn"
    browser_txt = "Playwright: Enabled" if enable_browser else "Playwright: Disabled"
    robots_dot = "ok" if respect_robots else "warn"
    robots_txt = "robots.txt: Enforced" if respect_robots else "robots.txt: Bypassed"

    return clean_html(f"""
    <div class="masthead">
        <div class="masthead-top">
            <div class="masthead-org">Victreat Health Tech &middot; BESE-16 Software Engineering</div>
            <div class="status-row">
                <span class="status-item"><span class="dot {robots_dot}"></span>{robots_txt}</span>
                <span class="status-item"><span class="dot {browser_dot}"></span>{browser_txt}</span>
                <span class="status-item"><span class="dot accent"></span>{total_records:,} Indexed Records</span>
            </div>
        </div>
        <h1 class="masthead-title">Smart Web Automation for Cancer Research</h1>
        <p class="masthead-sub">
            A three-tier biomedical data collection platform combining plain HTTP extraction, headless Playwright rendering,
            per-domain circuit breakers, and structured fail-over across ClinicalTrials.gov, PubMed, Europe PMC, ChEMBL, and OpenFDA.
        </p>
    </div>
    """)


def render_kpi_strip(cards: list[dict[str, Any]]) -> str:
    """Render 4 crisp architectural KPI cards."""
    items = []
    for c in cards:
        pct = max(6, min(100, int(c.get("pct", 65))))
        items.append(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">{_esc(c['label'])}</div>
                <div class="kpi-value">{_esc(c['value'])}</div>
                <div class="kpi-sub">{_esc(c['sub'])}</div>
                <div class="kpi-meter">
                    <div class="kpi-meter-fill" style="width:{pct}%; --accent-color:{c['color']};"></div>
                </div>
            </div>
            """
        )
    return clean_html(f'<div class="kpi-grid">{"".join(items)}</div>')


def render_architecture_flow(
    node_states: dict[str, str] | None = None,
    subtitle: str = "Layered fallback & ethical guardrail topology",
) -> str:
    """Clean Swiss-grid 5-stage pipeline diagram."""
    states = node_states or {}

    def _cls(key: str) -> str:
        s = states.get(key, "")
        return f"arch-step {s}".strip()

    return clean_html(f"""
    <div class="arch-frame">
        <div class="arch-head">
            <div class="arch-title">Layered Access Pipeline</div>
            <div class="arch-meta">{_esc(subtitle)}</div>
        </div>
        <div class="arch-row">
            <div class="{_cls('guard')}">
                <div class="arch-num">01 / Policy</div>
                <div class="arch-name">robots.txt &amp; Circuit</div>
                <div class="arch-desc">Domain rate-limit, policy check &amp; 900s cooldown gate</div>
            </div>
            <div class="arch-arrow">&rarr;</div>
            <div class="{_cls('http')}">
                <div class="arch-num">02 / Tier 1</div>
                <div class="arch-name">Plain HTTP</div>
                <div class="arch-desc">Requests + JS-shell &amp; anti-bot classifier</div>
            </div>
            <div class="arch-arrow">&rarr;</div>
            <div class="{_cls('browser')}">
                <div class="arch-num">03 / Tier 2</div>
                <div class="arch-name">Playwright</div>
                <div class="arch-desc">Headless Chromium DOM rendering for SPAs</div>
            </div>
            <div class="arch-arrow">&rarr;</div>
            <div class="{_cls('api')}">
                <div class="arch-num">04 / Tier 3</div>
                <div class="arch-name">Biomedical APIs</div>
                <div class="arch-desc">ClinicalTrials, PubMed, Europe PMC, ChEMBL, OpenFDA</div>
            </div>
            <div class="arch-arrow">&rarr;</div>
            <div class="{_cls('store')}">
                <div class="arch-num">05 / Persist</div>
                <div class="arch-name">SQLite &amp; Audit</div>
                <div class="arch-desc">Normalized records, enriched IDs &amp; access telemetry</div>
            </div>
        </div>
    </div>
    """)


def render_terminal_log(lines: list[str], title: str = "Execution Trace") -> str:
    """Render a clean, understated dark-slate monospace trace box."""
    body = "<br>".join(_esc(line) for line in lines) if lines else "<span style='color:#71717A;'>Ready.</span>"
    return clean_html(f"""
    <div class="trace-log">
        <div class="trace-log-head">{_esc(title)}</div>
        <div>{body}</div>
    </div>
    """)


def status_tag_class(status: str) -> str:
    s = (status or "").upper()
    if s in {"OK", "RECRUITING", "COMPLETED", "APPROVED"}:
        return "ok"
    if s in {"NEEDS_JAVASCRIPT", "NOT_YET_RECRUITING", "ACTIVE_NOT_RECRUITING", "RATE_LIMITED", "TIMEOUT"}:
        return "warn"
    if s in {"CLOUDFLARE_CHALLENGE", "CAPTCHA", "BLOCKED", "TERMINATED", "ROBOTS_DISALLOWED", "SKIPPED_FAILING_DOMAIN", "ERROR"}:
        return "danger"
    return "accent"


def render_trial_card(rec: dict[str, Any]) -> str:
    status = rec.get("status", "UNKNOWN")
    phases = rec.get("phases") or []
    phase_str = ", ".join(phases) if isinstance(phases, list) else str(phases)
    conds = rec.get("conditions") or []
    cond_str = ", ".join(conds[:3]) if isinstance(conds, list) else str(conds)
    intervs = rec.get("interventions") or []
    interv_str = ", ".join(intervs[:3]) if isinstance(intervs, list) else str(intervs)
    enrollment = rec.get("enrollment") or "–"
    sponsor = rec.get("sponsor") or "Sponsor N/A"
    url = rec.get("source_url") or ""
    link = f'<a href="{_esc(url)}" target="_blank" class="dossier-link">View registry &rarr;</a>' if url else ""

    return clean_html(f"""
    <div class="dossier">
        <div class="dossier-head">
            <div class="dossier-title">{_esc(rec.get('title', 'Untitled Trial'))}</div>
            <span class="tag {status_tag_class(status)}">{_esc(status)}</span>
        </div>
        <div class="dossier-tags">
            <span class="tag accent">{_esc(rec.get('nct_id', ''))}</span>
            <span class="tag info">{_esc(phase_str or 'Phase N/A')}</span>
            <span class="tag">Enrollment: {enrollment}</span>
            <span class="tag">{_esc(sponsor)}</span>
        </div>
        <div class="dossier-body">
            <strong>Conditions:</strong> {_esc(cond_str or '–')} &nbsp;&middot;&nbsp;
            <strong>Interventions:</strong> {_esc(interv_str or '–')} &nbsp;&nbsp;{link}
        </div>
    </div>
    """)


def render_paper_card(rec: dict[str, Any]) -> str:
    authors = rec.get("authors") or []
    if isinstance(authors, list):
        author_str = ", ".join(authors[:4]) + (" et al." if len(authors) > 4 else "")
    else:
        author_str = str(authors)
    oa = rec.get("is_open_access")
    oa_tag = '<span class="tag ok">Open Access</span>' if oa else '<span class="tag">Subscription</span>'
    cited = rec.get("cited_by")
    cited_tag = f'<span class="tag warn">{cited:,} citations</span>' if cited else ""
    abstract = (rec.get("abstract") or "No abstract available.")[:320]
    url = rec.get("source_url") or ""
    link = f'<a href="{_esc(url)}" target="_blank" class="dossier-link">Read article &rarr;</a>' if url else ""

    return clean_html(f"""
    <div class="dossier">
        <div class="dossier-head">
            <div class="dossier-title">{_esc(rec.get('title', 'Untitled Paper'))}</div>
            {oa_tag}
        </div>
        <div class="dossier-tags">
            <span class="tag accent">{_esc(rec.get('paper_id', ''))}</span>
            <span class="tag info">{_esc(rec.get('journal', 'Journal N/A'))}</span>
            <span class="tag">{_esc(rec.get('pub_date', '–'))}</span>
            {cited_tag}
        </div>
        <div class="dossier-body">
            <div style="color:#374151; margin-bottom:0.3rem;"><strong>Authors:</strong> {_esc(author_str or '–')}</div>
            {_esc(abstract)}{"..." if len(rec.get("abstract") or "") > 320 else ""} &nbsp;{link}
        </div>
    </div>
    """)


def render_drug_card(rec: dict[str, Any]) -> str:
    brands = rec.get("brand_names") or []
    brand_str = ", ".join(brands[:3]) if isinstance(brands, list) else str(brands)
    mechs = rec.get("mechanisms") or []
    mech_str = ", ".join(mechs[:2]) if isinstance(mechs, list) else str(mechs)
    inds = rec.get("indications") or []
    ind_str = ", ".join(inds[:3]) if isinstance(inds, list) else str(inds)
    phase = rec.get("max_phase")
    phase_txt = f"Phase {int(phase)} · Approved" if phase and float(phase) >= 4 else f"Phase {phase or 'N/A'}"
    bw = rec.get("boxed_warning") or ""
    bw_html = (
        f'<div class="boxed-warn"><strong>FDA Boxed Warning:</strong> {_esc(bw[:240])}</div>'
        if bw else ""
    )

    return clean_html(f"""
    <div class="dossier">
        <div class="dossier-head">
            <div class="dossier-title">{_esc(rec.get('name', 'Drug'))} <span style="color:#6B7280; font-weight:500;">({_esc(brand_str or 'Generic')})</span></div>
            <span class="tag ok">{_esc(phase_txt)}</span>
        </div>
        <div class="dossier-tags">
            <span class="tag accent">{_esc(rec.get('molecule_type') or 'Small Molecule / Biologic')}</span>
            <span class="tag info">First Approval: {_esc(rec.get('first_approval') or '–')}</span>
            <span class="tag">{_esc(rec.get('manufacturer') or 'Various')}</span>
        </div>
        <div class="dossier-body">
            <strong>Mechanism:</strong> {_esc(mech_str or '–')} &nbsp;&middot;&nbsp;
            <strong>Indications:</strong> {_esc(ind_str or '–')}
            {bw_html}
        </div>
    </div>
    """)


def render_attempt_timeline(attempts: list[Any]) -> str:
    """Render clean horizontal step timeline for URL scraping attempts."""
    if not attempts:
        return ""
    blocks = []
    for idx, a in enumerate(attempts):
        method = a.method.value if hasattr(a.method, "value") else str(a.method)
        status = a.status.value if hasattr(a.status, "value") else str(a.status)
        tag_cls = status_tag_class(status)
        http_code = f"HTTP {a.http_status}" if getattr(a, "http_status", None) else "Browser / API"
        ms = getattr(a, "elapsed_ms", 0)
        detail = getattr(a, "detail", "") or ""
        blocks.append(
            f"""
            <div style="flex:1 1 200px; background:#F8F7F4; border:1px solid #E5E3DC; border-radius:10px; padding:0.75rem 0.9rem;">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.35rem;">
                    <span class="tag accent">0{idx + 1} &middot; {_esc(method.upper())}</span>
                    <span class="tag {tag_cls}">{_esc(status)}</span>
                </div>
                <div style="font-family:'IBM Plex Mono',monospace; font-size:0.75rem; color:#374151;">
                    {_esc(http_code)} &middot; {ms} ms
                </div>
                <div style="font-size:0.76rem; color:#6B7280; margin-top:0.25rem;">{_esc(detail[:110])}</div>
            </div>
            """
        )
    return clean_html(f'<div style="display:flex; flex-wrap:wrap; gap:0.65rem; margin:0.6rem 0 0.85rem 0;">{"".join(blocks)}</div>')
