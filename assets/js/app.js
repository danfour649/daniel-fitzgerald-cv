/* Page wiring: theme, header, section nav, metric-source switch, menus,
   chart initialisation and the ⌘K command palette. */
(function () {
  'use strict';
  const CV = window.CV;
  if (!CV || !CV.D) return;
  const D = CV.D, M = D.metrics;
  const $ = (id) => document.getElementById(id);

  /* ---------------------------------------------------------------- theme */
  const root = document.documentElement;
  const ICON = { moon: $('theme-toggle') && $('theme-toggle').innerHTML };
  const SUN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';
  const isDark = () => root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  function paintToggle() {
    const b = $('theme-toggle'); if (!b) return;
    b.innerHTML = isDark() ? SUN : ICON.moon;
    b.setAttribute('aria-label', isDark() ? 'Switch to light mode' : 'Switch to dark mode');
  }
  function setTheme(t) {
    root.dataset.theme = t;
    try { localStorage.setItem('theme', t); } catch (e) { /* private mode */ }
    paintToggle();
  }
  const toggleTheme = () => setTheme(isDark() ? 'light' : 'dark');
  $('theme-toggle') && $('theme-toggle').addEventListener('click', toggleTheme);
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', paintToggle);
  paintToggle();

  /* ----------------------------------------------------- header & sections */
  const header = document.querySelector('.site-header');
  const onScroll = () => header.classList.toggle('scrolled', scrollY > 8);
  addEventListener('scroll', onScroll, { passive: true }); onScroll();
  const navLinks = [...document.querySelectorAll('.nav a')];
  const sections = navLinks.map((a) => document.querySelector(a.getAttribute('href'))).filter(Boolean);
  const io = new IntersectionObserver((entries) => {
    entries.forEach((en) => {
      if (!en.isIntersecting) return;
      navLinks.forEach((a) => a.setAttribute('aria-current', String(a.getAttribute('href') === '#' + en.target.id)));
    });
  }, { rootMargin: '-45% 0px -50% 0px' });
  sections.forEach((s) => io.observe(s));

  /* ------------------------------------------------- metric source switch */
  const SRC = {
    epmc: { name: 'Europe PMC', note: 'Europe PMC counts citations from PubMed-indexed literature — the most conservative of the four.' },
    openalex: { name: 'OpenAlex', note: 'OpenAlex indexes journals, books, preprints and conference papers, so counts run higher than Europe PMC.' },
    s2: { name: 'Semantic Scholar', note: 'Semantic Scholar also flags “highly influential” citations: ' + CV.fmt(M.influential) + ' across these articles.' },
    scholar: { name: 'Google Scholar', note: 'As reported on the Google Scholar profile, which also counts items beyond these 41 journal articles. Per-year data not available.' },
  };
  const card = document.querySelector('.profile-card');
  const setM = (k, v) => card.querySelectorAll(`[data-m="${k}"]`).forEach((el) => (el.textContent = v));
  function showSource(key) {
    const s = M.sources[key];
    setM('citations', CV.fmt(s.citations));
    setM('citations-sub', `${SRC[key].name} · ${key === 'scholar' ? 'all indexed items' : 'across ' + M.articles + ' articles'}`);
    setM('h', String(s.h));
    setM('h-sub', key === 'scholar' ? 'Google Scholar profile' : `m-quotient ${(s.h / (M.partial_year - M.span[0] + 1)).toFixed(2)}`);
    setM('note', SRC[key].note);
    card.querySelectorAll('[data-src]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.src === key)));
    CV.charts.heroSpark(key);
  }
  card.querySelectorAll('[data-src]').forEach((b) => b.addEventListener('click', () => showSource(b.dataset.src)));

  /* ---------------------------------------------------------------- menus */
  const exportBtn = $('export-btn'), exportMenu = $('export-menu');
  function menu(open) {
    exportMenu.hidden = !open; exportBtn.setAttribute('aria-expanded', String(open));
    if (open) exportMenu.querySelector('a').focus();
  }
  exportBtn.addEventListener('click', (e) => { e.stopPropagation(); menu(exportMenu.hidden); });
  document.addEventListener('click', (e) => { if (!exportMenu.hidden && !exportMenu.contains(e.target)) menu(false); });
  exportMenu.addEventListener('keydown', (e) => {
    const links = [...exportMenu.querySelectorAll('a')], i = links.indexOf(document.activeElement);
    if (e.key === 'Escape') { menu(false); exportBtn.focus(); }
    if (e.key === 'ArrowDown') { e.preventDefault(); links[(i + 1) % links.length].focus(); }
    if (e.key === 'ArrowUp') { e.preventDefault(); links[(i - 1 + links.length) % links.length].focus(); }
  });
  $('print-btn') && $('print-btn').addEventListener('click', () => print());

  const talksMore = $('talks-more');
  talksMore && talksMore.addEventListener('click', () => {
    const card = $('talks-card'), open = card.classList.toggle('collapsed') === false;
    talksMore.setAttribute('aria-expanded', String(open));
    talksMore.textContent = open ? 'Show fewer' : `Show all ${D.conferences.length} presentations`;
    if (!open) card.scrollIntoView({ block: 'nearest' });
  });

  /* ---------------------------------------------------------------- charts */
  const C = CV.charts;
  C.heroSpark('epmc');
  addEventListener('resize', () => C.heroSpark(card.querySelector('[data-src][aria-pressed="true"]').dataset.src));
  C.citations($('chart-citations'));
  C.hindex($('chart-hindex'));
  C.fwci($('chart-fwci'));
  C.swimlane($('chart-swimlane'));
  C.matrix($('chart-matrix'));
  C.career($('chart-career'));
  C.pubSparks();

  /* ------------------------------------------------------ command palette */
  const dlg = $('palette'), input = $('palette-q'), results = $('palette-results');
  const fold = (s) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  const go = (id) => () => CV.scrollTo(id);
  const entries = [];
  document.querySelectorAll('.nav a').forEach((a) => entries.push({ group: 'Sections', icon: '§', title: a.textContent, sub: 'Jump to section', run: go(a.getAttribute('href').slice(1)) }));
  entries.push(
    { group: 'Actions', icon: '◐', title: 'Toggle dark mode', sub: 'Theme', run: toggleTheme, keys: 'theme light dark' },
    { group: 'Actions', icon: '↓', title: 'Download academic CV (PDF)', sub: 'Long-form CV', run: () => (location.href = D.profile && 'files/Daniel-Fitzgerald-Academic-CV-long-form.pdf') },
    { group: 'Actions', icon: '“', title: 'Export all citations — BibTeX', sub: '41 entries', run: () => (location.href = 'files/exports/fitzgerald-publications.bib'), keys: 'bib export' },
    { group: 'Actions', icon: '“', title: 'Export all citations — RIS', sub: 'EndNote, Zotero, Mendeley', run: () => (location.href = 'files/exports/fitzgerald-publications.ris'), keys: 'ris export endnote zotero' },
    { group: 'Actions', icon: '⎙', title: 'Print as a conventional CV', sub: 'Print stylesheet', run: () => setTimeout(print, 50), keys: 'pdf print' },
    { group: 'Actions', icon: '⧉', title: 'Copy link to this profile', sub: location.origin === 'null' ? 'Local file' : location.host, run: () => CV.copy(location.href.split('?')[0].split('#')[0], 'Profile link copied') },
    { group: 'Actions', icon: '◎', title: 'Show second-degree network', sub: `${D.second.length} strongest of ${CV.fmt(M.second_degree)}`, run: () => { CV.scrollTo('network'); CV.network && CV.network.setDepth(2); }, keys: 'network graph' },
  );
  D.pubs.slice().sort((a, b) => b.cites.epmc - a.cites.epmc).forEach((p) => entries.push({
    group: 'Publications', icon: String(p.year).slice(2), title: p.title, sub: `${p.journal} · ${p.year} · ${p.cites.epmc} citations`,
    keys: p.authors.map((a) => a.n).join(' ') + ' ' + p.journal + ' ' + Object.values(p.tags).flat().join(' ') + ' ' + p.pmid + ' ' + p.doi,
    run: () => CV.emit('show-pub', p.id),
  }));
  D.coauthors.forEach((c) => entries.push({
    group: 'Co-authors', icon: c.name.split(' ').pop().slice(0, 2), title: c.name, sub: `${c.n} shared article${c.n > 1 ? 's' : ''} · ${c.years[0]}${c.years[1] !== c.years[0] ? '–' + c.years[1] : ''}${c.inst ? ' · ' + c.inst : ''}`,
    keys: c.short, run: () => { CV.scrollTo('network'); setTimeout(() => CV.emit('focus-node', c.k), 300); },
  }));
  Object.entries(D.tags).forEach(([dim, tags]) => tags.forEach((t) => entries.push({
    group: 'Themes', icon: '#', title: t.label, sub: `${t.n} article${t.n > 1 ? 's' : ''} · filter publications`, run: () => CV.emit('filter', { theme: t.label }),
  })));
  entries.forEach((e) => (e.hay = fold(e.title + ' ' + (e.keys || '') + ' ' + e.sub)));

  let shown = [], active = 0;
  function score(e, toks) {
    let s = 0;
    for (const t of toks) {
      const i = e.hay.indexOf(t);
      if (i < 0) return -1;
      s += fold(e.title).startsWith(t) ? 6 : fold(e.title).includes(' ' + t) ? 4 : i < e.title.length ? 2 : 1;
    }
    return s + (e.group === 'Sections' ? 1 : 0);
  }
  function renderPalette() {
    const toks = fold(input.value.trim()).split(/\s+/).filter(Boolean);
    let pool;
    if (!toks.length) pool = entries.filter((e) => e.group === 'Sections' || e.group === 'Actions').concat(entries.filter((e) => e.group === 'Publications').slice(0, 5));
    else {
      // best matches first, then a few per group so people and themes are not buried under articles
      const cap = { Sections: 4, Actions: 4, 'Co-authors': 6, Themes: 5, Publications: 25 }, used = {};
      pool = entries.map((e) => [e, score(e, toks)]).filter(([, s]) => s > 0).sort((a, b) => b[1] - a[1])
        .filter(([e]) => (used[e.group] = (used[e.group] || 0) + 1) <= cap[e.group]).map(([e]) => e);
    }
    const order = ['Sections', 'Actions', 'Co-authors', 'Themes', 'Publications'];
    pool.sort((a, b) => order.indexOf(a.group) - order.indexOf(b.group));
    shown = pool; active = 0;
    CV.clear(results);
    let last = '';
    pool.forEach((e, i) => {
      if (e.group !== last) { results.appendChild(CV.h('li', { class: 'group', role: 'presentation' }, e.group)); last = e.group; }
      results.appendChild(CV.h('li', { role: 'option', id: 'pal-' + i, 'aria-selected': String(i === 0), onclick: () => choose(i), onpointermove: () => setActive(i) },
        CV.h('span', { class: 'ico', 'aria-hidden': 'true' }, e.icon), CV.h('span', { class: 'main' }, CV.h('div', null, e.title), CV.h('small', null, e.sub))));
    });
    if (!pool.length) results.appendChild(CV.h('li', { class: 'group', role: 'presentation' }, 'No results'));
    input.setAttribute('aria-activedescendant', pool.length ? 'pal-0' : '');
  }
  function setActive(i) {
    if (!shown.length) return;
    active = (i + shown.length) % shown.length;
    results.querySelectorAll('[role="option"]').forEach((el) => el.setAttribute('aria-selected', String(el.id === 'pal-' + active)));
    const el = $('pal-' + active);
    el && el.scrollIntoView({ block: 'nearest' });
    input.setAttribute('aria-activedescendant', 'pal-' + active);
  }
  function choose(i) { const e = shown[i]; if (!e) return; dlg.close(); setTimeout(e.run, 30); }
  function openPalette() { if (dlg.open) return; input.value = ''; renderPalette(); dlg.showModal(); input.focus(); }
  input.addEventListener('input', renderPalette);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive(active + 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(active - 1); }
    else if (e.key === 'Enter') { e.preventDefault(); choose(active); }
  });
  $('open-palette').addEventListener('click', openPalette);
  document.addEventListener('keydown', (e) => {
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName) || document.activeElement.isContentEditable;
    if ((e.key === 'k' && (e.metaKey || e.ctrlKey)) || (e.key === '/' && !typing)) { e.preventDefault(); openPalette(); }
  });
  if (!/Mac|iPhone|iPad/.test(navigator.platform)) $('open-palette').querySelector('kbd').textContent = 'Ctrl K';

  document.body.classList.add('ready');
})();
