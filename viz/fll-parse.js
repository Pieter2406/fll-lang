// fll-parse.js: reads an FLL spec in the browser (or in node) into the model the visualizer draws.
// A port of the reading part of checker/fllc.py (Spec, and Checker.prepare's input types). It proves nothing:
// proofs, examples and the judge's verdicts come from fllc and are attached when they are available.
(function (root) {
'use strict';
const RANKS = ['technical', 'functional', 'business', 'invariant', 'mandatory'];   // low -> high
const SECTIONS = ['context', 'uses', 'publishes', 'glossary', 'settings', 'refusals', 'commands', 'rules', 'invariants', 'promises', 'axioms',
                  'obligations', 'queries'];
const SCALAR = {count: 'int', number: 'int', money: 'int', percent: 'int', date: 'int', moment: 'int',
                'yes/no': 'bool', text: 'text', period: 'period'};
const RX = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

// the line without its comment: `#` starts one, but not inside a text between quotes
function uncomment(raw) {
  if ((raw.split('"').length - 1) % 2) return raw.split('#')[0].replace(/\s+$/, '');
  let q = false;
  for (let i = 0; i < raw.length; i++) {
    if (raw[i] === '"') q = !q; else if (raw[i] === '#' && !q) return raw.slice(0, i).replace(/\s+$/, '');
  }
  return raw.replace(/\s+$/, '');
}
// the section `uses`: [[context, [the words taken from it]]], as fllc.used_contexts reads it
function usedContexts(lines) {
  const joined = [], out = [];
  for (const t of lines) if (joined.length && joined[joined.length - 1].endsWith(',')) joined[joined.length - 1] += ' ' + t; else joined.push(t);
  for (const t of joined) {
    const i = t.indexOf(':'), list = s => s.split(',').map(x => x.trim()).filter(Boolean);
    if (i >= 0) out.push([t.slice(0, i).trim(), list(t.slice(i + 1))]); else list(t).forEach(u => out.push([u, []]));
  }
  return out;
}
// `uses Household: Owner` in a file that stands alone: what Owner means is in the other file, so it gets an entry that says so.
// (fllviz.py gives the text with those words written out: fllc.link.)
function takeWords(source) {
  const taken = usedContexts((readSections(source).uses || []).map(l => l[1])).flatMap(([c, ws]) => ws.map(w => [w, c]));
  if (!taken.length) return source;
  const lines = source.split('\n'), head = s => lines.findIndex(l => l.split(/[\s#]/)[0] === s), g = head('glossary');
  const pad = g < 0 ? '  ' : ((lines.slice(g + 1).find(l => uncomment(l).trim()) || '  ').match(/^\s*/)[0] || '  ');
  const words = taken.flatMap(([w, c]) => [`${pad}${w}: a word of ${c}, explained there.`, `${pad}  published by ${c}`]);
  if (g >= 0) lines.splice(g + 1, 0, ...words);
  else { const u = head('uses'); let at = u + 1; while (at < lines.length && !/^\S/.test(lines[at])) at++; lines.splice(at, 0, 'glossary', ...words); }
  return lines.join('\n');
}
// ---- the requires/refuses notation (language v0.4): the same rules, written under their command
const LINE_WORDS = ['requires', 'refuses', 'then', 'undone', 'apply'];
const outsideQuotes = (text, fn) => text.split(/("[^"]*")/).map((x, i) => i % 2 ? x : fn(x)).join('');
function topFind(text, word, last = true) {
  let depth = 0, q = false, found = -1;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (ch === '"') q = !q;
    else if (!q && (ch === '(' || ch === '[')) depth++;
    else if (!q && (ch === ')' || ch === ']')) depth--;
    else if (!q && depth === 0 && ch === ' ' && text.startsWith(word + ' ', i + 1)) { found = i; if (!last) return i; }
  }
  return found;
}
const sameToOld = text => outsideQuotes(text, x => x.replace(/\b(\w+(?:\.\w+)*) has same (\w+)\b(?!\.)/g, '$1.$2 = $2'));
function splitWhen(body) {
  if (!body.startsWith('when ')) return null;
  let depth = 0, q = false;
  for (let i = 0; i < body.length; i++) {
    if (body[i] === '"') q = !q;
    else if (q) continue;
    else if (body[i] === '(') depth++; else if (body[i] === ')') depth--;
    else if (body[i] === ',' && depth === 0) return [body.slice(5, i).trim(), body.slice(i + 1).trim()];
  }
  return null;
}
function effectToOld(text) {
  const one = e => {
    e = outsideQuotes(e, x => x.replace(/\bcreate ([A-Z]\w*) (\w+) with\b/g, '$1 $2 exists with'));
    const i = topFind(e, 'becomes', false);
    return i < 0 ? e : e.slice(0, i) + ' =' + e.slice(i + ' becomes'.length);
  };
  text = sameToOld(text);
  const w = splitWhen(text);
  return (w ? `when ${w[0]}, ` : '') + splitTop(w ? w[1] : text, ';').map(one).join('; ');
}
// an input written `new Stay id` or `known dock`: [template, name, type, Thing]; `known yes/no` is an input called known
function mark(a) {
  let m = a.match(/^new ([A-Z]\w*) (\w+)(?: (.+))?$/);
  if (m) return ['Unique', m[2], m[3] || null, m[1]];
  m = a.match(/^known (\w+)(?: (.+))?$/);
  const rest = a.startsWith('known ') ? a.slice(6).trim().replace(/\s+(trimmed(\s+cut\s+at\s+\d+)?|cut\s+at\s+\d+)$/, '') : '';
  if (m && !(rest in SCALAR || rest.includes('|') || rest.startsWith('optional ') || /^[A-Z]\w*$/.test(rest) || rest === 'fixed' || rest === 'tree'))
    return ['Exists', m[1], m[2] || null, null];
  return null;
}
const OLD_FORM = 'this spec is written in the v0.3 notation (a section "rules" with "<id> <rank> <command> rejects … when …"). ' +
  'Since v0.4 every rule stands under its command (requires … else …, refuses … as …, then …). ' +
  'How a rule is written: language-v0.4.md, section 2: fll guide language 2';
function readSections(text) {
  const secs = {}; let cur = null;
  for (const raw of text.split('\n')) {
    const line = uncomment(raw);
    if (!line.trim()) continue;
    const head = line.trim().split(/\s+/)[0];
    if (!line.startsWith(' ') && SECTIONS.includes(head)) {
      cur = head; secs[cur] = secs[cur] || [];
      const rest = line.slice(head.length).trim();
      if (rest) secs[cur].push([0, rest]);
      continue;
    }
    if (cur === null) throw new Error('text before the first section: ' + line.trim());
    secs[cur].push([line.length - line.trimStart().length, outsideQuotes(line.trim(), x => x.replace(/ +/g, ' '))]);
  }
  return secs;
}
function items(lines) {
  if (!lines || !lines.length) return [];
  const base = Math.min(...lines.map(l => l[0])), out = [];
  for (const [ind, txt] of lines) {
    if (ind === base || !out.length) out.push([txt, []]); else out[out.length - 1][1].push([ind, txt]);
  }
  return out;
}
function joinCont(sub) {
  if (!sub.length) return [];
  const base = Math.min(...sub.map(l => l[0])), out = [];
  for (const [ind, txt] of sub) { if (ind === base || !out.length) out.push(txt); else out[out.length - 1] += ' ' + txt; }
  return out;
}
function splitTop(s, sep = ',') {
  const out = []; let depth = 0, cur = '', q = false;
  for (const ch of s) {
    if (ch === '"') q = !q;
    if (!q && ch === '(') depth++; else if (!q && ch === ')') depth--;
    if (ch === sep && depth === 0 && !q) { out.push(cur); cur = ''; } else cur += ch;
  }
  out.push(cur);
  return out.map(x => x.trim()).filter(Boolean);
}
const camel = n => n.split(' ').map(w => w[0].toUpperCase() + w.slice(1)).join('');
function joinTerms(text) {
  const names = []; let ing = false;
  for (const line of text.split('\n')) {
    if (line.trim() && !line.startsWith(' ')) { ing = line.trim().split(/\s+/)[0] === 'glossary'; continue; }
    const m = ing ? line.replace(/ +is +a +Person(?= *:)/, '').match(/^  ([A-Z][A-Za-z]*(?: [A-Za-z]+)+):/) : null;
    if (m) names.push(m[1]);
  }
  for (const n of names.slice().sort((a, b) => b.length - a.length))
    text = text.replace(new RegExp('\\b' + RX(n) + '\\b', 'g'), camel(n));
  return [text, names];
}

function parse(source) {
  const findings = [];
  const f = (level, code, msg) => findings.push({level, code, msg});
  const [text, multiword] = joinTerms(takeWords(source));
  const secs = readSections(text);
  if ('rules' in secs) throw new Error(OLD_FORM);
  // `s has same dock` is read wherever a condition is read
  for (const sec of ['glossary', 'invariants', 'promises', 'queries']) if (sec in secs) secs[sec] = secs[sec].map(([i, t]) => [i, sameToOld(t)]);
  const S = {context: ((secs.context || [])[0] || [0, '?'])[1], terms: {}, roles: {}, preds: [], records: {}, funcs: {},
             settings: {}, listSettings: new Set(), commands: {}, rules: [], undone: [], invariants: [], promises: [], axioms: [],
             obligations: [], queries: [], multiword, findings};
  const ftype = (toks, part) => {
    const last = toks.length > 1 && toks[toks.length - 2] !== '|' ? toks[toks.length - 1] : null;   // `bush | tree` is a value
    if (last === 'fixed') return Object.assign(ftype(toks.slice(0, -1), part), {fixed: true});
    if (last === 'tree') return Object.assign(ftype(toks.slice(0, -1), part), {tree: true});
    let opt = false;
    if (toks[0] === 'optional') { opt = true; toks = toks.slice(1); }
    const s = toks.join(' ');
    if (s.includes('|')) return {k: 'enum', vals: s.split('|').map(v => v.trim()), opt};
    if (s in SCALAR) return {k: SCALAR[s], opt, word: s};
    if (/^[A-Z]\w*$/.test(s)) return {k: 'ref', T: s, opt};
    f('error', 'G2', `unknown field type "${s}" in "${part}"`);
    return {k: 'int', opt};
  };
  // glossary
  for (const [txt, sub] of items(secs.glossary || [])) {
    const m = txt.match(/^([A-Z][A-Za-z ]*?)( +is +a +Person)? *:\s*(.*)$/);
    if (!m) { f('error', 'G1', 'glossary entry without "Term: definition": ' + txt); continue; }
    const name = m[1].trim(); let def = m[3];
    const person = !!m[2] || name === 'Person';
    const fields = {}, lines = joinCont(sub);
    while (lines.length && !def.trimEnd().endsWith('.')) def += ' ' + lines.shift();
    let from = null;
    for (const line of lines) {
      if (line.startsWith('published by ')) { from = line.split(/\s+/).pop(); continue; }      // the word of another context
      let fm = line.match(/^(\w+)\((.*?)\) (gives|means) (.+)$/);
      if (fm) { S.funcs[fm[1]] = {params: splitTop(fm[2]).map(p => p.split(/\s+/)), how: fm[3], body: fm[4], term: name}; continue; }
      const pm = line.match(/^(\w+) is (.+?) means (.+)$/);
      if (pm) { S.preds.push([pm[1], pm[2].toLowerCase(), pm[3], name]); continue; }
      for (const part of splitTop(line)) { const toks = part.split(/\s+/); fields[toks[0]] = ftype(toks.slice(1), part); }
    }
    S.terms[name] = {def, fields, person, from};
    if (Object.keys(fields).length || from && !person) S.records[name] = S.terms[name]; else if (person) S.roles[name] = S.terms[name];
  }
  if (!Object.keys(S.terms).length) f('error', 'G0', 'no glossary');
  // settings
  const RELATION = /^where\s+(?!\[|[\d:-]+\s*(,|$))/;                       // `where minimum ≤ maximum`: a line of its own
  S.relations = (secs.settings || []).map(l => l[1]).filter(l => RELATION.test(l)).map(l => l.replace(/^where\s+/, ''));
  const st = (secs.settings || []).map(l => l[1]).filter(l => !RELATION.test(l)).join(' ');
  for (const m of st.matchAll(/(\w+)\s+(\[[^\]]*\]|[\d:\-]+)/g)) {
    const [, n, v] = m;
    if (v.startsWith('[')) S.listSettings.add(n);
    else if (/^\d+:\d\d$/.test(v)) { const [h, mi] = v.split(':'); S.settings[n] = {default: +h * 60 + +mi, clock: true}; }
    else if (/^\d\d-\d\d$/.test(v)) { const [mo, d] = v.split('-'); S.settings[n] = {default: +mo * 100 + +d, clock: false}; }
    else S.settings[n] = {default: +v, clock: false};
  }
  const NEW_RANK = {integrity: 'invariant'};
  const rankIn = word => {
    if (word === 'invariant') f('error', 'S4', 'the rank "invariant" is written "integrity" in this notation');
    if (word in NEW_RANK) { S.saysIntegrity = true; return NEW_RANK[word]; }
    return word;
  };
  // `title text trimmed cut at 80`: what is done to a text that is sent stands behind the input, and is no part of its type
  // (not the last word of a choice, `mode plain | trimmed`, and not behind `new Stay id` or `known dock`: those are marked)
  const SHAPE = /^(\w(?:.*?[^|\s])?)\s+(trimmed(?:\s+cut\s+at\s+\d+)?|cut\s+at\s+\d+)$/;
  const command = (name, parts, by, marked = []) => {
    const shapes = {};
    const args = parts.map((a, i) => {
      const m = !marked[i] && a.trim().match(SHAPE), p = (m ? m[1] : a).split(/\s+/);
      if (m) shapes[p[0]] = m[2].replace(/\d+/, n => String(BigInt(n)));
      return [p[0], p.length > 1 ? p.slice(1).join(' ') : null];
    });
    S.commands[name] = {args, roles: (by || '').split(',').map(r => r.trim()).filter(Boolean), shapes};
  };
  const apply = (name, arg, cmd) => {
    if (/^[a-z]/.test(arg))
      S.rules.push({id: `${name}(${arg})@${cmd}`, tmpl: name, arg, cmd, rank: 'mandatory', kind: 'reject', reason: 'unknown_' + arg});
    else
      S.rules.push({id: `${name}(${arg})@${cmd}`, tmpl: name, T: arg, cmd, rank: 'mandatory', kind: 'reject',
                    reason: (name === 'Unique' ? 'duplicate_' : 'unknown_') + arg.toLowerCase()});
  };
  // commands with their rules under them
  const lines = secs.commands || [];
  const base = lines.length ? Math.min(...lines.map(l => l[0])) : 0;
  const open = t => (t.split('(').length - 1) > (t.split(')').length - 1);
  const blocks = [];
  for (const [ind, txt] of lines) {
    const b = blocks[blocks.length - 1];
    if (ind === base && !(b && open(b.head))) blocks.push({head: txt, body: [], ind: null});
    else if (!b) continue;
    else if (open(b.head)) b.head += ' ' + txt;
    else if (b.ind === null || ind <= b.ind) { if (b.ind === null) b.ind = ind; b.body.push(txt); }
    else b.body[b.body.length - 1] += ' ' + txt;
  }
  const known = (name, typ) => {
    const T = Object.keys(S.records).find(t => t.toLowerCase() === name);
    return T && (typ === null || typ === T) ? T : name;
  };
  const rulesOf = (cmds, body) => {
    for (const line of body) {
      const am = line.match(/^apply (\w+)\((\w+)\)$/);
      if (am) { for (const cmd of cmds) apply(am[1], am[2], cmd); continue; }
      const tm = line.match(/\s*\[(\w+)(?: (\w+))?\]$/);
      const word = line.split(/\s+/)[0];
      if (!LINE_WORDS.slice(0, 4).includes(word)) { f('error', 'S2', 'under a command stands "requires … else <reason>", "refuses … as <reason>", "then <effects>" or "undone by <command>(…)": ' + line.slice(0, 80)); continue; }
      if (!tm) { f('error', 'S2', 'a rule ends with its id between brackets, e.g. [R1] or [R1 mandatory]: ' + line.slice(0, 80)); continue; }
      if (tm[2] === 'functional') f('error', 'S4', `${tm[1]}: a rule without a rank is functional: write [${tm[1]}]`);
      let text = line.slice(word.length, tm.index).trim();
      const r = {id: tm[1], rank: rankIn(tm[2] || 'functional'), text: line, form: word};
      if (word === 'then') {
        const w = splitWhen(text);
        const old = splitTop(w ? w[1] : text, ';').map(e => e.trim()).filter(e => e && !e.startsWith('emits') &&
          topFind(' ' + e, 'becomes', false) < 0 && !/\bcreate [A-Z]/.test(e));
        if (old.length) { f('error', 'S2', `${r.id}: an effect is written "create <Thing> <id> with …" or "<x>.<field> becomes <value>": ${old[0].slice(0, 60)}`); continue; }
        Object.assign(r, {kind: 'does', body: effectToOld(text)});
      }
      else if (word === 'undone') {
        const w = splitWhen(text), by = (w ? w[1] : text).match(/^by (\w+)\(/);
        if (!by) { f('error', 'S2', `${r.id}: write "undone by <command>(<what it is sent>)", with "when <condition>," before "by" if it is not always so: ${line.slice(0, 80)}`); continue; }
        for (const cmd of cmds) S.undone.push(Object.assign({}, r, {cmd, kind: 'undone', by: by[1]}));
        continue;
      }
      else {
        const end = text.match(/(?:^|\s)(else|as) (\w+)$/);
        if (!end || end[1] !== (word === 'requires' ? 'else' : 'as')) {
          f('error', 'S2', `${r.id}: write "requires <what must hold> else <reason>" or "refuses <what may not be> as <reason>": ${line.slice(0, 80)}`); continue; }
        text = text.slice(0, end.index).trim();
        let unless = null;
        const um = text.match(/(?:^|\s)unless (\w+)$/);
        if (um) { text = text.slice(0, um.index).trim(); unless = um[1]; }
        if (word === 'requires') {
          const i = topFind(text, 'if');
          r.need = i < 0 ? text : text.slice(0, i).trim();
          if (i >= 0) r.if = text.slice(i + 4).trim();
          text = !r.need ? '' : r.if ? `(${r.if}) and not (${r.need})` : `not (${r.need})`;
        }
        if (!text) { f('error', 'S2', `${r.id}: no condition: ${line.slice(0, 80)}`); continue; }
        Object.assign(r, {kind: 'reject', reason: end[2], cond: sameToOld(text), unless});
      }
      for (const cmd of cmds) S.rules.push(Object.assign({}, r, {cmd}));
    }
  };
  const shared = [];
  for (const b of blocks) {
    if (/^\w+(\s*,\s*\w+)*$/.test(b.head)) { shared.push([b.head.split(',').map(c => c.trim()), b.body]); continue; }
    const m = b.head.match(/^(\w+)\((.*?)\)\s*(?:by (.*))?$/);
    if (!m) { f('error', 'S1', 'command not of the form name(inputs) by Role: ' + b.head); continue; }
    const marks = [], parts = [], marked = [];
    for (const a of splitTop(m[2])) {
      const mk = mark(a);
      if (mk && mk[0] === 'Unique' && mk[1] !== 'id') f('error', 'S1', `${m[1]}: the new ${mk[3]} is called id: "new ${mk[3]} id"`);
      if (mk) marks.push(mk);
      parts.push(mk ? mk[1] + (mk[2] ? ' ' + mk[2] : '') : a);
      marked.push(!!mk);
    }
    command(m[1], parts, m[3], marked);
    for (const mk of marks) apply(mk[0], mk[0] === 'Unique' ? mk[3] : known(mk[1], mk[2]), m[1]);
    rulesOf([m[1]], b.body);
  }
  for (const [cmds, body] of shared) {
    for (const c of cmds) if (!(c in S.commands)) f('error', 'S2', `rules for "${c}", which is not a command (a command is written name(inputs))`);
    rulesOf(cmds.filter(c => c in S.commands), body);
  }
  const order = Object.fromEntries(Object.keys(S.commands).map((c, i) => [c, i]));
  S.rules = S.rules.map((r, i) => [r, i]).sort((a, b) => (order[a[0].cmd] - order[b[0].cmd]) || (a[1] - b[1])).map(x => x[0]);
  const simple = (sec, out) => {
    for (const [txt, sub] of items(secs[sec] || [])) {
      const full = [txt, ...sub.map(l => l[1])].join(' ');
      const m = full.match(/^(\w+)\s+(\w+)\s+(.*)$/);
      if (!m) { f('error', 'S3', `${sec} entry not of the form "<id> <rank> …": ${full.slice(0, 60)}`); continue; }
      let body = m[3], about = null;
      const am = sec === 'axioms' && body.match(/^(.*)\s+about (.*)$/);      // the last "about", and only names after it: else it is part of the sentence
      const names = am ? am[2].split(',').map(a => a.trim()) : [];
      if (am && names.every(a => /^\w+\.?$/.test(a))) { body = am[1]; about = names.map(a => a.replace(/\.$/, '')); }
      else if (am && (am[2].includes(',') || /\b[A-Z]\w*\.?$/.test(am[2]))) f('error', 'W2', `${m[1]}: after "about" come names of terms or settings, with commas: "about ${am[2].slice(0, 40)}" (or it is part of the sentence: then end it otherwise)`);
      out.push({id: m[1], rank: rankIn(m[2]), text: body, about});
    }
  };
  simple('invariants', S.invariants); simple('promises', S.promises); simple('axioms', S.axioms); simple('obligations', S.obligations);
  for (const o of S.obligations) {
    const km = o.text.match(/^(behaviour|build)\s*:\s*(.*)$/);
    if (km) { o.kind = km[1]; o.text = km[2]; }
    else { o.kind = null; f('error', 'O2', `obligation ${o.id} must start with "behaviour:" or "build:"`); }
  }
  S.uses = [...new Set(usedContexts((secs.uses || []).map(l => l[1])).map(u => u[0]))];
  for (const [txt, sub] of items(secs.queries || [])) S.queries.push([txt, ...sub.map(l => l[1])].join(' '));
  S.inputs = {};
  for (const cmd of Object.keys(S.commands)) S.inputs[cmd] = inputTypes(S, cmd, ftype);
  lint(S, f);
  return S;
}

// Checker.prepare: an input's type is explicit, the created thing (id), a field of it, a field of a thing that must exist, or a term
function inputTypes(S, cmd, ftype) {
  const rules = S.rules.filter(r => r.cmd === cmd);
  let made = null;
  for (const r of rules) if (r.kind === 'does') { const m = r.body.match(/\b([A-Z]\w*) (\w+) exists with/); if (m) made = m[1]; }
  const uniq = rules.filter(r => r.tmpl === 'Unique').map(r => r.T);
  const named = uniq[0] && S.records[uniq[0]] ? uniq[0] : made;      // `new Box id`: id names a Box, whatever else is made
  made = made || named || null;
  const out = {};
  for (const [name, typ] of S.commands[cmd].args) {
    let ft = null;
    if (typ) ft = ftype(typ.split(/\s+/), `${cmd}(${name} ${typ})`);
    else if (name === 'id' && named) ft = {k: 'ref', T: named};
    else if (named && S.records[named] && name in S.records[named].fields) ft = S.records[named].fields[name];
    else if (made && S.records[made] && name in S.records[made].fields) ft = S.records[made].fields[name];
    else {
      const ex = rules.find(r => r.tmpl === 'Exists' && S.records[r.T] && name in S.records[r.T].fields);
      if (ex) ft = S.records[ex.T].fields[name];
      else if ((name[0].toUpperCase() + name.slice(1)) in S.terms) ft = {k: 'ref', T: name[0].toUpperCase() + name.slice(1)};
    }
    out[name] = ft || {k: '?'};
  }
  return out;
}

// structural checks that need no solver (a subset of fllc's; proofs need fllc)
function lint(S, f) {
  const rank = r => RANKS.indexOf(r);
  const seen = {};
  for (const r of S.rules) {
    if (rank(r.rank) < 0) f('error', 'S4', `${r.id}: unknown rank "${r.rank}"`);
    if (!(r.cmd in S.commands)) f('error', 'S6', `${r.id}: unknown command "${r.cmd}"`);
    (seen[r.id] = seen[r.id] || new Set()).add(r.text || r.id);
  }
  const ids = [...S.invariants, ...S.promises, ...S.axioms].map(x => x.id);
  for (const x of [...S.invariants, ...S.promises, ...S.axioms]) if (rank(x.rank) < 0) f('error', 'S4', `${x.id}: unknown rank "${x.rank}"`);
  const all = [...Object.keys(seen), ...ids];
  for (const d of new Set(all.filter((x, i) => all.indexOf(x) !== i || (seen[x] && seen[x].size > 1)))) f('error', 'S5', `id ${d} is used twice`);
  for (const [cmd, c] of Object.entries(S.commands)) {
    for (const role of c.roles) if (!(role in S.roles) && !(role in S.records)) f('error', 'W1', `${cmd}: "${role}" is not a glossary term`);
    if (!S.rules.some(r => r.kind === 'does' && r.cmd === cmd)) f('warn', 'G3', `${cmd}: no \`then\` rule, so an accepted ${cmd} changes nothing`);
    for (const [n, ft] of Object.entries(S.inputs[cmd])) if (ft.k === '?') f('error', 'T1', `${cmd}: cannot tell the type of input "${n}": give it one, e.g. ${cmd}(${n} count)`);
  }
  for (const r of S.rules.filter(r => r.unless)) {
    const t = S.rules.filter(x => x.id === r.unless && x.cmd === r.cmd);
    if (!t.length) f('error', 'U1', `${r.id}: unless ${r.unless}, but ${r.unless} is not a rule on ${r.cmd}`);
    else if (t.some(x => rank(x.rank) < rank(r.rank))) f('error', 'U2', `${r.id} (${r.rank}) unless ${r.unless}: ${r.unless} has a lower rank`);
  }
  for (const a of S.axioms) for (const w of a.about || [])
    if (!(w in S.terms) && !(w in S.settings) && !S.listSettings.has(w) && !['queries', 'commands'].includes(w))
      f('error', 'W2', `${a.id}: "about ${w}" is not a glossary term or setting`);
  for (const q of S.queries) { const m = q.match(/is described by axiom (\w+)/); if (m && !S.axioms.some(a => a.id === m[1])) f('error', 'S7', `query refers to unknown axiom ${m[1]}`); }
}

// ---------------------------------------------------------------- states and transitions (read from rule text)
function transitions(S) {
  const valsIn = (t, vals) => t.trim().split(/\s+or\s+/).filter(v => vals.includes(v));
  const machines = [];
  for (const [T, d] of Object.entries(S.records)) for (const [fld, ft] of Object.entries(d.fields)) {
    if (ft.k !== 'enum' || ft.fixed) continue;
    const vals = ft.vals, edges = [];
    for (const cmd of Object.keys(S.commands)) {
      const inp = S.inputs[cmd] || {};
      const names = new Set(Object.entries(inp).filter(([, t]) => t.k === 'ref' && t.T === T).map(([n]) => n));
      for (const r of S.rules) {
        if (r.cmd !== cmd || r.kind !== 'does') continue;
        let body = r.body, guard = null;
        const gm = body.match(/^when (.+?),\s*(.*)$/);
        if (gm) { guard = gm[1]; body = gm[2]; }
        for (const cm of body.matchAll(new RegExp('\\b' + T + ' (\\w+) exists with (.*?)(?:;|$)', 'g'))) {
          for (const part of splitTop(cm[2])) {
            const pm = part.trim().match(new RegExp('^' + RX(fld) + '(?:\\s*=\\s*|\\s+)(\\w+)$'));
            if (pm && vals.includes(pm[1])) edges.push({from: ['*'], to: pm[1], cmd, rule: r.id, guard, new: true});
            else if (pm && pm[1] in inp) vals.forEach(v => edges.push({from: ['*'], to: v, cmd, rule: r.id, guard, new: true, input: true}));
          }
        }
        const fe = body.match(new RegExp('for every ' + T + ' (\\w+) with (.+?):\\s*(.*)$'));
        if (fe) {
          const [, x, cond, rest] = fe;
          const am = rest.match(new RegExp('\\b' + x + '\\.' + fld + '\\s*=\\s*(\\w+)'));
          if (am && vals.includes(am[1])) {
            const pos = cond.match(new RegExp(x + '\\.' + fld + ' is (?!not)((?:\\w+)(?:\\s+or\\s+\\w+)*)'));
            edges.push({from: pos ? valsIn(pos[1], vals) : vals.filter(v => v !== am[1]), to: am[1], cmd, rule: r.id,
                        guard: (guard ? guard + '; ' : '') + 'for every ' + x + ' with ' + cond, bulk: true});
          }
        }
        if (!body.startsWith('for every'))
          for (const am of body.matchAll(new RegExp('\\b(\\w+)\\.' + fld + '\\s*=\\s*(\\w+)', 'g')))
            if (names.has(am[1]) && vals.includes(am[2])) edges.push({from: null, to: am[2], cmd, rule: r.id, guard, x: am[1]});
      }
      for (const e of edges) {
        if (e.cmd !== cmd || e.from !== null) continue;
        let allowed = vals.slice(); const by = []; let other = false;
        for (const r of S.rules) {
          if (r.cmd !== cmd || r.kind !== 'reject') continue;
          const c = (r.cond || '').trim();
          const m1 = c.match(new RegExp('^' + RX(e.x) + '\\.' + fld + ' is not (\\w+(?:\\s+or\\s+\\w+)*)$'));
          const m2 = c.match(new RegExp('^' + RX(e.x) + '\\.' + fld + ' is (\\w+(?:\\s+or\\s+\\w+)*)$'));
          if (m1) { const ok = valsIn(m1[1], vals); allowed = allowed.filter(v => ok.includes(v)); by.push(r.id); }
          else if (m2) { const no = valsIn(m2[1], vals); allowed = allowed.filter(v => !no.includes(v)); by.push(r.id); }
          else if (new RegExp(RX(e.x) + '\\.' + fld + '\\b').test(c)) { other = true; by.push(r.id); }
        }
        Object.assign(e, {from: allowed, by, partial: other});
      }
    }
    if (edges.length) machines.push({thing: T, field: fld, values: vals, edges});
  }
  return machines;
}

// fllc's text report ("  ✓ [P3] message") back into findings
function parseReport(text) {
  const lv = {'✓': 'ok', '✗': 'error', '!': 'warn', '·': 'info'};
  const out = [];
  for (const line of text.split('\n')) {
    const m = line.match(/^\s+([✓✗!·]) \[(\w+)\] (.*)$/);
    if (m) out.push({level: lv[m[1]], code: m[2], msg: m[3]});
  }
  return out;
}
function summariseExamples(exs) {
  const byCmd = {}, byRule = {};
  for (const e of exs) {
    const cmd = (e.situation && e.situation.cmd) || e.id.replace(/-\d+$/, '');
    const c = byCmd[cmd] = byCmd[cmd] || {total: 0, approved: 0, accepted: 0, rejected: 0};
    c.total++; c.approved += e.status === 'approved' ? 1 : 0;
    const reasons = (e.expect && e.expect.reasons) || [];
    c[reasons.length ? 'rejected' : 'accepted']++;
    const row = {id: e.id, about: e.about, status: e.status, reasons};
    const ids = new Set((e.about.match(/\((?:[^()]|\([^()]*\))*\)|\b[A-Z]+\d+\b/g) || []).map(x => x.replace(/^\(|\)$/g, '')));
    ids.forEach(id => (byRule[id] = byRule[id] || []).push(row));
    if (e.about === 'accepted') (byRule['cmd:' + cmd] = byRule['cmd:' + cmd] || []).push(row);
  }
  return {count: exs.length, approved: exs.filter(e => e.status === 'approved').length, by_cmd: byCmd, by_rule: byRule};
}
function sourceLines(text) {
  const out = {}; let sec = null, last = null;
  text.split('\n').forEach((line, i) => {
    const n = i + 1;
    if (line.trim() && !line.startsWith(' ')) { sec = line.trim().split(/\s+/)[0]; return; }
    let m = sec === 'commands' && uncomment(line).match(/\[(\w+)(?: \w+)?\]$/);       // v0.4: the id ends the rule
    if (m && !(m[1] in out)) { out[m[1]] = last || n; }
    if (sec === 'commands' && /^\s+(requires|refuses|then)\s/.test(line)) last = m ? null : n; else if (m) last = null;
    m = line.match(/^\s+(\w+)\s+(technical|functional|business|invariant|integrity|mandatory)\b/);
    if (m && ['rules', 'invariants', 'promises', 'axioms', 'obligations'].includes(sec) && !(m[1] in out)) out[m[1]] = n;
    m = line.match(/^\s+apply (\w+)\((\w+)\) on (\w+)/);
    if (m && sec === 'rules') out[`${m[1]}(${m[2]})@${m[3]}`] = out[`${m[1]}(${m[2]})@${m[3]}`] || n;
    m = line.match(/^\s+(\w+)\(/);
    if (m && sec === 'commands') out['cmd:' + m[1]] = out['cmd:' + m[1]] || n;
    m = line.match(/^  ([A-Z][A-Za-z ]*?)(?: +is +a +Person)? *:/);
    if (m && sec === 'glossary') out['term:' + m[1]] = out['term:' + m[1]] || n;
  });
  return out;
}

// the visualizer's model: what parse() reads plus, when given, fllc's findings, the judge's verdicts and examples
function model({path, source, linked, findings, report, verdicts, examples, inherited}) {
  let S;
  try { S = parse(linked || source); } catch (e) { return {path, context: path, fatal: e.message, source, findings: [], counts: {}}; }
  const U = s => { if (typeof s !== 'string') return s; for (const n of S.multiword) s = s.replace(new RegExp('\\b' + RX(camel(n)) + '\\b', 'g'), n); return s; };
  const checked = !!(findings || report);
  let fs = findings || (report ? parseReport(report) : []);
  const led = {};
  for (const v of verdicts || []) led[v.axiom] = v;
  if (!findings && verdicts) fs = fs.map(x => {           // a report without verdicts: merge them like fllc does
    const m = x.code === 'J1' && x.msg.match(/^([\w.]+) \(axiom/), v = m && led[m[1]];
    if (!v) return x;
    return v.answer === 'satisfied' ? {level: 'ok', code: 'J1', msg: `${m[1]} judged satisfied by ${v.judge_model}`}
      : v.answer === 'violated' ? {level: 'error', code: 'J1', msg: `${m[1]} judged VIOLATED by ${v.judge_model}: ${v.case || v.why}`}
      : {level: 'warn', code: 'J1', msg: `${m[1]}: the judge cannot tell; a person decides`};
  });
  if (!checked) fs = S.findings.concat([{level: 'info', code: 'B1', msg: 'Read in the browser: structure only. Proofs, examples and verdicts come from fllc (add its .report.txt).'}]);
  else fs = fs.concat(S.findings.filter(x => x.code === 'U1' || x.code === 'U2'));
  const protectedIds = new Set();
  for (const x of fs) { const m = x.code === 'P3' && x.msg.match(/relies on (.*)\)$/); if (m) m[1].split(/,\s*/).forEach(i => protectedIds.add(i.trim())); }
  const counts = {ok: 0, error: 0, warn: 0, info: 0};
  fs.forEach(x => counts[x.level]++);
  const rej = S.rules.filter(r => r.kind === 'reject');
  const terms = Object.entries(S.terms).map(([name, d]) => ({
    name: U(name), def: U(d.def), from: d.from, person: d.person || name in S.roles,
    fields: Object.entries(d.fields).map(([fn, ft]) => ({name: fn, type: ft.k === 'enum' ? ft.vals.join(' | ') : ft.k === 'ref' ? U(ft.T) : ft.word || ft.k,
      ref: ft.k === 'ref' ? U(ft.T) : null, optional: !!ft.opt, fixed: !!ft.fixed, tree: !!ft.tree})),
    preds: S.preds.filter(p => p[3] === name).map(p => ({x: p[0], words: p[1], means: U(p[2])})),
    funcs: Object.entries(S.funcs).filter(([, fd]) => fd.term === name).map(([n, fd]) => ({name: n, params: fd.params.map(p => p.join(' ')), how: fd.how, body: U(fd.body)}))}));
  const rules = S.rules.concat(S.undone).map(r => {
    const x = {id: r.id, rank: r.rank, cmd: r.cmd, kind: r.kind, protected: protectedIds.has(r.id)};
    if (r.tmpl) Object.assign(x, {template: r.tmpl, arg: r.T || r.arg, reason: r.reason});
    else if (r.kind === 'reject') Object.assign(x, {reason: r.reason, cond: U(r.cond), unless: r.unless});
    else if (r.kind === 'undone') x.by = r.by;
    else x.body = U(r.body);
    if (r.form && !r.tmpl) Object.assign(x, {form: r.form, text: U(r.text)}, r.need ? {need: U(r.need)} : {}, r.if ? {if: U(r.if)} : {});
    return x;
  });
  const simple = xs => xs.map(x => ({id: x.id, rank: x.rank, text: U(x.text), about: x.about, kind: x.kind || null, inherited: null}));
  const machines = transitions(S).map(m => Object.assign(m, {thing: U(m.thing)}));
  return {
    path, context: S.context, uses: S.uses, source, lines: sourceLines(source), checked,
    terms, settings: Object.entries(S.settings).map(([n, v]) => ({name: n, default: v.default, clock: v.clock}))
      .concat([...S.listSettings].sort().map(n => ({name: n, list: true}))),
    relations: S.relations.map(U),
    commands: Object.entries(S.commands).map(([c, d]) => ({name: c, args: d.args.map(([a, t]) => ({name: a, type: [t ? U(t) : null, d.shapes[a]].filter(Boolean).join(' ') || null})), roles: d.roles.map(U)})),
    rules, invariants: simple(S.invariants), promises: simple(S.promises), axioms: simple(S.axioms).concat((inherited || []).map(x => Object.assign({}, x))), obligations: simple(S.obligations),
    queries: S.queries.map(U), findings: fs.map(x => Object.assign({}, x, {msg: U(x.msg)})), counts, verdicts: led, machines,
    metrics: checked ? {rejects: rej.length, protected: rej.filter(r => protectedIds.has(r.id)).length} : {},
    examples: examples ? (Array.isArray(examples) ? summariseExamples(examples) : examples) : null,
  };
}

const FLL = {parse, model, transitions, parseReport, summariseExamples, RANKS, uncomment};
if (typeof module !== 'undefined' && module.exports) module.exports = FLL; else root.FLL = FLL;
})(typeof window !== 'undefined' ? window : globalThis);
