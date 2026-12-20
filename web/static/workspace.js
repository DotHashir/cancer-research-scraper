/* Victreat Oncology — Working Research Workspace Client */

const ws = {
  view: 'repo',
  repoType: 'trials',
  repoRecords: [],
  logs: [],
  logFilter: '',
  stats: [],
  chartSuccess: null,
  dossierCurrent: null,
  dossierHistory: [],
  relatedReqSeq: 0,
};

const esc = (s) =>
  String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');

function showToast(msg) {
  const el = document.getElementById('toast');
  if (!el) return;
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.remove('show'), 3200);
}

function statusClass(status) {
  const s = String(status || '').toUpperCase();
  if (['OK', 'RECRUITING', 'COMPLETED', 'APPROVED'].includes(s)) return 'ok';
  if (['NEEDS_JAVASCRIPT', 'ACTIVE_NOT_RECRUITING', 'NOT_YET_RECRUITING', 'RATE_LIMITED', 'TIMEOUT'].includes(s)) return 'warn';
  if (['CLOUDFLARE_CHALLENGE', 'CAPTCHA', 'BLOCKED', 'TERMINATED', 'ROBOTS_DISALLOWED', 'SKIPPED_FAILING_DOMAIN', 'ERROR'].includes(s)) return 'danger';
  return '';
}

/* ── View Switching ─────────────────────────────────────────────────────── */
const VIEW_TITLES = {
  repo: 'Repository',
  search: 'Live API search',
  scrape: 'Scrape URLs',
  eval: 'Access evaluation',
};

function switchView(viewId) {
  ws.view = VIEW_TITLES[viewId] ? viewId : 'repo';
  document.getElementById('topbarViewTitle').textContent = VIEW_TITLES[ws.view];

  document.querySelectorAll('#sidebarNav .sidebar-item').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.view === ws.view);
  });

  document.querySelectorAll('.view-panel').forEach((p) => {
    p.classList.toggle('active', p.id === `view-${ws.view}`);
  });

  // Update topbar export links to match active table
  const exportGroup = document.getElementById('topbarExportGroup');
  if (exportGroup) {
    if (ws.view === 'repo' || ws.view === 'eval') {
      exportGroup.style.display = 'flex';
      const table = ws.view === 'eval' ? 'access_log' : ws.repoType;
      document.getElementById('btnTopExportCsv').href = `/api/export/${table}?format=csv`;
      document.getElementById('btnTopExportJson').href = `/api/export/${table}?format=json`;
    } else {
      exportGroup.style.display = 'none';
    }
  }

  const hint = document.getElementById('topbarShortcutHint');
  if (hint) hint.style.display = ws.view === 'repo' ? 'inline-flex' : 'none';

  document.getElementById('appSidebar')?.classList.remove('open');
  document.getElementById('sidebarBackdrop')?.classList.remove('open');

  if (ws.view === 'repo') loadRepository();
  if (ws.view === 'eval') loadEvaluation();
}

/* ── Stage Scrape Presets ───────────────────────────────────────────────── */
const SCRAPE_PRESETS = {
  tier1: {
    label: 'Tier 1 · Static page (Wikipedia)',
    condition: 'breast cancer',
    urls: ['https://en.wikipedia.org/wiki/Pembrolizumab'],
  },
  tier2: {
    label: 'Tier 2 · JS SPA (ClinicalTrials.gov)',
    condition: 'breast cancer',
    urls: ['https://clinicaltrials.gov/study/NCT02819518'],
  },
  tier3: {
    label: 'Tier 3 · API fail-over (KEYNOTE-355)',
    condition: 'breast cancer',
    urls: ['https://www.example.org/research/KEYNOTE-355'],
  },
  batch: {
    label: 'Full 3-tier stage batch',
    condition: 'breast cancer',
    urls: [
      'https://en.wikipedia.org/wiki/Pembrolizumab',
      'https://clinicaltrials.gov/study/NCT02819518',
      'https://www.example.org/research/KEYNOTE-355',
    ],
  },
};

/* ── Summary & Stats ────────────────────────────────────────────────────── */
function applySummary(counts, stats) {
  const c = counts || {};
  const st = stats || [];
  ws.stats = st;

  const trials = c.trials || 0;
  const papers = c.papers || 0;
  const drugs = c.drugs || 0;
  const pages = c.pages || 0;

  document.getElementById('statTrials').textContent = trials.toLocaleString();
  document.getElementById('statPapers').textContent = papers.toLocaleString();
  document.getElementById('statDrugs').textContent = drugs.toLocaleString();

  const setTabCount = (id, n) => {
    const el = document.getElementById(id);
    if (el) el.textContent = n > 0 ? String(n) : '';
  };
  setTabCount('tabCountTrials', trials);
  setTabCount('tabCountPapers', papers);
  setTabCount('tabCountDrugs', drugs);
  setTabCount('tabCountPages', pages);

  const totalRecords = trials + papers + drugs;
  document.getElementById('navCountRepo').textContent = totalRecords.toLocaleString();

  const byM = Object.fromEntries(st.map((s) => [s.method, s]));
  const totalAttempts = st.reduce((acc, s) => acc + (s.attempts || 0), 0);
  const apiStat = byM.api;
  const apiRateText = apiStat && apiStat.attempts > 0
    ? `${Number(apiStat.success_rate).toFixed(apiStat.success_rate % 1 === 0 ? 0 : 1)}%`
    : '—';

  document.getElementById('statApiRate').textContent = apiRateText;
  document.getElementById('statAttemptsMeta').textContent = `${totalAttempts.toLocaleString()} logged attempts`;
  document.getElementById('navCountLogs').textContent = totalAttempts.toLocaleString();
}

