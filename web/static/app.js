/* Victreat Oncology Research Platform — Interactive Client */

const state = {
  scenarios: {},
  repoType: 'trials',
  repoRecords: [],
  charts: { success: null, latency: null },
  animating: false,
};

const esc = (s) =>
  String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');

function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => t.classList.remove('show'), 3200);
}

function animateNumber(el, target, suffix = '') {
  const start = parseInt(el.dataset.val || '0', 10) || 0;
  const end = Number(target) || 0;
  el.dataset.val = String(end);
  const duration = 520;
  const t0 = performance.now();
  function frame(now) {
    const p = Math.min(1, (now - t0) / duration);
    const eased = 1 - Math.pow(1 - p, 3);
    const val = Math.round(start + (end - start) * eased);
    el.textContent = val.toLocaleString() + suffix;
    if (p < 1) requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}

function badgeClass(status) {
  const s = String(status || '').toUpperCase();
  if (['OK', 'RECRUITING', 'COMPLETED', 'APPROVED'].includes(s)) return 'ok';
  if (['NEEDS_JAVASCRIPT', 'ACTIVE_NOT_RECRUITING', 'NOT_YET_RECRUITING', 'RATE_LIMITED', 'TIMEOUT'].includes(s)) return 'warn';
  if (['CLOUDFLARE_CHALLENGE', 'CAPTCHA', 'BLOCKED', 'TERMINATED', 'ROBOTS_DISALLOWED', 'SKIPPED_FAILING_DOMAIN', 'ERROR'].includes(s)) return 'danger';
  return 'blue';
}

/* ── Navbar Dark -> Light + Top Scroll Progress Bar ─────────────────────── */
window.addEventListener('scroll', () => {
  const nav = document.getElementById('topNav');
  const hero = document.querySelector('.hero');
  const prog = document.getElementById('scrollProgress');
  if (nav && hero) {
    const threshold = hero.offsetHeight - 72;
    nav.classList.toggle('scrolled-light', window.scrollY > threshold);
  }
  if (prog) {
    const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    prog.style.width = `${Math.min(100, (window.scrollY / maxScroll) * 100)}%`;
  }
});

/* ── Scroll Reveal Observer ─────────────────────────────────────────────── */
const revealObserver = new IntersectionObserver(
  (entries) => {
    entries.forEach((e) => {
      if (e.isIntersecting) {
        e.target.classList.add('visible');
        revealObserver.unobserve(e.target);
      }
    });
  },
  { threshold: 0.12 }
);
document.querySelectorAll('.reveal').forEach((el) => revealObserver.observe(el));

/* ── Sliding Tab Rail ───────────────────────────────────────────────────── */
function positionSlider(activeBtn) {
  const slider = document.getElementById('consoleTabSlider');
  if (!slider || !activeBtn) return;
  slider.style.width = `${activeBtn.offsetWidth}px`;
  slider.style.transform = `translateX(${activeBtn.offsetLeft - 4}px)`;
}

function switchConsoleTab(tabId) {
  const rail = document.getElementById('consoleTabRail');
  const btns = rail.querySelectorAll('.tab-btn');
  let targetBtn = null;
  btns.forEach((b) => {
    const isMatch = b.dataset.tab === tabId;
    b.classList.toggle('active', isMatch);
    if (isMatch) targetBtn = b;
  });
  document.querySelectorAll('.tab-panel').forEach((p) => {
    p.classList.toggle('active', p.id === `panel-${tabId}`);
  });
  positionSlider(targetBtn);
  if (tabId === 'eval') loadEvaluation();
  if (tabId === 'repo') loadRepository();
}
window.switchConsoleTab = switchConsoleTab;

document.querySelectorAll('#consoleTabRail .tab-btn').forEach((btn) => {
  btn.addEventListener('click', () => switchConsoleTab(btn.dataset.tab));
});
window.addEventListener('resize', () => {
  const active = document.querySelector('#consoleTabRail .tab-btn.active');
  positionSlider(active);
});

/* ── Hero Embedded Pipeline Animation with Traveling Signal Connectors ──── */
async function animateHeroScenario(scenarioKey) {
  if (state.animating) return;
  const sc = state.scenarios[scenarioKey];
  if (!sc) return;
  state.animating = true;

  const nodes = document.querySelectorAll('#heroPipelineNodes .p-node');
  const conns = document.querySelectorAll('#heroPipelineNodes .p-connector');
  const bar = document.getElementById('stageProgressBar');
  const strip = document.getElementById('heroTraceStrip');
  const nodeOrder = ['guard', 'http', 'browser', 'api', 'store'];

  nodes.forEach((n) => n.classList.remove('active', 'success', 'warn', 'blocked'));
  conns.forEach((c) => c.classList.remove('flowing', 'done'));
  if (bar) bar.style.width = '0%';
  strip.innerHTML = '';

  const lines = [];
  for (let i = 0; i < sc.steps.length; i++) {
    const step = sc.steps[i];
    const activeIdx = nodeOrder.indexOf(step.node);
    nodes.forEach((n) => {
      n.classList.remove('active', 'success', 'warn', 'blocked');
      const st = step.states[n.dataset.node];
      if (st) n.classList.add(st);
    });
    conns.forEach((c, ci) => {
      c.classList.remove('flowing', 'done');
      if (ci < activeIdx) c.classList.add('done');
      if (ci === activeIdx && i < sc.steps.length - 1) c.classList.add('flowing');
    });
    if (bar) bar.style.width = `${Math.round(((i + 1) / sc.steps.length) * 100)}%`;
    lines.push(`<div class="trace-line">${esc(step.log)}</div>`);
    strip.innerHTML = lines.join('');
    strip.scrollTop = strip.scrollHeight;
    await new Promise((r) => setTimeout(r, 560));
  }
  conns.forEach((c) => {
    c.classList.remove('flowing');
    c.classList.add('done');
  });
  state.animating = false;
}

/* ── Case Study Cards & Choreographed Modal Transition ──────────────────── */
const CASE_ROUTES = [
  [{ label: 'Policy', cls: 'ok' }, { label: 'HTTP 200', cls: 'ok' }, { label: 'Enrich API', cls: 'ok' }],
  [{ label: 'HTTP SPA', cls: 'warn' }, { label: 'Playwright', cls: 'ok' }, { label: 'API v2', cls: 'ok' }],
  [{ label: 'Cloudflare 403', cls: 'danger' }, { label: 'Backoff', cls: 'danger' }, { label: 'Official APIs', cls: 'ok' }],
  [{ label: 'Circuit Open', cls: 'warn' }, { label: '0ms Skip', cls: 'ok' }, { label: 'Direct API', cls: 'ok' }],
];

function renderCaseStudies() {
  const grid = document.getElementById('caseStudyGrid');
  const entries = Object.entries(state.scenarios);
  grid.innerHTML = entries
    .map(([name, sc], idx) => {
      const cleanName = name.replace(/^\d+\s*·\s*/, '');
      const lastMetric = sc.steps?.[sc.steps.length - 1]?.metric || '';
      const route = (CASE_ROUTES[idx] || [])
        .map((r) => `<span class="route-pill ${r.cls}">${esc(r.label)}</span>`)
        .join('<span>&rarr;</span>');
      const chips = (sc.entities || [])
        .slice(0, 3)
        .map((e) => `<span class="badge">${esc(e)}</span>`)
        .join('');
      return `
        <article class="case-card" data-scenario="${esc(name)}">
          <div class="case-card-top">
            <div class="case-meta-left">
              <span class="case-index">CASE STUDY 0${idx + 1}</span>
              <span class="badge blue">${esc(lastMetric)}</span>
            </div>
            <span class="case-arrow">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 17 17 7M7 7h10v10"/></svg>
            </span>
          </div>
          <h3>${esc(cleanName)}</h3>
          <p>${esc(sc.summary)}</p>
          <div class="case-route">${route}</div>
          <div class="case-tags">${chips}</div>
        </article>
      `;
    })
    .join('');

  grid.querySelectorAll('.case-card').forEach((card) => {
    card.addEventListener('mousemove', (e) => {
      const rect = card.getBoundingClientRect();
      card.style.setProperty('--mx', `${e.clientX - rect.left}px`);
      card.style.setProperty('--my', `${e.clientY - rect.top}px`);
    });
    card.addEventListener('click', () => openScenarioModal(card.dataset.scenario));
  });
}

function openModal(kicker, title, bodyHtml) {
  document.getElementById('modalKicker').textContent = kicker;
  document.getElementById('modalTitle').textContent = title;
  document.getElementById('modalBody').innerHTML = bodyHtml;
  document.getElementById('detailModal').classList.add('open');
}

function closeModal() {
  document.getElementById('detailModal').classList.remove('open');
}

document.getElementById('modalCloseBtn').addEventListener('click', closeModal);
document.getElementById('detailModal').addEventListener('click', (e) => {
  if (e.target.id === 'detailModal') closeModal();
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') closeModal();
});

function openScenarioModal(name) {
  const sc = state.scenarios[name];
  if (!sc) return;
  const stepsHtml = sc.steps
    .map(
      (s, i) => `
      <div class="modal-step-row" style="animation-delay:${i * 70}ms;">
        <div class="mono" style="font-size:0.74rem; color:var(--blue); font-weight:600; min-width:56px;">STEP 0${i + 1}</div>
        <div style="flex:1;">
          <div class="mono" style="font-size:0.79rem; color:var(--ink);">${esc(s.log)}</div>
        </div>
        <div class="mono" style="font-size:0.73rem; color:var(--ink-muted); white-space:nowrap;">${esc(s.metric)}</div>
      </div>`
    )
    .join('');

  const entities = (sc.entities || []).map((e) => `<span class="badge blue">${esc(e)}</span>`).join(' ');

  openModal(
    'Pipeline Case Study',
    name.replace(/^\d+\s*·\s*/, ''),
    `
      <div style="margin-bottom:16px;">
        <span class="badge">TARGET URL</span>
        <code class="mono" style="margin-left:8px; font-size:0.82rem; color:var(--ink);">${esc(sc.url)}</code>
      </div>
      <p style="color:var(--ink-soft); font-size:0.93rem; margin-bottom:20px;">${esc(sc.summary)}</p>
      <div style="margin-bottom:18px;">${stepsHtml}</div>
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; padding-top:14px; border-top:1px solid var(--border);">
        <div style="display:flex; gap:6px; flex-wrap:wrap;">${entities}</div>
        <button class="btn btn-primary btn-sm" id="btnReplayInHero">Replay Live in Hero Stage</button>
      </div>
    `
  );

  document.getElementById('btnReplayInHero').addEventListener('click', () => {
    closeModal();
    document.getElementById('heroScenarioSelect').value = name;
    document.getElementById('top').scrollIntoView({ behavior: 'smooth' });
    setTimeout(() => animateHeroScenario(name), 450);
  });
}

/* ── Record Cards & Dossier Detail Modal ────────────────────────────────── */
function renderRecordCards(container, dtype, records) {
  if (!records || !records.length) {
    container.innerHTML = `<div style="grid-column:1/-1; padding:32px; text-align:center; color:var(--ink-muted); border:1px dashed var(--border-strong); border-radius:12px;">No records found. Click <strong>Populate Oncology Demo Data</strong> to load sample clinical datasets.</div>`;
    return;
  }

  container.innerHTML = records
    .slice(0, 16)
    .map((r, idx) => {
      if (dtype === 'trials') {
        const phases = Array.isArray(r.phases) ? r.phases.join(', ') : r.phases || 'Phase N/A';
        const conds = Array.isArray(r.conditions) ? r.conditions.slice(0, 2).join(', ') : r.conditions || '';
        return `
          <div class="record-card" data-idx="${idx}" style="animation-delay:${Math.min(idx, 8) * 45}ms;">
            <div class="record-card-head">
              <div class="record-title">${esc(r.title)}</div>
              <span class="badge ${badgeClass(r.status)}">${esc(r.status || 'UNKNOWN')}</span>
            </div>
            <div class="record-meta">
              <span class="badge blue">${esc(r.nct_id)}</span>
              <span class="badge">${esc(phases)}</span>
              ${r.enrollment ? `<span class="badge">n=${r.enrollment}</span>` : ''}
            </div>
            <div class="record-snippet">${esc(conds)} &middot; ${esc(r.sponsor || 'Sponsor N/A')}</div>
          </div>`;
      }
      if (dtype === 'papers') {
        const authors = Array.isArray(r.authors) ? r.authors.slice(0, 3).join(', ') : r.authors || '';
        return `
          <div class="record-card" data-idx="${idx}" style="animation-delay:${Math.min(idx, 8) * 45}ms;">
            <div class="record-card-head">
              <div class="record-title">${esc(r.title)}</div>
              <span class="badge ${r.is_open_access ? 'ok' : ''}">${r.is_open_access ? 'Open Access' : 'Subscription'}</span>
            </div>
            <div class="record-meta">
              <span class="badge blue">${esc(r.paper_id)}</span>
              <span class="badge">${esc(r.journal || 'Journal')}</span>
              <span class="badge">${esc(r.pub_date || '')}</span>
            </div>
            <div class="record-snippet">${esc(authors)} — ${esc((r.abstract || '').slice(0, 145))}...</div>
          </div>`;
      }
      const brands = Array.isArray(r.brand_names) ? r.brand_names.slice(0, 2).join(', ') : r.brand_names || '';
      const mechs = Array.isArray(r.mechanisms) ? r.mechanisms.slice(0, 1).join(', ') : r.mechanisms || '';
      return `
        <div class="record-card" data-idx="${idx}" style="animation-delay:${Math.min(idx, 8) * 45}ms;">
          <div class="record-card-head">
            <div class="record-title">${esc(r.name)} ${brands ? `<span style="color:var(--ink-muted); font-weight:500;">(${esc(brands)})</span>` : ''}</div>
            <span class="badge ok">Phase ${r.max_phase ? Math.round(r.max_phase) : 'N/A'}</span>
          </div>
          <div class="record-meta">
            <span class="badge blue">${esc(r.molecule_type || 'Oncology Agent')}</span>
            ${r.first_approval ? `<span class="badge">Approved ${esc(r.first_approval)}</span>` : ''}
            ${r.boxed_warning ? `<span class="badge danger">FDA Boxed Warning</span>` : ''}
          </div>
          <div class="record-snippet">${esc(mechs || r.fda_indications || '')}</div>
        </div>`;
    })
    .join('');

  container.querySelectorAll('.record-card').forEach((el) => {
    el.addEventListener('click', () => {
      const rec = records[Number(el.dataset.idx)];
      openRecordModal(dtype, rec);
    });
  });
}

function openRecordModal(dtype, r) {
  if (dtype === 'trials') {
    const listStr = (v) => (Array.isArray(v) ? v.join(', ') : v || '–');
    openModal(
      `Clinical Trial · ${r.nct_id}`,
      r.title,
      `
        <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:18px;">
          <span class="badge ${badgeClass(r.status)}">${esc(r.status)}</span>
          <span class="badge blue">${esc(listStr(r.phases))}</span>
          <span class="badge">Enrollment: ${esc(r.enrollment || '–')}</span>
          <span class="badge">${esc(r.start_date || '–')} → ${esc(r.completion_date || '–')}</span>
        </div>
        <div style="display:grid; gap:12px; font-size:0.88rem; color:var(--ink-soft);">
          <div><strong style="color:var(--ink);">Sponsor:</strong> ${esc(r.sponsor || '–')}</div>
          <div><strong style="color:var(--ink);">Conditions:</strong> ${esc(listStr(r.conditions))}</div>
          <div><strong style="color:var(--ink);">Interventions:</strong> ${esc(listStr(r.interventions))}</div>
          <div><strong style="color:var(--ink);">Countries:</strong> ${esc(listStr(r.countries))}</div>
        </div>
        ${r.source_url ? `<div style="margin-top:22px;"><a class="btn btn-primary btn-sm" href="${esc(r.source_url)}" target="_blank">Open ClinicalTrials.gov Registry →</a></div>` : ''}
      `
    );
  } else if (dtype === 'papers') {
    const authors = Array.isArray(r.authors) ? r.authors.join(', ') : r.authors || '–';
    openModal(
      `Research Paper · ${r.paper_id}`,
      r.title,
      `
        <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:16px;">
          <span class="badge blue">${esc(r.journal || 'Journal')}</span>
          <span class="badge">${esc(r.pub_date || '')}</span>
          ${r.cited_by ? `<span class="badge warn">${r.cited_by.toLocaleString()} citations</span>` : ''}
          <span class="badge ${r.is_open_access ? 'ok' : ''}">${r.is_open_access ? 'Open Access' : 'Subscription'}</span>
        </div>
        <div style="font-size:0.85rem; color:var(--ink-muted); margin-bottom:14px;"><strong style="color:var(--ink);">Authors:</strong> ${esc(authors)}</div>
        <p style="font-size:0.91rem; color:var(--ink-soft); line-height:1.68;">${esc(r.abstract || 'No abstract available.')}</p>
        ${r.source_url ? `<div style="margin-top:22px;"><a class="btn btn-primary btn-sm" href="${esc(r.source_url)}" target="_blank">Read Full Publication →</a></div>` : ''}
      `
    );
  } else {
    const listStr = (v) => (Array.isArray(v) ? v.join(', ') : v || '–');
    openModal(
      `Cancer Drug · ${r.chembl_id || 'ChEMBL + OpenFDA'}`,
      `${r.name} ${r.brand_names?.length ? `(${r.brand_names.join(', ')})` : ''}`,
      `
        <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:16px;">
          <span class="badge ok">Max Phase: ${esc(r.max_phase || '–')}</span>
          <span class="badge blue">${esc(r.molecule_type || '–')}</span>
          <span class="badge">First Approval: ${esc(r.first_approval || '–')}</span>
          <span class="badge">${esc(r.manufacturer || 'Various')}</span>
        </div>
        <div style="display:grid; gap:10px; font-size:0.88rem; color:var(--ink-soft);">
          <div><strong style="color:var(--ink);">Mechanism:</strong> ${esc(listStr(r.mechanisms))}</div>
          <div><strong style="color:var(--ink);">Indications:</strong> ${esc(listStr(r.indications))}</div>
          <div><strong style="color:var(--ink);">FDA Label Summary:</strong> ${esc(r.fda_indications || '–')}</div>
        </div>
        ${r.boxed_warning ? `<div style="margin-top:16px; padding:12px 14px; border-radius:10px; background:var(--crimson-soft); border-left:3px solid var(--crimson); color:#991B1B; font-size:0.83rem;"><strong>FDA Boxed Warning:</strong> ${esc(r.boxed_warning)}</div>` : ''}
        ${r.source_url ? `<div style="margin-top:20px;"><a class="btn btn-primary btn-sm" href="${esc(r.source_url)}" target="_blank">Open ChEMBL Record →</a></div>` : ''}
      `
    );
  }
}

/* ── API Loaders ────────────────────────────────────────────────────────── */
function updateHeroMetrics(counts, stats) {
  animateNumber(document.getElementById('metricTrials'), counts.trials || 0);
  animateNumber(document.getElementById('metricPapers'), counts.papers || 0);
  animateNumber(document.getElementById('metricDrugs'), counts.drugs || 0);
  const byM = Object.fromEntries((stats || []).map((s) => [s.method, s]));
  const totalAtt = (stats || []).reduce((acc, s) => acc + (s.attempts || 0), 0);
  const apiRate = byM.api ? Math.round(byM.api.success_rate) : 100;
  animateNumber(document.getElementById('metricApiRate'), apiRate, '%');
  document.getElementById('metricAttemptsSub').textContent = `${totalAtt} logged access attempts`;
}

async function loadSummary() {
  const res = await fetch('/api/summary');
  const data = await res.json();
  state.scenarios = data.scenarios || {};
  updateHeroMetrics(data.counts, data.stats);

  const sel = document.getElementById('heroScenarioSelect');
  sel.innerHTML = Object.keys(state.scenarios)
    .map((k) => `<option value="${esc(k)}">${esc(k)}</option>`)
    .join('');

  renderCaseStudies();
}

async function loadRepository() {
  const q = document.getElementById('repoFilterInput').value.trim();
  const res = await fetch(`/api/records/${state.repoType}?q=${encodeURIComponent(q)}`);
  const data = await res.json();
  state.repoRecords = data.records || [];
  renderRecordCards(document.getElementById('repoRecordList'), state.repoType, state.repoRecords);
}

async function loadEvaluation() {
  const res = await fetch('/api/logs?limit=150');
  const data = await res.json();
  const stats = data.stats || [];
  const logs = data.logs || [];

  const order = ['http', 'browser', 'api'];
  const byM = Object.fromEntries(stats.map((s) => [s.method, s]));
  const labels = order.filter((m) => byM[m]).map((m) => m.toUpperCase());
  const rates = order.filter((m) => byM[m]).map((m) => Number(byM[m].success_rate.toFixed(1)));
  const latencies = order.filter((m) => byM[m]).map((m) => byM[m].avg_ms);
  const colors = order
    .filter((m) => byM[m])
    .map((m) => (m === 'api' ? '#059669' : m === 'browser' ? '#2563EB' : '#475569'));

  if (window.Chart) {
    if (state.charts.success) state.charts.success.destroy();
    if (state.charts.latency) state.charts.latency.destroy();

    const baseOpts = {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, ticks: { font: { family: 'IBM Plex Mono', size: 11 } } },
        y: { grid: { color: '#E3E6EC' }, ticks: { font: { family: 'IBM Plex Mono', size: 11 } } },
      },
    };

    state.charts.success = new Chart(document.getElementById('chartSuccess'), {
      type: 'bar',
      data: { labels, datasets: [{ data: rates, backgroundColor: colors, borderRadius: 7, maxBarThickness: 54 }] },
      options: { ...baseOpts, scales: { ...baseOpts.scales, y: { ...baseOpts.scales.y, max: 100 } } },
    });

    state.charts.latency = new Chart(document.getElementById('chartLatency'), {
      type: 'bar',
      data: { labels, datasets: [{ data: latencies, backgroundColor: colors, borderRadius: 7, maxBarThickness: 54 }] },
      options: baseOpts,
    });
  }

  const wrap = document.getElementById('evalLogTableWrap');
  if (!logs.length) {
    wrap.innerHTML = `<div style="padding:24px; text-align:center; color:var(--ink-muted);">No access attempts logged yet.</div>`;
    return;
  }
  wrap.innerHTML = `
    <table class="data-table">
      <thead>
        <tr><th>Method</th><th>Domain</th><th>Classification</th><th>HTTP</th><th>Latency</th><th>Detail</th></tr>
      </thead>
      <tbody>
        ${logs
          .slice(0, 30)
          .map(
            (l) => `
          <tr>
            <td class="mono" style="font-weight:600;">${esc((l.method || '').toUpperCase())}</td>
            <td class="mono">${esc(l.domain)}</td>
            <td><span class="badge ${badgeClass(l.status)}">${esc(l.status)}</span></td>
            <td class="mono">${esc(l.http_status || '–')}</td>
            <td class="mono">${esc(l.elapsed_ms)} ms</td>
            <td style="color:var(--ink-soft);">${esc(l.detail || '')}</td>
          </tr>`
          )
          .join('')}
      </tbody>
    </table>`;
}

