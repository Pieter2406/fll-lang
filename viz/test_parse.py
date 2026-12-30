#!/usr/bin/env python3
"""viz/fll-parse.js reads every spec as checker/fllc.py does: the same commands with inputs and roles, the same rules
with command, rank, reason, condition, exception and effects, the same other statements. Run: python3 viz/test_parse.py
(needs node)."""
import glob, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'checker'))
import fllc

JS = """
const FLL = require(process.argv[1]), texts = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = {};
for (const f in texts) {
  try {
    const S = FLL.parse(texts[f]);
    out[f] = {uses: S.uses, people: Object.entries(S.terms).filter(([, d]) => d.person).map(([n]) => n), relations: S.relations, taken: Object.entries(S.terms).filter(([, d]) => d.from).map(([n, d]) => [n, d.from]), commands: Object.fromEntries(Object.entries(S.commands).map(([c, d]) => [c, [d.args, d.roles, d.shapes]])),
      rules: S.rules.map(r => [r.cmd, r.id, r.rank, r.kind, r.reason || null, r.tmpl ? null : (r.cond || r.body || '').replace(/\\s+/g, ' ').trim(), r.unless || null]),
      undone: S.undone.map(r => [r.cmd, r.id, r.rank, r.by]),
      simple: ['invariants', 'promises', 'axioms', 'obligations'].map(k => S[k].map(x => [x.id, x.rank, x.text.replace(/\\s+/g, ' ').trim()]))};
  } catch (e) { out[f] = {error: String(e.message)}; }
}
console.log(JSON.stringify(out));
"""


def javascript(texts):
    """what fll-parse.js reads in {name: text}"""
    return json.loads(subprocess.run(['node', '-e', JS, os.path.join(HERE, 'fll-parse.js')], input=json.dumps(texts), capture_output=True,
                                     text=True, check=True).stdout)


def python(f):
    S = fllc.Spec(open(f).read(), f)
    sq = lambda s: ' '.join((s or '').split())
    return {'uses': S.uses, 'people': [n for n, d in S.terms.items() if d['person']], 'relations': S.relations, 'taken': [[n, d['from']] for n, d in S.terms.items() if d.get('from')], 'commands': {c: [[list(a) for a in d['args']], d['roles'], {n: fllc.shape_words(w) for n, w in d['shapes'].items()}] for c, d in S.commands.items()},
            'rules': [[r['cmd'], r['id'], r['rank'], r['kind'], r.get('reason'), None if r.get('tmpl') else sq(r.get('cond') or r.get('body')),
                       r.get('unless')] for r in S.rules],
            'undone': [[r['cmd'], r['id'], r['rank'], r['by']] for r in S.undone],
            'simple': [[[x['id'], x['rank'], sq(x['text'])] for x in getattr(S, k) if not x.get('inherited')]
                       for k in ('invariants', 'promises', 'axioms', 'obligations')]}


def main(files):
    got = javascript({f: fllc.read_spec(f) for f in files})        # as the page gets it: with the words of other contexts
    alone = javascript({f: open(f).read() for f in files})         # a file opened in the browser, without the others
    bad = 0
    for f in files:
        want, have = python(f), got[f]
        want['rules'].sort(key=lambda r: (r[0], r[1])); have.get('rules', []).sort(key=lambda r: (r[0], r[1]))
        for k in ('uses', 'taken'):
            if alone[f].get(k) != want[k]:
                have[k] = alone[f].get(k)
        if want != have:
            bad += 1
            keys = [k for k in want if want[k] != have.get(k)]
            print(f'DIFFERENT {os.path.relpath(f, ROOT)}: {", ".join(keys)} {have.get("error", "")}')
            for k in keys[:1]:
                a, b = want[k], have.get(k)
                if isinstance(a, list) and isinstance(b, list):
                    for x in [x for x in a if x not in b][:3]:
                        print('   python:', json.dumps(x, ensure_ascii=False)[:200])
                    for x in [x for x in b if x not in a][:3]:
                        print('   js:    ', json.dumps(x, ensure_ascii=False)[:200])
    print(f'{len(files) - bad} of {len(files)} specs read the same by fll-parse.js and fllc.py')
    return 1 if bad else 0


OLD = """context Old
glossary
  Box: a box.
    size count
commands
  add(id, size)
rules
  R1 functional add rejects small when size < 1
"""


def old_is_refused():
    """a file in the v0.3 notation: both readers refuse it in the same words, which say where the new notation is explained"""
    js = javascript({'old': OLD})['old'].get('error')
    try:
        fllc.Spec(OLD)
        py = None
    except fllc.SpecError as e:
        py = str(e)
    ok = py is not None and py == js and 'language-v0.4.md' in py
    print('the v0.3 notation is refused by both readers in the same words' if ok else f'OLD NOTATION: python says {py!r}, js says {js!r}')
    return 0 if ok else 1


OUTRIGHT = """context Said
glossary
  Night guard is a Person: someone at night.
    since date
  Badge: a person can open a door with it.
    code text
settings
  minimum 5, maximum 30
  where minimum ≤ maximum
  step 2
commands
  add(new Badge id, code) by Night guard
    then create Badge id with code [A1]
"""