async function loadSummary() {
  const res = await fetch('/api/summary', { cache: 'no-store' });
  const data = await res.json();
  applySummary(data.counts, data.stats);
  if (data.config) {
    document.getElementById('chkBrowser').checked = Boolean(data.config.enable_browser);
    document.getElementById('chkRobots').checked = Boolean(data.config.respect_robots_txt);
  }
}

/* ── Record Tables & Slide-Over Dossier ─────────────────────────────────── */
function openDossier(kicker, title, html) {
  document.getElementById('recDrawerKicker').textContent = kicker;
  document.getElementById('recDrawerTitle').textContent = title;
  document.getElementById('recDrawerBody').innerHTML = html;
  document.getElementById('recordDrawer').classList.add('open');
}

function closeDossier() {
  document.getElementById('recordDrawer')?.classList.remove('open');
  ws.dossierCurrent = null;
  ws.dossierHistory = [];
  const backBtn = document.getElementById('recDrawerBack');
  if (backBtn) backBtn.style.display = 'none';
}

function recordPrimaryId(dtype, r) {
  if (dtype === 'trials') return r.nct_id || '';
  if (dtype === 'papers') return r.paper_id || '';
  if (dtype === 'drugs') return r.name || '';
  return r.url || '';
}

async function loadRelatedEntities(dtype, r) {
  const container = document.getElementById('dossierRelated');
  if (!container) return;
  const recId = recordPrimaryId(dtype, r);
  if (!recId) {
    container.innerHTML = '';
    return;
  }
  const reqId = ++ws.relatedReqSeq;
  try {
    const res = await fetch(
      `/api/related?type=${encodeURIComponent(dtype)}&id=${encodeURIComponent(recId)}`,
      { cache: 'no-store' }
    );
    const data = await res.json();
    if (reqId !== ws.relatedReqSeq) return;

    const items = [];
    (data.drugs || []).forEach((d) =>
      items.push({
        type: 'drugs',
        badge: 'Drug',
        badgeCls: 'accent',
        id: d.chembl_id || d.first_approval || 'ChEMBL + FDA',
        title: `${d.name}${d.brand_names?.length ? ` (${d.brand_names[0]})` : ''}`,
        record: d,
      })
    );
    (data.trials || []).forEach((t) =>
      items.push({
        type: 'trials',
        badge: 'Trial',
        badgeCls: 'ok',
        id: `${t.nct_id}${t.phases?.length ? ` · ${t.phases[0]}` : ''}`,
        title: t.title || t.nct_id,
        record: t,
      })
    );
    (data.papers || []).forEach((p) =>
      items.push({
        type: 'papers',
        badge: 'Paper',
        badgeCls: 'warn',
        id: `${p.paper_id}${p.journal ? ` · ${p.journal}` : ''}`,
        title: p.title || p.paper_id,
        record: p,
      })
    );
    (data.pages || []).forEach((pg) =>
      items.push({
        type: 'pages',
        badge: 'Page',
        badgeCls: '',
        id: `${pg.domain || 'web'} · ${(pg.method || pg.fetch_method || 'http').toUpperCase()}`,
        title: pg.title || pg.url,
        record: pg,
      })
    );

    if (!items.length) {
      container.innerHTML = '';
      return;
    }

    container.innerHTML = `
      <div class="related-head">
        <div class="fig-tag">Connected in repository</div>
        <span class="mono" style="font-size:11.5px; color:var(--ink-muted);">${items.length} linked record${items.length === 1 ? '' : 's'}</span>
      </div>
      <div class="related-list">
        ${items
          .map(
            (it, idx) => `
          <button type="button" class="related-card" data-rel-idx="${idx}">
            <div class="related-card-top">
              <span class="status-tag ${it.badgeCls}">${esc(it.badge)}</span>
              <span class="mono related-card-id">${esc(it.id)}</span>
            </div>
            <div class="related-card-title">${esc(it.title)}</div>
          </button>`
          )
          .join('')}
      </div>
    `;

    container.querySelectorAll('.related-card').forEach((btn) => {
      btn.addEventListener('click', () => {
        const chosen = items[Number(btn.dataset.relIdx)];
        if (chosen) openRecordDossier(chosen.type, chosen.record, { pushHistory: true });
      });
    });
  } catch {
    if (reqId === ws.relatedReqSeq) container.innerHTML = '';
  }
}