async function handleLoadDemo() {
  const res = await fetch('/api/demo/load', { method: 'POST' });
  const data = await res.json();
  updateHeroMetrics(data.counts, data.stats);
  await loadRepository();
  await loadEvaluation();
  showToast('Loaded authentic oncology trials, papers, drugs & telemetry.');
}

/* ── Event Bindings ─────────────────────────────────────────────────────── */
document.getElementById('btnLoadDemoTop').addEventListener('click', handleLoadDemo);
document.getElementById('btnLoadDemoConsole').addEventListener('click', handleLoadDemo);

document.getElementById('btnAnimateStage').addEventListener('click', () => {
  animateHeroScenario(document.getElementById('heroScenarioSelect').value);
});
document.getElementById('btnRunHeroFlow').addEventListener('click', () => {
  animateHeroScenario(document.getElementById('heroScenarioSelect').value);
});

document.querySelectorAll('.repo-type-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.repo-type-btn').forEach((b) => {
      b.classList.remove('btn-primary');
      b.classList.add('btn-outline');
    });
    btn.classList.remove('btn-outline');
    btn.classList.add('btn-primary');
    state.repoType = btn.dataset.dtype;
    loadRepository();
  });
});

let filterDebounce;
document.getElementById('repoFilterInput').addEventListener('input', () => {
  clearTimeout(filterDebounce);
  filterDebounce = setTimeout(loadRepository, 180);
});

