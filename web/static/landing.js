/* Victreat Oncology — Landing Page Choreography & Live Specimen */

const landingState = {
  scenarios: {},
  animatingHero: false,
  currentFlowStage: 0,
};

const esc = (s) =>
  String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');

const prefersReducedMotion = () =>
  window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ── Scroll Progress Rail ───────────────────────────────────────────────── */
window.addEventListener(
  'scroll',
  () => {
    const rail = document.getElementById('scrollRail');
    if (!rail) return;
    const max = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    rail.style.width = `${Math.min(100, (window.scrollY / max) * 100)}%`;
  },
  { passive: true }
);

/* ── Animated Counter ───────────────────────────────────────────────────── */
function animateCount(el, target) {
  if (!el) return;
  const end = Number(target) || 0;
  if (prefersReducedMotion()) {
    el.textContent = end.toLocaleString();
    return;
  }
  const t0 = performance.now();
  const dur = 500;
  function tick(now) {
    const p = Math.min(1, (now - t0) / dur);
    const eased = 1 - Math.pow(1 - p, 3);
    el.textContent = Math.round(end * eased).toLocaleString();
    if (p < 1) requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
}

/* ── Scroll-Choreographed Extraction Flow Stages ────────────────────────── */
const FLOW_STAGES = [
  {
    filename: 'gate_00_policy.log',
    pill: 'Allowed · Circuit closed',
    pillClass: 'ok',
    title: 'Policy & rate-limit gate',
    stepTag: 'Stage 01 / 05',
    note: 'Honest User-Agent attached · robots.txt cached per domain',
    metric: '18 ms elapsed',
    progress: '20%',
    code: [
      `<span class="tok-muted"># Target URL queued for collection</span>`,
      `<span class="tok-key">URL</span>        https://clinicaltrials.gov/study/NCT02819518`,
      `<span class="tok-key">ROBOTS</span>     GET /robots.txt → <span class="tok-str">ALLOW</span>`,
      `<span class="tok-key">PACING</span>     domain_interval = <span class="tok-num">2.0s</span> (ready)`,
      `<span class="tok-key">CIRCUIT</span>    clinicaltrials.gov → <span class="tok-str">CLOSED</span> (0 failures)`,
      `<span class="tok-key">IDENTITY</span>   CancerResearchCollector/1.0 (Victreat BESE-16)`,
    ].join('\n'),
  },
  {
    filename: 'tier_01_http_response.html',
    pill: 'Needs JavaScript',
    pillClass: 'warn',
    title: 'Plain HTTP inspection',
    stepTag: 'Stage 02 / 05',
    note: 'Visible text < 400 chars triggers automatic Tier 2 escalation',
    metric: '260 ms elapsed',
    progress: '40%',
    code: [
      `<span class="tok-muted">&lt;!-- HTTP 200 OK · Raw response inspected --&gt;</span>`,
      `&lt;html lang="en"&gt;`,
      `  &lt;body&gt;`,
      `    &lt;app-root&gt;<span class="tok-muted">Loading ClinicalTrials.gov study...</span>&lt;/app-root&gt;`,
      `  &lt;/body&gt;`,
      `&lt;/html&gt;`,
      ``,
      `<span class="tok-key">DETECTOR</span>   visible_chars = <span class="tok-num">112</span> (&lt; 400 threshold)`,
      `<span class="tok-key">STATUS</span>     <span class="tok-num">NEEDS_JAVASCRIPT</span> → escalating to Playwright`,
    ].join('\n'),
  },
  {
    filename: 'tier_02_playwright_dom.txt',
    pill: 'DOM rendered · 19.4 KB',
    pillClass: 'ok',
    title: 'Headless Chromium extraction',
    stepTag: 'Stage 03 / 05',
    note: 'Entity extractor pulls NCT IDs, PMIDs, and oncology drugs',
    metric: '1,870 ms elapsed',
    progress: '60%',
    code: [
      `<span class="tok-muted">// Playwright Chromium · networkidle reached</span>`,
      `<span class="tok-key">VISIBLE_TEXT</span>  <span class="tok-num">19,400</span> characters extracted`,
      `<span class="tok-key">TITLE</span>         <span class="tok-str">"Study of Pembrolizumab (MK-3475) Plus Chemotherapy"</span>`,
      ``,
      `<span class="tok-muted">// Discovered biomedical entities</span>`,
      `<span class="tok-key">NCT_IDS</span>       [<span class="tok-str">"NCT02819518"</span>]`,
      `<span class="tok-key">DRUGS</span>         [<span class="tok-str">"Pembrolizumab"</span>, <span class="tok-str">"Paclitaxel"</span>, <span class="tok-str">"Carboplatin"</span>]`,
      `<span class="tok-key">CONDITIONS</span>    [<span class="tok-str">"Triple Negative Breast Neoplasms"</span>]`,
    ].join('\n'),
  },
  {
    filename: 'tier_03_ctgov_v2.json',
    pill: 'API v2 enriched',
    pillClass: 'ok',
    title: 'Structured biomedical registry',
    stepTag: 'Stage 04 / 05',
    note: 'Official registry record replaces brittle HTML scraping',
    metric: '370 ms elapsed',
    progress: '80%',
    code: [
      `{`,
      `  <span class="tok-key">"nct_id"</span>: <span class="tok-str">"NCT02819518"</span>,`,
      `  <span class="tok-key">"title"</span>: <span class="tok-str">"KEYNOTE-355: Pembrolizumab + Chemo in TNBC"</span>,`,
      `  <span class="tok-key">"status"</span>: <span class="tok-str">"COMPLETED"</span>,`,
      `  <span class="tok-key">"phases"</span>: [<span class="tok-str">"PHASE3"</span>],`,
      `  <span class="tok-key">"enrollment"</span>: <span class="tok-num">847</span>,`,
      `  <span class="tok-key">"sponsor"</span>: <span class="tok-str">"Merck Sharp &amp; Dohme LLC"</span>,`,
      `  <span class="tok-key">"source"</span>: <span class="tok-str">"clinicaltrials.gov/api/v2"</span>`,
      `}`,
    ].join('\n'),
  },
  {
    filename: 'sqlite_research_db.sql',
    pill: 'Persisted · Audited',
    pillClass: 'ok',
    title: 'Normalized repository & audit log',
    stepTag: 'Stage 05 / 05',
    note: 'Ready for filtering, evaluation charts, and CSV/JSON export',
    metric: '2.58 s total',
    progress: '100%',
    code: [
      `<span class="tok-muted">-- Written to data/research.db</span>`,
      `<span class="tok-key">UPSERT</span> trials       → <span class="tok-str">NCT02819518</span> (1 row)`,
      `<span class="tok-key">UPSERT</span> pages        → <span class="tok-str">clinicaltrials.gov/study/NCT02819518</span>`,
      `<span class="tok-key">INSERT</span> access_log   → <span class="tok-num">http</span>: needs_javascript (260 ms)`,
      `<span class="tok-key">INSERT</span> access_log   → <span class="tok-str">browser</span>: ok (1870 ms)`,
      `<span class="tok-key">INSERT</span> access_log   → <span class="tok-str">api</span>: ok (370 ms)`,
    ].join('\n'),
  },
];

function renderFlowStage(idx) {
  const clamped = Math.max(0, Math.min(FLOW_STAGES.length - 1, idx));
  if (clamped === landingState.currentFlowStage && document.getElementById('inspectorCode')?.innerHTML) {
    return;
  }
  landingState.currentFlowStage = clamped;
  const st = FLOW_STAGES[clamped];

  document.querySelectorAll('#flowSteps .flow-step').forEach((btn, i) => {
    const active = i === clamped;
    btn.classList.toggle('is-current', active);
    btn.setAttribute('aria-selected', String(active));
  });

  const fn = document.getElementById('inspectorFilename');
  const pill = document.getElementById('inspectorPill');
  const title = document.getElementById('inspectorTitle');
  const tag = document.getElementById('inspectorStepTag');
  const code = document.getElementById('inspectorCode');
  const note = document.getElementById('inspectorNote');
  const metric = document.getElementById('inspectorMetric');
  const prog = document.getElementById('inspectorProgress');

  if (fn) fn.textContent = st.filename;
  if (pill) {
    pill.textContent = st.pill;
    pill.className = `status-tag ${st.pillClass}`;
  }
  if (title) title.textContent = st.title;
  if (tag) tag.textContent = st.stepTag;
  if (note) note.textContent = st.note;
  if (metric) metric.textContent = st.metric;
  if (prog) prog.style.width = st.progress;

  if (code) {
    code.innerHTML = st.code;
    if (window.gsap && !prefersReducedMotion()) {
      window.gsap.fromTo(code, { opacity: 0.35, y: 6 }, { opacity: 1, y: 0, duration: 0.28, ease: 'power2.out' });
    }
  }
}

/* ── Hero Live Specimen Animation ───────────────────────────────────────── */
function formatSpecimenJson(sc, stepIdx) {
  const step = sc.steps[stepIdx] || sc.steps[sc.steps.length - 1];
  const entities = (sc.entities || []).map((e) => `<span class="tok-str">"${esc(e)}"</span>`).join(', ');
  const statesEntries = Object.entries(step.states || {})
    .map(([k, v]) => `    <span class="tok-key">"${esc(k)}"</span>: <span class="tok-str">"${esc(v)}"</span>`)
    .join(',\n');

  return [
    `{`,
    `  <span class="tok-key">"stage"</span>: <span class="tok-str">"${esc(step.node)}"</span>,`,
    `  <span class="tok-key">"metric"</span>: <span class="tok-num">"${esc(step.metric)}"</span>,`,
    `  <span class="tok-key">"tier_states"</span>: {`,
    statesEntries,
    `  },`,
    `  <span class="tok-key">"extracted_entities"</span>: [${entities}]`,
    `}`,
  ].join('\n');
}

async function runHeroSpecimen(scenarioKey) {
  const sc = landingState.scenarios[scenarioKey];
  if (!sc || landingState.animatingHero) return;
  landingState.animatingHero = true;

  const urlEl = document.getElementById('specimenUrl');
  const badgeEl = document.getElementById('specimenStatusBadge');
  const outEl = document.getElementById('specimenOutput');
  const logEl = document.getElementById('specimenLogLine');
  const latEl = document.getElementById('specimenLatency');
  const chips = document.querySelectorAll('#specimenTiers .tier-chip');

  if (urlEl) urlEl.textContent = sc.url;
  if (badgeEl) {
    badgeEl.textContent = 'Running';
    badgeEl.className = 'status-tag accent';
  }

  for (let i = 0; i < sc.steps.length; i++) {
    const step = sc.steps[i];
    chips.forEach((chip) => {
      chip.classList.remove('is-active', 'is-ok', 'is-warn', 'is-blocked');
      const st = step.states?.[chip.dataset.tier];
      if (st === 'active') chip.classList.add('is-active');
      else if (st === 'success') chip.classList.add('is-ok');
      else if (st === 'warn') chip.classList.add('is-warn');
      else if (st === 'blocked') chip.classList.add('is-blocked');
    });

    if (outEl) outEl.innerHTML = formatSpecimenJson(sc, i);
    if (logEl) logEl.textContent = step.log.replace(/^\[[^\]]+\]\s*/, '');
    if (latEl) latEl.textContent = step.metric || '';

    if (prefersReducedMotion()) break;
    await new Promise((r) => setTimeout(r, 520));
  }

  if (badgeEl) {
    badgeEl.textContent = 'Resolved';
    badgeEl.className = 'status-tag ok';
  }
  landingState.animatingHero = false;
}

