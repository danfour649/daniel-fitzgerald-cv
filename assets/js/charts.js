/* SVG charts: hero sparkline, citations per year, h-index, FWCI, collaboration
   timeline, theme matrix, career timeline, per-article sparklines and the
   publication year histogram. Colours come from CSS custom properties so
   light/dark switching needs no re-render. */
(function () {
  'use strict';
  const CV = window.CV;
  if (!CV || !CV.D) return;
  const D = CV.D, M = D.metrics, svg = CV.svg, text = CV.text;
  const charts = (CV.charts = {});
  const STACK = ['early', 'radboud', 'uic']; // bottom → top, chronological
  const PARTIAL = M.partial_year;

  function frame(el, W, H) {
    CV.clear(el);
    const s = svg('svg', { width: W, height: H, viewBox: `0 0 ${W} ${H}` }, el);
    return s;
  }
  function yAxis(g, ticks, y, x0, x1, fmt) {
    const grid = svg('g', { class: 'grid' }, g);
    ticks.forEach((t) => {
      svg('line', { x1: x0, x2: x1, y1: Math.round(y(t)) + 0.5, y2: Math.round(y(t)) + 0.5 }, grid);
      text(g, x0 - 8, y(t) + 4, fmt ? fmt(t) : CV.fmt(t), { 'text-anchor': 'end' });
    });
  }

  /* ------------------------------------------------------------ hero spark */
  charts.heroSpark = function (source) {
    const el = document.getElementById('hero-spark');
    if (!el) return;
    const series = source === 'openalex' ? M.oa_by_year : source === 'epmc' ? M.citations_by_year : null;
    CV.clear(el);
    if (!series) { sourceBars(el, source); return; }
    const data = series.filter((r) => r.year < PARTIAL);
    const W = el.clientWidth || 220, H = el.clientHeight || 64, pad = 5;
    el.setAttribute('viewBox', `0 0 ${W} ${H}`);
    const x = CV.linear(data[0].year, data[data.length - 1].year, pad, W - pad);
    const max = Math.max(...data.map((r) => r.total));
    const y = CV.linear(0, max, H - pad, pad + 2);
    const pts = data.map((r) => [x(r.year), y(r.total)]);
    const line = 'M' + pts.map((p) => p.map((v) => v.toFixed(1)).join(',')).join('L');
    svg('path', { d: `${line}L${pts[pts.length - 1][0]},${H - pad}L${pts[0][0]},${H - pad}Z`, style: 'fill:var(--accent);opacity:.08' }, el);
    svg('path', { d: line, fill: 'none', style: 'stroke:var(--ink-3)', 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, el);
    const last = pts[pts.length - 1];
    svg('circle', { cx: last[0], cy: last[1], r: 4, style: 'fill:var(--accent);stroke:var(--surface)', 'stroke-width': 2 }, el);
    const peak = data.reduce((a, b) => (b.total > a.total ? b : a));
    el.setAttribute('aria-label', `Citations per year ${data[0].year}–${data[data.length - 1].year}; peak ${peak.total} in ${peak.year}; ${data[data.length - 1].total} in ${data[data.length - 1].year}.`);
  };

  // Sources without per-year counts (Google Scholar, Semantic Scholar): compare
  // the four indexes instead, current one highlighted; each row switches source.
  const SOURCE_ORDER = [['scholar', 'Google Scholar'], ['openalex', 'OpenAlex'], ['s2', 'Semantic Scholar'], ['epmc', 'Europe PMC']];
  function sourceBars(el, current) {
    const W = el.clientWidth || 220, H = el.clientHeight || 64;
    el.setAttribute('viewBox', `0 0 ${W} ${H}`);
    const rows = SOURCE_ORDER.map(([k, name]) => ({ k, name, n: M.sources[k].citations }));
    const max = Math.max(...rows.map((r) => r.n));
    const rowH = H / rows.length, barH = Math.min(7, rowH - 9);
    // labels first, so the bars start just after the widest name at any width
    const groups = rows.map((r, i) => {
      const y0 = i * rowH, on = r.k === current;
      const g = svg('g', { class: 'src-row', role: 'button', tabindex: on ? -1 : 0, 'aria-label': `${r.name}: ${CV.fmt(r.n)} citations` }, el);
      svg('rect', { class: 'hit', x: 0, y: y0, width: W, height: rowH }, g);
      const t = text(g, 0, y0 + rowH / 2 + 3.5, r.name, { class: on ? 'label-strong' : '', style: 'font-size:10.5px' });
      return { r, g, t, y0, on };
    });
    let widest = 0;
    groups.forEach(({ t }) => { try { widest = Math.max(widest, t.getComputedTextLength()); } catch (e) { widest = 84; } });
    const labelW = Math.min(Math.ceil(widest) + 8, W * 0.62);
    groups.forEach(({ r, g, y0, on }) => {
      const bw = Math.max(3, ((W - labelW) * r.n) / max);
      const by = y0 + (rowH - barH) / 2, rr = Math.min(3, barH / 2, bw);
      // horizontal bar, rounded at the data end only
      svg('path', { d: `M${labelW},${by}H${labelW + bw - rr}Q${labelW + bw},${by} ${labelW + bw},${by + rr}V${by + barH - rr}Q${labelW + bw},${by + barH} ${labelW + bw - rr},${by + barH}H${labelW}Z`,
        style: on ? 'fill:var(--accent)' : 'fill:var(--ink-3);opacity:.45' }, g);
      if (!on) g.addEventListener('click', () => CV.emit('source', r.k));
      g.addEventListener('keydown', (e) => { if (!on && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); CV.emit('source', r.k); } });
    });
    el.setAttribute('aria-label', 'Citations by index: ' + rows.map((r) => `${r.name} ${CV.fmt(r.n)}`).join(', ') + '.');
  }

  /* ------------------------------------------------------- citations/year */
  charts.citations = function (el) {
    let mode = 'year';
    const ctl = el.closest('figure').querySelector('[aria-label="Citation chart mode"]');
    const r = CV.responsive(el, draw);
    if (ctl) ctl.addEventListener('click', (e) => {
      const b = e.target.closest('button'); if (!b) return;
      mode = b.dataset.mode;
      ctl.querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
      r.redraw();
    });

    function draw(W) {
      const H = el.clientHeight || 300, m = { t: 22, r: 6, b: 26, l: 44 };
      const s = frame(el, W, H);
      let rows = M.citations_by_year.map((r) => Object.assign({}, r));
      if (mode === 'cumulative') {
        const acc = { uic: 0, radboud: 0, early: 0, total: 0 };
        rows = rows.map((r) => { for (const k in acc) acc[k] += r[k]; return Object.assign({ year: r.year }, acc); });
      }
      const n = rows.length, bw = (W - m.l - m.r) / n, barW = Math.min(24, bw * 0.64);
      const max = Math.max(...rows.map((r) => r.total));
      const ticks = CV.ticks(max, 4);
      const y = CV.linear(0, ticks[ticks.length - 1], H - m.b, m.t);
      yAxis(s, ticks, y, m.l, W - m.r, CV.compact);
      const axis = svg('g', { class: 'axis' }, s);
      svg('line', { x1: m.l, x2: W - m.r, y1: H - m.b + 0.5, y2: H - m.b + 0.5 }, axis);
      const every = Math.ceil(34 / bw);
      const cols = svg('g', null, s);
      const peak = rows.reduce((a, b) => (b.total > a.total ? b : a));
      rows.forEach((r, i) => {
        const cx = m.l + bw * i + bw / 2, x0 = cx - barW / 2;
        const g = svg('g', { 'data-year': r.year }, cols);
        if (r.year === PARTIAL) g.setAttribute('opacity', 0.5);
        let acc = 0;
        const present = STACK.filter((k) => r[k] > 0);
        present.forEach((k, j) => {
          const y0 = y(acc), y1 = y(acc + r[k]);
          acc += r[k];
          const top = j === present.length - 1;
          const h = y0 - y1 - (j > 0 ? 2 : 0); // 2px surface gap between segments
          if (h <= 0.4) return;
          svg('path', { d: top ? CV.barPath(x0, y1, barW, h) : `M${x0},${y1}h${barW}v${h}h${-barW}Z`, 'data-series': k }, g);
        });
        if ((n - 1 - i) % every === 0) text(s, cx, H - m.b + 16, (r.year === PARTIAL ? r.year + '*' : String(r.year)), { 'text-anchor': 'middle' });
        if (r === peak && mode === 'year') text(s, cx, y(r.total) - 6, CV.fmt(r.total), { 'text-anchor': 'middle', class: 'annot' });
        if (mode === 'cumulative' && i === n - 1) text(s, cx, y(r.total) - 6, CV.fmt(r.total), { 'text-anchor': 'end', class: 'annot' });
        const hit = svg('rect', { class: 'hit', x: m.l + bw * i, y: m.t, width: bw, height: H - m.t - m.b, tabindex: 0,
          'aria-label': `${r.year}: ${r.total} citations` }, s);
        CV.hover(hit, (t) => {
          CV.tip.title(t, r.year === PARTIAL ? `${r.year} (to date)` : mode === 'cumulative' ? `Through ${r.year}` : String(r.year));
          t.appendChild(CV.h('div', { class: 'tt-big' }, CV.fmt(r.total) + (mode === 'cumulative' ? ' total' : ' citations')));
          D.chapters.forEach((c) => CV.tip.row(t, c.short, CV.fmt(r[c.id]), CV.chapterVar(c.id)));
        });
        hit.addEventListener('pointerenter', () => cols.querySelectorAll('g').forEach((x) => x.classList.toggle('muted', x !== g)));
        hit.addEventListener('pointerleave', () => cols.querySelectorAll('g').forEach((x) => x.classList.remove('muted')));
      });
    }
  };

  /* --------------------------------------------------------------- h-index */
  charts.hindex = function (el) {
    CV.responsive(el, (W) => {
      const H = el.clientHeight || 240, m = { t: 22, r: 8, b: 26, l: 34 };
      const s = frame(el, W, H);
      const pubs = D.pubs.slice().sort((a, b) => b.cites.epmc - a.cites.epmc);
      const h = M.sources.epmc.h, n = pubs.length;
      const cap = Math.ceil((h * 3.2) / 25) * 25;
      const y = CV.linear(0, cap, H - m.b, m.t);
      const bw = (W - m.l - m.r) / n, barW = Math.max(2, Math.min(24, bw - 2));
      const x = (rank) => m.l + bw * rank; // rank 0..n
      yAxis(s, CV.ticks(cap, 4).filter((t) => t <= cap), y, m.l, W - m.r);
      svg('line', { class: 'axis', x1: m.l, x2: W - m.r, y1: H - m.b + 0.5, y2: H - m.b + 0.5, style: 'stroke:var(--axis)' }, s);
      pubs.forEach((p, i) => {
        const v = p.cites.epmc, capped = v > cap;
        const top = y(Math.min(v, cap));
        const fill = i < h ? 'var(--s1)' : 'var(--axis)';
        svg('path', { d: CV.barPath(x(i) + (bw - barW) / 2, top, barW, H - m.b - top), style: `fill:${fill}` }, s);
        if (capped) svg('path', { d: `M${x(i)},${top + 9}l${bw},-4`, style: 'stroke:var(--surface)', 'stroke-width': 2 }, s);
        const hit = svg('rect', { class: 'hit', x: x(i), y: m.t, width: bw, height: H - m.t - m.b }, s);
        CV.hover(hit, (t) => {
          CV.tip.title(t, `#${i + 1} · ${p.year}`);
          t.appendChild(CV.h('div', { style: { fontFamily: 'var(--font-serif)', fontSize: '13.5px', margin: '2px 0 6px' } }, p.title.length > 90 ? p.title.slice(0, 88) + '…' : p.title));
          CV.tip.row(t, 'Citations (Europe PMC)', CV.fmt(v));
        }, () => CV.emit('show-pub', p.id));
      });
      text(s, x(0) + bw / 2, m.t - 8, `${pubs[0].cites.epmc} ↑`, { 'text-anchor': 'start', class: 'annot' });
      // diagonal y = rank and the h-square
      svg('line', { x1: x(0), y1: y(0), x2: x(Math.min(n, cap)), y2: y(Math.min(n, cap)), style: 'stroke:var(--ink-2)', 'stroke-width': 1 }, s);
      svg('rect', { x: x(0), y: y(h), width: x(h) - x(0), height: y(0) - y(h), fill: 'none', style: 'stroke:var(--ink)', 'stroke-width': 1.5 }, s);
      text(s, x(h) + 6, y(h) - 6, `h = ${h}`, { class: 'label-strong' });
      for (const r of [1, 10, 20, 30, 40].filter((r) => r <= n)) text(s, x(r - 0.5), H - m.b + 16, String(r), { 'text-anchor': 'middle' });
    });
  };

  /* ------------------------------------------------------------------ FWCI */
  charts.fwci = function (el) {
    CV.responsive(el, (W) => {
      const H = el.clientHeight || 240, m = { t: 14, r: 10, b: 26, l: 34 };
      const s = frame(el, W, H);
      const pubs = D.pubs.filter((p) => p.fwci > 0);
      const lo = Math.min(0.5, Math.min(...pubs.map((p) => p.fwci)) * 0.8);
      const hi = Math.max(30, Math.max(...pubs.map((p) => p.fwci)) * 1.15);
      const y = CV.log(lo, hi, H - m.b, m.t);
      const [y0, y1] = M.span;
      const x = CV.linear(y0 - 0.6, y1 + 0.6, m.l, W - m.r);
      const grid = svg('g', { class: 'grid' }, s);
      [0.5, 1, 2, 5, 10, 20, 50].filter((t) => t >= lo && t <= hi).forEach((t) => {
        svg('line', { x1: m.l, x2: W - m.r, y1: Math.round(y(t)) + 0.5, y2: Math.round(y(t)) + 0.5 }, grid);
        text(s, m.l - 6, y(t) + 4, String(t), { 'text-anchor': 'end' });
      });
      svg('line', { x1: m.l, x2: W - m.r, y1: y(1), y2: y(1), style: 'stroke:var(--ink-2)', 'stroke-width': 1.5 }, s);
      // early articles all sit above the line, so the reference label goes below it on the left
      text(s, m.l + 4, y(1) + 14, 'World average = 1', { 'text-anchor': 'start' });
      for (let yr = y0 + (y0 % 2); yr <= y1; yr += 2) text(s, x(yr), H - m.b + 16, '’' + String(yr).slice(2), { 'text-anchor': 'middle' });
      const byYear = {};
      pubs.forEach((p) => (byYear[p.year] = byYear[p.year] || []).push(p));
      const step = Math.min(7, (x(1) - x(0)) / 3);
      Object.values(byYear).forEach((list) => {
        list.sort((a, b) => a.fwci - b.fwci);
        list.forEach((p, i) => {
          const cx = x(p.year) + (i - (list.length - 1) / 2) * step * (list.length > 4 ? 0.6 : 1);
          const g = svg('g', { tabindex: 0, role: 'button', 'aria-label': `${p.title}, ${p.year}: FWCI ${p.fwci}` }, s);
          svg('circle', { cx, cy: y(p.fwci), r: 12, class: 'hit' }, g);
          svg('circle', { cx, cy: y(p.fwci), r: 4.5, style: `fill:${CV.chapterVar(p.chapter)};stroke:var(--surface)`, 'stroke-width': 2 }, g);
          CV.hover(g, (t) => {
            CV.tip.title(t, `${p.year} · ${p.journal}`);
            t.appendChild(CV.h('div', { style: { fontFamily: 'var(--font-serif)', fontSize: '13.5px', margin: '2px 0 6px' } }, p.title.length > 90 ? p.title.slice(0, 88) + '…' : p.title));
            CV.tip.row(t, 'FWCI', p.fwci.toFixed(2), CV.chapterVar(p.chapter));
            if (p.percentile != null) CV.tip.row(t, 'Field percentile', p.percentile.toFixed(1));
            CV.tip.row(t, 'Citations (Europe PMC)', CV.fmt(p.cites.epmc));
          }, () => CV.emit('show-pub', p.id));
        });
      });
    });
  };

  /* ---------------------------------------------------- collaboration lanes */
  charts.swimlane = function (el) {
    const top = D.coauthors.slice(0, 16);
    CV.responsive(el, (W) => {
      const rowH = 28, m = { t: 6, r: 14, b: 24, l: Math.min(190, Math.max(120, W * 0.22)) };
      const H = m.t + rowH * top.length + m.b;
      const s = frame(el, W, H);
      const [y0, y1] = M.span;
      const x = CV.linear(y0, y1, m.l + 14, W - m.r - 10);
      const grid = svg('g', { class: 'grid' }, s);
      for (let yr = y0; yr <= y1; yr++) {
        svg('line', { x1: Math.round(x(yr)) + 0.5, x2: Math.round(x(yr)) + 0.5, y1: m.t, y2: H - m.b }, grid);
        if (W > 640 || yr % 2 === 1) text(s, x(yr), H - m.b + 16, W > 640 ? String(yr) : '’' + String(yr).slice(2), { 'text-anchor': 'middle' });
      }
      top.forEach((c, i) => {
        const cy = m.t + rowH * i + rowH / 2;
        const row = svg('g', { class: 'row', tabindex: 0, role: 'button', 'aria-label': `${c.name}: ${c.n} shared articles, ${c.years[0]}–${c.years[1]}. Show in network.` }, s);
        svg('rect', { class: 'row-bg', x: 0, y: cy - rowH / 2, width: W, height: rowH, rx: 6 }, row);
        text(row, 4, cy + 4, c.name, { class: 'name' });
        const ys = {};
        c.papers.forEach((id) => {
          const p = CV.pubById.get(id);
          (ys[p.year] = ys[p.year] || []).push(p);
        });
        const yrs = Object.keys(ys).map(Number).sort((a, b) => a - b);
        if (yrs.length > 1) svg('line', { class: 'span', x1: x(yrs[0]), x2: x(yrs[yrs.length - 1]), y1: cy, y2: cy }, row);
        yrs.forEach((yr) => {
          const list = ys[yr];
          const cnt = {};
          list.forEach((p) => (cnt[p.chapter] = (cnt[p.chapter] || 0) + 1));
          const ch = Object.keys(cnt).sort((a, b) => cnt[b] - cnt[a])[0];
          const dot = svg('circle', { cx: x(yr), cy, r: Math.min(rowH / 2 - 2, 3.5 + 2.2 * Math.sqrt(list.length)), style: `fill:${CV.chapterVar(ch)};stroke:var(--surface)`, 'stroke-width': 2 }, row);
          CV.hover(dot, (t) => {
            CV.tip.title(t, `${c.name} · ${yr}`);
            t.appendChild(CV.h('div', { class: 'tt-big' }, `${list.length} shared article${list.length > 1 ? 's' : ''}`));
            list.slice(0, 4).forEach((p) => t.appendChild(CV.h('div', { style: { fontFamily: 'var(--font-serif)', marginTop: '4px' } }, '· ' + (p.title.length > 70 ? p.title.slice(0, 68) + '…' : p.title))));
            if (list.length > 4) t.appendChild(CV.h('div', { class: 'tt-title' }, `+${list.length - 4} more`));
          });
        });
        const go = () => { CV.emit('focus-node', c.k); CV.scrollTo('network'); };
        row.addEventListener('click', go);
        row.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
      });
    });
  };

  /* ---------------------------------------------------------- theme matrix */
  const RAMP = ['var(--q200)', 'var(--q350)', 'var(--q450)', 'var(--q550)', 'var(--q700)'];
  charts.matrix = function (el) {
    const groups = [['region', 'Brain regions'], ['condition', 'Conditions'], ['method', 'Methods'], ['construct', 'Constructs']];
    const rows = [];
    groups.forEach(([dim, label]) => {
      const tags = D.tags[dim].filter((t) => t.n >= 2).sort((a, b) => b.n - a.n).slice(0, 5);
      if (!tags.length) return;
      rows.push({ group: label });
      tags.forEach((t) => rows.push({ dim, label: t.label, n: t.n }));
    });
    CV.responsive(el, (W) => {
      const [y0, y1] = M.span, years = y1 - y0 + 1;
      const m = { t: 18, r: 4, b: 4, l: Math.min(170, Math.max(118, W * 0.3)) };
      const cw = Math.min(30, (W - m.l - m.r) / years), rh = 20, gh = 24;
      const H = m.t + rows.reduce((h, r) => h + (r.group ? gh : rh), 0) + m.b;
      const s = frame(el, W, H);
      for (let i = 0; i < years; i++) if (cw > 24 || i % 2 === 0) text(s, m.l + cw * i + cw / 2, 12, '’' + String(y0 + i).slice(2), { 'text-anchor': 'middle' });
      let yy = m.t;
      rows.forEach((r) => {
        if (r.group) { text(s, 0, yy + 17, r.group, { class: 'group' }); yy += gh; return; }
        text(s, 0, yy + 14, r.label, { class: 'row' });
        for (let i = 0; i < years; i++) {
          const year = y0 + i;
          const pubs = D.pubs.filter((p) => p.year === year && p.tags[r.dim].includes(r.label));
          const n = pubs.length;
          const cell = svg('rect', { class: 'cell', x: m.l + cw * i, y: yy, width: cw, height: rh, rx: 3,
            style: `fill:${n ? RAMP[Math.min(n, 5) - 1] : 'var(--q-empty)'}`, tabindex: n ? 0 : null, role: n ? 'button' : null,
            'aria-label': n ? `${r.label}, ${year}: ${n} article${n > 1 ? 's' : ''}. Filter publications.` : null }, s);
          if (n) CV.hover(cell, (t) => {
            CV.tip.title(t, `${r.label} · ${year}`);
            t.appendChild(CV.h('div', { class: 'tt-big' }, `${n} article${n > 1 ? 's' : ''}`));
            pubs.slice(0, 4).forEach((p) => t.appendChild(CV.h('div', { style: { fontFamily: 'var(--font-serif)', marginTop: '4px' } }, '· ' + (p.title.length > 70 ? p.title.slice(0, 68) + '…' : p.title))));
          }, () => CV.emit('filter', { theme: r.label, year }));
        }
        yy += rh;
      });
    });
  };

  /* ------------------------------------------------------- career timeline */
  function num(s, isEnd) {
    if (!s) return PARTIAL + 0.92;
    const [y, mo] = s.split('-').map(Number);
    return mo ? y + (mo - 1) / 12 : y + (isEnd ? 0.5 : 0.5);
  }
  const SHORT_ORG = {
    'University of Illinois at Chicago': 'UIC', 'Radboud University Nijmegen': 'Radboud', 'University of Chicago': 'UChicago',
    'Wayne State University': 'Wayne State', 'University of New Brunswick': 'UNB',
  };
  charts.career = function (el) {
    const colour = { 'University of Illinois at Chicago': 'uic', 'Radboud University Nijmegen': 'radboud', 'University of Chicago': 'early', 'Wayne State University': 'early' };
    CV.responsive(el, (W) => {
      const m = { t: 8, r: 12, b: 26, l: W > 560 ? 92 : 12 }, trackH = 30, gap = 10;
      const tracks = [['Research', D.positions.filter((p) => p.track === 'research')], ['Industry', D.positions.filter((p) => p.track === 'industry')], ['Education', D.education]];
      const pubsH = 58;
      const H = m.t + pubsH + gap + tracks.length * (trackH + gap) + m.b;
      const s = frame(el, W, H);
      const x0 = 1997, x1 = PARTIAL + 1;
      const x = CV.linear(x0, x1, m.l, W - m.r);
      const grid = svg('g', { class: 'grid' }, s);
      const stepY = W > 700 ? 2 : 5;
      for (let yr = x0 + 3; yr <= x1; yr++) {
        if (yr % stepY) continue;
        svg('line', { x1: Math.round(x(yr)) + 0.5, x2: Math.round(x(yr)) + 0.5, y1: m.t, y2: H - m.b }, grid);
        text(s, x(yr), H - m.b + 16, String(yr), { 'text-anchor': 'middle' });
      }
      // each article is one small block, stacked in its year and coloured by chapter
      const per = {};
      D.pubs.slice().sort((a, b) => a.chapter.localeCompare(b.chapter)).forEach((p) => (per[p.year] = per[p.year] || []).push(p));
      const maxPer = Math.max(...Object.values(per).map((a) => a.length));
      const pitch = Math.min(6, (pubsH - 4) / maxPer), blockH = pitch - 1.5, blockW = Math.min(16, (x(2001) - x(2000)) * 0.55);
      if (m.l > 20) text(s, 0, m.t + pubsH / 2 + 4, 'Articles', { class: 'track-label' });
      Object.entries(per).forEach(([yr, list]) => {
        const g = svg('g', { tabindex: 0, role: 'button', 'aria-label': `${yr}: ${list.length} article${list.length > 1 ? 's' : ''}. Filter publications.` }, s);
        const cx = x(+yr + 0.5);
        list.forEach((p, i) => svg('rect', { x: cx - blockW / 2, y: m.t + pubsH - (i + 1) * pitch, width: blockW, height: blockH, rx: 1, style: `fill:${CV.chapterVar(p.chapter)}` }, g));
        svg('rect', { class: 'hit', x: x(+yr), y: m.t, width: x(+yr + 1) - x(+yr), height: pubsH }, g);
        CV.hover(g, (t) => { CV.tip.title(t, yr); t.appendChild(CV.h('div', { class: 'tt-big' }, `${list.length} article${list.length > 1 ? 's' : ''}`)); t.appendChild(CV.h('div', { class: 'tt-title', style: { marginTop: '4px' } }, 'Click to filter')); },
          () => CV.emit('filter', { year: +yr }));
      });
      tracks.forEach(([label, items], ti) => {
        const ty = m.t + pubsH + gap + ti * (trackH + gap);
        if (m.l > 20) text(s, 0, ty + trackH / 2 + 4, label, { class: 'track-label' });
        items.forEach((it) => {
          const a = x(num(it.start)), b = x(num(it.end, true));
          const w = Math.max(3, b - a - 2);
          const cls = label === 'Education' ? 'edu' : label === 'Industry' ? 'industry' : '';
          const ch = colour[it.org];
          const g = svg('g', { tabindex: 0, 'aria-label': `${it.title || it.degree}, ${it.org}` }, s);
          svg('rect', { class: 'bar ' + cls, x: a, y: ty, width: w, height: trackH, rx: 6, style: ch && !cls ? `fill:${CV.chapterVar(ch)}` : null }, g);
          const lbl = SHORT_ORG[it.org] || (cls === 'industry' ? 'Industry' : it.org);
          if (lbl.length * 6.4 + 12 < w) text(g, a + 8, ty + trackH / 2 + 4, lbl, { class: 'bar-label' + (cls === 'edu' ? ' dark' : '') });
          CV.hover(g, (t) => {
            CV.tip.title(t, `${it.start.slice(0, 4)} – ${it.end ? it.end.slice(0, 4) : 'present'}`);
            t.appendChild(CV.h('div', { class: 'tt-big' }, it.title || it.degree));
            t.appendChild(CV.h('div', null, `${it.org} · ${it.city}`));
          });
        });
      });
      const now = svg('g', { class: 'now' }, s);
      svg('line', { x1: x(PARTIAL + 0.92), x2: x(PARTIAL + 0.92), y1: m.t, y2: H - m.b }, now);
    });
  };

  /* ------------------------------------------------- per-article sparklines */
  charts.pubSparks = function () {
    document.querySelectorAll('svg[data-spark]').forEach((el) => {
      const p = CV.pubById.get(el.dataset.spark);
      if (!p) return;
      const W = 130, H = 34;
      el.setAttribute('viewBox', `0 0 ${W} ${H}`);
      const years = [];
      for (let y = p.year; y <= PARTIAL; y++) years.push([y, p.by_year[y] || 0]);
      const max = Math.max(1, ...years.map((d) => d[1]));
      const bw = W / years.length, barW = Math.max(1.5, bw - 1.5);
      const peak = years.reduce((a, b) => (b[1] > a[1] ? b : a));
      years.forEach(([y, v], i) => {
        const h = Math.max(v ? 1.5 : 0, (v / max) * (H - 2));
        if (!h) return;
        svg('path', { d: CV.barPath(i * bw, H - h, barW, h, 1.5), style: `fill:${y === peak[0] ? 'var(--s1)' : 'var(--axis)'};${y === PARTIAL ? 'opacity:.5' : ''}` }, el);
      });
      el.setAttribute('aria-label', `Citations per year since ${p.year}; peak ${peak[1]} in ${peak[0]}.`);
      el.addEventListener('pointerenter', (e) => CV.tip.show(e, (t) => {
        CV.tip.title(t, 'Citations per year (Europe PMC)');
        CV.tip.row(t, `Peak (${peak[0]})`, String(peak[1]), 'var(--s1)');
        CV.tip.row(t, `${PARTIAL - 1}`, String(p.by_year[PARTIAL - 1] || 0));
        CV.tip.row(t, 'Total', CV.fmt(p.cites.epmc));
      }));
      el.addEventListener('pointermove', (e) => CV.tip.move(e));
      el.addEventListener('pointerleave', () => CV.tip.hide());
    });
  };

  /* ------------------------------------------------ year filter histogram */
  charts.yearHist = function (el, getSelected, onSelect) {
    const r = CV.responsive(el, draw);
    function draw(W) {
      const H = 74, m = { t: 6, b: 20 };
      const s = frame(el, W, H);
      const [y0, y1] = M.span;
      const rows = M.pubs_by_year;
      const n = rows.length, bw = W / n, barW = Math.min(24, bw * 0.6);
      const max = Math.max(...rows.map((r) => STACK.reduce((a, k) => a + r[k], 0)));
      const y = CV.linear(0, max, H - m.b, m.t);
      const sel = getSelected();
      svg('line', { x1: 0, x2: W, y1: H - m.b + 0.5, y2: H - m.b + 0.5, style: 'stroke:var(--axis)' }, s);
      rows.forEach((r, i) => {
        const total = STACK.reduce((a, k) => a + r[k], 0);
        const cx = bw * i + bw / 2, x0 = cx - barW / 2;
        const g = svg('g', { tabindex: 0, role: 'button', 'aria-pressed': String(sel === r.year), 'aria-label': `${r.year}: ${total} articles` }, s);
        if (sel && sel !== r.year) g.setAttribute('opacity', 0.3);
        let acc = 0;
        const present = STACK.filter((k) => r[k] > 0);
        present.forEach((k, j) => {
          const ya = y(acc), yb = y(acc + r[k]); acc += r[k];
          const h = ya - yb - (j > 0 ? 2 : 0);
          svg('path', { d: j === present.length - 1 ? CV.barPath(x0, yb, barW, h, 3) : `M${x0},${yb}h${barW}v${h}h${-barW}Z`, style: `fill:${CV.chapterVar(k)}` }, g);
        });
        if (W > 520 || i % 2 === 0) text(s, cx, H - 4, W > 620 ? String(r.year) : '’' + String(r.year).slice(2), { 'text-anchor': 'middle', class: sel === r.year ? 'label-strong' : '' });
        svg('rect', { class: 'hit', x: bw * i, y: 0, width: bw, height: H }, g);
        CV.hover(g, (t) => {
          CV.tip.title(t, String(r.year));
          t.appendChild(CV.h('div', { class: 'tt-big' }, `${total} article${total === 1 ? '' : 's'}`));
          D.chapters.forEach((c) => r[c.id] && CV.tip.row(t, c.short, String(r[c.id]), CV.chapterVar(c.id)));
          t.appendChild(CV.h('div', { class: 'tt-title', style: { marginTop: '4px' } }, sel === r.year ? 'Click to clear' : 'Click to filter'));
        }, () => onSelect(sel === r.year ? null : r.year));
      });
    }
    return r;
  };
})();
