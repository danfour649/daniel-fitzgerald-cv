/* Anatomy & geography: a schematic midline brain with selectable regions,
   and an Equal Earth world map (projected at build time) with collaborating
   cities and the career path. */
(function () {
  'use strict';
  const CV = window.CV;
  if (!CV || !CV.D) return;
  const D = CV.D, svg = CV.svg, text = CV.text;

  /* ---------------------------------------------------------------- brain */
  // Midline (sagittal) schematic, anterior to the left. Region anchors are
  // approximate; deep/lateral structures are projected onto the midline.
  const REGIONS = {
    'Prefrontal cortex': { x: 96, y: 128, lx: -2, ly: -30, a: 'middle' },
    'Orbitofrontal cortex': { x: 112, y: 228, lx: -4, ly: 36, a: 'middle' },
    'Anterior cingulate': { x: 182, y: 142, lx: 0, ly: -27, a: 'middle' },
    'Striatum': { x: 236, y: 170, lx: 0, ly: -18, a: 'middle' },
    'Insula': { x: 236, y: 210, lx: 18, ly: 4, a: 'start' },
    'Amygdala': { x: 192, y: 250, lx: 0, ly: 46, a: 'middle' },
    'Hippocampus': { x: 250, y: 252, lx: 14, ly: 22, a: 'start' },
    'Thalamus': { x: 288, y: 188, lx: 14, ly: 4, a: 'start' },
    'Default mode network': { x: 372, y: 140, lx: 0, ly: -18, a: 'middle', label: 'Posterior cingulate / DMN' },
  };
  function brain() {
    const el = document.getElementById('chart-brain');
    if (!el) return;
    const s = svg('svg', { viewBox: '0 0 520 380', role: 'presentation' }, el);
    const defs = svg('defs', null, s);
    const grad = svg('radialGradient', { id: 'brain-glow', cx: '50%', cy: '50%', r: '50%' }, defs);
    svg('stop', { offset: '0%', 'stop-color': 'currentColor', 'stop-opacity': 0.06 }, grad);
    svg('stop', { offset: '100%', 'stop-color': 'currentColor', 'stop-opacity': 0 }, grad);
    // cerebellum & brainstem behind the cerebrum
    svg('path', { class: 'stem', d: 'M270 246C264 286 271 326 283 372L319 372C311 326 314 290 324 252Z' }, s);
    svg('path', { class: 'cerebellum', d: 'M330 262C352 244 418 246 448 262C476 278 474 318 446 334C414 352 356 348 334 324C316 304 314 276 330 262Z' }, s);
    const fol = svg('g', { class: 'sulcus', style: 'opacity:.5' }, s);
    ['M342 284C372 276 420 278 458 292', 'M340 302C372 296 420 300 456 310', 'M348 320C376 318 410 322 440 328'].forEach((d) => svg('path', { d }, fol));
    // cerebrum outline
    svg('path', { class: 'outline', d: 'M62 212C34 174 38 108 92 70C146 32 248 20 330 36C410 52 470 102 480 166C486 210 468 248 434 260C404 268 372 260 346 250C322 242 302 238 286 242C262 248 238 262 206 264C176 266 150 258 126 252C98 246 76 234 62 212Z' }, s);
    // corpus callosum & key sulci
    svg('path', { class: 'cc', d: 'M168 178C158 148 192 122 254 118C318 114 360 136 362 168C362 182 348 186 340 176C330 154 302 142 256 142C208 142 190 156 188 174C186 186 174 190 168 178Z' }, s);
    const sul = svg('g', { class: 'sulcus' }, s);
    ['M134 176C132 118 196 86 272 88C336 90 380 108 398 136', 'M408 110C424 152 416 190 400 212', 'M400 216C424 218 448 222 474 230', 'M224 40C230 64 240 80 256 90', 'M88 118C100 102 116 96 134 96'].forEach((d) => svg('path', { d }, sul));
    const labels = svg('g', { style: 'font:500 10.5px var(--font-sans);fill:var(--ink-3)' }, s);
    [['Frontal', 70, 60], ['Parietal', 380, 58], ['Occipital', 472, 150], ['Cerebellum', 396, 362], ['Corpus callosum', 260, 132]].forEach(([t, x, y]) => text(labels, x, y, t, { 'text-anchor': 'middle', style: t === 'Corpus callosum' ? 'font-size:9.5px' : null }));
    const regions = D.tags.region.slice().sort((a, b) => b.n - a.n);
    const g = svg('g', null, s);
    regions.slice().reverse().forEach((r) => {
      const pos = REGIONS[r.label];
      if (!pos) return;
      const rad = 6 + 3 * Math.sqrt(r.n);
      const node = svg('g', { class: 'region', tabindex: 0, role: 'button', 'aria-label': `${r.label}: ${r.n} article${r.n > 1 ? 's' : ''}. Filter publications.`, 'data-tag': r.label }, g);
      svg('circle', { class: 'halo', cx: pos.x, cy: pos.y, r: rad + 9 }, node);
      svg('circle', { class: 'core', cx: pos.x, cy: pos.y, r: rad }, node);
      if (rad >= 10) text(node, pos.x, pos.y + 4, String(r.n), { class: 'n', 'text-anchor': 'middle' });
      text(node, pos.x + pos.lx, pos.y + pos.ly, (pos.label || r.label) + (rad < 10 ? ` · ${r.n}` : ''), { 'text-anchor': pos.a });
      CV.hover(node, (t) => {
        CV.tip.title(t, 'Brain region');
        t.appendChild(CV.h('div', { class: 'tt-big' }, r.label));
        CV.tip.row(t, 'Articles', String(r.n), 'var(--q500)');
        CV.tip.row(t, 'Years', r.years[0] === r.years[r.years.length - 1] ? String(r.years[0]) : `${r.years[0]}–${r.years[r.years.length - 1]}`);
        t.appendChild(CV.h('div', { class: 'tt-title', style: { marginTop: '4px' } }, 'Click to filter publications'));
      }, () => {
        CV.emit('filter', { theme: r.label });
        CV.scrollTo('publications');
      });
    });
    CV.on('filters-changed', (st) => g.querySelectorAll('.region').forEach((n) => n.classList.toggle('active', st.theme === n.dataset.tag)));
  }

  /* ------------------------------------------------------------------ map */
  function map() {
    const el = document.getElementById('chart-map');
    if (!el) return;
    const W = D.map.w, H = D.map.h, ASPECT = 2.5;
    const figure = el.closest('figure');
    // region presets computed from the data
    const bbox = (pts, pad) => {
      const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y);
      let x0 = Math.min(...xs) - pad, x1 = Math.max(...xs) + pad, y0 = Math.min(...ys) - pad, y1 = Math.max(...ys) + pad;
      const aspect = ASPECT, w = x1 - x0, hgt = y1 - y0;
      if (w / hgt > aspect) { const nh = w / aspect; y0 -= (nh - hgt) / 2; y1 = y0 + nh; } else { const nw = hgt * aspect; x0 -= (nw - w) / 2; x1 = x0 + nw; }
      return [x0, y0, x1 - x0, y1 - y0];
    };
    const na = D.places.filter((p) => p.country === 'US' || p.country === 'CA').concat(D.career_path.filter((p) => /NB|IL|MI/.test(p.city)));
    const eu = D.places.filter((p) => ['NL', 'GB', 'DE', 'IT', 'FR', 'BE', 'CH'].includes(p.country));
    // "World" is cropped to the inhabited band around the data (no polar caps)
    const all = D.places.concat(D.career_path), wh = W / ASPECT;
    const cy = (Math.min(...all.map((p) => p.y)) + Math.max(...all.map((p) => p.y))) / 2;
    const PRESETS = { world: [0, Math.max(0, Math.min(H - wh, cy - wh / 2)), W, wh], na: bbox(na, 26), eu: bbox(eu, 30) };
    const header = figure.querySelector('header');
    const ctl = CV.h('div', { class: 'segmented', role: 'group', 'aria-label': 'Map region' },
      ...[['world', 'World'], ['na', 'North America'], ['eu', 'Europe']].map(([k, l]) => CV.h('button', { type: 'button', 'data-view': k, 'aria-pressed': String(k === 'world') }, l)));
    header.appendChild(ctl);

    const s = svg('svg', { viewBox: PRESETS.world.join(' '), preserveAspectRatio: 'xMidYMid meet' }, el);
    s.style.display = 'block';
    const outline = svg('path', { class: 'sphere' }, s);
    // Equal Earth outline: sample the projected edge at ±180°
    outline.setAttribute('d', sphereOutline(W, H));
    const land = svg('g', null, s);
    D.world.forEach((c) => { const p = svg('path', { class: 'land' + (c.on ? ' on' : ''), d: c.d }, land); const t = svg('title', null, p); t.textContent = c.name; });
    const route = svg('g', null, s);
    const dots = svg('g', null, s);
    const labels = svg('g', null, s);
    let current = 'world';

    function draw() {
      const vb = PRESETS[current], k = W / vb[2];
      CV.clear(route); CV.clear(dots); CV.clear(labels);
      // career path: Fredericton → positions in order, as gentle arcs
      const home = D.career_path[D.career_path.length - 1];
      const stops = [{ x: home.x, y: home.y, city: 'Fredericton, NB', org: 'University of New Brunswick', start: '1997' }].concat(D.career_path);
      let d = `M${stops[0].x},${stops[0].y}`;
      for (let i = 1; i < stops.length; i++) {
        const a = stops[i - 1], b = stops[i];
        if (a.x === b.x && a.y === b.y) continue;
        const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2, len = Math.hypot(b.x - a.x, b.y - a.y);
        d += ` Q${mx},${my - len * 0.22} ${b.x},${b.y}`;
      }
      svg('path', { class: 'career', d, 'stroke-width': 1.6 / k, 'stroke-dasharray': `${2 / k} ${5 / k}` }, route);
      const seen = new Set();
      stops.forEach((p) => {
        const key = p.x + ',' + p.y;
        if (seen.has(key)) return; seen.add(key);
        svg('circle', { class: 'career-stop', cx: p.x, cy: p.y, r: 4.2 / k, 'stroke-width': 1.8 / k }, route);
      });
      // cities (largest drawn first so small ones stay on top)
      D.places.slice().sort((a, b) => b.papers - a.papers).forEach((p) => {
        const r = (2.4 + 2.1 * Math.sqrt(p.papers)) / Math.sqrt(k);
        const g = svg('g', { class: 'place', tabindex: 0, role: 'img', 'aria-label': `${p.city}, ${p.country}: ${p.papers} articles; ${p.insts.join('; ')}` }, dots);
        svg('circle', { class: 'dot', cx: p.x, cy: p.y, r, 'stroke-width': 1.5 / k }, g);
        svg('circle', { class: 'hit', cx: p.x, cy: p.y, r: Math.max(r, 12 / k) }, g);
        CV.hover(g, (t) => {
          CV.tip.title(t, `${p.city}, ${p.country}`);
          t.appendChild(CV.h('div', { class: 'tt-big' }, `${p.papers} article${p.papers > 1 ? 's' : ''}`));
          CV.tip.row(t, 'Authors based here', String(p.people));
          p.insts.slice(0, 4).forEach((n) => t.appendChild(CV.h('div', { style: { marginTop: '3px' } }, '· ' + n)));
          if (p.insts.length > 4) t.appendChild(CV.h('div', { class: 'tt-title' }, `+${p.insts.length - 4} more`));
        });
      });
      // selective labels
      const want = current === 'world' ? ['Chicago', 'Nijmegen', 'Melbourne', 'Fredericton'] :
        current === 'na' ? D.places.filter((p) => (p.country === 'US' || p.country === 'CA') && p.papers >= 2).map((p) => p.city).concat(['Fredericton']) :
          eu.map((p) => p.city);
      const placed = [];
      want.forEach((city) => {
        const p = D.places.find((q) => q.city === city) || (city === 'Fredericton' ? { x: home.x, y: home.y, papers: 0 } : null);
        if (!p) return;
        const r = (2.4 + 2.1 * Math.sqrt(p.papers || 1)) / Math.sqrt(k);
        const lx = p.x + r + 3 / k, ly = p.y + 4 / k;
        if (placed.some((q) => Math.abs(q[0] - lx) < 60 / k && Math.abs(q[1] - ly) < 12 / k)) return;
        placed.push([lx, ly]);
        text(labels, lx, ly, city, { class: 'city-label', style: `font-size:${11.5 / k}px;stroke-width:${3 / k}px` });
      });
    }
    function go(view) {
      if (view === current) return;
      const from = s.getAttribute('viewBox').split(' ').map(Number), to = PRESETS[view];
      current = view;
      ctl.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === view)));
      draw();
      if (CV.reducedMotion) { s.setAttribute('viewBox', to.join(' ')); return; }
      const t0 = performance.now(), dur = 650;
      const step = (now) => {
        const t = Math.min(1, (now - t0) / dur), e = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
        s.setAttribute('viewBox', from.map((v, i) => (v + (to[i] - v) * e).toFixed(2)).join(' '));
        if (t < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    }
    ctl.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) go(b.dataset.view); });
    draw();
  }

  function sphereOutline(W, H) {
    // Equal Earth: x ∝ λ·cos θ / (…); sample the ±180° meridians.
    const A1 = 1.340264, A2 = -0.081106, A3 = 0.000893, A4 = 0.003796, M = Math.sqrt(3) / 2;
    const proj = (lon, lat) => {
      const l = (lon * Math.PI) / 180, p = (lat * Math.PI) / 180, th = Math.asin(M * Math.sin(p)), t2 = th * th, t6 = t2 * t2 * t2;
      return [(l * Math.cos(th)) / (M * (A1 + 3 * A2 * t2 + t6 * (7 * A3 + 9 * A4 * t2))), th * (A1 + A2 * t2 + t6 * (A3 + A4 * t2))];
    };
    const xMax = proj(180, 0)[0], yMax = proj(0, 90)[1];
    const toPx = ([x, y]) => [((x / xMax + 1) * W) / 2, ((1 - y / yMax) * H) / 2];
    const pts = [];
    for (let lat = -90; lat <= 90; lat += 3) pts.push(toPx(proj(180, lat)));
    for (let lat = 90; lat >= -90; lat -= 3) pts.push(toPx(proj(-180, lat)));
    return 'M' + pts.map((p) => p.map((v) => v.toFixed(1)).join(',')).join('L') + 'Z';
  }

  brain();
  map();
})();
