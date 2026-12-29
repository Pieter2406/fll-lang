#!/usr/bin/env python3
"""What the checker understands of a spec, as data: every command with its inputs and roles, every rule with its command,
rank, reason, condition, exception and effects, and every other statement with its id, rank and text. Two notations of
the same spec must give the same snapshot.

  python3 checker/snapshot.py spec.fll            print it
  python3 checker/snapshot.py --store DIR         write one file per spec of this repository into DIR
  python3 checker/snapshot.py --compare DIR       say which specs no longer match the files in DIR
  python3 checker/snapshot.py --shape DIR         the same, but a condition may be worded otherwise (a spec rewritten in
                                                  another notation: `not (P)` for what was the opposite of P)
"""
import glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))


def squeeze(s):
    return re.sub(r'\s+', ' ', s).strip() if isinstance(s, str) else s


def lines(text, section):
    """the lines of a section without their comments; `s has same dock` as `s.dock = dock`"""
    out, sec = [], None
    for raw in text.split('\n'):
        line = fllc.uncomment(raw)
        if line[:1].strip():
            sec, line = line.split()[0], line[len(line.split()[0]):]
        if sec == section and line.strip():
            out.append(squeeze(same(line)))
    return out


def same(text):
    return re.sub(r'\b(\w+(?:\.\w+)*) has same (\w+)\b(?!\.)', r'\1.\2 = \2', text)


def snapshot(text, path=None):
    sp = fllc.Spec(text, path)
    rules = []
    for r in sp.rules:
        d = {'id': r['id'], 'cmd': r['cmd'], 'rank': r['rank'], 'kind': r['kind']}
        if r['kind'] == 'reject':
            d.update(reason=r['reason'], cond=squeeze(r['cond']), unless=r['unless'])
        else:
            d.update(body=squeeze(r['body']))
        rules.append(d)
    simple = lambda xs: [{'id': x['id'], 'rank': x['rank'], 'text': squeeze(x['text']), 'about': x.get('about')} for x in xs
                         if not x.get('inherited')]
    return {'context': sp.context, 'uses': sp.uses,
            'commands': {c: {'inputs': [[a, t] for a, t in d['args']], 'by': d['roles'], **({'shapes': d['shapes']} if d['shapes'] else {})}
                         for c, d in sp.commands.items()},
            **({'undone': [{'id': r['id'], 'cmd': r['cmd'], 'rank': r['rank'], 'text': squeeze(r['text'])} for r in sp.undone]} if sp.undone else {}),
            'rules': sorted(rules, key=lambda d: (d['cmd'], d['id'])),          # the order of the rules is not part of it
            'order': {c: [r['id'] for r in sp.rules if r['cmd'] == c] for c in sp.commands},
            'invariants': simple(sp.invariants), 'promises': simple(sp.promises), 'axioms': simple(sp.axioms),
            'obligations': simple(sp.obligations), 'queries': [squeeze(same(q)) for q in sp.queries],
            'glossary': lines(sp.text, 'glossary'),
            'settings': lines(sp.text, 'settings'),
            'problems': sorted(m for level, code, m in sp.findings if level == 'error')}


def shape(d):
    """a snapshot without the wording of its conditions"""
    d = json.loads(json.dumps(d))
    for r in d['rules']:
        r.pop('cond', None)
        if 'body' in r:
            r['body'] = re.sub(r'\s*;\s*', '; ', r['body'])
    d.pop('order', None)
    return d


def specs():
    return [f for f in sorted(glob.glob(os.path.join(ROOT, '**', '*.fll'), recursive=True))
            if 'v0.2' not in f and os.sep + 'kernel' + os.sep not in f]


def name(f):
    return os.path.relpath(f, ROOT).replace(os.sep, '__')[:-4] + '.json'


if __name__ == '__main__':
    if sys.argv[1] in ('--store', '--compare', '--shape'):
        out, bad, newer = sys.argv[2], [], []
        os.makedirs(out, exist_ok=True)
        for f in specs():
            s = json.dumps(snapshot(open(f).read(), f), ensure_ascii=False, indent=1, sort_keys=True) + '\n'
            p = os.path.join(out, name(f))
            if sys.argv[1] == '--store':
                open(p, 'w').write(s)
            elif not os.path.exists(p):
                newer.append(f)                    # written after that notation: nothing to compare with
            elif open(p).read() != s if sys.argv[1] == '--compare' else shape(json.load(open(p))) != shape(json.loads(s)):
                bad.append(os.path.relpath(f, ROOT))
        print(f'{len(specs()) - len(newer)} specs' + (f' ({len(newer)} newer ones have no snapshot)' if newer else '') + (f', {len(bad)} differ: ' + ', '.join(bad) if bad else ', all the same'
                                         if sys.argv[1] != '--store' else f' stored in {out}'))
        sys.exit(1 if bad else 0)
    print(json.dumps(snapshot(open(sys.argv[1]).read(), sys.argv[1]), ensure_ascii=False, indent=1, sort_keys=True))
