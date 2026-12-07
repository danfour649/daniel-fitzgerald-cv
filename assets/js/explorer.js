/* Publication explorer: search, filter, sort (with view transitions),
   shareable URL state, cite dialog and in-page PDF reader. Operates on the
   prerendered list, so the page is complete without JavaScript. */
(function () {
  'use strict';
  const CV = window.CV;
  if (!CV || !CV.D) return;
  const D = CV.D;
  const list = document.getElementById('pub-list');
  if (!list) return;
  const $ = (id) => document.getElementById(id);
  const fold = (s) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

  const items = [...list.querySelectorAll(':scope > li.pub')];
  const info = new Map(items.map((li) => {
    const a = li.querySelector('.pub-title a');
    return [li.dataset.id, { li, text: fold(li.textContent), title: a, titleText: a.textContent }];
  }));
  const tagLabel = new Map();
  Object.values(D.tags).flat().forEach((t) => tagLabel.set(slug(t.label), t.label));

  const DEFAULTS = { q: '', theme: '', chapter: '', role: '', pdf: false, oa: false, sort: 'cites', year: null, author: '' };
  const state = Object.assign({}, DEFAULTS);
  const ctl = { q: $('pub-q'), theme: $('pub-theme'), chapter: $('pub-chapter'), role: $('pub-role'), pdf: $('pub-pdf'), oa: $('pub-oa'), sort: $('pub-sort') };

  /* ------------------------------------------------------------- matching */
  function matches(li, inf) {
    if (state.q) {
      for (const tok of fold(state.q).split(/\s+/).filter(Boolean)) if (!inf.text.includes(tok)) return false;
    }
    if (state.theme && !li.dataset.tags.split(' ').includes(state.theme)) return false;
    if (state.chapter && li.dataset.chapter !== state.chapter) return false;
    if (state.role && li.dataset.role !== state.role) return false;
    if (state.pdf && li.dataset.pdf !== '1') return false;
    if (state.oa && li.dataset.oa !== '1') return false;
    if (state.year && +li.dataset.year !== state.year) return false;
    if (state.author && !li.dataset.authors.split(' ').includes(state.author)) return false;
    return true;
  }
  const SORTS = {
    cites: (a, b) => b.dataset.cites - a.dataset.cites || b.dataset.year - a.dataset.year,
    newest: (a, b) => (b.dataset.date || b.dataset.year).localeCompare(a.dataset.date || a.dataset.year),
    oldest: (a, b) => (a.dataset.date || a.dataset.year).localeCompare(b.dataset.date || b.dataset.year),
    fwci: (a, b) => b.dataset.fwci - a.dataset.fwci,
    title: (a, b) => info.get(a.dataset.id).titleText.localeCompare(info.get(b.dataset.id).titleText),
  };

  function highlightTitle(inf) {
    const toks = fold(state.q).split(/\s+/).filter((t) => t.length > 1);
    const src = inf.titleText;
    CV.clear(inf.title);
    if (!toks.length) { inf.title.textContent = src; return; }
    const f = fold(src);
    const marks = [];
    toks.forEach((t) => { let i = f.indexOf(t); while (i >= 0) { marks.push([i, i + t.length]); i = f.indexOf(t, i + t.length); } });
    marks.sort((a, b) => a[0] - b[0]);
    let pos = 0;
    marks.forEach(([s, e]) => {
      if (s < pos) return;
      inf.title.appendChild(document.createTextNode(src.slice(pos, s)));
      inf.title.appendChild(CV.h('mark', null, src.slice(s, e)));
      pos = e;
    });
    inf.title.appendChild(document.createTextNode(src.slice(pos)));
  }

  let hist;
  function apply(opts) {
    opts = opts || {};
    const order = items.slice().sort(SORTS[state.sort] || SORTS.cites);
    let shown = 0, cites = 0;
    const run = () => {
      order.forEach((li) => {
        const inf = info.get(li.dataset.id), ok = matches(li, inf);
        li.hidden = !ok;
        if (ok) { shown++; cites += +li.dataset.cites; }
        highlightTitle(inf);
        list.appendChild(li);
      });
    };
    if (opts.animate && document.startViewTransition && !CV.reducedMotion) {
      items.forEach((li) => (li.style.viewTransitionName = 'pub-' + li.dataset.id));
      const t = document.startViewTransition(run);
      t.finished.finally(() => items.forEach((li) => (li.style.viewTransitionName = '')));
    } else run();
    $('pub-count').textContent = shown === items.length
      ? `Showing all ${items.length} articles · ${CV.fmt(cites)} citations`
      : `Showing ${shown} of ${items.length} articles · ${CV.fmt(cites)} citations`;
    $('pub-empty').hidden = shown > 0;
    renderChips();
    syncControls();
    syncURL();
    if (hist) hist.redraw();
    CV.emit('filters-changed', Object.assign({}, state, { themeLabel: tagLabel.get(state.theme) }));
  }

  function renderChips() {
    const box = $('active-filters');
    CV.clear(box);
    const add = (label, clear) => box.appendChild(CV.h('button', { type: 'button', 'aria-label': `Remove filter: ${label}`, onclick: () => { clear(); apply({ animate: true }); } }, label));
    if (state.q) add(`“${state.q}”`, () => (state.q = ''));
    if (state.theme) add(tagLabel.get(state.theme) || state.theme, () => (state.theme = ''));
    if (state.chapter) add(CV.chapterById.get(state.chapter).short, () => (state.chapter = ''));
    if (state.role) add(state.role === 'first' ? 'First author' : 'Co-author', () => (state.role = ''));
    if (state.year) add(String(state.year), () => (state.year = null));
    if (state.author) add('With ' + CV.coByK.get(state.author).name, () => (state.author = ''));
    if (state.pdf) add('PDF available', () => (state.pdf = false));
    if (state.oa) add('Open access', () => (state.oa = false));
    const n = box.childElementCount;
    if (n) {
      box.appendChild(CV.h('button', { type: 'button', style: { background: 'transparent', color: 'var(--ink-2)' }, onclick: () => reset(true) }, 'Clear all'));
      const visible = items.filter((li) => !li.hidden);
      box.appendChild(CV.h('button', { type: 'button', style: { background: 'var(--surface-2)', color: 'var(--ink)' }, class: 'no-x',
        onclick: () => CV.download('fitzgerald-selection.bib', visible.map((li) => CV.pubById.get(li.dataset.id).cite.bibtex).join('\n'), 'application/x-bibtex') }, `Export ${visible.length} as BibTeX`));
    }
  }
  function syncControls() {
    ctl.q.value !== state.q && document.activeElement !== ctl.q && (ctl.q.value = state.q);
    ctl.theme.value = state.theme; ctl.chapter.value = state.chapter; ctl.role.value = state.role;
    ctl.pdf.checked = state.pdf; ctl.oa.checked = state.oa; ctl.sort.value = state.sort;
  }
  function syncURL() {
    const p = new URLSearchParams();
    for (const k in DEFAULTS) if (state[k] && state[k] !== DEFAULTS[k]) p.set(k, state[k] === true ? '1' : state[k]);
    const qs = p.toString();
    history.replaceState(null, '', location.pathname + (qs ? '?' + qs : '') + location.hash);
  }
  function reset(animate) {
    Object.assign(state, DEFAULTS, { sort: state.sort });
    apply({ animate });
  }

  /* ------------------------------------------------------------- controls */
  let typing;
  ctl.q.addEventListener('input', () => { clearTimeout(typing); typing = setTimeout(() => { state.q = ctl.q.value.trim(); apply(); }, 120); });
  ctl.theme.addEventListener('change', () => { state.theme = ctl.theme.value; apply({ animate: true }); });
  ctl.chapter.addEventListener('change', () => { state.chapter = ctl.chapter.value; apply({ animate: true }); });
  ctl.role.addEventListener('change', () => { state.role = ctl.role.value; apply({ animate: true }); });
  ctl.pdf.addEventListener('change', () => { state.pdf = ctl.pdf.checked; apply({ animate: true }); });
  ctl.oa.addEventListener('change', () => { state.oa = ctl.oa.checked; apply({ animate: true }); });
  ctl.sort.addEventListener('change', () => { state.sort = ctl.sort.value; apply({ animate: true }); });
  $('pub-clear').addEventListener('click', () => reset(true));
  // TL;DR summaries: compact list by default, preference remembered
  const tldr = $('pub-tldr');
  const setTldr = (on) => { list.classList.toggle('show-tldr', on); tldr.checked = on; try { localStorage.setItem('tldr', on ? '1' : '0'); } catch (e) { /* ignore */ } };
  try { setTldr(localStorage.getItem('tldr') === '1'); } catch (e) { setTldr(false); }
  tldr.addEventListener('change', () => setTldr(tldr.checked));

  hist = CV.charts && CV.charts.yearHist($('year-hist'), () => state.year, (y) => { state.year = y; apply({ animate: true }); });

  CV.on('filter', (f) => {
    Object.assign(state, DEFAULTS, { sort: state.sort });
    if (f.theme) state.theme = slug(f.theme);
    if (f.year) state.year = f.year;
    if (f.author) state.author = f.author;
    if (f.q) state.q = f.q;
    apply();
    CV.scrollTo('publications');
  });
  CV.on('show-pub', (id) => {
    const inf = info.get(id);
    if (!inf) return;
    if (inf.li.hidden) reset(false);
    location.hash = 'pmid-' + id;
  });

  // restore state from the URL (shareable filtered views)
  const params = new URLSearchParams(location.search);
  for (const k in DEFAULTS) {
    if (!params.has(k)) continue;
    const v = params.get(k);
    state[k] = typeof DEFAULTS[k] === 'boolean' ? v === '1' : k === 'year' ? +v || null : v;
  }
  if (state.author && !CV.coByK.has(state.author)) state.author = '';
  apply();
  if (params.toString() && !location.hash) setTimeout(() => CV.scrollTo('publications'), 50);

  /* ---------------------------------------------------------- cite dialog */
  const citeDlg = $('cite-dialog');
  let citePub = null, citeFmt = 'apa';
  const EXT = { apa: 'txt', vancouver: 'txt', bibtex: 'bib', ris: 'ris' };
  function showCite() {
    const pre = $('cite-text');
    pre.textContent = citePub.cite[citeFmt];
    pre.classList.toggle('prose', citeFmt === 'apa' || citeFmt === 'vancouver');
    citeDlg.querySelectorAll('[data-fmt]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.fmt === citeFmt)));
  }
  document.addEventListener('click', (e) => {
    const b = e.target.closest('[data-cite]');
    if (!b) return;
    citePub = CV.pubById.get(b.dataset.cite);
    showCite();
    citeDlg.showModal();
  });
  citeDlg.querySelectorAll('[data-fmt]').forEach((b) => b.addEventListener('click', () => { citeFmt = b.dataset.fmt; showCite(); }));
  $('cite-copy').addEventListener('click', () => CV.copy(citePub.cite[citeFmt], 'Citation copied'));
  $('cite-download').addEventListener('click', () => CV.download(`${citePub.key}.${EXT[citeFmt]}`, citePub.cite[citeFmt]));

  /* ------------------------------------------------------------ PDF reader */
  const pdfDlg = $('pdf-dialog');
  document.addEventListener('click', (e) => {
    const a = e.target.closest('a[data-pdf]');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
    if (innerWidth < 760) return; // phones: let the OS viewer handle it
    e.preventDefault();
    $('pdf-title').textContent = a.dataset.title;
    $('pdf-open').href = a.getAttribute('href');
    $('pdf-frame').src = a.getAttribute('href') + '#view=FitH';
    pdfDlg.showModal();
  });
  pdfDlg.addEventListener('close', () => { $('pdf-frame').src = 'about:blank'; });

  // shared dialog behaviour: close buttons and backdrop clicks
  document.querySelectorAll('dialog').forEach((dlg) => {
    dlg.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', () => dlg.close()));
    dlg.addEventListener('click', (e) => { if (e.target === dlg) dlg.close(); });
  });

  CV.explorer = { apply, reset, state };
})();