function openRecordDossier(dtype, r, opts = {}) {
  if (opts.pushHistory && ws.dossierCurrent) {
    ws.dossierHistory.push(ws.dossierCurrent);
  } else if (!opts.fromBack) {
    ws.dossierHistory = [];
  }
  ws.dossierCurrent = { dtype, r };

  const backBtn = document.getElementById('recDrawerBack');
  if (backBtn) {
    backBtn.style.display = ws.dossierHistory.length ? 'inline-flex' : 'none';
  }

  const listStr = (v) => (Array.isArray(v) ? v.join(', ') : v || '—');
  const relatedSlot = `<div id="dossierRelated" class="related-section"></div>`;

  if (dtype === 'trials') {
    openDossier(
      `Clinical trial · ${r.nct_id || ''}`,
      r.title || 'Untitled trial',
      `
        <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:20px;">
          <span class="status-tag ${statusClass(r.status)}"><span class="status-dot"></span>${esc(r.status || 'Unknown')}</span>
          <span class="status-tag">${esc(listStr(r.phases))}</span>
          ${r.enrollment ? `<span class="status-tag">Enrollment ${Number(r.enrollment).toLocaleString()}</span>` : ''}
        </div>
        <dl class="dossier-dl">
          <dt>NCT ID</dt><dd class="mono">${esc(r.nct_id || '—')}</dd>
          <dt>Sponsor</dt><dd>${esc(r.sponsor || '—')}</dd>
          <dt>Conditions</dt><dd>${esc(listStr(r.conditions))}</dd>
          <dt>Interventions</dt><dd>${esc(listStr(r.interventions))}</dd>
          <dt>Timeline</dt><dd class="mono">${esc(r.start_date || '—')} &rarr; ${esc(r.completion_date || '—')}</dd>
          <dt>Countries</dt><dd>${esc(listStr(r.countries))}</dd>
        </dl>
        ${r.source_url ? `<div style="margin-top:24px;"><a class="btn btn-primary btn-sm" href="${esc(r.source_url)}" target="_blank" rel="noopener">Open ClinicalTrials.gov record</a></div>` : ''}
        ${relatedSlot}
      `
    );
  } else if (dtype === 'papers') {
    openDossier(
      `Research paper · ${r.paper_id || ''}`,
      r.title || 'Untitled publication',
      `
        <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:20px;">
          <span class="status-tag ${r.is_open_access ? 'ok' : ''}">${r.is_open_access ? 'Open access' : 'Subscription'}</span>
          <span class="status-tag">${esc(r.journal || 'Journal')}</span>
          ${r.pub_date ? `<span class="status-tag">${esc(r.pub_date)}</span>` : ''}
          ${r.cited_by ? `<span class="status-tag warn">${Number(r.cited_by).toLocaleString()} citations</span>` : ''}
        </div>
        <dl class="dossier-dl">
          <dt>Authors</dt><dd>${esc(listStr(r.authors))}</dd>
          <dt>DOI</dt><dd class="mono">${esc(r.doi || '—')}</dd>
          <dt>Source</dt><dd class="mono">${esc(r.source || '—')}</dd>
        </dl>
        <div style="margin-top:20px;">
          <div class="mono" style="font-size:12px; color:var(--ink-muted); margin-bottom:8px;">Abstract</div>
          <p style="font-size:14px; color:var(--ink-secondary); line-height:1.68;">${esc(r.abstract || 'No abstract available.')}</p>
        </div>
        ${r.source_url ? `<div style="margin-top:24px;"><a class="btn btn-primary btn-sm" href="${esc(r.source_url)}" target="_blank" rel="noopener">Open full publication</a></div>` : ''}
        ${relatedSlot}
      `
    );
  } else if (dtype === 'drugs') {
    openDossier(
      `Cancer drug · ${r.chembl_id || 'ChEMBL + OpenFDA'}`,
      `${r.name || 'Unnamed drug'}${r.brand_names?.length ? ` (${r.brand_names.join(', ')})` : ''}`,
      `
        <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:20px;">
          <span class="status-tag ok">Max phase ${r.max_phase ? Math.round(r.max_phase) : 'N/A'}</span>
          <span class="status-tag">${esc(r.molecule_type || 'Oncology agent')}</span>
          ${r.first_approval ? `<span class="status-tag">Approved ${esc(r.first_approval)}</span>` : ''}
        </div>
        <dl class="dossier-dl">
          <dt>ChEMBL ID</dt><dd class="mono">${esc(r.chembl_id || '—')}</dd>
          <dt>Manufacturer</dt><dd>${esc(r.manufacturer || '—')}</dd>
          <dt>Mechanisms</dt><dd>${esc(listStr(r.mechanisms))}</dd>
          <dt>Indications</dt><dd>${esc(listStr(r.indications))}</dd>
          <dt>FDA label</dt><dd>${esc(r.fda_indications || '—')}</dd>
        </dl>
        ${r.boxed_warning ? `<div class="warning-box"><strong>FDA boxed warning:</strong> ${esc(r.boxed_warning)}</div>` : ''}
        ${r.source_url ? `<div style="margin-top:24px;"><a class="btn btn-primary btn-sm" href="${esc(r.source_url)}" target="_blank" rel="noopener">Open ChEMBL record</a></div>` : ''}
        ${relatedSlot}
      `
    );
  } else {
    const method = (r.method || r.fetch_method || 'http').toUpperCase();
    const fetchedAt = r.retrieved_at || r.fetched_at || '—';
    const excerpt = r.text_excerpt || r.description || 'No excerpt captured.';
    const textLen = Number(r.text_length || excerpt.length || 0);
    const entities = [
      ...(r.nct_ids || []),
      ...(r.pmids || []).map((p) => `PMID:${p}`),
      ...(r.drug_names || []).map((d) => String(d).toUpperCase()),
    ];
    openDossier(
      `Scraped page · ${r.domain || ''}`,
      r.title || r.url || 'Scraped page',
      `
        <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:20px;">
          <span class="status-tag ok">${esc(method)}</span>
          <span class="status-tag">${textLen.toLocaleString()} chars</span>
          ${entities.slice(0, 6).map((e) => `<span class="status-tag accent">${esc(e)}</span>`).join('')}
        </div>
        <dl class="dossier-dl">
          <dt>URL</dt><dd class="mono" style="word-break:break-all;">${esc(r.url || '—')}</dd>
          <dt>Domain</dt><dd class="mono">${esc(r.domain || '—')}</dd>
          <dt>Retrieved at</dt><dd class="mono">${esc(fetchedAt)}</dd>
          ${r.description ? `<dt>Description</dt><dd>${esc(r.description)}</dd>` : ''}
        </dl>
        <div style="margin-top:20px;">
          <div class="mono" style="font-size:12px; color:var(--ink-muted); margin-bottom:8px;">Extracted text excerpt</div>
          <p style="font-size:13.5px; color:var(--ink-secondary); line-height:1.65;">${esc(excerpt)}</p>
        </div>
        ${r.url ? `<div style="margin-top:24px;"><a class="btn btn-primary btn-sm" href="${esc(r.url)}" target="_blank" rel="noopener">Open source page</a></div>` : ''}
        ${relatedSlot}
      `
    );
  }

  document.getElementById('recDrawerBody')?.scrollTo({ top: 0 });
  loadRelatedEntities(dtype, r);
}