/* ── Case Study Cards & Slide-Over Dossier ──────────────────────────────── */
const CASE_ROUTES = [
  [{ label: 'Policy OK', cls: 'ok' }, { label: 'HTTP 200', cls: 'ok' }, { label: 'API enrich', cls: 'ok' }],
  [{ label: 'HTTP SPA', cls: 'warn' }, { label: 'Playwright DOM', cls: 'ok' }, { label: 'API v2', cls: 'ok' }],
  [{ label: 'Cloudflare 403', cls: 'danger' }, { label: 'Ethical backoff', cls: 'danger' }, { label: 'Official APIs', cls: 'ok' }],
  [{ label: 'Circuit open', cls: 'warn' }, { label: '0 ms skip', cls: 'ok' }, { label: 'Direct API', cls: 'ok' }],
];

function openCaseDrawer(name) {
  const sc = landingState.scenarios[name];
  if (!sc) return;
  const cleanTitle = name.replace(/^\d+\s*·\s*/, '');
  document.getElementById('drawerKicker').textContent = 'Pipeline case study';
  document.getElementById('drawerTitle').textContent = cleanTitle;

  const stepsHtml = (sc.steps || [])
    .map(
      (s, i) => `
      <div class="trace-row">
        <span style="color:var(--accent); font-weight:500;">Step 0${i + 1}</span>
        <span style="color:var(--ink);">${esc(s.log)}</span>
        <span style="color:var(--ink-muted); white-space:nowrap;">${esc(s.metric)}</span>
      </div>`
    )
    .join('');

  const entities = (sc.entities || [])
    .map((e) => `<span class="status-tag">${esc(e)}</span>`)
    .join('');

  document.getElementById('drawerBody').innerHTML = `
    <div style="margin-bottom:16px;">
      <div class="mono" style="font-size:12px; color:var(--ink-muted); margin-bottom:4px;">Target URL</div>
      <div class="mono" style="font-size:13px; color:var(--ink); word-break:break-all;">${esc(sc.url)}</div>
    </div>
    <p style="font-size:14px; color:var(--ink-secondary); line-height:1.6; margin-bottom:20px;">${esc(sc.summary)}</p>
    <div style="margin-bottom:20px; border-top:1px solid var(--hairline);">${stepsHtml}</div>
    <div style="display:flex; gap:6px; flex-wrap:wrap; margin-bottom:24px;">${entities}</div>
    <div style="display:flex; gap:10px; flex-wrap:wrap;">
      <a class="btn btn-accent btn-sm" href="/workspace?tab=scrape&url=${encodeURIComponent(sc.url)}">Test URL in workspace</a>
      <button class="btn btn-secondary btn-sm" id="btnReplayFromDrawer">Replay in hero specimen</button>
    </div>
  `;

  document.getElementById('caseDrawer').classList.add('open');

  const replayBtn = document.getElementById('btnReplayFromDrawer');
  if (replayBtn) {
    replayBtn.addEventListener('click', () => {
      closeCaseDrawer();
      const sel = document.getElementById('heroScenarioSelect');
      if (sel) sel.value = name;
      window.scrollTo({ top: 0, behavior: 'smooth' });
      setTimeout(() => runHeroSpecimen(name), 400);
    });
  }
}

