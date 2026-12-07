/* Co-author network: a small force-directed layout written for this page
   (springs + many-body repulsion + collision), rendered in SVG.
   Depth 1 = co-authors; depth 2 adds second-degree connections. */
(function () {
  'use strict';
  const CV = window.CV;
  if (!CV || !CV.D) return;
  const D = CV.D;
  const svgEl = document.getElementById('network-svg');
  if (!svgEl) return;
  const stage = svgEl.parentElement;
  const panel = document.getElementById('network-panel');
  const defaultPanel = panel.querySelector('[data-panel="default"]');
  const svg = CV.svg, h = CV.h;

  /* ---------------------------------------------------------------- model */
  let seed = 7;
  const rand = () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const SECTOR = { uic: -0.3, radboud: 2.3, early: 3.9 };

  const nodes = [], byId = new Map(), links = [];
  const me = { id: 'me', kind: 'me', name: D.profile.name, r: 17, x: 0, y: 0, vx: 0, vy: 0, fixed: true };
  nodes.push(me); byId.set('me', me);
  D.coauthors.forEach((c) => {
    const a = SECTOR[c.chapter] + (rand() - 0.5) * 1.6, rad = 60 + 150 / Math.sqrt(c.n) + rand() * 30;
    const n = { id: c.k, kind: 'co', data: c, name: c.name, chapter: c.chapter, r: 4.5 + 2.5 * Math.sqrt(c.n), x: Math.cos(a) * rad, y: Math.sin(a) * rad, vx: 0, vy: 0 };
    nodes.push(n); byId.set(n.id, n);
    links.push({ s: me, t: n, w: c.n, kind: 'me' });
  });
  D.edges.forEach(([a, b, w]) => links.push({ s: byId.get(a), t: byId.get(b), w, kind: 'co' }));
  const secondNodes = D.second.map((s) => ({ id: s.k, kind: 'second', data: s, name: s.name, r: 3.5 + 0.9 * Math.sqrt(s.via.length), x: 0, y: 0, vx: 0, vy: 0, hidden: true }));
  secondNodes.forEach((n) => { nodes.push(n); byId.set(n.id, n); n.data.via.forEach(([k, w]) => byId.has(k) && links.push({ s: n, t: byId.get(k), w, kind: 'second' })); });

  const adj = new Map(nodes.map((n) => [n.id, new Set()]));
  links.forEach((l) => { adj.get(l.s.id).add(l.t.id); adj.get(l.t.id).add(l.s.id); });

  let depth = 1;
  const hiddenChapters = new Set();
  const visible = (n) => !(n.kind === 'second' && depth < 2) && !(n.chapter && hiddenChapters.has(n.chapter));

  /* ------------------------------------------------------------ simulation */
  function tick(alpha) {
    const act = nodes.filter((n) => !(n.kind === 'second' && depth < 2));
    for (const l of links) {
      if ((l.s.kind === 'second' || l.t.kind === 'second') && depth < 2) continue;
      const dx = l.t.x - l.s.x, dy = l.t.y - l.s.y, d = Math.hypot(dx, dy) || 1;
      const L = l.kind === 'me' ? 46 + 150 / Math.sqrt(l.w) : l.kind === 'co' ? 54 : 40;
      const k = l.kind === 'me' ? 0.06 : l.kind === 'co' ? 0.04 * Math.min(l.w, 4) : 0.05;
      const f = ((d - L) / d) * alpha * k;
      if (!l.s.fixed) { l.s.vx += dx * f; l.s.vy += dy * f; }
      if (!l.t.fixed) { l.t.vx -= dx * f; l.t.vy -= dy * f; }
    }
    for (let i = 0; i < act.length; i++) {
      const a = act[i];
      for (let j = i + 1; j < act.length; j++) {
        const b = act[j];
        let dx = b.x - a.x, dy = b.y - a.y, d2 = dx * dx + dy * dy;
        if (d2 === 0) { dx = rand() - 0.5; dy = rand() - 0.5; d2 = dx * dx + dy * dy; }
        const ca = a.kind === 'second' ? 200 : 420, cb = b.kind === 'second' ? 200 : 420;
        if (d2 < 360000) {
          const f = (alpha * Math.sqrt(ca * cb)) / d2;
          if (!a.fixed) { a.vx -= dx * f; a.vy -= dy * f; }
          if (!b.fixed) { b.vx += dx * f; b.vy += dy * f; }
        }
        const min = a.r + b.r + 3, d = Math.sqrt(d2);
        if (d < min) {
          const push = ((min - d) / d) * 0.5;
          if (!a.fixed) { a.x -= dx * push; a.y -= dy * push; }
          if (!b.fixed) { b.x += dx * push; b.y += dy * push; }
        }
      }
    }
    for (const n of act) {
      if (n.fixed) { n.vx = n.vy = 0; continue; }
      n.vx -= n.x * 0.012 * alpha; n.vy -= n.y * 0.012 * alpha;
      n.vx *= 0.6; n.vy *= 0.6;
      n.x += n.vx; n.y += n.vy;
    }
  }
  function settle(iter, alpha0) {
    let a = alpha0 || 1;
    for (let i = 0; i < iter; i++) { tick(a); a *= 0.985; }
  }
  let anim;
  function animate(frames, alpha0, done) {
    cancelAnimationFrame(anim);
    if (CV.reducedMotion) { settle(frames * 2, alpha0); render(); done && done(); return; }
    let a = alpha0, f = 0;
    const step = () => {
      tick(a); tick(a * 0.99); a *= 0.975; f++;
      render();
      if (f < frames && a > 0.004) anim = requestAnimationFrame(step); else done && done();
    };
    anim = requestAnimationFrame(step);
  }

  // surname only, unless it is ambiguous (shared with another co-author or with Daniel)
  const surnameCount = new Map();
  D.coauthors.forEach((c) => { const s = c.short.replace(/ ([A-Z]+)$/, ''); surnameCount.set(s, (surnameCount.get(s) || 0) + 1); });
  const mySurname = D.profile.name.split(' ').pop();
  function coLabel(c) {
    const s = c.short.replace(/ ([A-Z]+)$/, '');
    if (surnameCount.get(s) > 1 || s === mySurname) return c.name.split(' ').slice(0, -1).map((w) => w[0] + '.').join(' ') + ' ' + s;
    return s;
  }

  /* --------------------------------------------------------------- render */
  const view = { k: 1, x: 0, y: 0 };
  const root = svg('g', null, svgEl);
  const gEdges = svg('g', null, root), gNodes = svg('g', null, root);
  links.forEach((l) => { l.el = svg('line', { class: 'edge ' + (l.kind === 'me' ? 'me' : l.kind === 'second' ? 'second' : ''), 'stroke-width': l.kind === 'co' ? Math.min(3, 0.6 + l.w * 0.5) : l.kind === 'me' ? 1 : 1 }, gEdges); });
  nodes.forEach((n) => {
    n.el = svg('g', { class: 'node ' + n.kind, 'data-id': n.id }, gNodes);
    const fill = n.kind === 'me' ? 'var(--me)' : n.kind === 'co' ? CV.chapterVar(n.chapter) : null;
    svg('circle', { r: n.r, style: fill ? `fill:${fill}` : null }, n.el);
    const txt = n.kind === 'me' ? D.profile.name : n.kind === 'co' ? coLabel(n.data) : n.name;
    n.label = CV.text(n.el, n.kind === 'me' ? 0 : n.r + 4, n.kind === 'me' ? n.r + 16 : 4, txt, { 'text-anchor': n.kind === 'me' ? 'middle' : 'start' });
    n.labelW = txt.length * (n.kind === 'me' ? 7.4 : 6.4);
  });

  function render() {
    root.setAttribute('transform', `translate(${view.x},${view.y}) scale(${view.k})`);
    svgEl.style.setProperty('--zk', view.k.toFixed(3));
    for (const l of links) {
      const on = visible(l.s) && visible(l.t);
      l.el.style.display = on ? '' : 'none';
      if (!on) continue;
      l.el.setAttribute('x1', l.s.x.toFixed(1)); l.el.setAttribute('y1', l.s.y.toFixed(1));
      l.el.setAttribute('x2', l.t.x.toFixed(1)); l.el.setAttribute('y2', l.t.y.toFixed(1));
    }
    for (const n of nodes) {
      const on = visible(n);
      n.el.style.display = on ? '' : 'none';
      if (on) n.el.setAttribute('transform', `translate(${n.x.toFixed(1)},${n.y.toFixed(1)})`);
    }
    updateLabels();
  }
  // Labels: candidates by priority, each tried right / left / above / below its
  // dot; a label that collides everywhere is dropped (the strongest are kept).
  const SIDES = [['start', 1, 0], ['end', -1, 0], ['middle', 0, -1], ['middle', 0, 1]];
  function updateLabels() {
    const k = view.k;
    const focusSet = focus ? new Set([focus.id, ...adj.get(focus.id)]) : null;
    const secondTop = new Set(D.second.slice(0, 6).map((s) => s.k));
    const cand = [];
    for (const n of nodes) {
      let show = visible(n) && (n.kind === 'me' || (n.kind === 'co' && (n.data.n >= 2 || k > 1.5)) || (n.kind === 'second' && (secondTop.has(n.id) || k > 2.2)));
      if (focusSet) show = visible(n) && (focusSet.has(n.id) && (n.kind !== 'second' || focus.kind === 'second' || k > 1.4 || secondTop.has(n.id)) || n === focus);
      n.label.style.display = 'none';
      if (show) cand.push(n);
    }
    const pri = (n) => (n === focus ? 1e6 : n.kind === 'me' ? 1e5 : n.kind === 'co' ? n.data.n * 10 : n.data.via.length);
    cand.sort((a, b) => pri(b) - pri(a));
    const placed = [];
    const obstacles = nodes.filter(visible).map((n) => {
      const sx = view.x + n.x * k, sy = view.y + n.y * k, rk = n.r * k;
      return [sx - rk, sy - rk, sx + rk, sy + rk, n];
    });
    const overlap = (a, q) => a[0] < q[2] && a[2] > q[0] && a[1] < q[3] && a[3] > q[1];
    const hits = (box, self) => placed.some((q) => overlap(box, q)) || obstacles.some((q) => q[4] !== self && overlap(box, q));
    for (const n of cand) {
      const sx = view.x + n.x * k, sy = view.y + n.y * k, w = n.labelW, rk = n.r * k;
      const sides = n.kind === 'me' ? [['middle', 0, 1]] : SIDES;
      let chosen = null;
      for (const side of sides) {
        const [, dx, dy] = side;
        const cx = sx + dx * (rk + 4), cy = sy + dy * (rk + 9);
        const box = dx > 0 ? [cx, cy - 7, cx + w, cy + 7] : dx < 0 ? [cx - w, cy - 7, cx, cy + 7] : [cx - w / 2, cy - 7, cx + w / 2, cy + 7];
        if (!hits(box, n)) { chosen = [side, box]; break; }
      }
      const forced = n === focus || n.kind === 'me' || (n.kind === 'co' && n.data.n >= 6);
      if (!chosen && forced) {
        const cx = sx + rk + 4, side = n.kind === 'me' ? ['middle', 0, 1] : SIDES[0];
        chosen = [side, n.kind === 'me' ? [sx - w / 2, sy + rk + 2, sx + w / 2, sy + rk + 18] : [cx, sy - 7, cx + w, sy + 7]];
      }
      if (!chosen) continue;
      const [[anchor, dx, dy], box] = chosen;
      placed.push(box);
      n.label.setAttribute('text-anchor', anchor);
      n.label.setAttribute('x', (dx * (n.r + 4 / k)).toFixed(1));
      n.label.setAttribute('y', (dy ? dy * (n.r + (dy > 0 ? 13 : 5) / k) : 4 / k).toFixed(1));
      n.label.style.display = '';
    }
  }
  function fit(animateFit) {
    const vis = nodes.filter(visible);
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    vis.forEach((n) => { x0 = Math.min(x0, n.x - n.r); y0 = Math.min(y0, n.y - n.r); x1 = Math.max(x1, n.x + n.r + 40); y1 = Math.max(y1, n.y + n.r + 10); });
    const W = stage.clientWidth, H = stage.clientHeight, padTop = 64, pad = 28;
    const k = Math.min((W - pad * 2) / (x1 - x0), (H - padTop - pad - 40) / (y1 - y0), 2.2);
    const target = { k, x: W / 2 - ((x0 + x1) / 2) * k, y: padTop + (H - padTop - 40) / 2 - ((y0 + y1) / 2) * k };
    tween(target, animateFit);
  }
  let tw;
  function tween(target, smooth) {
    cancelAnimationFrame(tw);
    if (!smooth || CV.reducedMotion) { Object.assign(view, target); render(); return; }
    const from = Object.assign({}, view), t0 = performance.now(), dur = 420;
    const step = (now) => {
      const t = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - t, 3);
      view.k = from.k + (target.k - from.k) * e; view.x = from.x + (target.x - from.x) * e; view.y = from.y + (target.y - from.y) * e;
      render();
      if (t < 1) tw = requestAnimationFrame(step);
    };
    tw = requestAnimationFrame(step);
  }
  function zoomBy(f, cx, cy) {
    const W = stage.clientWidth, H = stage.clientHeight;
    cx = cx == null ? W / 2 : cx; cy = cy == null ? H / 2 : cy;
    const k = Math.max(0.3, Math.min(5, view.k * f));
    const gx = (cx - view.x) / view.k, gy = (cy - view.y) / view.k;
    tween({ k, x: cx - gx * k, y: cy - gy * k }, true);
  }

  /* -------------------------------------------------------- interactions */
  let focus = null, hover = null;
  function highlight(n) {
    const set = n ? new Set([n.id, ...adj.get(n.id)]) : null;
    svgEl.classList.toggle('has-focus', !!n);
    for (const m of nodes) m.el.classList.toggle('hl', !!set && set.has(m.id));
    for (const l of links) l.el.classList.toggle('hl', !!n && (l.s === n || l.t === n));
    updateLabels();
  }
  const toLocal = (e) => { const r = svgEl.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
  const toGraph = (p) => ({ x: (p.x - view.x) / view.k, y: (p.y - view.y) / view.k });

  const pointers = new Map();
  let drag = null, pan = null, pinch = null, moved = 0;
  svgEl.addEventListener('pointerdown', (e) => {
    pointers.set(e.pointerId, toLocal(e));
    svgEl.setPointerCapture(e.pointerId);
    moved = 0;
    if (pointers.size === 2) {
      const [a, b] = [...pointers.values()];
      pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), k: view.k };
      drag = pan = null; return;
    }
    const g = e.target.closest('.node');
    if (g) { drag = byId.get(g.dataset.id); drag.fixedBefore = drag.fixed; drag.fixed = true; }
    else pan = { x: e.clientX - view.x, y: e.clientY - view.y };
    svgEl.classList.add('dragging');
  });
  svgEl.addEventListener('pointermove', (e) => {
    if (pointers.has(e.pointerId)) pointers.set(e.pointerId, toLocal(e));
    if (pinch && pointers.size === 2) {
      const [a, b] = [...pointers.values()];
      const d = Math.hypot(a.x - b.x, a.y - b.y);
      const k = Math.max(0.3, Math.min(5, pinch.k * (d / pinch.d)));
      const c = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }, g = toGraph(c);
      view.k = k; view.x = c.x - g.x * k; view.y = c.y - g.y * k; render(); return;
    }
    if (drag) {
      moved += Math.abs(e.movementX || 0) + Math.abs(e.movementY || 0);
      if (drag.id === 'me' && moved < 4) return;
      const p = toGraph(toLocal(e)); drag.x = p.x; drag.y = p.y;
      tick(0.25); render(); CV.tip.hide(); return;
    }
    if (pan) {
      moved += Math.abs(e.movementX || 0) + Math.abs(e.movementY || 0);
      view.x = e.clientX - pan.x; view.y = e.clientY - pan.y; render(); return;
    }
    const g = e.target.closest('.node');
    const n = g ? byId.get(g.dataset.id) : null;
    if (n !== hover) {
      hover = n;
      if (!focus) highlight(n);
      if (n) CV.tip.show(e, (t) => tipContent(t, n)); else CV.tip.hide();
    } else if (n) CV.tip.move(e);
  });
  const end = (e) => {
    pointers.delete(e.pointerId);
    if (pinch && pointers.size < 2) { pinch = null; return; }
    svgEl.classList.remove('dragging');
    if (drag) {
      const n = drag; n.fixed = n.fixedBefore; drag = null;
      if (moved < 4) select(n); else animate(40, 0.15);
    } else if (pan && moved < 4) select(null);
    pan = null;
  };
  svgEl.addEventListener('pointerup', end);
  svgEl.addEventListener('pointercancel', end);
  svgEl.addEventListener('pointerleave', () => { if (!drag && !pan) { hover = null; if (!focus) highlight(null); CV.tip.hide(); } });
  svgEl.addEventListener('wheel', (e) => {
    if (!(e.ctrlKey || e.metaKey)) return; // plain wheel keeps scrolling the page
    e.preventDefault();
    const p = toLocal(e);
    const k = Math.max(0.3, Math.min(5, view.k * Math.exp(-e.deltaY * 0.0022)));
    const g = toGraph(p);
    view.k = k; view.x = p.x - g.x * k; view.y = p.y - g.y * k; render();
  }, { passive: false });

  stage.querySelectorAll('[data-zoom]').forEach((b) => b.addEventListener('click', () => {
    if (b.dataset.zoom === 'in') zoomBy(1.4); else if (b.dataset.zoom === 'out') zoomBy(1 / 1.4); else { select(null); fit(true); }
  }));
  const depthCtl = stage.querySelector('[aria-label="Network depth"]');
  depthCtl.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) setDepth(+b.dataset.depth); });
  stage.querySelectorAll('.network-legend [data-chapter]').forEach((b) => b.addEventListener('click', () => {
    const id = b.dataset.chapter;
    if (hiddenChapters.has(id)) hiddenChapters.delete(id); else hiddenChapters.add(id);
    b.setAttribute('aria-pressed', String(!hiddenChapters.has(id)));
    render();
  }));

  function setDepth(d, cb) {
    if (d === depth) { cb && cb(); return; }
    depth = d;
    depthCtl.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(+b.dataset.depth === d)));
    if (d === 2) {
      secondNodes.forEach((n) => {
        const via = n.data.via.map(([k]) => byId.get(k)).filter(Boolean);
        const cx = via.reduce((a, v) => a + v.x, 0) / via.length, cy = via.reduce((a, v) => a + v.y, 0) / via.length;
        const len = Math.hypot(cx, cy) || 1;
        n.x = cx + (cx / len) * 90 + (rand() - 0.5) * 40; n.y = cy + (cy / len) * 90 + (rand() - 0.5) * 40; n.vx = n.vy = 0;
      });
    }
    if (focus && focus.kind === 'second' && d < 2) select(null);
    animate(140, 0.5, () => fit(true));
    fit(true);
    cb && setTimeout(cb, CV.reducedMotion ? 0 : 450);
  }

  const search = document.getElementById('network-search');
  function findNode(q) {
    q = q.trim().toLowerCase();
    if (!q) return null;
    const all = nodes.filter((n) => n.kind !== 'me');
    return all.find((n) => n.name.toLowerCase() === q) || all.find((n) => n.name.toLowerCase().includes(q)) ||
      all.find((n) => n.kind === 'co' && n.data.short.toLowerCase().startsWith(q));
  }
  if (search) {
    search.addEventListener('change', () => { const n = findNode(search.value); if (n) focusNode(n.id); });
    search.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); const n = findNode(search.value); if (n) focusNode(n.id); else CV.toast('No matching co-author'); } });
  }

  function focusNode(id) {
    const n = byId.get(id);
    if (!n) return;
    const go = () => {
      select(n);
      const W = stage.clientWidth, H = stage.clientHeight, k = Math.max(view.k, 1.25);
      tween({ k, x: W / 2 - n.x * k, y: H / 2 + 20 - n.y * k }, true);
    };
    if (n.kind === 'second' && depth < 2) setDepth(2, go); else go();
  }
  CV.on('focus-node', focusNode);
  document.addEventListener('click', (e) => {
    const au = e.target.closest('button.au[data-k]');
    if (au) { focusNode(au.dataset.k); CV.scrollTo('network'); return; }
    const pn = e.target.closest('[data-node]');
    if (pn && panel.contains(pn)) focusNode(pn.dataset.node);
  });

  /* ---------------------------------------------------------------- panel */
  function tipContent(t, n) {
    if (n.kind === 'me') { CV.tip.title(t, 'Profile owner'); t.appendChild(h('div', { class: 'tt-big' }, n.name)); return; }
    if (n.kind === 'co') {
      CV.tip.title(t, `Co-author · ${CV.chapterById.get(n.chapter).short}`);
      t.appendChild(h('div', { class: 'tt-big' }, n.name));
      CV.tip.row(t, 'Shared articles', String(n.data.n), CV.chapterVar(n.chapter));
      CV.tip.row(t, 'Years', n.data.years[0] === n.data.years[1] ? String(n.data.years[0]) : n.data.years.join('–'));
    } else {
      CV.tip.title(t, 'Second-degree connection');
      t.appendChild(h('div', { class: 'tt-big' }, n.name));
      CV.tip.row(t, 'Linked via co-authors', String(n.data.via.length));
      if (n.data.inst) t.appendChild(h('div', { class: 'tt-title', style: { marginTop: '4px' } }, n.data.inst));
    }
  }
  function select(n) {
    focus = n;
    nodes.forEach((m) => m.el.classList.toggle('selected', m === n));
    highlight(n);
    renderPanel(n);
  }
  const pubmedLink = (term) => 'https://pubmed.ncbi.nlm.nih.gov/?term=' + encodeURIComponent(term);
  function renderPanel(n) {
    panel.querySelectorAll('[data-panel="detail"]').forEach((x) => x.remove());
    defaultPanel.hidden = !!n;
    if (!n) return;
    const box = h('div', { 'data-panel': 'detail' });
    const back = h('button', { class: 'btn small', type: 'button', onclick: () => select(null) }, '← All collaborators');
    if (n.kind === 'me') {
      box.append(
        h('p', { class: 'eyebrow' }, 'Profile owner'), h('h3', null, n.name),
        h('div', { class: 'kv' }, kv(D.metrics.coauthors, 'co-authors'), kv(D.edges.length, 'co-author pairs'), kv(D.metrics.mean_authors, 'authors / article')),
        h('p', { class: 'small' }, `Co-authors are linked when they shared an article with Daniel. Thicker links mean more shared articles. Switch on “+ Second degree” to add the ${D.second.length} researchers most strongly connected through his co-authors (of ${CV.fmt(D.metrics.second_degree)} in total).`),
        back);
    } else if (n.kind === 'co') {
      const c = n.data, ch = CV.chapterById.get(c.chapter);
      const neigh = [...adj.get(n.id)].map((id) => byId.get(id)).filter((m) => m.kind === 'co')
        .map((m) => ({ m, w: links.find((l) => l.kind === 'co' && ((l.s === n && l.t === m) || (l.t === n && l.s === m))).w }))
        .sort((a, b) => b.w - a.w).slice(0, 6);
      const papers = c.papers.map((id) => CV.pubById.get(id)).sort((a, b) => b.year - a.year);
      box.append(
        h('p', { class: 'eyebrow' }, h('span', { class: 'legend' }, h('span', { class: 'key dot', style: { background: CV.chapterVar(c.chapter) } })), `Co-author · ${ch.short}`),
        h('h3', null, c.name),
        c.inst ? h('p', { class: 'small', style: { margin: 0 } }, c.inst + (c.country ? ` (${c.country})` : ''), ' · latest affiliation, OpenAlex') : null,
        h('div', { class: 'kv' }, kv(c.n, c.n === 1 ? 'shared article' : 'shared articles'), kv(c.years[1] - c.years[0] + 1, c.years[0] === c.years[1] ? `year · ${c.years[0]}` : `years · ${c.years[0]}–${String(c.years[1]).slice(2)}`), kv(c.works ? CV.compact(c.works) : '—', 'works in total')),
        h('div', null, h('h4', { class: 'eyebrow', style: { margin: '4px 0 8px' } }, 'Shared articles'),
          h('ul', { class: 'panel-papers' }, papers.map((p) => h('li', null, h('span', { class: 'y' }, String(p.year)), h('a', { href: '#pmid-' + p.id, onclick: (e) => { e.preventDefault(); CV.emit('show-pub', p.id); } }, p.title))))),
        neigh.length ? h('div', null, h('h4', { class: 'eyebrow', style: { margin: '4px 0 8px' } }, 'Most frequent co-authors in common'),
          h('ul', { class: 'panel-list' }, neigh.map(({ m, w }) => h('li', null, h('button', { type: 'button', 'data-node': m.id }, h('span', { class: 'sw', style: { background: CV.chapterVar(m.chapter) } }), h('span', { class: 't' }, m.name), h('span', { class: 'cnt' }, `${w} together`)))))) : null,
        h('div', { class: 'link-row' },
          c.oa ? h('a', { href: 'https://openalex.org/authors/' + c.oa, rel: 'noopener' }, 'OpenAlex profile') : null,
          c.orcid ? h('a', { href: 'https://orcid.org/' + c.orcid, rel: 'noopener' }, 'ORCID') : null,
          h('a', { href: pubmedLink(`Fitzgerald DA[au] AND ${c.short}[au]`), rel: 'noopener' }, 'Joint papers on PubMed'),
          h('a', { href: '#publications', onclick: (e) => { e.preventDefault(); CV.emit('filter', { author: c.k }); CV.scrollTo('publications'); } }, 'Filter publications')),
        back);
    } else {
      const s = n.data;
      box.append(
        h('p', { class: 'eyebrow' }, h('span', { class: 'legend' }, h('span', { class: 'key ring' })), 'Second-degree connection'),
        h('h3', null, s.name),
        s.inst ? h('p', { class: 'small', style: { margin: 0 } }, s.inst + (s.country ? ` (${s.country})` : ''), ' · OpenAlex') : null,
        h('div', { class: 'kv' }, kv(s.via.length, 'linking co-authors'), kv(s.works ? CV.compact(s.works) : '—', 'works'), kv(s.h || '—', 'h-index')),
        h('div', null, h('h4', { class: 'eyebrow', style: { margin: '4px 0 8px' } }, 'Connected through'),
          h('ul', { class: 'panel-list' }, s.via.map(([k, w]) => { const c = CV.coByK.get(k); return h('li', null, h('button', { type: 'button', 'data-node': k }, h('span', { class: 'sw', style: { background: CV.chapterVar(c.chapter) } }), h('span', { class: 't' }, c.name), h('span', { class: 'cnt' }, `${w} joint works`))); }))),
        h('p', { class: 'small' }, 'Joint-work counts are between this researcher and each co-author, from OpenAlex.'),
        h('div', { class: 'link-row' },
          h('a', { href: 'https://openalex.org/authors/' + s.oa, rel: 'noopener' }, 'OpenAlex profile'),
          h('a', { href: pubmedLink(s.name + '[au]'), rel: 'noopener' }, 'Search PubMed')),
        back);
    }
    panel.appendChild(box);
    panel.scrollTop = 0;
  }
  function kv(v, label) { return h('div', null, h('b', null, String(v)), h('span', null, label)); }

  /* ----------------------------------------------------------------- init */
  settle(420, 1);
  // Pre-place second-degree nodes too so a later toggle starts from a sane layout.
  render();
  let fitted = false;
  new ResizeObserver(() => { if (stage.clientWidth) { fit(fitted); fitted = true; } }).observe(stage);
  CV.network = { focusNode, setDepth };
})();