function renderRecordsTable(container, dtype, records) {
  if (!records || !records.length) {
    container.innerHTML = `<div class="empty-state">No records stored for this view yet. Click <strong>Populate demo data</strong> in the sidebar or run a live API search.</div>`;
    return;
  }

  let head = '';
  let rows = '';

  if (dtype === 'trials') {
    head = `<tr><th>NCT ID</th><th>Study title &amp; sponsor</th><th>Phase</th><th>Enrollment</th><th>Status</th></tr>`;
    rows = records
      .map((r, i) => {
        const phases = Array.isArray(r.phases) ? r.phases.join(', ') : r.phases || '—';
        return `
          <tr class="clickable" data-idx="${i}">
            <td class="mono" style="white-space:nowrap;">${esc(r.nct_id)}</td>
            <td>
              <div class="cell-title">${esc(r.title)}</div>
              <div class="cell-sub">${esc(r.sponsor || 'Sponsor N/A')}</div>
            </td>
            <td class="mono" style="white-space:nowrap;">${esc(phases)}</td>
            <td class="mono" style="text-align:right; white-space:nowrap;">${r.enrollment ? Number(r.enrollment).toLocaleString() : '—'}</td>
            <td><span class="status-tag ${statusClass(r.status)}"><span class="status-dot"></span>${esc(r.status || 'Unknown')}</span></td>
          </tr>`;
      })
      .join('');
  } else if (dtype === 'papers') {
    head = `<tr><th>ID</th><th>Publication title &amp; authors</th><th>Journal</th><th>Date</th><th>Access</th></tr>`;
    rows = records
      .map((r, i) => {
        const authors = Array.isArray(r.authors) ? r.authors.slice(0, 3).join(', ') : r.authors || '';
        return `
          <tr class="clickable" data-idx="${i}">
            <td class="mono" style="white-space:nowrap;">${esc(r.paper_id)}</td>
            <td>
              <div class="cell-title">${esc(r.title)}</div>
              <div class="cell-sub">${esc(authors)}</div>
            </td>
            <td style="white-space:nowrap;">${esc(r.journal || '—')}</td>
            <td class="mono" style="white-space:nowrap;">${esc(r.pub_date || '—')}</td>
            <td><span class="status-tag ${r.is_open_access ? 'ok' : ''}">${r.is_open_access ? 'Open access' : 'Subscription'}</span></td>
          </tr>`;
      })
      .join('');
  } else if (dtype === 'drugs') {
    head = `<tr><th>Drug name</th><th>Mechanism / FDA indication</th><th>Type</th><th>Approval</th><th>Warning</th></tr>`;
    rows = records
      .map((r, i) => {
        const brands = Array.isArray(r.brand_names) && r.brand_names.length ? ` (${r.brand_names.slice(0, 2).join(', ')})` : '';
        const mech = Array.isArray(r.mechanisms) ? r.mechanisms[0] : r.mechanisms || r.fda_indications || '—';
        return `
          <tr class="clickable" data-idx="${i}">
            <td>
              <div class="cell-title">${esc(r.name)}${esc(brands)}</div>
              <div class="cell-sub mono">${esc(r.chembl_id || '')}</div>
            </td>
            <td style="max-width:360px; color:var(--ink-secondary);">${esc(String(mech).slice(0, 120))}</td>
            <td style="white-space:nowrap;">${esc(r.molecule_type || '—')}</td>
            <td class="mono" style="white-space:nowrap;">${esc(r.first_approval || '—')}</td>
            <td>${r.boxed_warning ? `<span class="status-tag danger">Boxed warning</span>` : `<span class="status-tag ok">Standard</span>`}</td>
          </tr>`;
      })
      .join('');
  } else {
    head = `<tr><th>Domain</th><th>Page title &amp; URL</th><th>Method</th><th style="text-align:right;">Chars</th></tr>`;
    rows = records
      .map((r, i) => {
        const method = (r.method || r.fetch_method || 'http').toUpperCase();
        const textLen = Number(r.text_length || (r.text_excerpt || r.description || '').length || 0);
        return `
        <tr class="clickable" data-idx="${i}">
          <td class="mono" style="white-space:nowrap;">${esc(r.domain || '—')}</td>
          <td>
            <div class="cell-title">${esc(r.title || 'Untitled page')}</div>
            <div class="cell-sub mono">${esc(r.url)}</div>
          </td>
          <td><span class="status-tag ${method === 'BROWSER' ? 'warn' : 'ok'}">${esc(method)}</span></td>
          <td class="mono" style="text-align:right;">${textLen.toLocaleString()}</td>
        </tr>`;
      })
      .join('');
  }

  container.innerHTML = `<table class="data-table"><thead>${head}</thead><tbody>${rows}</tbody></table>`;
  container.querySelectorAll('tbody tr.clickable').forEach((tr) => {
    tr.addEventListener('click', () => openRecordDossier(dtype, records[Number(tr.dataset.idx)]));
  });
}

