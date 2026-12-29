// structure.js: finds the structure and the hierarchy in any set of FLL files. It works on what fll-parse.js reads (FLL.model).
//
//   set of files > context > thing > (the things that belong to it) > command > rule
//
// How a place is found, always from the text of the spec and never from a name that only one app has:
//   context    `Shop.Orders` stands inside `Shop`, when both are there
//   thing      a thing with exactly one required reference to another thing of its file belongs to that thing (an Answer to its Poll);
//              a reference to a person is no belonging
//   command    the thing it makes (`new Stay id`), else the thing whose fields it changes most (one it is given before one it looks up),
//              else the first thing it is given
//   statement  an invariant, promise, axiom or query stands with the thing it speaks of first; without one it stands with the context
// What a command, rule or statement touches besides its place becomes a link, so nothing that is found is lost.
(function (root) {
'use strict';
const words = s => String(s || '').match(/[A-Za-z_]\w*/g) || [];
const node = (kind, name, more) => Object.assign({kind, name, kids: [], links: []}, more);

// ---- the hierarchy inside a rule: when it counts at all, what it asks, and what overrules it
// cut a text at a word or sign that stands outside brackets and quotes; after the `:` of `some Stay s: …` all belongs to that `some`
function cutTop(text, sep, colon) {
  const out = []; let depth = 0, q = false, from = 0;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === '"') q = !q; else if (q) continue; else if ('(['.includes(c)) depth++; else if (')]'.includes(c)) depth--;
    else if (depth === 0) { if (c === ':' && colon && /^\s/.test(text.slice(i + 1))) break; if (text.startsWith(sep, i)) { out.push(text.slice(from, i)); from = i + sep.length; i = from - 1; } }
  }
  return [...out, text.slice(from)].map(t => t.trim()).filter(Boolean);
}
// a condition as a tree: {op: 'or' | 'and', kids} or {text}
function condition(text, inputs = []) {
  text = text.trim();
  for (const op of ['or', 'and']) { let p = cutTop(text, ` ${op} `, true);
    // `x.status is open or done` is one test with two values, unless `done` is a yes/no input
    if (op === 'or') p = p.reduce((a, t) => (/^[a-z]\w*$/.test(t) && !inputs.includes(t) && a.length && /\bis (not )?\w+( or \w+)*$/.test(a.at(-1)) ? a[a.length - 1] += ' or ' + t : a.push(t), a), []);
    if (p.length > 1) return {op, kids: p.map(t => condition(t, inputs)), text}; }
  const inner = text.match(/^\((.*)\)$/);
  if (inner) { let d = 0, whole = true; for (let i = 0; i < text.length - 1; i++) { d += text[i] === '(' ? 1 : text[i] === ')' ? -1 : 0; if (!d) { whole = false; break; } } if (whole) return condition(inner[1], inputs); }
  return {text};
}
// {when, asks, does, reason}: `when` is what must be so before the rule counts at all
function insideRule(r, inputs) {
  const condition_ = t => condition(t, inputs);
  const t = (r.text || '').replace(/^\w+\s+/, '').replace(/\s*\[[^\]]*\]\s*$/, '');
  if (r.kind === 'does' || r.kind === 'undone') {
    if (!t.startsWith('when ')) return {does: t};
    const p = cutTop(t.slice(5), ',', false); return {when: condition_(p[0]), does: t.slice(5 + t.slice(5).indexOf(p[0]) + p[0].length + 1).trim()};
  }
  if (r.need) return {when: r.if ? condition_(r.if) : null, asks: condition_(r.need), reason: r.reason};
  return {asks: condition_(t.replace(/\s+as \w+$/, '').replace(/\s+unless \w+$/, '')), reason: r.reason};
}

// which thing an input or a variable is: its type, or the thing that `known dock` names
function inputThings(S, cmd, names) {
  const out = {}, rules = S.rules.filter(r => r.cmd === cmd.name && r.template), low = Object.fromEntries(names.map(n => [n.replace(/\W/g, '').toLowerCase(), n]));
  for (const a of cmd.args) {
    const t = words(a.type).find(w => names.includes(w));
    if (t) out[a.name] = t; else if (low[a.name.toLowerCase()]) out[a.name] = low[a.name.toLowerCase()];
  }
  for (const r of rules) if (r.template === 'Unique' && names.includes(r.arg)) out.id = r.arg;
  return out;
}
// the variables that a rule names itself: `some Loan l`, `for every Todo t`, `no two out Loan a, b`
function ownThings(text, names) {
  const out = {};
  for (const n of names) for (const m of text.matchAll(new RegExp('\\b' + n + ' ([a-z]\\w*)(?:, ([a-z]\\w*)(?=:))?', 'g'))) { out[m[1]] = n; if (m[2]) out[m[2]] = n; }
  return out;
}
function touched(text, vars, names) {
  const out = [], add = n => n && !out.includes(n) && out.push(n);
  for (const w of words(text)) { if (names.includes(w)) add(w); else if (Object.hasOwn(vars, w)) add(vars[w]); }
  return out;
}