function closeCaseDrawer() {
  document.getElementById('caseDrawer')?.classList.remove('open');
}

function renderCaseStudies() {
  const grid = document.getElementById('caseGrid');
  if (!grid) return;
  const entries = Object.entries(landingState.scenarios);

  grid.innerHTML = entries
    .map(([name, sc], idx) => {
      const cleanName = name.replace(/^\d+\s*·\s*/, '');
      const lastMetric = sc.steps?.[sc.steps.length - 1]?.metric || '';
      const route = (CASE_ROUTES[idx] || [])
        .map((r) => `<span class="status-tag ${r.cls}">${esc(r.label)}</span>`)
        .join('<span class="route-arrow">&rarr;</span>');

      return `
        <article class="case-card reveal-block" data-scenario="${esc(name)}" tabindex="0" role="button">
          <div class="case-top">
            <span class="fig-tag">Case 0${idx + 1}</span>
            <div style="display:flex; align-items:center; gap:8px;">
              <span class="mono" style="font-size:12px; color:var(--ink-muted);">${esc(lastMetric)}</span>
              <span class="case-arrow" aria-hidden="true">
                <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M7 17 17 7M7 7h10v10"/>
                </svg>
              </span>
            </div>
          </div>
          <h3 class="case-title">${esc(cleanName)}</h3>
          <p class="case-summary">${esc(sc.summary)}</p>
          <div class="case-route">${route}</div>
        </article>
      `;
    })
    .join('');

  grid.querySelectorAll('.case-card').forEach((card) => {
    card.addEventListener('click', () => openCaseDrawer(card.dataset.scenario));
    card.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        openCaseDrawer(card.dataset.scenario);
      }
    });
  });
}

