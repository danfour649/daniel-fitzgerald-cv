/* Core utilities shared by every module: data lookups, DOM/SVG helpers,
   scales, tooltip, toast and resize handling. No dependencies. */
(function () {
  'use strict';
  const D = window.PROFILE;
  if (!D) return;
  const CV = (window.CV = window.CV || {});
  const NS = 'http://www.w3.org/2000/svg';

  CV.D = D;
  CV.pubById = new Map(D.pubs.map((p) => [p.id, p]));
  CV.coByK = new Map(D.coauthors.map((c) => [c.k, c]));
  CV.secondByK = new Map(D.second.map((s) => [s.k, s]));
  CV.chapterById = new Map(D.chapters.map((c) => [c.id, c]));
  CV.reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;

  CV.chapterVar = (id) => `var(--s${CV.chapterById.get(id).slot})`;

  /* Element builders — text always goes through textContent. */
  CV.svg = function (tag, attrs, parent) {
    const el = document.createElementNS(NS, tag);
    if (attrs) for (const k in attrs) if (attrs[k] != null) el.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(el);
    return el;
  };
  CV.h = function (tag, attrs, ...kids) {
    const el = document.createElement(tag);
    if (attrs) for (const k in attrs) {
      const v = attrs[k];
      if (v == null || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
      else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
      else if (k === 'dataset') Object.assign(el.dataset, v);
      else el.setAttribute(k, v === true ? '' : v);
    }
    for (const kid of kids.flat()) {
      if (kid == null || kid === false) continue;
      el.appendChild(typeof kid === 'string' || typeof kid === 'number' ? document.createTextNode(String(kid)) : kid);
    }
    return el;
  };
  CV.text = (parent, x, y, str, attrs) => {
    const t = CV.svg('text', Object.assign({ x, y }, attrs || {}), parent);
    t.textContent = str;
    return t;
  };
  CV.clear = (el) => { while (el.firstChild) el.removeChild(el.firstChild); return el; };

  CV.fmt = (n) => (typeof n === 'number' ? n.toLocaleString('en-US') : String(n));
  CV.compact = (n) => (n >= 10000 ? (n / 1000).toFixed(0) + 'K' : n >= 1000 ? (n / 1000).toFixed(1).replace(/\.0$/, '') + 'K' : String(n));

  CV.linear = function (d0, d1, r0, r1) {
    const f = (v) => r0 + ((v - d0) / (d1 - d0 || 1)) * (r1 - r0);
    f.invert = (p) => d0 + ((p - r0) / (r1 - r0 || 1)) * (d1 - d0);
    return f;
  };
  CV.log = function (d0, d1, r0, r1) {
    const l0 = Math.log10(d0), l1 = Math.log10(d1);
    return (v) => r0 + ((Math.log10(Math.max(v, d0)) - l0) / (l1 - l0)) * (r1 - r0);
  };
  /* "Nice" tick values from 0..max. */
  CV.ticks = function (max, count) {
    if (max <= 0) return [0];
    const raw = max / (count || 4);
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) || mag * 10;
    const out = [];
    for (let v = 0; v <= max + step * 0.001; v += step) out.push(Math.round(v * 1000) / 1000);
    if (out[out.length - 1] < max) out.push(out[out.length - 1] + step);
    return out;
  };

  /* Rounded-top bar path: 4px data-end, square at the baseline. */
  CV.barPath = function (x, y, w, h, r) {
    if (h <= 0) return '';
    r = Math.min(r == null ? 4 : r, w / 2, h);
    return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
  };

  /* --------------------------------------------------------------- tooltip */
  const tip = document.getElementById('tooltip');
  let tipTimer;
  CV.tip = {
    show(evt, build) {
      if (!tip) return;
      clearTimeout(tipTimer);
      CV.clear(tip);
      build(tip);
      tip.classList.add('show');
      CV.tip.move(evt);
    },
    move(evt) {
      if (!tip || !tip.classList.contains('show')) return;
      let x, y;
      if (evt && 'clientX' in evt && evt.clientX) { x = evt.clientX; y = evt.clientY; }
      else {
        const r = (evt.currentTarget || evt.target || evt).getBoundingClientRect();
        x = r.left + r.width / 2; y = r.top;
      }
      const w = tip.offsetWidth, hgt = tip.offsetHeight, pad = 14;
      let left = x + pad, top = y - hgt - pad;
      if (left + w > innerWidth - 8) left = x - w - pad;
      if (top < 8) top = y + pad;
      tip.style.left = Math.max(8, left) + 'px';
      tip.style.top = top + 'px';
    },
    hide() { tipTimer = setTimeout(() => tip && tip.classList.remove('show'), 40); },
    title: (el, s) => el.appendChild(CV.h('div', { class: 'tt-title' }, s)),
    row(el, label, value, color, dashed) {
      el.appendChild(CV.h('div', { class: 'tt-row' },
        CV.h('span', null, color ? CV.h('i', { class: 'tt-key', style: { background: color, opacity: dashed ? 0.5 : 1 } }) : null, label),
        CV.h('b', null, value)));
    },
  };
  /* Wire hover + keyboard focus to the same tooltip. */
  CV.hover = function (el, build, onClick) {
    el.addEventListener('pointerenter', (e) => CV.tip.show(e, build));
    el.addEventListener('pointermove', (e) => CV.tip.move(e));
    el.addEventListener('pointerleave', () => CV.tip.hide());
    el.addEventListener('focus', (e) => CV.tip.show(e, build));
    el.addEventListener('blur', () => CV.tip.hide());
    if (onClick) {
      el.addEventListener('click', onClick);
      el.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onClick(e); } });
    }
  };

  /* ------------------------------------------------------------------ toast */
  const toastEl = document.getElementById('toast');
  let toastTimer;
  CV.toast = function (msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove('show'), 2200);
  };
  CV.copy = async function (text, msg) {
    try { await navigator.clipboard.writeText(text); CV.toast(msg || 'Copied to clipboard'); }
    catch (e) {
      const ta = CV.h('textarea', { style: { position: 'fixed', opacity: 0 } }); ta.value = text;
      document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); CV.toast(msg || 'Copied to clipboard'); } catch (_) { CV.toast('Copy failed'); }
      ta.remove();
    }
  };
  CV.download = function (name, text, type) {
    const url = URL.createObjectURL(new Blob([text], { type: type || 'text/plain' }));
    const a = CV.h('a', { href: url, download: name });
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  /* Re-render a chart whenever its container width changes. */
  CV.responsive = function (el, render) {
    if (!el) return;
    let last = 0, raf;
    const run = () => {
      const w = Math.round(el.clientWidth);
      if (w && w !== last) { last = w; render(w); }
    };
    new ResizeObserver(() => { cancelAnimationFrame(raf); raf = requestAnimationFrame(run); }).observe(el);
    run();
    return { redraw: () => { last = 0; run(); } };
  };

  /* Tiny event bus for cross-module actions (filters, focus a co-author…). */
  CV.on = (name, fn) => document.addEventListener('cv:' + name, (e) => fn(e.detail));
  CV.emit = (name, detail) => document.dispatchEvent(new CustomEvent('cv:' + name, { detail }));

  CV.scrollTo = function (id) {
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: CV.reducedMotion ? 'auto' : 'smooth', block: 'start' });
  };
})();