async function loadRepository() {
  const q = document.getElementById('repoFilterInput').value.trim();
  const statusFilter = document.getElementById('repoStatusFilter');
  const isTrials = ws.repoType === 'trials';
  if (statusFilter) statusFilter.style.display = isTrials ? '' : 'none';

  document.getElementById('btnTopExportCsv').href = `/api/export/${ws.repoType}?format=csv`;
  document.getElementById('btnTopExportJson').href = `/api/export/${ws.repoType}?format=json`;

  let url = ws.repoType === 'pages'
    ? `/api/pages?q=${encodeURIComponent(q)}`
    : `/api/records/${ws.repoType}?q=${encodeURIComponent(q)}${isTrials && statusFilter?.value ? `&status=${encodeURIComponent(statusFilter.value)}` : ''}`;

  const res = await fetch(url, { cache: 'no-store' });
  const data = await res.json();
  ws.repoRecords = data.records || [];
  renderRecordsTable(document.getElementById('repoTableWrap'), ws.repoType, ws.repoRecords);
}

/* ── Live Search Dynamic Filters & Execution ────────────────────────────── */
function syncSearchFilters() {
  const t = document.getElementById('searchType').value;
  document.getElementById('filterTrialStatusWrap').style.display = t === 'trials' ? 'flex' : 'none';
  document.getElementById('filterPaperYearsWrap').style.display = t === 'papers' ? 'flex' : 'none';
  document.getElementById('filterPaperOpenWrap').style.display = t === 'papers' ? 'flex' : 'none';
  document.getElementById('filterDrugApprovedWrap').style.display = t === 'drugs' ? 'flex' : 'none';
}