/* ── GSAP Scroll Choreography ───────────────────────────────────────────── */
function initGsapChoreography() {
  if (!window.gsap || !window.ScrollTrigger || prefersReducedMotion()) return;
  const { gsap, ScrollTrigger } = window;
  gsap.registerPlugin(ScrollTrigger);

  // Subtle load entrance for hero elements (single entrance, short rise)
  gsap.from('.hero-enter', {
    opacity: 0,
    y: 12,
    duration: 0.45,
    stagger: 0.055,
    ease: 'power2.out',
    clearProps: 'transform,opacity',
  });

  // Desktop pinned scroll choreography for the 5-stage DOM-to-JSON flow
  const mm = gsap.matchMedia();
  mm.add('(min-width: 1081px)', () => {
    ScrollTrigger.create({
      trigger: '#flow',
      start: 'top top',
      end: '+=180%',
      pin: '#flowPinned',
      scrub: 0.6,
      onUpdate: (self) => {
        const idx = Math.min(FLOW_STAGES.length - 1, Math.floor(self.progress * FLOW_STAGES.length));
        renderFlowStage(idx);
      },
    });
  });

  // Subtle editorial scroll reveals for sections below (one-shot, crisp opacity)
  gsap.utils.toArray('.reveal-block').forEach((el) => {
    gsap.fromTo(
      el,
      { opacity: 0, y: 14 },
      {
        opacity: 1,
        y: 0,
        duration: 0.38,
        ease: 'power2.out',
        clearProps: 'transform,opacity',
        scrollTrigger: {
          trigger: el,
          start: 'top 95%',
          once: true,
        },
      }
    );
  });
  ScrollTrigger.refresh();
}