def outright_is_read():
    """who is a person, and how two settings relate, are read the same by both"""
    js, S = javascript({'said': OUTRIGHT})['said'], fllc.Spec(OUTRIGHT)
    py = [[n for n, d in S.terms.items() if d['person']], S.relations]
    ok = [js.get('people'), js.get('relations')] == py == [['NightGuard'], ['minimum ≤ maximum']]
    print('who is a person and how settings relate is read the same by both readers' if ok else f'SAID OUTRIGHT: python {py}, js {js}')
    return 0 if ok else 1


SENT = """context Sent
glossary
  Box: a box.
    label text, note optional text, size count, t text, u text
commands
  add(new Box id, label trimmed, note   cut  at 12, size)
    then create Box id with label, note, size [R1]
  name(known box, label   text  trimmed   cut  at   80, trimmed text, cut count, known yes/no)
    then box.label becomes label [R2]
  move(known trimmed Box, known cut optional Box)
    then trimmed.size becomes 1 [R3]
  go(known box, new text trimmed, known text cut at 080, mode plain | trimmed)
    then box.label becomes new [R4]
  tag(known box, t trimmed, u cut at 5, v text cut at 99999999999999999999999)
    then box.label becomes t [R5]
"""

SHOWN = """
const FLL = require(process.argv[1]);
const m = FLL.model({path: 'sent.fll', source: require('fs').readFileSync(0, 'utf8')});
console.log(JSON.stringify(Object.fromEntries(m.commands.map(c => [c.name, c.args.map(a => [a.name, a.type])]))));
"""


def sent_text_is_read():
    """what is done to a text that is sent (`label trimmed cut at 80`) is read the same by both, and is no part of the input's type"""
    S = fllc.Spec(SENT)
    py = {c: [[list(a) for a in d['args']], d['shapes']] for c, d in S.commands.items()}
    want = {'add': [[['id', None], ['label', None], ['note', None], ['size', None]], {'label': {'trimmed': True}, 'note': {'cut': 12}}],
            'name': [[['box', None], ['label', 'text'], ['trimmed', 'text'], ['cut', 'count'], ['known', 'yes/no']], {'label': {'trimmed': True, 'cut': 80}}],
            'move': [[['trimmed', 'Box'], ['cut', 'optional Box']], {}],                 # an input that is called so; `new` and `known` too
            'go': [[['box', None], ['new', 'text'], ['known', 'text'], ['mode', 'plain | trimmed']], {'new': {'trimmed': True}, 'known': {'cut': 80}}],
            'tag': [[['box', None], ['t', None], ['u', None], ['v', 'text']], {'t': {'trimmed': True}, 'u': {'cut': 5}, 'v': {'cut': 99999999999999999999999}}]}
    js = javascript({'sent': SENT})['sent'].get('commands')
    told = {c: [args, {n: fllc.shape_words(w) for n, w in shapes.items()}] for c, (args, shapes) in want.items()}
    shown = json.loads(subprocess.run(['node', '-e', SHOWN, os.path.join(HERE, 'fll-parse.js')], input=SENT, capture_output=True, text=True, check=True).stdout)
    seen = {c: [[n, ' '.join(filter(None, [t, fllc.shape_words(shapes.get(n, {}))])) or None] for n, t in args] for c, (args, shapes) in want.items()}
    ok = py == want and js is not None and {c: [args, shapes] for c, (args, _, shapes) in js.items()} == told and not [f for f in S.findings if f[0] == 'error']
    ok = ok and shown == seen                                  # and the page shows it behind the type: `label text trimmed cut at 80`
    print('a text that is trimmed or cut is read the same by both readers' if ok else f'SENT TEXT: python reads {py!r}, js reads {js!r}, the page shows {shown!r}')
    return 0 if ok else 1


UNDONE = """context Undone
glossary
  Box: a box.
    label text, away yes/no
commands
  add(new Box id, label)
    then create Box id with label, away no [R1]
    undone when label is not "a, by b(", by drop(box = new Box) within 60 minutes, leaving Box b with b.away, Box.label [U1]
  drop(known box)
    then box.away becomes yes [R2]
    undone by lift(box) [U2 business]
  lift(known box)
    then box.away becomes no [R3]
  add, lift
    undone by drop(box) [U3]
"""


def undone_is_read():
    """a line `undone by …` is read by both as one of its command, with the command that undoes it, and is no rule for either"""
    S, js = fllc.Spec(UNDONE), javascript({'undone': UNDONE})['undone']
    want = [['add', 'U1', 'functional', 'drop'], ['add', 'U3', 'functional', 'drop'], ['drop', 'U2', 'business', 'lift'], ['lift', 'U3', 'functional', 'drop']]
    py = sorted([r['cmd'], r['id'], r['rank'], r['by']] for r in S.undone)
    rules = [[r['cmd'], r['id']] for r in S.rules if not r.get('tmpl')]
    ok = py == want == sorted(js.get('undone', [])) and rules == [['add', 'R1'], ['drop', 'R2'], ['lift', 'R3']] == [r[:2] for r in js['rules'] if '@' not in r[1]]
    print('a line that says what an undo puts back is read the same by both readers' if ok else f'UNDONE: python reads {py!r}, js reads {js!r}')
    return 0 if ok else 1


if __name__ == '__main__':
    if not sys.argv[1:] and (old_is_refused() or sent_text_is_read() or undone_is_read() or outright_is_read()):
        sys.exit(1)
    files = sys.argv[1:] or [f for f in sorted(glob.glob(os.path.join(ROOT, '**', '*.fll'), recursive=True))
                             if os.sep + 'kernel' + os.sep not in f]
    sys.exit(main(files))