document.getElementById('btnExportJson').addEventListener('click', () => {
  const blob = new Blob([JSON.stringify(state.repoRecords, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `${state.repoType}.json`;
  a.click();
});

document.querySelectorAll('.search-preset').forEach((btn) => {
  btn.addEventListener('click', () => {
    document.getElementById('searchType').value = btn.dataset.type;
    document.getElementById('searchCondition').value = btn.dataset.cond;
    document.getElementById('searchQuery').value = btn.dataset.q;
  });
});

document.getElementById('btnExecuteSearch').addEventListener('click', async () => {
  const btn = document.getElementById('btnExecuteSearch');
  const statusEl = document.getElementById('searchStatus');
  const dtype = document.getElementById('searchType').value;
  btn.disabled = true;
  btn.textContent = 'Querying APIs...';
  statusEl.textContent = 'Contacting official biomedical registry...';

  try {
    const res = await fetch('/api/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        type: dtype,
        condition: document.getElementById('searchCondition').value,
        query: document.getElementById('searchQuery').value,
        limit: 12,
        enable_browser: document.getElementById('chkBrowser').checked,
        respect_robots: document.getElementById('chkRobots').checked,
      }),
    });
    const data = await res.json();
    statusEl.textContent = `Retrieved and stored ${data.count} record(s).`;
    renderRecordCards(document.getElementById('searchResults'), dtype, data.records || []);
    if (data.counts) {
      const sumRes = await fetch('/api/summary');
      const sum = await sumRes.json();
      updateHeroMetrics(sum.counts, sum.stats);
    }
  } catch (err) {
    statusEl.textContent = `Search failed: ${err.message}`;
  } finally {
    btn.disabled = false;
    btn.textContent = 'Search Official APIs';
  }
});