function ofContext(S, at) {
  if (S.fatal) return node('context', S.path, {id: at, spec: at, path: S.path, uses: [], fatal: S.fatal});       // on the map, saying what is wrong
  const things = S.terms.filter(t => t.fields.length || t.from && !t.person), names = things.map(t => t.name);
  const ctx = node('context', S.context, {id: at, spec: at, path: S.path, uses: S.uses || [], line: 1});
  const by = {}, L = S.lines || {};
  for (const t of S.terms) by[t.name] = node(names.includes(t.name) ? 'thing' : t.person ? 'role' : 'word', t.name,
    {id: `${at}/${t.name}`, spec: at, text: t.def, fields: t.fields, says: [...t.preds.map(p => `${p.x} is ${p.words} means ${p.means}`),
      ...t.funcs.map(f => `${f.name}(${f.params.join(', ')}) ${f.how} ${f.body}`)], from: t.from, line: L['term:' + t.name]});
  // a thing belongs to the one thing it can't be without
  const owner = {};
  for (const t of things) {
    const need = [...new Set(t.fields.filter(f => f.ref && !f.optional && !f.tree && f.ref !== t.name && names.includes(f.ref)).map(f => f.ref))];
    if (need.length === 1) owner[t.name] = need[0];
  }
  for (const n of names) { const seen = [n]; let o = owner[n]; while (o && !seen.includes(o)) { seen.push(o); o = owner[o]; } if (o) delete owner[n]; }  // no circles
  for (const t of S.terms) {
    if (!t.from) (owner[t.name] ? by[owner[t.name]] : ctx).kids.push(by[t.name]);
    for (const f of t.fields) if (f.ref && by[f.ref] && f.ref !== t.name) by[t.name].links.push({to: by[f.ref].id, how: f.name, field: true});
  }
  const rest = (name, x) => { let g = ctx.kids.find(k => k.kind === 'group' && k.name === name);
    if (!g) ctx.kids.push(g = node('group', name, {id: `${at}/:${name}`, spec: at})); g.kids.push(x); };
  const link = (x, home, list) => { for (const n of list) if (n !== home && by[n]) x.links.push({to: by[n].id, how: 'touches'}); };
  const settings = S.settings.map(s => s.name), uses = t => settings.filter(s => words(t).includes(s));

  for (const c of S.commands) {
    const vars = inputThings(S, c, names), rs = S.rules.filter(r => r.cmd === c.name), score = {};
    const made = rs.find(r => r.template === 'Unique' && names.includes(r.arg));
    for (const r of rs) if (r.kind === 'does') for (const m of r.body.matchAll(/\b([a-z]\w*)(?:\.\w+)+ =/g)) {
      const t = vars[m[1]] || ownThings(r.body, names)[m[1]]; if (t) score[t] = (score[t] || 0) + (vars[m[1]] ? 100 : 1); }     // what it is given counts first
    const born = rs.filter(r => r.kind === 'does').flatMap(r => [...r.body.matchAll(/\b([A-Z]\w*) \w+ exists with/g)].map(m => m[1])).find(n => names.includes(n));
    const best = Object.keys(score).sort((a, b) => score[b] - score[a])[0];
    const home = made ? made.arg : best || born || Object.values(vars).find(Boolean);
    const x = node('command', c.name, {id: `${at}/${c.name}()`, spec: at, args: c.args, roles: c.roles, line: L['cmd:' + c.name]});
    const all = new Set();
    x.needs = rs.filter(r => r.template);                       // `new Stay id`, `known dock`: said by the inputs, so no rules of their own on the map
    for (const r of rs) {
      if (r.template) continue;
      const text = r.text || r.cond || r.body || '', v = {...vars, ...ownThings(text, names)}, own = touched(text, v, names);
      own.forEach(n => all.add(n));
      const y = node(r.kind === 'reject' ? 'refuses' : r.kind === 'undone' ? 'undone' : 'then', r.id, {id: `${at}/${c.name}()/${r.id}`, spec: at, rank: r.rank, text: r.text, reason: r.reason,
        form: r.form, inside: insideRule(r, c.args.map(a => a.name)), settings: uses(text), unless: r.unless, relied: r.protected, line: L[r.id] || x.line});
      link(y, home, own); x.kids.push(y);
    }
    const turn = {refuses: 0, then: 1, undone: 2}; const strong = ['mandatory', 'invariant', 'business', 'functional', 'technical'];
    // first when it says no, the strictest rule in front, then what happens
    x.kids.sort((a, b) => turn[a.kind] - turn[b.kind]
      || (a.kind === 'refuses' ? strong.indexOf(a.rank) - strong.indexOf(b.rank) : !!a.inside.when - !!b.inside.when));          // what always happens before what happens only when
    for (const r of x.kids) if (r.unless) {                    // `unless M1`: M1 stands under the rule that it overrules
      const by = x.kids.find(o => o.name === r.unless); if (!by) continue;
      r.except = {id: by.id, name: by.name, rank: by.rank, when: by.inside.when || by.inside.asks || null};
      (by.overrules ||= []).push(r.id); r.links.push({to: by.id, how: 'except'});
    }
    Object.values(vars).forEach(n => all.add(n));
    link(x, home, all);
    for (const r of c.roles) if (by[r]) x.links.push({to: by[r].id, how: 'by'});
    if (home) by[home].kids.push(x); else rest('Commands on the whole', x);
  }
  const say = (list, kind, group) => list.forEach((s, i) => {
    const text = kind === 'query' ? s : s.text, v = ownThings(text, names);
    const own = [...new Set([...(s.about || []).filter(a => by[a]), ...touched(text, kind === 'invariant' ? v : {}, S.terms.map(t => t.name))])], home = own[0];
    const x = node(kind, kind === 'query' ? text.split(/[ (]/)[0] : s.id, {id: `${at}/${kind}/${kind === 'query' ? i : s.id}`, spec: at, rank: s.rank, text,
      settings: uses(text), line: L[s.id], inherited: s.inherited});
    link(x, home, own);
    if (home) by[home].kids.push(x); else rest(group, x);
  });
  say(S.invariants, 'invariant', 'Always true'); say(S.promises, 'promise', 'Promises'); say(S.queries, 'query', 'Questions it answers');
  say(S.axioms.filter(a => !a.inherited), 'axiom', 'In words'); say(S.obligations, 'obligation', 'For every app');
  S.settings.forEach(s => rest('Settings', node('setting', s.name, {id: `${at}/=${s.name}`, spec: at, value: s.list ? 'a list' : s.default, clock: s.clock})));
  // a word of another file stands here only when something of this file hangs on it
  for (const t of S.terms) if (t.from) { by[t.name].borrowed = `${t.from}/${t.name}`; if (by[t.name].kids.length) ctx.kids.push(by[t.name]); else rest('Words from other files', by[t.name]); }
  return ctx;
}

function all(list) { return list.flatMap(n => [n, ...all(n.kids)]); }
// all files together: a tree with one top, an index by id, and every link in both directions
function structure(models) {
  const top = node('set', models.length === 1 ? models[0].context : 'All files', {id: ''}), ctx = {}, index = {}, back = {};
  const list = models.map((S, i) => ofContext(S, Object.hasOwn(ctx, S.context) ? `${S.context}~${i}` : (ctx[S.context] = 1, S.context)));
  for (const c of list) ctx[c.id] = c;
  for (const c of list) {
    let p = c.name; do p = p.includes('.') ? p.slice(0, p.lastIndexOf('.')) : ''; while (p && !(ctx[p] && ctx[p] !== c));
    const up = p ? ctx[p] : top; c.short = p ? c.name.slice(p.length + 1) : c.name;
    up.kids.push(c);
  }
  for (const c of list) for (const u of c.uses) c.links.push({to: ctx[u] && ctx[u] !== c ? u : null, how: 'uses', name: u});
  for (const n of all(list)) if (n.borrowed) n.links.push({to: n.borrowed, how: 'explained in'});
  // two files under one name in front, with no file of that name itself (`Kernel.Time`, `Kernel.Person`), get a group
  const heads = {};
  for (const c of top.kids) if (c.name.includes('.')) (heads[c.name.split('.')[0]] ||= []).push(c);
  for (const [h, cs] of Object.entries(heads)) if (cs.length > 1 && cs.length < top.kids.length) {
    const g = node('group', h, {id: ':' + h}); g.kids = cs; cs.forEach(c => c.short = c.name.slice(h.length + 1));
    top.kids = top.kids.filter(c => !cs.includes(c)).concat(g);
  }
  const count = (n, up) => { index[n.id] = n; n.up = up; n.size = n.kids.reduce((a, k) => a + count(k, n), 0) || 1; return n.size; };
  count(top, null);
  for (const n of Object.values(index)) for (const l of n.links) { if (l.to && !index[l.to]) l.to = null; if (l.to) (back[l.to] ||= []).push({from: n.id, how: l.how}); }
  return {top, index, back};
}

const API = {structure, condition};
if (typeof module !== 'undefined' && module.exports) module.exports = API; else root.FLLStructure = API;
})(typeof window !== 'undefined' ? window : globalThis);