/* ── Boot ───────────────────────────────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', async () => {
  // Initial flow stage render
  renderFlowStage(0);

  // Clickable flow steps
  document.querySelectorAll('#flowSteps .flow-step').forEach((btn) => {
    btn.addEventListener('click', () => renderFlowStage(Number(btn.dataset.stage)));
  });

  // Drawer close controls
  document.getElementById('drawerCloseBtn')?.addEventListener('click', closeCaseDrawer);
  document.getElementById('caseDrawer')?.addEventListener('click', (e) => {
    if (e.target.id === 'caseDrawer') closeCaseDrawer();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeCaseDrawer();
  });

  // Fetch live summary & scenarios
  try {
    const res = await fetch('/api/summary', { cache: 'no-store' });
    const data = await res.json();
    landingState.scenarios = data.scenarios || {};
    animateCount(document.getElementById('heroCountTrials'), data.counts?.trials || 0);
    animateCount(document.getElementById('heroCountPapers'), data.counts?.papers || 0);
    animateCount(document.getElementById('heroCountDrugs'), data.counts?.drugs || 0);

    const apiStat = (data.stats || []).find((s) => s.method === 'api');
    const rateEl = document.getElementById('heroApiRate');
    if (rateEl) {
      if (apiStat && apiStat.attempts > 0) {
        const val = Number(apiStat.success_rate);
        rateEl.textContent = `${val.toFixed(val % 1 === 0 ? 0 : 1)}%`;
      } else {
        rateEl.textContent = '—';
      }
    }

    const sel = document.getElementById('heroScenarioSelect');
    const keys = Object.keys(landingState.scenarios);
    if (sel) {
      sel.innerHTML = keys
        .map((k) => `<option value="${esc(k)}">${esc(k.replace(/^\d+\s*·\s*/, ''))}</option>`)
        .join('');
      sel.addEventListener('change', () => runHeroSpecimen(sel.value));
    }

    document.getElementById('btnReplayHero')?.addEventListener('click', () => {
      if (sel?.value) runHeroSpecimen(sel.value);
    });

    renderCaseStudies();
    initGsapChoreography();

    if (keys.length) {
      setTimeout(() => runHeroSpecimen(keys[0]), 450);
    }
  } catch (err) {
    console.error('Failed to load landing summary:', err);
    initGsapChoreography();
  }
});