document.getElementById('btnFillSampleUrls').addEventListener('click', () => {
  document.getElementById('scrapeUrlsInput').value = [
    'https://www.cancer.gov/about-cancer/treatment/clinical-trials/what-are-trials',
    'https://clinicaltrials.gov/study/NCT02819518',
    'https://en.wikipedia.org/wiki/Pembrolizumab',
  ].join('\n');
});

document.getElementById('btnRunScrape').addEventListener('click', async () => {
  const btn = document.getElementById('btnRunScrape');
  const out = document.getElementById('scrapeOutput');
  const urls = document.getElementById('scrapeUrlsInput').value.trim();
  if (!urls) {
    showToast('Please enter at least one URL.');
    return;
  }
  btn.disabled = true;
  btn.textContent = 'Running Pipeline...';
  out.innerHTML = `<div class="mono" style="font-size:0.8rem; color:var(--ink-muted);">Executing 3-tier access pipeline...</div>`;

  try {
    const res = await fetch('/api/scrape', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        urls,
        condition: document.getElementById('scrapeCondition').value,
        enable_browser: document.getElementById('chkBrowser').checked,
        respect_robots: document.getElementById('chkRobots').checked,
      }),
    });
    const data = await res.json();
    if (data.counts) updateHeroMetrics(data.counts, data.stats);

    out.innerHTML = (data.results || [])
      .map((r) => {
        const attempts = (r.attempts || [])
          .map(
            (a, i) => `
            <span class="badge ${badgeClass(a.status)}">0${i + 1} ${esc(a.method.toUpperCase())} · ${esc(a.status)} (${a.elapsed_ms}ms)</span>`
          )
          .join(' ');
        return `
          <div style="border:1px solid var(--border); border-radius:12px; padding:16px 18px; margin-bottom:12px; background:#FFFFFF;">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:12px; margin-bottom:8px;">
              <strong class="mono" style="font-size:0.82rem;">${esc(r.url)}</strong>
              <span class="badge ${r.success ? 'ok' : 'danger'}">${r.success ? 'SUCCESS' : 'FALLBACK'}</span>
            </div>
            <div style="display:flex; gap:6px; flex-wrap:wrap; margin-bottom:8px;">${attempts}</div>
            ${r.page ? `<div style="font-size:0.84rem; color:var(--ink-soft);">Extracted: <strong>${esc(r.page.title)}</strong> (${(r.trials || []).length} trials, ${(r.papers || []).length} papers, ${(r.drugs || []).length} drugs)</div>` : ''}
          </div>`;
      })
      .join('');
  } catch (err) {
    out.innerHTML = `<div class="badge danger">Error: ${esc(err.message)}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = 'Run Pipeline';
  }
});

/* ── Boot ───────────────────────────────────────────────────────────────── */
(async function boot() {
  const firstRepoBtn = document.querySelector('.repo-type-btn[data-dtype="trials"]');
  if (firstRepoBtn) {
    firstRepoBtn.classList.remove('btn-outline');
    firstRepoBtn.classList.add('btn-primary');
  }
  positionSlider(document.querySelector('#consoleTabRail .tab-btn.active'));
  await loadSummary();
  await loadRepository();
  setTimeout(() => {
    const firstKey = Object.keys(state.scenarios)[0];
    if (firstKey) animateHeroScenario(firstKey);
  }, 600);
})();
