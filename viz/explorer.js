// explorer.js: the map of the rules explorer. fll-parse.js reads the files, structure.js finds the tree, this file lays it out as
// boxes in boxes (the text always at one size, so the map is as large as the app), draws it, and keeps the panel beside it.
(function () {
'use strict';
const $ = id => document.getElementById(id), KEY = 'fllviz-opened';            // the visualizer keeps opened files under the same key
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const SAMPLES = (JSON.parse($('data').textContent) || {specs: []}).specs;
const store = {
  get() { try { return JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (e) { return []; } },
  set(list) { try { localStorage.setItem(KEY, JSON.stringify(list)); return true; } catch (e) { return false; } }};
// which of the kept files are shown: those opened last here; without that, all that can still be read. A browser may hold files of an
// older FLL from the visualizer: they never take the place of the examples and never stand between the files just opened.
const SHOW = 'fll-explorer-show';
const readable = r => !FLL.model({path: r.path, source: r.source}).fatal;
const last = { get() { try { return JSON.parse(localStorage.getItem(SHOW) || 'null'); } catch (e) { return null; } }, set(v) { try { localStorage.setItem(SHOW, JSON.stringify(v)); } catch (e) {} } };
const why = f => /v0\.3 notation/.test(f) ? 'it is written in an older version of FLL. Open a newer copy of it.' : f;
const RANK = {mandatory: ['mandatory', 'always, safety or law'], invariant: ['integrity', 'else the data would be wrong'], business: ['business', 'a choice that may change'],
              functional: ['functional', 'how it works'], technical: ['technical', 'how it is made']};
const KIND = {set: 'Everything that is open', context: 'File', thing: 'Thing', role: 'Person', word: 'Word', command: 'Action', refuses: 'When it says no', then: 'What happens',
              undone: 'How it is undone', invariant: 'Always true', promise: 'Promise', axiom: 'Rule in words, not proved', query: 'Question it answers', obligation: 'For every app that uses it', setting: 'Setting', group: 'Group'};
// the level of a place in one or two words: the same words on the map, in the path above it and in the panel
const LEVEL = {set: 'all', thing: 'thing', role: 'person', word: 'word', command: 'action', refuses: 'rule', then: 'rule', undone: 'rule', invariant: 'always true', promise: 'promise', axiom: 'in words', query: 'question', obligation: 'for every app', setting: 'setting', group: 'group'};
const level = n => n.kind !== 'context' ? LEVEL[n.kind] : n.up && n.up.kind === 'context' ? 'part' : n.kids.some(k => k.kind === 'context') ? 'app' : 'file';
const cap = s => s[0].toUpperCase() + s.slice(1);
const MANY = {context: 'files', thing: 'things', command: 'actions', refuses: 'reasons to say no', then: 'effects', invariant: 'always true', axiom: 'rules in words'};
let G, sel, hi = null, cam = {x: 0, y: 0, k: 1}, C = {}, W = 1, H = 1, mode = 'samples', busy = 0, lowNote = '';
const cv = $('map'), cx = cv.getContext('2d'), FONT = 'Figtree,system-ui,sans-serif';

// ---------------------------------------------------------------- layout: every box gets n.x, n.y, n.w, n.h on one large sheet
const CW = 330, PAD = 14, LH = 18;
const font = (px, w = 400) => `${w} ${px}px ${FONT}`;
function wrap(text, width, f) {
  cx.font = f; const out = []; let cur = '';
  for (let w of String(text).split(/\s+/)) {
    if (cur && cx.measureText(cur + ' ' + w).width > width) { out.push(cur); cur = ''; }
    while (!cur && w.length > 8 && cx.measureText(w).width > width) { let i = w.length; while (i > 4 && cx.measureText(w.slice(0, i)).width > width) i--; out.push(w.slice(0, i)); w = w.slice(i); }
    cur = cur ? cur + ' ' + w : w;
  }
  if (cur) out.push(cur);
  return out;
}
const isBox = n => ['set', 'context', 'thing', 'group', 'role', 'word'].includes(n.kind) && (n.kids.length || ['context', 'set'].includes(n.kind));
const title = n => n.short || n.name;
const inputs = n => n.args.map(a => {
  const u = n.needs.find(r => r.template === 'Unique'), low = a.name.toLowerCase();
  if (u && a.name === 'id') return 'new ' + u.arg;
  return (n.needs.some(r => r.template === 'Exists' && r.arg.toLowerCase() === low) ? 'known ' : '') + a.name; }).join(', ');
const body = n => n.text ? String(n.text).replace(/\s*\[[^\]]*\]\s*$/, '') : '';
// a rule as steps: what holds in general, and under it when it counts, what overrules it, or which ways there are to pass
const ONE = {refuses: 'any one of these is enough:', requires: 'one of these is enough:'};
function ruleRows(r, add) {
  const i = r.inside, word = r.form, flat = c => c.text;
  if (r.kind === 'refuses') {
    if (i.asks.op === 'or') { add(`${word} ${ONE[word]}`, 0); i.asks.kids.forEach(k => add('• ' + flat(k), 1)); add(`${word === 'requires' ? 'else' : 'as'} ${i.reason}`, 0); }
    else add(`${word} ${flat(i.asks)} ${word === 'requires' ? 'else' : 'as'} ${i.reason}`, 0);
    if (i.when) add('only when ' + flat(i.when), 1, {mute: 1});
    if (r.except) add(`except when ${r.except.when ? flat(r.except.when) : r.except.name + ' applies'} (${r.except.name})`, 1, {w: 800, edge: r.except.rank});
  } else {
    if (i.when) add('only when ' + flat(i.when), 0, {mute: 1});
    add(i.does, i.when ? 1 : 0);
  }
}
function card(n) {                                           // an action with its rules, or one statement
  // a rule in words is one long sentence that nothing checks: at half size, so that it does not hide the rules that are checked
  const z = n.s = n.kind === 'axiom' ? .5 : 1;
  n.w = CW * z; n.rows = []; let y = PAD * z;
  const add = (text, px, w, more) => { for (const t of wrap(text, CW - 2 * PAD - (more && more.in || 0), font(px, w))) { n.rows.push(Object.assign({t, y: y + px * z, px: px * z, w}, more)); y += (px + 5) * z; } };
  if (n.kind === 'command') {
    add(n.name.replace(/_/g, ' '), 18, 800);
    const sub = [inputs(n), n.roles.length ? 'by ' + n.roles.join(', ') : ''].filter(Boolean).join(' · '); if (sub) add(sub, 12, 400, {mute: 1});
    let part = '';
    for (const r of n.kids) {
      const p = r.kind === 'refuses' ? 'Says no' : r.kind === 'undone' ? 'Undone' : 'What happens';
      if (p !== part) { y += 5; add(p, 11, 600, {mute: 1}); part = p; }
      r.x = 6; r.y = y - 1; r.w = CW - 12; ruleRows(r, (t, deep, more) => add(t, 13, 400, {in: 14 + 14 * deep, of: r, ...more})); r.h = y - r.y + 1; y += 5; }
  } else if (n.kind === 'setting') { n.w = 170; add(n.name, 13, 600); add(shown(n), 13, 400, {mute: 1}); }
  else {
    add(n.kind === 'axiom' ? n.name : n.kind === 'invariant' ? n.name + ' · always true' : n.name, 13, 800, {mute: n.kind === 'axiom'});
    add(n.kind === 'query' ? body(n).slice(n.name.length) : body(n) || (n.kind === 'word' && n.borrowed ? 'explained in ' + n.from : ''), 13, 400);
  }
  n.h = y + (PAD - 6) * z;
}
const shown = s => s.clock ? `${Math.floor(s.value / 60)}:${String(s.value % 60).padStart(2, '0')}` : String(s.value);
function fieldRows(n) {                                      // the fields of a thing, as the first card in its box
  const f = {kind: 'fields', id: n.id, name: '', kids: [], links: [], w: CW, rows: []}; let y = PAD;
  for (const x of n.fields) for (const [i, t] of wrap(`${x.name}  ${x.ref ? '→ ' + x.ref : x.type}`, CW - 2 * PAD, font(12.5)).entries()) { f.rows.push({t, y: y + 12, px: 12.5, w: 400, ref: !!x.ref, name: i ? '' : x.name}); y += 17; }
  f.h = y + PAD - 4; return f;
}
// put boxes in columns so that the whole comes near the shape asked for; the lowest free place first
function pack(list, want, gap) {
  const area = list.reduce((a, b) => a + (b.w + gap) * (b.h + gap), 0), wide = Math.max(...list.map(b => b.w));
  let best = null;
  for (let i = 0; i < 40; i++) {
    const w = Math.max(wide, Math.sqrt(area * want) * (.7 + i * .025)); let sky = [{x: 0, y: 0, w: w + gap}], at = [], hh = 0, ww = 0;
    for (const b of list) {
      let p = null;
      for (let s = 0; s < sky.length; s++) {
        const x = sky[s].x; if (x + b.w > w + .5) break;
        let y = 0; for (let j = s; j < sky.length && sky[j].x < x + b.w + gap - .5; j++) y = Math.max(y, sky[j].y);
        if (!p || y < p.y - .5) p = {x, y};
      }
      at.push(p); const x2 = p.x + b.w + gap, top = p.y + b.h + gap, next = [];
      for (const s of sky) { const e = s.x + s.w; if (e <= p.x + .01 || s.x >= x2 - .01) { next.push(s); continue; }
        if (s.x < p.x) next.push({x: s.x, y: s.y, w: p.x - s.x}); if (e > x2) next.push({x: x2, y: s.y, w: e - x2}); }
      next.push({x: p.x, y: top, w: b.w + gap}); next.sort((a, c) => a.x - c.x); sky = next; hh = Math.max(hh, top - gap); ww = Math.max(ww, p.x + b.w);
    }
    const r = ww / hh, bad = ww * hh * (1 + Math.abs(Math.log(r / want)) * .5);
    if (!best || bad < best.bad) best = {bad, at, w: ww, h: hh};
  }
  list.forEach((b, i) => { b.x = best.at[i].x; b.y = best.at[i].y; });
  return best;
}
// what stands in a box is sorted by what it is, with a heading over each kind
const SECTIONS = [['Parts', ['context']], ['Things', []], ['What is known', ['fields']], ['Actions', ['command']], ['Belongs to it', ['thing']], ['Always true', ['invariant', 'promise']],
                  ['Also', ['axiom', 'query', 'obligation', 'group', 'role', 'word', 'setting']]];
function sectionBox(name, list, n, size) {
  if (!list.length) return null;
  if (n.kind === 'context' && name === 'Belongs to it') name = 'Things';
  list.sort((a, b) => b.h * b.w - a.h * a.w);
  const p = pack(list, name === 'Actions' || name === 'Things' ? 1.5 : 1.2, name === 'Parts' ? 30 : 12), fs = (cx.font = font(100, 600), Math.max(13, Math.min(size, p.w / cx.measureText(name).width * 95)));
  list.forEach(k => { k.y += fs * 1.7; });
  return {kind: 'section', name, id: n.id, kids: [], links: [], inner: list, w: p.w, h: p.h + fs * 1.7, fs};
}
function lay(n, want) {
  if (!isBox(n)) return card(n);
  n.kids.forEach(k => lay(k, 1.3));
  n.inner = n.kids.filter(k => k.w).slice();
  if (n.fields && n.fields.length) n.inner.unshift(fieldRows(n));
  const all = Math.sqrt(n.inner.reduce((a, k) => a + k.w * k.h, 0)) * .035;      // the headings in one box are all of one size
  if (n.kind === 'thing' || n.kind === 'context' || n.kind === 'word') n.inner = SECTIONS.map(([name, kinds]) => sectionBox(name, n.inner.filter(k => kinds.includes(k.kind)), n, all)).filter(Boolean);
  if (!n.inner.length) { n.w = CW; n.h = 90; n.head = 40; n.fs = 18; return; }
  // large boxes first, so small ones fill the holes; sections keep their order
  if (n.inner[0].kind !== 'section') n.inner.sort((a, b) => b.h * b.w - a.h * a.w);
  const gap = n.kind === 'set' ? 60 : n.kind === 'context' ? 26 : 12, p = pack(n.inner, want, gap), pad = gap + 4;
  cx.font = font(100, 800); const tw = cx.measureText(title(n)).width / 100;
  n.w = p.w + 2 * pad; n.fs = n.kind === 'set' ? 0 : Math.max(17, Math.min(Math.sqrt(n.w * p.h) * .07, (n.w - 2 * pad) / tw));
  n.head = n.fs ? n.fs * 1.25 + pad * .6 : 0; n.h = p.h + n.head + 2 * pad - (n.fs ? pad * .6 : 0);
  n.inner.forEach(k => { k.x += pad; k.y += n.head + (n.fs ? pad * .4 : pad); });
}
function place(n, x, y, d) { n.ax = x; n.ay = y; n.depth = d; for (const k of n.inner || n.kids) if (k.w) place(k, x + k.x, y + k.y, d + 1); }

// ---------------------------------------------------------------- drawing
const colour = n => C[n.kind === 'axiom' || !n.rank ? 'words' : n.rank] || C.words;
function readColours() {
  const s = document.createElement('i'); document.body.append(s);
  for (const c of ['bg', 'ink', 'mute', 'line', 'card', 'b1', 'b2', 'mandatory', 'invariant', 'business', 'functional', 'technical', 'words']) { s.style.color = `var(--${c})`; C[c] = getComputedStyle(s).color; }
  s.remove();
}
const rr = (x, y, w, h, r) => { cx.beginPath(); cx.roundRect(x, y, w, h, Math.min(r, w / 2, h / 2)); };
let lit = null;                                              // ids that stay bright while something is chosen
const inside = (n, a) => { for (; n; n = n.up) if (n === a) return true; return false; };
function draw() {
  busy = 0; const dpr = devicePixelRatio || 1;
  cx.setTransform(dpr, 0, 0, dpr, 0, 0); cx.fillStyle = C.bg; cx.fillRect(0, 0, W, H);
  const {x: ox, y: oy, k} = cam, later = [];
  const sx = v => v * k + ox, sy = v => v * k + oy;
  const paint = (n, under, named) => {
    const x = sx(n.ax), y = sy(n.ay), w = n.w * k, h = n.h * k;
    if (x > W || y > H || x + w < 0 || y + h < 0 || w < 1.5) return;
    if (n.rows) {                                            // a card
      cx.fillStyle = C.card; rr(x, y, w, h, 9 * k); cx.fill();
      if (k > .25) { cx.strokeStyle = C.line; cx.lineWidth = 1; cx.stroke(); }
      const side = n.kind === 'command' ? null : n.kind === 'fields' ? null : colour(n);
      if (side) { cx.fillStyle = side; cx.fillRect(x, y + 8 * k, Math.max(1.2, 4 * k), h - 16 * k); }
      if (n.kind === 'command') for (const r of n.kids) {
        const ry = sy(n.ay + r.y); if (r.id === hi || sel === r) { cx.fillStyle = C.b2; rr(x + 6 * k, ry, w - 12 * k, r.h * k, 6 * k); cx.fill(); }
        cx.fillStyle = colour(r); const by = ry + 4 * k, bh = r.h * k - 7 * k;
        if (r.kind === 'refuses') { cx.fillRect(x + PAD * k, by, Math.max(1.2, 4 * k), bh); } else { cx.globalAlpha = .22; rr(x + 8 * k, ry, w - 16 * k, r.h * k - 2 * k, 5 * k); cx.fill(); cx.globalAlpha = 1; cx.fillRect(x + PAD * k, by, Math.max(1.2, 4 * k), bh); }
      }
      for (const r of n.rows) {
        const ty = sy(n.ay + r.y), px = r.px * k; if (ty < -20 || ty > H + 20) continue;
        const tx = x + (PAD * (n.s || 1) + (r.in || 0)) * k;
        if (r.edge) { cx.fillStyle = C[r.edge]; cx.fillRect(tx - 7 * k, ty - r.px * k * .9, Math.max(1.2, 3 * k), r.px * k * 1.2); }
        if (px >= 5) {
          cx.font = font(px, r.w); cx.fillStyle = r.mute ? C.mute : C.ink;
          if (n.kind === 'fields') { cx.fillStyle = C.mute; cx.fillText(r.t, tx, ty); if (r.name) { cx.fillStyle = C.ink; cx.fillText(r.name, tx, ty); } }
          else cx.fillText(r.t, tx, ty);
        } else if (px > .9) { cx.fillStyle = r.of ? colour(r.of) : r.w === 800 ? C.ink : C.mute; cx.globalAlpha = r.w === 800 ? .8 : .45;
          cx.fillRect(tx, ty - px * .75, r.len * k, Math.max(.8, px * .6)); cx.globalAlpha = 1; }
      }
      if (!named && n.kind === 'command' && 18 * k < 9.5) tag(n, x, y, w, h, later);
      return;
    }
    if (n.kind === 'section') {
      const px = n.fs * k; if (px >= 7.5) { cx.font = font(px, 600); cx.fillStyle = C.mute; cx.fillText(n.name, x, y + px); }
    } else if (n.kind !== 'set') {
      cx.fillStyle = n.kind === 'context' ? C.b1 : under % 2 ? C.b2 : C.b1; rr(x, y, w, h, n.kind === 'context' ? 22 * Math.max(k, .3) : 14 * k); cx.fill();
      cx.strokeStyle = n.kind === 'context' ? C.mute : C.line; cx.lineWidth = n.kind === 'context' ? 1.5 : 1; cx.stroke();
      const px = n.fs * k, pad = (n.kind === 'context' ? 30 : 16) * k;
      if (px >= 9.5) { cx.font = font(px, 800); cx.fillStyle = C.ink; const by = y + pad * .6 + px;
        const tw = Math.min(cx.measureText(title(n)).width, w - 2 * pad); cx.fillText(title(n), x + pad, by, w - 2 * pad);
        const q = Math.max(9, Math.min(px * .5, 20)); cx.font = font(q, 600); cx.fillStyle = C.mute; const lw = cx.measureText(level(n)).width; if (tw + q + lw < w - 2 * pad) cx.fillText(level(n), x + pad + tw + q * .7, by); }
      else if (!named) named = tag(n, x, y, w, h, later) || named;
    }
    for (const c of n.inner || []) paint(c, under + (n.kind === 'section' ? 0 : 1), named);
    if (named && later.at(-1) && later.at(-1).n === n) { cx.globalAlpha = .45; cx.fillStyle = C.b1; cx.fillRect(x, y, w, h); cx.globalAlpha = 1; }       // calm behind the name
  };
  paint(G.top, 0, false);
  if (lit) { cx.fillStyle = C.bg; cx.globalAlpha = .62; cx.beginPath(); cx.rect(0, 0, W, H);          // dim all but what is lit
    for (const n of lit.top) { const a = n.ax * k + ox, b = n.ay * k + oy; cx.rect(a + n.w * k, b, -n.w * k, n.h * k); }
    cx.fill('evenodd'); cx.globalAlpha = 1; }
  if (sel && sel.kind !== 'set') {
    const mid = n => [sx(n.ax + n.w / 2), sy(n.ay + n.h / 2)], [mx, my] = mid(sel);
    // a line leaves at the side of the box, so that it does not run over what is in it
    const side = (bx, by) => { const f = Math.min(1, sel.w * k / 2 / Math.max(1, Math.abs(bx - mx)), sel.h * k / 2 / Math.max(1, Math.abs(by - my))); return [mx + (bx - mx) * f, my + (by - my) * f]; };
    if (lit) for (const l of lit.lines) { const [bx, by] = mid(l.n), [ax, ay] = side(bx, by); cx.strokeStyle = l.out ? C.invariant : C.mandatory; cx.lineWidth = 2; cx.globalAlpha = lit.lines.length > 40 ? .35 : .8;
      const dx = bx - ax, dy = by - ay; cx.beginPath(); cx.moveTo(ax, ay); cx.quadraticCurveTo(ax + dx / 2 - dy * .15, ay + dy / 2 + dx * .15, bx, by); cx.stroke();
      cx.beginPath(); cx.arc(bx, by, 4, 0, 7); cx.fillStyle = cx.strokeStyle; cx.fill(); cx.globalAlpha = 1; }
    cx.strokeStyle = C.ink; cx.lineWidth = 3; rr(sx(sel.ax) - 2, sy(sel.ay) - 2, sel.w * k + 4, sel.h * k + 4, (sel.kind === 'context' ? 22 * Math.max(k, .3) : sel.rows ? 9 * k : isBox(sel) ? 14 * k : 5 * k) + 2); cx.stroke();
  }
  cx.textAlign = 'center';
  for (const t of later) { cx.font = font(t.px, 800); cx.globalAlpha = .9; cx.fillStyle = C.card; rr(t.x - t.w / 2 - 6, t.y - t.px * .8, t.w + 12, t.px * 1.5 + (t.rows.length - 1 + (t.what ? .95 : 0)) * t.px * 1.1, 7); cx.fill(); cx.globalAlpha = 1; cx.fillStyle = C.ink;
    t.rows.forEach((s, i) => cx.fillText(s, t.x, t.y + t.px * .3 + i * t.px * 1.1));
    if (t.what) { cx.font = font(Math.max(9, t.px * .8), 600); cx.fillStyle = C.mute; cx.fillText(t.what, t.x, t.y + t.px * .2 + t.rows.length * t.px * 1.1); } }
  cx.textAlign = 'left';
}
function tag(n, x, y, w, h, later) {                         // the name on top of a box whose own heading is too small to read
  if (w < 46 || h < 18) return false;
  const px = n.kind === 'context' ? 14 : n.kind === 'command' ? 11 : 12, name = title(n).replace(/_/g, ' ');
  let rows = wrap(name, w - 8, font(px, 800)); cx.font = font(px, 800);
  const tw = Math.max(...rows.map(r => cx.measureText(r).width));
  if (tw > w || rows.join(' ') !== name || rows.length * px * 1.1 + 6 > h) return n.kind === 'context';
  const what = n.kind === 'group' ? '' : level(n), roomy = what && h > (rows.length + 1.4) * px * 1.1 + 6;
  later.push({n, rows, x: x + w / 2, y: y + h / 2 - (rows.length - 1 + (roomy ? .8 : 0)) * px * .55, w: tw, px, what: roomy ? what : ''}); return true;
}
const redraw = () => { if (!busy) busy = requestAnimationFrame(draw); };

// ---------------------------------------------------------------- moving around
let fly = 0, own = false;                                      // own: the visitor moved the map, so it stays where it is
const calm = matchMedia('(prefers-reduced-motion:reduce)');
const limits = () => { const all = fit(G.top); return [all.k * .7, 4]; };
function fit(n, pad = 26) {
  let b = n, r = n; if (!b.w) return cam;
  const top = 66, w = W - 2 * pad, h = H - top - pad, k = Math.min(w / b.w, h / b.h, n.kind === 'set' ? 9 : 1.35 / (n.s || (n.kids[0] && n.kids[0].s) || 1));
  const kk = Math.max(k, n.rows || b.kind === 'refuses' || b.kind === 'then' ? Math.min(.8 / (n.s || 1), w / (n.w || CW)) : 0);
  return {k: kk, x: W / 2 - (r.ax + r.w / 2) * kk, y: b.h * kk > h ? top - r.ay * kk : top + h / 2 - (r.ay + r.h / 2) * kk};
}
function go(to, ms = 480) {
  cancelAnimationFrame(fly); if (calm.matches || !ms) { cam = to; return redraw(); }
  const a = {...cam}, t0 = performance.now(), c = [W / 2, H / 2];
  // the middle of the view moves in a straight line over the sheet, the zoom changes evenly
  const ma = [(c[0] - a.x) / a.k, (c[1] - a.y) / a.k], mb = [(c[0] - to.x) / to.k, (c[1] - to.y) / to.k];
  const step = t => { let p = Math.max(0, Math.min(1, (t - t0) / ms)); const e = p < .5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2, k = a.k * (to.k / a.k) ** e;
    const f = Math.abs(to.k - a.k) < 1e-6 ? e : (1 / a.k - 1 / k) / (1 / a.k - 1 / to.k), x = ma[0] + (mb[0] - ma[0]) * f, y = ma[1] + (mb[1] - ma[1]) * f;
    cam = {k, x: c[0] - x * k, y: c[1] - y * k}; draw(); if (p < 1) fly = requestAnimationFrame(step); else cam = to, redraw(); };
  fly = requestAnimationFrame(step);
}
function zoom(f, x = W / 2, y = H / 2) { cancelAnimationFrame(fly); own = true; const [lo, hiK] = limits(), k = Math.min(hiK, Math.max(lo, cam.k * f)); f = k / cam.k; cam = {k, x: x - (x - cam.x) * f, y: y - (y - cam.y) * f}; redraw(); }
function at(x, y) {                                          // the deepest box under a point that is large enough to mean it
  const px = (x - cam.x) / cam.k, py = (y - cam.y) / cam.k; let n = G.top, found = G.top;
  for (;;) {
    const c = (n.inner || n.kids).find(b => b.w && b.ax !== undefined && px >= b.ax && py >= b.ay && px <= b.ax + b.w && py <= b.ay + b.h);
    if (!c || c.kind === 'fields' || c.kind !== 'section' && (c.w * cam.k < 46 || c.h * cam.k < 14)) return found;
    if ((c.kind === 'refuses' || c.kind === 'then' || c.kind === 'undone') && 13 * cam.k < 6) return found;
    n = c; if (c.kind === 'section') continue;
    found = c;
    if (!c.rows && c.fs * cam.k < 9.5 && c.w * cam.k < 170) return c;       // its name lies on top of it: that is what is tapped
  }
}
function choose(n, how = {}) {
  sel = n; lit = null;
  const lines = [], seen = new Set();
  if (n.kind !== 'set' && n.kind !== 'context' && n.kind !== 'group') {
    const add = (id, out) => { const o = G.index[id]; if (!o || !o.w || o === n || ['role', 'word'].includes(o.kind) || seen.has(id) || inside(n, o) && o.kind !== 'thing' || inside(o, n)) return; seen.add(id); lines.push({n: o, out}); };
    n.links.forEach(l => l.to && add(l.to, true)); (G.back[n.id] || []).forEach(b => { const o = G.index[b.from]; add(o.rows || !o.up || !o.up.rows ? b.from : o.up.id, false); });
    const tops = [n, ...lines.map(l => l.n)].filter((a, i, all) => !all.some(b => b !== a && inside(a, b)));
    lit = {top: [...new Set(tops)], lines};
    if (lit.top.some(t => inside(n, t) && t !== n)) lit.top = [...new Set(lit.top)];
  }
  own = false;
  panel(); crumbs(); if (how.still) redraw(); else go(fit(n));
  if (!how.quiet) history[how.replace ? 'replaceState' : 'pushState'](null, '', n.id ? '#' + encodeURI(n.id) : location.pathname + location.search);
}

// ---------------------------------------------------------------- the panel: the same tree in words and buttons
const css = n => `--c:var(--${n.kind === 'axiom' || !n.rank ? 'words' : n.rank})`;
const strict = r => RANK[r.rank] ? RANK[r.rank][0] : '';
// the inside of a rule as steps under each other, and the rule that overrules it right under it
const steps = (c, how) => c.op ? `<li>${c.op === 'and' ? 'all of these' : how === 'no' ? 'any one of these is enough' : 'one of these is enough'}<ul>${c.kids.map(k => steps(k, how)).join('')}</ul></li>` : `<li>${esc(c.text)}</li>`;
function tree(n, seen = []) {
  const i = n.inside; let h = '';
  if (n.kind === 'refuses') h += `<p class="lab">${n.form === 'requires' ? 'Asks' : 'Refuses'}</p><ul class="steps">${steps(i.asks, n.form === 'refuses' ? 'no' : '')}</ul>`;
  if (i.when) h += `<p class="lab">Only when</p><ul class="steps">${steps(i.when)}</ul>`;
  if (i.does) h += `<p class="lab">${i.when ? 'Then' : 'Always'}</p><ul class="steps">${(i.does).split(/;\s*/).map(t => `<li>${esc(t)}</li>`).join('')}</ul>`;
  if (i.reason) h += `<p class="lab">Else the answer is</p><p><b>${esc(i.reason)}</b></p>`.replace('Else the', n.form === 'requires' ? 'Else the' : 'The');
  const e = n.except && !seen.includes(n.except.id) && G.index[n.except.id];
  if (e) h += `<div class="over" style="${css(e)}"><p class="lab">Except when this rule applies</p>${btn(e, '', strict(e))}${n.except.when ? `<ul class="steps">${steps(n.except.when)}</ul>` : ''}<p class="mute">It wins because it is ${e.rank === n.rank ? 'as strict as' : 'stricter than'} ${esc(n.name)}: ${strict(e)} against ${strict(n)}.</p></div>`;
  return h;
}
const btn = (n, extra = '', end = '') => `<button class="go" data-go="${esc(n.id)}" style="${css(n)}"><i class="${n.kind}"></i><b>${esc(title(n).replace(/_/g, n.kind === 'command' ? ' ' : '_'))}</b><span>${esc(extra || (n.rows || !isBox(n) ? body(n).slice(0, 160) : ''))}</span>${isBox(n) || n.kind === 'command' ? `<em>${n.size}</em>` : end ? `<em>${esc(end)}</em>` : ''}</button>`;
function tally(n) { const c = {}; (function f(x) { c[x.kind] = (c[x.kind] || 0) + 1; x.kids.forEach(f); })(n); c[n.kind]--; return c; }
const section = (t, list, max = 60) => list.length ? `<h2>${esc(t)}</h2>${list.slice(0, max).join('')}${list.length > max ? `<p class="mute">and ${list.length - max} more</p>` : ''}` : '';
function sentence(n) { const c = tally(n), one = {context: 'file', thing: 'thing', command: 'action', refuses: 'reason to say no', then: 'effect', axiom: 'rule in words'};
  return Object.keys(MANY).filter(k => c[k]).map(k => k === 'invariant' ? `${c[k]} always true` : k === 'context' && n.kind === 'context' ? `${c[k]} ${c[k] === 1 ? 'part' : 'parts'}` : `${c[k].toLocaleString('en')} ${c[k] === 1 ? one[k] : MANY[k]}`).join(' · '); }
function panel() {
  const n = sel, P = $('panel'), up = G.back[n.id] || [], S = n.spec && G.index[n.spec];
  let h = `<button id="grip" aria-label="Show more or less">more</button><p class="kind">${esc(n.kind === 'context' ? cap(level(n)) : KIND[n.kind])}${n.rank ? ` · ${RANK[n.rank] ? RANK[n.rank].join(': ') : esc(n.rank)}` : ''}</p><h1>${esc((n.kind === 'command' ? n.name.replace(/_/g, ' ') : n.kind === 'set' ? (mode === 'mine' ? 'Your files' : 'Examples') : n.name))}</h1>`;
  if (n.fatal) h += `<p class="warn">This file can't be read: ${esc(why(n.fatal))}</p>`;
  if (isBox(n)) h += `<p class="mute">${sentence(n)}</p>`;
  if (n.kind === 'set') h += (lowNote ? `<p class="warn">${esc(lowNote)}</p>` : '') + `<h2>How it is built up</h2><ol class="ladder">${[...(G.top.kids.some(c => level(c) === 'app') ? [['App', 'Everything about one product'], ['Part', 'One subject of the app, one file']] : [['File', 'One subject']]), ['Thing', 'Something the app keeps, such as an order'], ['Action', 'What can be done with it'], ['Rule', 'When the action says no, and what happens if not']].map(([a, b], i) => `<li style="margin-left:${i * 14}px"><b>${a}</b> <span>${b}</span></li>`).join('')}</ol>
    <p class="mute">Tap a box to go one level in. The path at the top takes you back.</p>${mode === 'samples' ? '<p>These are small examples. <b>Open files</b> shows your own app the same way.</p>' : ''}
    <h2>How strict a rule is, strictest first</h2><p class="mute">An exception must be at least as strict as the rule it overrules.</p><div class="key">${Object.entries(RANK).filter(([k]) => k !== 'technical').map(([k, v]) => `<i style="--c:var(--${k})"></i><span><b>${v[0]}</b> ${v[1]}</span>`).join('')}<i style="--c:var(--words)"></i><span><b>in words</b> a person or an AI weighs it</span></div>
    <p class="mute" style="margin-top:8px">A coloured line is a rule that can say no. A coloured field is what happens.</p>`;
  if (n.kind === 'command') { const given = inputs(n);
    h += `<p>${given ? `Given <b>${esc(given)}</b>. ` : ''}${n.roles.length ? `Only a ${esc(n.roles.join(' or '))} may do it.` : 'Anyone, or the system itself, may do it.'}</p>`
      + section('Says no', n.kids.filter(r => r.kind === 'refuses').map(r => btn(r, '', strict(r)) + (r.except ? `<div class="over" style="${css(G.index[r.except.id])}"><p class="lab">Except when</p>${btn(G.index[r.except.id], r.except.when ? r.except.when.text : '', strict(G.index[r.except.id]))}</div>` : ''))) + section('What happens', n.kids.filter(r => r.kind === 'then').map(r => btn(r))) + section('How it is undone', n.kids.filter(r => r.kind === 'undone').map(r => btn(r))); }
  else if (!isBox(n) || n.text) h += body(n) ? `<p class="rule" style="${css(n)}">${esc(body(n))}</p>` : '';
  if (n.inside) h += tree(n);
  if (n.overrules) h += section('Overrules', n.overrules.map(id => G.index[id]).map(x => btn(x, '', strict(x))));
  if (n.kind === 'setting') h += `<p class="rule">${esc(shown(n))}</p>`;
  if (isBox(n) && n.kind !== 'group') { const all = []; (function f(x) { if (x.except) all.push(x); x.kids.forEach(f); })(n);
    h += section('Rules with an exception', all.map(x => btn(x, `${x.up.name.replace(/_/g, ' ')}: ${x.inside.asks.text}, except when ${x.except.when ? x.except.when.text : x.except.name + ' applies'}`, strict(x)))); }
  if (isBox(n)) for (const [k, t] of [['context', n.kind === 'context' ? 'Parts' : 'Files'], ['command', 'Actions'], ['thing', n.kind === 'context' ? 'Things' : 'Belongs to it'], ['role', 'People'], ['word', 'Words'], ['group', 'Also'], ['invariant', 'Always true'], ['promise', 'Promises'], ['query', 'Questions it answers'], ['setting', 'Settings'], ['axiom', 'In words'], ['obligation', 'For every app']])
    h += section(t, n.kids.filter(x => x.kind === k).map(x => btn(x, k === 'setting' ? shown(x) : '')));
  if (n.fields && n.fields.length) h += `<h2>What is known of it</h2>` + n.fields.map(f => { const t = f.ref && G.index[`${n.spec}/${f.ref}`];
    return t ? `<button class="go" data-go="${esc(t.id)}" style="--c:var(--invariant)"><i></i><b>${esc(f.name)}</b><span>${f.optional ? 'maybe a ' : 'a '}${esc(f.ref)}</span></button>` : `<div class="go"><i></i><b>${esc(f.name)}</b><span>${esc((f.optional ? 'optional ' : '') + f.type)}</span></div>`; }).join('');
  if (n.says && n.says.length) h += `<h2>Words about it</h2>` + n.says.map(s => `<p class="mute">${esc(s)}</p>`).join('');
  const seen = new Set([n.id]), pick = (list, f) => list.map(f).filter(x => x && !seen.has(x.id) && seen.add(x.id));
  if (n.settings && n.settings.length) h += section('Uses these numbers', n.settings.map(s => G.index[`${n.spec}/=${s}`]).filter(Boolean).map(s => btn(s, shown(s))));
  if (n.kind === 'setting') h += section('Used by', Object.values(G.index).filter(x => x.spec === n.spec && (x.settings || []).includes(n.name)).map(x => btn(x)));
  const home = n.kind === 'command' ? n.up : null;
  h += section(n.kind === 'context' ? 'Uses' : 'Touches', n.kind === 'context' ? n.links.map(l => l.to ? btn(G.index[l.to]) : `<div class="go"><i></i><span>${esc(l.name)}, not opened</span></div>`) : pick(n.links.filter(l => l.how !== 'explained in' && l.how !== 'except' && !l.field), l => l.to && G.index[l.to]).map(x => btn(x)));
  h += section('Explained in', pick(n.links.filter(l => l.how === 'explained in'), l => l.to && G.index[l.to]).map(x => btn(x)));
  h += section(n.kind === 'context' ? 'Used by' : n.kind === 'role' ? 'May do' : 'Touched by', pick(up, l => { const x = G.index[l.from]; return ['refuses', 'then', 'undone'].includes(x.kind) ? x.up : x; }).filter(x => x !== home && !(x.up === n)).map(x => btn(x, x.up && x.up !== n.up ? 'in ' + title(x.up) : '')));
  if (S && S.path && n.kind !== 'group') h += `<h2>In the text</h2><p class="mute">${esc(S.path)}${n.line ? ', line ' + n.line : ''}</p><p><a href="${viz(n, S)}">${['refuses', 'then', 'invariant', 'promise', 'axiom'].includes(n.kind) ? 'Is it proved? See it in the visualizer' : 'Open the file in the visualizer'}</a></p>`;
  P.innerHTML = h; P.scrollTop = 0; $('toViz').href = S ? viz(n, S) : '../viz/';
}
function viz(n, S) {                                         // the same rule in the visualizer: #<slug>-rules~<id>
  const name = S.name + (mode === 'mine' ? '-file' : ''), slug = name.toLowerCase().replace(/[^a-z0-9]+/g, '-'), st = ['refuses', 'then', 'invariant', 'promise', 'axiom'].includes(n.kind);
  return `../viz/#${slug}-${n.kind === 'context' ? 'overview' : n.kind === 'thing' ? 'glossary' : 'rules'}${st ? '~' + encodeURIComponent(n.name) : ''}`;
}
function crumbs() { const p = []; for (let n = sel; n; n = n.up) p.unshift(n); $('crumbs').innerHTML = p.map(n => `<button data-go="${esc(n.id)}"><small>${esc(level(n))}</small>${esc(n.kind === 'set' ? 'Everything' : title(n).replace(/_/g, ' '))}</button>`).join('<i>›</i>'); $('crumbs').scrollLeft = 9999; }

// ---------------------------------------------------------------- files
async function unzip(buf) {                                  // .zip without a library: the browser itself unpacks what is in it
  const d = new DataView(buf), out = []; let e = buf.byteLength - 22; while (e >= 0 && d.getUint32(e, true) !== 0x06054b50) e--;
  if (e < 0) throw new Error('this is no .zip file');
  let p = d.getUint32(e + 16, true);
  for (let i = d.getUint16(e + 10, true); i > 0; i--) {
    if (d.getUint32(p, true) !== 0x02014b50) throw new Error('the .zip file is damaged');
    const how = d.getUint16(p + 10, true), size = d.getUint32(p + 20, true), nl = d.getUint16(p + 28, true), at = d.getUint32(p + 42, true), name = new TextDecoder().decode(new Uint8Array(buf, p + 46, nl));
    if (/\.fll$/i.test(name) && !/(^|\/)(__MACOSX|\.)/.test(name)) {
      const from = at + 30 + d.getUint16(at + 26, true) + d.getUint16(at + 28, true), part = new Uint8Array(buf, from, size);
      out.push({path: name, source: how ? await new Response(new Blob([part]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).text() : new TextDecoder().decode(part)});
    }
    p += 46 + nl + d.getUint16(p + 30, true) + d.getUint16(p + 32, true);
  }
  return out;
}
async function fromDrop(dt) {
  const out = [], walk = async (e, at) => {
    if (e.isFile) { const f = await new Promise((y, n) => e.file(y, n)); out.push([at + f.name, f]); return; }
    const r = e.createReader(); for (;;) { const l = await new Promise((y, n) => r.readEntries(y, n)); if (!l.length) break; for (const x of l) await walk(x, at + e.name + '/'); }
  };
  const es = [...dt.items].map(i => i.webkitGetAsEntry && i.webkitGetAsEntry()).filter(Boolean), plain = [...dt.files];
  if (es.length) { for (const e of es) await walk(e, ''); return out; }
  return plain.map(f => [f.name, f]);
}
async function take(list) {
  const got = [], wrong = [];
  for (const [path, f] of list) try {
    if (/\.zip$/i.test(path)) got.push(...await unzip(await f.arrayBuffer())); else if (/\.fll$/i.test(path)) got.push({path, source: await f.text()});
  } catch (e) { wrong.push(`${path}: ${e.message}`); }
  if (!got.length) return filesDialog(wrong[0] || 'There was no .fll file in it.');
  const all = store.get().filter(o => !got.some(g => g.path === o.path)).concat(got);
  lowNote = [wrong.length ? `Not read: ${wrong.join('; ')}` : '', store.set(all) ? '' : 'These files are too large to keep in this browser: open them again next time.'].filter(Boolean).join(' ');
  if ($('dlg').open) $('dlg').close();
  last.set(got.map(g => g.path)); load('mine', got);
}
const left = list => { const n = list.filter(r => !readable(r)).length; return n ? `${n} older ${n === 1 ? 'file' : 'files'} in this browser can't be read and ${n === 1 ? 'is' : 'are'} left out.` : ''; };
function filesDialog(note) {
  const mine = store.get(), ok = mine.filter(readable), old = mine.length - ok.length;
  $('dlg').innerHTML = `<h1 id="dlgT">Open files</h1><p>One <b>.fll</b> file, many, a folder or a <b>.zip</b>. The files stay in this browser; nothing is uploaded.</p>${note ? `<p class="warn">${esc(note)}</p>` : ''}
   <div class="row"><button class="btn main" data-do="pick">Choose files</button><button class="btn" data-do="dir">Choose a folder</button></div>
   ${mine.length ? `<h2>Your files</h2><p class="mute">${mine.length} in this browser, also in the visualizer${old ? `; ${old} can't be read, most likely from an older FLL` : ''}</p><div class="row">${ok.length ? '<button class="btn" data-do="mine">Show them</button>' : ''}<button class="btn" data-do="clear">Remove them from this browser</button></div>` : ''}
   <h2>Examples</h2><div class="row"><button class="btn" data-do="samples">All examples</button>${SAMPLES.map((s, i) => `<button class="btn" data-do="s${i}">${esc((s.source.match(/^context\s+(\S+)/m) || [])[1] || s.path)}</button>`).join('')}</div>
   <div class="row" style="justify-content:flex-end"><button class="btn" data-do="close">Close</button></div>`;
  if (!$('dlg').open) $('dlg').showModal();
}
function load(as, raw, id = '') {
  mode = as; G = FLLStructure.structure(raw.map(r => FLL.model({path: r.path, source: r.source}))); relay();
  const n = G.index[id] || (G.top.kids.length === 1 && G.top.kids[0]) || G.top; cam = fit(G.top); choose(n, {replace: true}); if (n !== G.top) go(fit(n), 0);
}
function relay() {
  lay(G.top, Math.max(.45, Math.min(2.2, W / Math.max(1, H - 60)))); place(G.top, 0, 0, 0);
  (function all(n) { if (n.rows) measure(n); (n.inner || []).forEach(all); })(G.top);
}
const measure = n => n.rows.forEach(r => { cx.font = font(r.px, r.w); r.len = cx.measureText(r.t).width; });

// ---------------------------------------------------------------- events
document.addEventListener('click', e => {
  const t = e.target.closest('[data-go],[data-do],#grip'); if (!t) { if (!e.target.closest('.find')) $('hits').innerHTML = ''; return; }
  if (t.id === 'grip') return $('panel').classList.toggle('low'), void resize();
  if (t.dataset.go !== undefined) { $('hits').innerHTML = ''; return choose(G.index[t.dataset.go]); }
  const d = t.dataset.do, dlg = $('dlg');
  if (d === 'pick') $('pick').click(); else if (d === 'dir') $('pickDir').click(); else dlg.close();
  if (d === 'mine') { last.set(null); lowNote = left(store.get()); load('mine', store.get().filter(readable)); } if (d === 'samples') lowNote = '', load('samples', SAMPLES);
  if (d === 'clear') { store.set([]); last.set(null); lowNote = ''; load('samples', SAMPLES); }
  if (/^s\d+$/.test(d)) load('samples', [SAMPLES[+d.slice(1)]]);
});
for (const id of ['pick', 'pickDir']) $(id).addEventListener('change', e => { take([...e.target.files].map(f => [f.webkitRelativePath || f.name, f])); e.target.value = ''; });
if (!('webkitdirectory' in document.createElement('input'))) $('pickDir').remove();
$('files').onclick = () => filesDialog(); $('zin').onclick = () => zoom(1.5); $('zout').onclick = () => zoom(1 / 1.5); $('zall').onclick = () => choose(G.top);
addEventListener('dragover', e => { e.preventDefault(); $('stage').classList.add('over'); });
addEventListener('dragleave', e => { if (!e.relatedTarget) $('stage').classList.remove('over'); });
addEventListener('drop', async e => { e.preventDefault(); $('stage').classList.remove('over'); take(await fromDrop(e.dataTransfer)); });
$('q').addEventListener('input', () => {
  const q = $('q').value.trim().toLowerCase().replace(/_/g, ' '); if (q.length < 2) return void ($('hits').innerHTML = '');
  const score = n => { const t = title(n).toLowerCase().replace(/_/g, ' '); return t === q ? 0 : t.startsWith(q) ? 1 : t.includes(q) ? 2 : (n.text || n.reason) && `${body(n)} ${n.reason || ''}`.toLowerCase().replace(/_/g, ' ').includes(q) ? 4 : 9; };
  const all = Object.values(G.index).filter(n => n.kind !== 'group' && n.up).map(n => [score(n) + (isBox(n) ? 0 : n.kind === 'command' ? .2 : .5), n]).filter(x => x[0] < 9).sort((a, b) => a[0] - b[0]);
  $('hits').innerHTML = all.length ? all.slice(0, 40).map(([, n]) => btn(n, `${KIND[n.kind].toLowerCase()} in ${title(n.up).replace(/_/g, ' ')}`)).join('') + (all.length > 40 ? `<p class="mute">${all.length - 40} more: type a longer word</p>` : '') : '<p class="mute" style="padding:8px">Nothing found</p>';
});
$('q').addEventListener('keydown', e => { if (e.key === 'Enter') { const b = $('hits').querySelector('button'); if (b) b.click(); } if (e.key === 'Escape') $('hits').innerHTML = ''; });
const pts = new Map(); let moved = 0, pinch = 0;
cv.addEventListener('pointerdown', e => { cv.setPointerCapture(e.pointerId); pts.set(e.pointerId, [e.offsetX, e.offsetY]); moved = pts.size > 1 ? 99 : 0; pinch = 0; cancelAnimationFrame(fly); });
cv.addEventListener('pointermove', e => {
  if (!pts.has(e.pointerId)) { const n = at(e.offsetX, e.offsetY); cv.style.cursor = n === G.top ? 'grab' : 'pointer'; if (hi !== n.id) { hi = n.id; redraw(); } return; }
  const o = pts.get(e.pointerId), p = [e.offsetX, e.offsetY]; pts.set(e.pointerId, p); moved += Math.hypot(p[0] - o[0], p[1] - o[1]);
  if (pts.size === 2) { const [a, b] = [...pts.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]), m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    if (pinch) { cam.x += m[0] - pinch[1]; cam.y += m[1] - pinch[2]; zoom(d / pinch[0], m[0], m[1]); } pinch = [d, ...m]; }
  else if (moved > 6) { own = true; cam.x += p[0] - o[0]; cam.y += p[1] - o[1]; redraw(); }
});
const end = (e, tap) => { if (!pts.delete(e.pointerId)) return; pinch = 0; if (tap && !pts.size && moved <= 6) { const n = at(e.offsetX, e.offsetY); choose(n === sel && n.up ? n.up : n); } };
cv.addEventListener('pointerup', e => end(e, true)); cv.addEventListener('pointercancel', e => end(e, false));
cv.addEventListener('wheel', e => { e.preventDefault(); zoom(Math.exp(-e.deltaY * (e.ctrlKey ? .01 : .0016) * (e.deltaMode ? 16 : 1)), e.offsetX, e.offsetY); }, {passive: false});
cv.addEventListener('keydown', e => { const m = {ArrowLeft: [80, 0], ArrowRight: [-80, 0], ArrowUp: [0, 80], ArrowDown: [0, -80]}[e.key];
  if (m) { cam.x += m[0]; cam.y += m[1]; redraw(); e.preventDefault(); } else if (e.key === '+' || e.key === '=') zoom(1.4); else if (e.key === '-') zoom(1 / 1.4); else if (e.key === 'Escape' && sel.up) choose(sel.up); });
const fromHash = () => { try { return decodeURI(location.hash.slice(1)); } catch (e) { return ''; } };
addEventListener('popstate', () => { const n = G.index[fromHash()] || G.top; if (n !== sel) choose(n, {quiet: true}); });
function resize() { const r = $('stage').getBoundingClientRect(), dpr = devicePixelRatio || 1; const cxm = (W / 2 - cam.x) / cam.k, cym = (H / 2 - cam.y) / cam.k; W = r.width; H = r.height; cv.width = W * dpr; cv.height = H * dpr; cam.x = W / 2 - cxm * cam.k; cam.y = H / 2 - cym * cam.k; if (!G) return; if (own) redraw(); else { cancelAnimationFrame(fly); cam = fit(sel); draw(); } }
new ResizeObserver(resize).observe($('stage'));
const dark = matchMedia('(prefers-color-scheme:dark)'); dark.addEventListener('change', () => { readColours(); redraw(); });

function start() {
  readColours(); resize(); const id = fromHash(), names = last.get(), kept = store.get(), mine = names ? kept.filter(r => names.includes(r.path)) : kept.filter(readable), has = (list) => id && list.some(r => { const c = (r.source.match(/^context\s+(\S+)/m) || [])[1]; return c && (id === c || id.startsWith(c + '/')); });
  if (mine.length && (!has(SAMPLES) || has(mine))) load('mine', mine, id); else load('samples', SAMPLES, id);
}
// the letters are measured, so wait for the font; without network the system font does
Promise.race([document.fonts ? Promise.all([400, 600, 800].map(w => document.fonts.load(`${w} 16px Figtree`))) : 0, new Promise(r => setTimeout(r, 1500))]).then(start, start);
window.FLLExplorer = {get G() { return G; }, get sel() { return sel; }, get cam() { return cam; }, take, load};
})();
