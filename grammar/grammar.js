// grammar.js: checks FLL against grammar/fll.grammar, in the browser or in node. The same program as checker/grammar.py, which
// explains it; checker/test_grammar.py compares the two on every spec and on damaged ones. It holds no rule of FLL itself.
//   const G = FLLGrammar.load(textOfTheGrammarFile);
//   G.check(text)               -> [[line, column, message], …], counted from 1; empty when the text is a spec or a story
//   G.read(text, 'Condition')   -> {tree} or {at, expected}
//   G.rules, G.examples         -> what the website draws its diagrams from
(function (root) {
'use strict';
const MARKS = {SECTION: '\n§', ITEM: '\n•', LINE: '\n›'};
const SAYS = {SECTION: 'a new section', ITEM: 'a new line', LINE: 'a new line under it'};
const FLAT = ['context', 'uses', 'publishes', 'settings', 'refusals'], DEEP = ['glossary', 'commands'];
const META = /\s*(?:(#[^\n]*)|("[^"\n]*"|'[^'\n]*')|\/((?:\\.|\[(?:\\.|[^\]\\])*\]|[^/\\\n])+)\/|([A-Za-z][A-Za-z0-9]*)|([=|?*+!&()]))/y;
const quoteRx = s => s.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&');

// ---- reading the grammar file: an expression is ['lit', s], ['re', s], ['ref', s], ['mark', s], ['end'], ['seq', [..]], ['alt', [..]],
// ['opt' | 'star' | 'plus' | 'and' | 'not', x]
function readGrammar(text) {
  text = text.trimEnd();
  const toks = [], examples = {}, about = {}, rules = {};
  let pos = 0, waiting = [], i = 0, name = 'the grammar';
  while (pos < text.length) {
    META.lastIndex = pos;
    const m = META.exec(text);
    if (!m) throw new Error('the grammar: cannot read "' + text.slice(pos, pos + 30).trim() + '"');
    const at = [1, 2, 3, 4, 5].find(k => m[k] !== undefined);
    pos = META.lastIndex;
    if (at === 1) { if (m[1].startsWith('# e.g. ')) waiting.push(m[1].slice(7)); continue; }
    const start = pos - m[at].length, first = at === 4 && (start === 0 || text[start - 1] === '\n');
    toks.push([first ? 'rule' : ['', '', 'lit', 're', 'ref', 'op'][at], at === 2 ? m[2].slice(1, -1) : m[at]]);
    if (first) { if (waiting.length) examples[m[4]] = waiting; waiting = []; }
  }
  const op = v => i < toks.length && toks[i][0] === 'op' && toks[i][1] === v;
  function alt() {
    const out = [seq()];
    while (op('|')) { i++; out.push(seq()); }
    return out.length === 1 ? out[0] : ['alt', out];
  }
  function seq() {
    const out = [];
    while (i < toks.length && toks[i][0] !== 'rule' && !op('|') && !op(')')) out.push(item());
    if (!out.length) throw new Error(name + ': an empty way');
    return out.length === 1 ? out[0] : ['seq', out];
  }
  function item() {
    const [k, v] = toks[i++];
    let x;
    if (k === 'op' && (v === '!' || v === '&')) return [v === '!' ? 'not' : 'and', item()];
    if (k === 'op' && v === '(') { x = alt(); if (!op(')')) throw new Error(name + ': a bracket is not closed'); i++; }
    else if (k === 'op') throw new Error(name + ': "' + v + '" cannot stand here');
    else if (k === 'ref') x = v in MARKS ? ['mark', v] : v === 'END' ? ['end'] : ['ref', v];
    else x = [k, v];
    while (op('?') || op('*') || op('+')) x = [{'?': 'opt', '*': 'star', '+': 'plus'}[toks[i++][1]], x];
    return x;
  }
  while (i < toks.length) {
    let label = null;
    name = toks[i++][1];
    if (i < toks.length && toks[i][0] === 'lit') label = toks[i++][1];
    if (!op('=')) throw new Error(name + ': write ' + name + ' = …');
    i++;
    rules[name] = [label, alt()];
  }
  return {rules, examples};
}

// ---- putting the lines together
function uncomment(raw) {
  const lone = (raw.split('"').length - 1) % 2;
  let q = false;
  for (let i = 0; i < raw.length; i++) {
    if (raw[i] === '"' && !lone) q = !q;
    if (raw[i] === '#' && !q) return raw.slice(0, i).trimEnd();
  }
  return raw.trimEnd();
}
function several(text) {
  const out = []; let sec = null;
  for (const raw of text.split('\n')) {
    const line = uncomment(raw).replace(/ +is +a +Person(?= *:)/, ''); let m;      // `Open guest is a Person: …`
    if (/^\S/.test(line)) sec = line.split(/\s/)[0];
    if (sec === 'glossary') { if ((m = line.match(/^ +([A-Z][A-Za-z]*(?: [A-Za-z]+)+):/))) out.push(m[1]); }
    else if (sec === 'uses' && line.includes(':')) {
      for (const w of line.slice(line.indexOf(':') + 1).split(',')) if (/^\s*[A-Z][A-Za-z]*( [A-Za-z]+)+\s*$/.test(w)) out.push(w.trim());
    } else if (sec === 'increment' && (m = line.match(/^ +(?:add term|(?:add|remove) (?:field|value|meaning) (?:to|from)|set) ([A-Z][A-Za-z]*(?: [A-Za-z]+)+)[:.]/)
      || line.match(/^ +retire ([A-Z][A-Za-z]*(?: [A-Za-z]+)+)$/)
      || line.match(/^ +(?:add|remove) published field (?:to|from) ([A-Z][A-Za-z]*(?: [A-Za-z]+)+):/)
      || line.match(/^ +(?:add|remove) published ([A-Z][A-Za-z]*(?: [A-Za-z]+)+) *(?:\(|$)/)
      || line.match(/^ +(?:add|remove) use of [A-Za-z0-9_.]+ *: *([A-Z][A-Za-z]*(?: [A-Za-z]+)+) *$/))) out.push(m[1]);     // also a term of the spec, where it is what changes
  }
  return out;
}
const count = (s, c) => s.split(c).length - 1;
function layout(text, names) {
  const at = [], bad = []; let flat = '', sec = null, group = [];
  const put = (mark, [n, col, code]) => {
    flat += mark + code;
    for (let k = 0; k < mark.length; k++) at.push([n, col]);
    for (let k = 0; k < code.length; k++) at.push([n, col + k]);
  };
  const flush = () => {
    const base = Math.min(...group.map(g => g[1]));
    let i = 0;
    while (i < group.length) {
      const code = group[i][2];
      put(MARKS.ITEM, group[i++]);
      if (FLAT.includes(sec)) continue;
      const deep = DEEP.includes(sec) || sec === 'increment' && /^add (command|term)\b/.test(code);
      const head = sec === 'commands' || sec === 'increment' && /^add command\b/.test(code);
      let whole = code; const sub = [];
      while (i < group.length && head && count(whole, '(') > count(whole, ')')) { put(' ', group[i]); whole += group[i++][2]; }
      while (i < group.length && group[i][1] > base) sub.push(group[i++]);
      const under = Math.min(...sub.map(g => g[1]));
      sub.forEach((g, k) => put(deep && (g[1] === under || k === 0) ? MARKS.LINE : ' ', g));
      if (head && sub.length && sub[0][1] > under)
        bad.push([sub.find(g => g[1] === under)[0], under, 'the rules under a command start at the same depth: this line stands further to the left than the first one']);
    }
    group = [];
  };
  text.split('\n').forEach((raw, n) => {
    const line = uncomment(raw);
    if (!line.trim()) return;
    const col = line.length - line.replace(/^ +/, '').length;
    if (/^\s*\t/.test(line)) bad.push([n, 0, 'a tab at the start of a line: indent with spaces']);
    if (col) { group.push([n, col, line.slice(col)]); return; }
    flush();
    sec = line.trim().split(/\s+/)[0];
    put(MARKS.SECTION, [n, 0, line]);
  });
  flush();
  at.push(at.length ? at[at.length - 1] : [0, 0]);
  for (const name of [...new Set([...(names || []), ...several(text)])].sort((a, b) => b.length - a.length))
    flat = flat.replace(new RegExp('"[^"\\n]*"|\\b' + name + '\\b', 'g'), m => m[0] === '"' ? m : m.replace(/ /g, '·'));
  return [flat, at, bad];
}

// ---- following the grammar
class Grammar {
  constructor(text) {
    Object.assign(this, readGrammar(text));
    this.code = {};
    for (const n in this.rules) this.code[n] = this.compile(this.rules[n][1]);
  }
  compile(x) {
    const kind = x[0];
    if (kind === 'ref') return p => this.rule(x[1], p);
    if (kind === 'lit' || kind === 're') {
      const word = kind === 'lit' && /[A-Za-z0-9_]$/.test(x[1]);
      const rx = new RegExp(' *(?:' + (kind === 'lit' ? quoteRx(x[1]) + (word ? '(?![A-Za-z0-9_·([-])' : '') : x[1]) + ')', 'y');
      const says = kind === 'lit' ? '"' + x[1] + '"' : 'other text';
      return p => { rx.lastIndex = p; if (rx.test(this.s) && !(word && this.s[p] !== ' ' && ')]'.includes(this.s[p - 1] || ' '))) return rx.lastIndex; this.miss(p, says); return -1; };
    }
    if (kind === 'mark') return p => { if (this.s.startsWith(MARKS[x[1]], p)) return p + 2; this.miss(p, SAYS[x[1]]); return -1; };
    if (kind === 'end') return p => { if (p === this.s.length) return p; this.miss(p, 'the end'); return -1; };
    if (kind === 'seq') {
      const parts = x[1].map(y => this.compile(y));
      return p => { for (const f of parts) if ((p = f(p)) < 0) return -1; return p; };
    }
    if (kind === 'alt') {
      const ways = x[1].map(y => this.compile(y));
      return p => { const had = this.kids.length; for (const f of ways) { const q = f(p); if (q >= 0) return q; this.kids.length = had; } return -1; };
    }
    const f = this.compile(x[1]);
    if (kind === 'and' || kind === 'not') return p => {
      const had = this.kids.length, far = this.far, exp = this.exp;
      this.far = this.s.length + 1; this.exp = new Set();
      const q = f(p);
      this.kids.length = had; this.far = far; this.exp = exp;
      return (q >= 0) === (kind === 'and') ? p : -1;
    };
    return p => {
      for (let n = 0; ; n++) {
        const had = this.kids.length, q = f(p);
        if (q < 0) { this.kids.length = had; return kind === 'plus' && !n ? -1 : p; }
        if (q === p || kind === 'opt') return q;
        p = q;
      }
    };
  }
  miss(p, what) {
    while (this.s[p] === ' ') p++;
    if (p > this.far) { this.far = p; this.exp = new Set([what]); } else if (p === this.far) this.exp.add(what);
  }
  rule(name, p) {
    let memo = this.memo.get(name), got;
    if (!memo) this.memo.set(name, memo = new Map());
    if (!(got = memo.get(p))) {
      const {kids, far, exp} = this;
      this.kids = []; this.far = -1; this.exp = new Set();
      const q = this.code[name](p), label = this.rules[name][0];
      let start = p;
      while (this.s[start] === ' ') start++;
      if (label && q < 0 && this.far <= start) { this.far = start; this.exp = new Set([label]); }
      got = [q, q >= 0 ? {rule: name, start, end: q, kids: this.kids} : null, this.far, this.exp];
      memo.set(p, got);
      this.kids = kids; this.far = far; this.exp = exp;
    }
    if (got[2] > this.far) { this.far = got[2]; this.exp = new Set(got[3]); } else if (got[2] === this.far) got[3].forEach(e => this.exp.add(e));
    if (got[1]) this.kids.push(got[1]);
    return got[0];
  }
  read(s, rule) {
    this.s = s; this.memo = new Map(); this.kids = []; this.far = -1; this.exp = new Set();
    const q = this.rule(rule, 0);
    if (q >= 0 && !s.slice(q).trim()) return {tree: this.kids[0]};
    if (q >= 0) this.miss(q, 'the end');
    return {at: this.far, expected: [...this.exp].sort()};
  }
  explain(text, rule) {                       // what is wrong with one piece of FLL, or null
    const got = this.read(text, rule);
    return got.tree ? null : message(text.slice(got.at), got.expected);
  }
  check(text, names, most = 20) {
    let [s, at, bad] = layout(text, names);
    const found = bad.map(([n, c, m]) => [n + 1, c + 1, m]);
    const start = s.startsWith(MARKS.SECTION + 'increment') ? 'Story' : 'Spec';
    if (/\n§rules(?![^\n ])/.test(s))
      return [[text.split('\n').findIndex(l => /^rules\b/.test(l)) + 1, 1, 'a section "rules" is the notation v0.3: write every rule under its command (language-v0.4.md, section 2)']];
    while (found.length < most) {
      const got = this.read(s, start);
      if (got.tree) break;
      const p = got.at, here = s.slice(p).split('\n')[0].trim();
      let [n, c] = at[Math.min(p, at.length - 1)];
      if (p && (p === s.length || s[p] === '\n') && s.slice(0, p).trim()) { [n, c] = at[p - 1]; c++; }
      const a = Math.max(p ? s.lastIndexOf('\n', p - 1) : 0, 0);
      const line = s.slice(a).replace(/^[\n§•› ]+/, '').split('\n')[0];
      found.push([n + 1, c + 1, message(here.replace(/·/g, ' '), got.expected, line)]);
      const ends = [...({'§': '§', '•': '§•'}[s[a + 1]] || '§•›')].map(m => s.indexOf('\n' + m, a + 1)).filter(i => i >= 0);
      const b = Math.min(s.length, ...ends);
      if (a === 0) break;
      s = s.slice(0, a) + s.slice(b); at = at.slice(0, a).concat(at.slice(b));
    }
    const seen = new Set();
    return found.sort((a, b) => a[0] - b[0] || a[1] - b[1] || (a[2] < b[2] ? -1 : a[2] > b[2] ? 1 : 0)).filter(f => !seen.has(f.join()) && seen.add(f.join()));
  }
}
// a sentence can nearly always go on with one of these; they are only named when nothing else could stand there
const SUMS = ['"("', '".."', '+ or -', '× ÷ or mod'];
const GOES_ON = [...SUMS, '"has"', '"in"', '"is"', '"overlaps"', 'a comparison (= ≠ < ≤ > ≥)', '"and"', '"or"'];
// lines of a story as they were written before, and what to write now
const WAS = [
  [/^add rule (?!to\b)/, 'a rule is added under its command: write `add rule to <command>: requires … else <reason> [R1]` (or `refuses … as <reason>`, `then …`)'],
  [/^set [A-Za-z0-9_]+ ?\. ?rank to "?invariant\b/, 'the rank "invariant" is written "integrity"'],
  [/^set [A-Za-z0-9_]+ ?\. ?does\b/, 'the effects of a rule are its field `then`']];
function message(here, exp, line = '') {
  for (const [was, now] of WAS) if (was.test(line)) return now;
  const known = exp.filter(e => e !== 'other text'); if (known.length) exp = known;
  if (here[0] === '"' && here.split('"').length === 2) return 'this quote is not closed: a text ends with " on the same line';
  const rank = here.match(/^(?:\[([A-Za-z0-9_]+) )?(invariant|functional)\b/);
  if (rank && exp.some(e => e.startsWith(rank[1] ? 'the id of the rule' : 'a rank (')))
    return rank[2] === 'invariant' ? 'the rank "invariant" is written "integrity"' : 'a rule without a rank is functional: write [' + rank[1] + ']';
  const glued = here.match(/^(\w+)\(/);
  if (glued && exp.includes('"' + glued[1] + '"')) return 'a space is missing between "' + glued[1] + '" and the bracket';
  const first = here.match(/^[\p{L}\p{N}_]+/u);
  if (first && exp.includes('"' + first[0] + '"')) {                         // the right word, but stuck to its neighbour
    const after = here[first[0].length];
    return 'a space is missing ' + (after && '[-'.includes(after) ? 'behind' : 'before') + ' "' + first[0] + '"';
  }
  const all = exp.filter(e => !e.startsWith('a new') && e !== 'the end'), ends = exp.filter(e => !all.includes(e));
  const rest = all.filter(e => !GOES_ON.includes(e)), some = all.filter(e => !SUMS.includes(e)), signs = rest.length ? rest : some.length ? some : all;
  const say = [...signs.slice(0, 8), ...(signs.length > 8 ? ['…'] : []), ...(ends.length && here ? ['the end of the line'] : !signs.length ? ends.slice(0, 1) : [])];
  const word = here.match(/^(?:"[^"]*"|[\p{L}\p{N}_.]+|\S)/u);
  return (word ? '"' + word[0] + '" cannot stand here' : 'the line stops too early') + (say.length ? ': expected ' + say.join(' or ') : '');
}

const api = {load: text => new Grammar(text), readGrammar, layout, several};
if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.FLLGrammar = api;
})(typeof window !== 'undefined' ? window : globalThis);