async function executeLiveSearch() {
  const btn = document.getElementById('btnExecuteSearch');
  const statusEl = document.getElementById('searchStatus');
  const eventsWrap = document.getElementById('searchEventsWrap');
  const resultsWrap = document.getElementById('searchResultsWrap');
  const dtype = document.getElementById('searchType').value;

  btn.disabled = true;
  btn.textContent = 'Querying APIs...';
  statusEl.textContent = 'Contacting official biomedical registry...';

  const payload = {
    type: dtype,
    condition: document.getElementById('searchCondition').value.trim(),
    query: document.getElementById('searchQuery').value.trim(),
    limit: Number(document.getElementById('searchLimit').value) || 12,
    enable_browser: document.getElementById('chkBrowser').checked,
    respect_robots: document.getElementById('chkRobots').checked,
  };
  if (dtype === 'trials') payload.status = document.getElementById('searchTrialStatus').value;
  if (dtype === 'papers') {
    const yf = document.getElementById('searchYearFrom').value;
    if (yf) payload.year_from = Number(yf);
    payload.open_access = document.getElementById('searchOpenAccess').checked;
  }
  if (dtype === 'drugs') {
    payload.approved_only = document.getElementById('searchApprovedOnly').checked;
  }

  try {
    const res = await fetch('/api/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    statusEl.textContent = `Retrieved and stored ${data.count || 0} normalized record(s).`;

    if (data.events?.length) {
      eventsWrap.innerHTML = `<div class="event-log-box">${data.events.map((e) => `<div>${esc(e)}</div>`).join('')}</div>`;
    } else {
      eventsWrap.innerHTML = '';
    }

    resultsWrap.style.display = 'block';
    renderRecordsTable(resultsWrap, dtype, data.records || []);
    if (data.counts && data.stats) {
      applySummary(data.counts, data.stats);
    } else {
      await loadSummary();
    }
  } catch (err) {
    statusEl.textContent = `Search failed: ${err.message}`;
  } finally {
    btn.disabled = false;
    btn.textContent = 'Search official APIs';
  }
}

/* ── Scrape URLs Pipeline Execution ─────────────────────────────────────── */
async function executeScrapePipeline() {
  const btn = document.getElementById('btnRunScrape');
  const out = document.getElementById('scrapeOutputWrap');
  const rawUrls = document.getElementById('scrapeUrlsInput').value.trim();

  if (!rawUrls) {
    showToast('Enter at least one URL to run the pipeline.');
    return;
  }

  const types = Array.from(document.querySelectorAll('.scrape-type-chk:checked')).map((c) => c.value);

  btn.disabled = true;
  btn.textContent = 'Running pipeline...';
  out.innerHTML = `<div class="panel-card mono" style="font-size:13px; color:var(--ink-secondary);">Executing 3-tier access pipeline...</div>`;

  try {
    const res = await fetch('/api/scrape', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        urls: rawUrls,
        condition: document.getElementById('scrapeCondition').value.trim() || 'cancer',
        types,
        enable_browser: document.getElementById('chkBrowser').checked,
        respect_robots: document.getElementById('chkRobots').checked,
      }),
    });
    const data = await res.json();
    if (data.counts) applySummary(data.counts, data.stats);

    const cards = (data.results || [])
      .map((r) => {
        const attempts = (r.attempts || [])
          .map(
            (a, i) => `
            <span class="status-tag ${statusClass(a.status)}">0${i + 1} ${esc(a.method.toUpperCase())} · ${esc(a.status)} (${a.elapsed_ms} ms)</span>`
          )
          .join('<span class="route-arrow">&rarr;</span>');

        return `
          <div class="scrape-result-card">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap;">
              <strong class="mono" style="font-size:13px; word-break:break-all;">${esc(r.url)}</strong>
              <span class="status-tag ${r.success ? 'ok' : 'warn'}">${r.success ? 'Collected' : 'API fallback'}</span>
            </div>
            <div class="attempt-strip">${attempts || '<span class="status-tag">No attempts</span>'}</div>
            <div style="margin-top:12px; font-size:13.5px; color:var(--ink-secondary);">
              ${r.page ? `Page: <strong style="color:var(--ink);">${esc(r.page.title || r.page.url)}</strong> · ` : ''}
              Extracted <span class="mono">${(r.trials || []).length}</span> trials,
              <span class="mono">${(r.papers || []).length}</span> papers,
              <span class="mono">${(r.drugs || []).length}</span> drugs.
              ${r.notes ? `<div style="margin-top:4px; color:var(--ink-muted);">${esc(r.notes)}</div>` : ''}
            </div>
          </div>`;
      })
      .join('');

    const evLog = data.events?.length
      ? `<div class="event-log-box">${data.events.map((e) => `<div>${esc(e)}</div>`).join('')}</div>`
      : '';

    out.innerHTML = cards + evLog;
    showToast(`Completed pipeline for ${(data.results || []).length} URL(s).`);
  } catch (err) {
    out.innerHTML = `<div class="panel-card"><span class="status-tag danger">Error: ${esc(err.message)}</span></div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = 'Run 3-tier pipeline';
  }
}

/* ── Access Evaluation (Tier KPIs + Primary Chart + Ranked Latency + Log Table) ─ */
function renderEvalLogs() {
  const wrap = document.getElementById('evalLogTableWrap');
  const meta = document.getElementById('evalLogCountMeta');
  const filtered = ws.logFilter ? ws.logs.filter((l) => l.method === ws.logFilter) : ws.logs;

  if (meta) {
    const label = ws.logFilter ? ws.logFilter.toUpperCase() : 'all tiers';
    meta.textContent = `Showing ${filtered.length.toLocaleString()} of ${ws.logs.length.toLocaleString()} attempts (${label})`;
  }

  if (!filtered.length) {
    wrap.innerHTML = `<div class="empty-state">No access attempts logged yet for this filter.</div>`;
    return;
  }

  wrap.innerHTML = `
    <table class="data-table">
      <thead>
        <tr><th>Method</th><th>Domain</th><th>Classification</th><th>HTTP</th><th style="text-align:right;">Latency</th><th>Detail</th></tr>
      </thead>
      <tbody>
        ${filtered
          .slice(0, 80)
          .map(
            (l) => `
          <tr>
            <td class="mono" style="font-weight:500;">${esc((l.method || '').toUpperCase())}</td>
            <td class="mono">${esc(l.domain)}</td>
            <td><span class="status-tag ${statusClass(l.status)}"><span class="status-dot"></span>${esc(l.status)}</span></td>
            <td class="mono">${esc(l.http_status || '—')}</td>
            <td class="mono" style="text-align:right; white-space:nowrap;">${Number(l.elapsed_ms || 0).toLocaleString()} ms</td>
            <td style="color:var(--ink-secondary);">${esc(l.detail || '')}</td>
          </tr>`
          )
          .join('')}
      </tbody>
    </table>`;
}

function renderEvalTierSummary(present, byM) {
  const el = document.getElementById('evalTierSummary');
  if (!el) return;
  if (!present.length) {
    el.innerHTML = '';
    return;
  }
  const tierMeta = {
    http: { title: 'Tier 1 · Plain HTTP', sub: 'Static HTML baseline' },
    browser: { title: 'Tier 2 · Playwright', sub: 'Headless Chromium fallback' },
    api: { title: 'Tier 3 · Official APIs', sub: 'Structured biomedical registries' },
  };
  el.innerHTML = present
    .map((m) => {
      const s = byM[m];
      const info = tierMeta[m] || { title: m.toUpperCase(), sub: '' };
      const rate = Number(s.success_rate || 0).toFixed(1);
      const denials = (s.challenges || 0) + (s.blocked || 0) + (s.rate_limited || 0);
      return `
        <div class="tier-kpi-card ${m === 'api' ? 'is-highlight' : ''}">
          <div class="tier-kpi-top">
            <span class="mono" style="font-size:12px; font-weight:500;">${esc(info.title)}</span>
            <span class="status-tag ${m === 'api' ? 'ok' : m === 'browser' ? 'warn' : ''}">${rate}% ok</span>
          </div>
          <div class="tier-kpi-nums">
            <span class="mono" style="font-size:24px; font-weight:500; color:var(--ink);">${s.successes}/${s.attempts}</span>
            <span class="mono" style="font-size:12px; color:var(--ink-muted);">${Number(s.avg_ms || 0).toLocaleString()} ms avg</span>
          </div>
          <div class="tier-kpi-foot">
            <span>${esc(info.sub)}</span>
            <span class="mono">${denials > 0 ? `${denials} denied/challenged` : '0 denials'}</span>
          </div>
        </div>`;
    })
    .join('');
}

async function loadEvaluation() {
  const res = await fetch('/api/logs?limit=200', { cache: 'no-store' });
  const data = await res.json();
  ws.logs = data.logs || [];
  ws.stats = data.stats || [];

  const order = ['http', 'browser', 'api'];
  const byM = Object.fromEntries(ws.stats.map((s) => [s.method, s]));
  const present = order.filter((m) => byM[m]);

  renderEvalTierSummary(present, byM);

  const labels = present.map((m) => m.toUpperCase());
  const rates = present.map((m) => Number(byM[m].success_rate.toFixed(1)));
  // Unslop chart discipline: one accent for the key series (API), neutral ramp for the rest
  const colors = present.map((m) => (m === 'api' ? '#B83227' : m === 'browser' ? '#5E554A' : '#A99F92'));

  const canvasWrap = document.getElementById('chartTierSuccess')?.parentElement;
  if (window.Chart && present.length) {
    if (ws.chartSuccess) ws.chartSuccess.destroy();
    ws.chartSuccess = new Chart(document.getElementById('chartTierSuccess'), {
      type: 'bar',
      data: {
        labels,
        datasets: [
          {
            data: rates,
            backgroundColor: colors,
            borderRadius: 6,
            maxBarThickness: 64,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (ctx) => {
                const m = present[ctx.dataIndex];
                const s = byM[m];
                return ` ${ctx.parsed.y}% (${s.successes}/${s.attempts} ok · ${s.avg_ms} ms avg)`;
              },
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: { font: { family: 'IBM Plex Mono', size: 12 }, color: '#5E554A' },
          },
          y: {
            beginAtZero: true,
            max: 100,
            grid: { color: 'rgba(31, 27, 22, 0.08)' },
            ticks: {
              font: { family: 'IBM Plex Mono', size: 11 },
              color: '#756C60',
              callback: (v) => `${v}%`,
            },
          },
        },
      },
    });
  } else if (canvasWrap && present.length) {
    // Offline-safe CSS fallback chart if Chart.js CDN is unavailable on stage
    canvasWrap.innerHTML = `
      <div class="fallback-bars">
        ${present
          .map((m, idx) => `
            <div class="fallback-bar-col">
              <div class="mono" style="font-size:12px; font-weight:500;">${rates[idx]}%</div>
              <div class="fallback-bar-track">
                <div class="fallback-bar-fill" style="height:${rates[idx]}%; background:${colors[idx]};"></div>
              </div>
              <div class="mono" style="font-size:12px; color:var(--ink-secondary);">${labels[idx]}</div>
            </div>`)
          .join('')}
      </div>`;
  }

  // Ranked latency & attempts list (different in kind from the primary chart)
  const rankEl = document.getElementById('evalRankList');
  if (!present.length) {
    rankEl.innerHTML = `<div style="font-size:13px; color:var(--ink-muted);">Reset demo data or run a scrape to compare tier latency.</div>`;
  } else {
    const maxMs = Math.max(...present.map((m) => byM[m].avg_ms || 1), 1);
    rankEl.innerHTML = present
      .map((m) => {
        const s = byM[m];
        const pct = Math.max(8, Math.round((s.avg_ms / maxMs) * 100));
        return `
          <div>
            <div class="rank-item-head">
              <span class="mono" style="font-weight:500;">${m.toUpperCase()} <span style="color:var(--ink-muted); font-weight:400;">(${s.successes}/${s.attempts} ok)</span></span>
              <span class="mono">${Number(s.avg_ms).toLocaleString()} ms</span>
            </div>
            <div class="rank-bar-track">
              <div class="rank-bar-fill ${m === 'api' ? 'is-accent' : ''}" style="width:${pct}%;"></div>
            </div>
          </div>`;
      })
      .join('');
  }

  renderEvalLogs();
}

/* ── Boot & Event Listeners ─────────────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', async () => {
  // Sidebar navigation
  document.querySelectorAll('#sidebarNav .sidebar-item').forEach((btn) => {
    btn.addEventListener('click', () => switchView(btn.dataset.view));
  });

  // Mobile sidebar toggle & backdrop
  const closeSidebar = () => {
    document.getElementById('appSidebar')?.classList.remove('open');
    document.getElementById('sidebarBackdrop')?.classList.remove('open');
  };
  document.getElementById('mobileMenuBtn')?.addEventListener('click', () => {
    const sb = document.getElementById('appSidebar');
    const bd = document.getElementById('sidebarBackdrop');
    const next = !sb?.classList.contains('open');
    sb?.classList.toggle('open', next);
    bd?.classList.toggle('open', next);
  });
  document.getElementById('sidebarCloseBtn')?.addEventListener('click', closeSidebar);
  document.getElementById('sidebarBackdrop')?.addEventListener('click', closeSidebar);

  // Repository segmented switch & filters
  document.querySelectorAll('#repoTypeRail .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#repoTypeRail .seg-btn').forEach((b) => {
        b.classList.remove('active');
        b.setAttribute('aria-selected', 'false');
      });
      btn.classList.add('active');
      btn.setAttribute('aria-selected', 'true');
      ws.repoType = btn.dataset.dtype;
      loadRepository();
    });
  });

  let filterTimer;
  document.getElementById('repoFilterInput')?.addEventListener('input', () => {
    clearTimeout(filterTimer);
    filterTimer = setTimeout(loadRepository, 160);
  });
  document.getElementById('repoStatusFilter')?.addEventListener('change', loadRepository);

  // Search view bindings
  document.getElementById('searchType')?.addEventListener('change', syncSearchFilters);
  document.querySelectorAll('.search-preset').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.getElementById('searchType').value = btn.dataset.type;
      document.getElementById('searchCondition').value = btn.dataset.cond;
      document.getElementById('searchQuery').value = btn.dataset.q;
      syncSearchFilters();
      if (document.getElementById('chkSearchAutoRun')?.checked) {
        executeLiveSearch();
      }
    });
  });
  document.getElementById('btnExecuteSearch')?.addEventListener('click', executeLiveSearch);

  // Scrape view bindings (Stage shortcuts)
  document.querySelectorAll('.scrape-preset').forEach((btn) => {
    btn.addEventListener('click', () => {
      const preset = SCRAPE_PRESETS[btn.dataset.preset];
      if (!preset) return;
      document.getElementById('scrapeUrlsInput').value = preset.urls.join('\n');
      document.getElementById('scrapeCondition').value = preset.condition;
      if (document.getElementById('chkScrapeAutoRun')?.checked) {
        executeScrapePipeline();
      } else {
        showToast(`Loaded shortcut: ${preset.label}`);
      }
    });
  });
  document.getElementById('btnClearScrapeUrls')?.addEventListener('click', () => {
    document.getElementById('scrapeUrlsInput').value = '';
    document.getElementById('scrapeOutputWrap').innerHTML = '';
    document.getElementById('scrapeUrlsInput')?.focus();
  });
  document.getElementById('btnRunScrape')?.addEventListener('click', executeScrapePipeline);

  // Evaluation filter bindings
  document.querySelectorAll('#evalMethodRail .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#evalMethodRail .seg-btn').forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      ws.logFilter = btn.dataset.method;
      renderEvalLogs();
    });
  });

  // Reset & load demo dataset
  const triggerResetDemo = async () => {
    const btn = document.getElementById('btnLoadDemo');
    if (!btn || btn.disabled) return;
    btn.disabled = true;
    try {
      const res = await fetch('/api/demo/load', { method: 'POST', cache: 'no-store' });
      const data = await res.json();
      applySummary(data.counts, data.stats);
      await loadRepository();
      if (ws.view === 'eval') await loadEvaluation();
      showToast('Reset database with curated oncology dataset & 3-tier telemetry.');
    } finally {
      btn.disabled = false;
    }
  };
  document.getElementById('btnLoadDemo')?.addEventListener('click', triggerResetDemo);

  // Shortcuts modal
  const openShortcuts = () => {
    const m = document.getElementById('shortcutsModal');
    if (m) {
      m.classList.add('open');
      m.setAttribute('aria-hidden', 'false');
    }
  };
  const closeShortcuts = () => {
    const m = document.getElementById('shortcutsModal');
    if (m) {
      m.classList.remove('open');
      m.setAttribute('aria-hidden', 'true');
    }
  };
  document.getElementById('btnShowShortcuts')?.addEventListener('click', openShortcuts);
  document.getElementById('shortcutsCloseBtn')?.addEventListener('click', closeShortcuts);
  document.getElementById('shortcutsModal')?.addEventListener('click', (e) => {
    if (e.target.id === 'shortcutsModal') closeShortcuts();
  });

  // Drawer close, back navigation & stage keyboard shortcuts
  document.getElementById('recDrawerBack')?.addEventListener('click', () => {
    const prev = ws.dossierHistory.pop();
    if (prev) openRecordDossier(prev.dtype, prev.r, { fromBack: true });
  });
  document.getElementById('recDrawerClose')?.addEventListener('click', closeDossier);
  document.getElementById('recordDrawer')?.addEventListener('click', (e) => {
    if (e.target.id === 'recordDrawer') closeDossier();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeDossier();
      closeShortcuts();
      return;
    }
    const tag = document.activeElement?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || e.metaKey || e.ctrlKey || e.altKey) {
      return;
    }
    if (e.key === '/') {
      e.preventDefault();
      if (ws.view !== 'repo') switchView('repo');
      document.getElementById('repoFilterInput')?.focus();
    } else if (e.key === '1') {
      switchView('repo');
    } else if (e.key === '2') {
      switchView('search');
    } else if (e.key === '3') {
      switchView('scrape');
    } else if (e.key === '4') {
      switchView('eval');
    } else if (e.key === 'r' || e.key === 'R') {
      e.preventDefault();
      triggerResetDemo();
    } else if (e.key === '?') {
      e.preventDefault();
      const m = document.getElementById('shortcutsModal');
      if (m?.classList.contains('open')) closeShortcuts();
      else openShortcuts();
    }
  });

  // Deep link support (?tab=scrape&url=... or ?tab=eval)
  const params = new URLSearchParams(window.location.search);
  const initialTab = params.get('tab') || 'repo';
  const initialUrl = params.get('url');
  if (initialUrl) {
    document.getElementById('scrapeUrlsInput').value = initialUrl;
  }

  syncSearchFilters();
  await loadSummary();
  switchView(initialTab);
});
