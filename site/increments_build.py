#!/usr/bin/env python3
"""Builds the increments page (docs/increments/index.html): a timeline of story increments on the
room-booking spec, the dependency groups of the backlog, and live spec toggles. Every number on the page comes
from running checker/increments.py and fllc here; nothing is typed by hand."""
import json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'checker'))
import increments as I

SPEC = os.path.join(ROOT, 'examples', 'room-booking.fll')
INC = os.path.join(ROOT, 'examples', 'increments')
TIMELINE = ['ROOM-11', 'ROOM-12', 'ROOM-13', 'ROOM-14', 'ROOM-15', 'ROOM-18', 'ROOM-16', 'ROOM-17']
BY = {'ROOM-14': 'olga'}                      # rank changes to invariant need an owner
TOGGLES = ['ROOM-19', 'ROOM-21']
LOOP = os.path.join(ROOT, 'loop', 'rooms')       # the five measured stories: stories/ROOM-n.fli turns specs/n-1.fll into n.fll
STORIES = range(1, 6)

def load(n):
    return I.load(os.path.join(INC, n + '.fli'))

def src(inc):
    return [l for l in open(inc.path).read().rstrip().split('\n')]

def stats(text):
    _, fs = I.check_text_raw(text, SPEC)
    return (sum(1 for f in fs if f[0] == 'ok'),
            [f'[{c}] {m}' for lv, c, m in sorted(fs) if lv == 'error' and c != 'J1'])

def items(text):
    d = I.Doc(text)
    return {it['key']: I.item_text(it) for _, _, its in d.sections for it in its if it['key']}

def changed(before, after):
    a, b = items(before), items(after)
    out = []
    for k in sorted(set(a) | set(b), key=lambda k: (k not in a, k)):
        if a.get(k) != b.get(k):
            out.append({'id': k, 'before': a.get(k), 'after': b.get(k)})
    return out

def rebuilds():
    """what checker/story.py says of each measured story: what to build again, its tests, its questions"""
    with tempfile.TemporaryDirectory() as tmp:
        runs = []
        for n in STORIES:
            fli = os.path.join(LOOP, 'stories', f'ROOM-{n}.fli')
            runs.append((n, fli, subprocess.Popen(
                [sys.executable, os.path.join(ROOT, 'checker', 'story.py'), os.path.join(LOOP, 'specs', f'{n - 1}.fll'), fli,
                 '-o', os.path.join(tmp, str(n))], stdout=subprocess.DEVNULL)))
        failed = [n for n, _, p in runs if p.wait()]
        if failed:
            sys.exit(f'story.py failed on ROOM-{failed}')
        out = []
        for n, fli, _ in runs:
            story, tests = (json.load(open(os.path.join(tmp, str(n), f))) for f in ('story.json', 'tests.json'))
            tests = tests['tests'] if isinstance(tests, dict) else tests
            inc = I.load(fli)
            out.append({'id': inc.name, 'story': inc.story, 'source': src(inc), 'ask': story['ask'],
                        'parts': [{'name': k, **v} for kind in ('commands', 'queries') for k, v in story[kind].items()],
                        'tests': len(tests), 'was': sum('was' in t for t in tests)})
        return out

def main():
    base = open(SPEC).read()
    text, applied, hist, steps = base, [], [], []
    p0, e0 = stats(base)
    steps.append({'kind': 'base', 'id': 'v0', 'story': 'Room booking as released', 'hash': I.spec_hash(base),
                  'proved': p0, 'errors': e0})
    for n in TIMELINE:
        inc = load(n)
        ok, problems = I.gate(text, inc, applied, SPEC, history=hist)
        okw, why = I.may_apply(text, inc, BY.get(n), ['olga'], SPEC) if ok else (True, '')
        step = {'kind': 'increment', 'id': n, 'story': inc.story, 'source': src(inc), 'depends': inc.depends,
                'based_on': inc.base, 'by': BY.get(n)}
        if not ok or not okw:
            step.update(status='blocked', problems=problems + ([why] if not okw else []))
        else:
            new, undo = I.apply(text, inc)
            hist.append({'increment': n, 'retired': I.retired(undo)})
            p, e = stats(new)
            step.update(status='applied', hash=I.spec_hash(new), proved=p, errors=e, changes=changed(text, new))
            text = new
            applied.append(inc)
        steps.append(step)
    # the backlog of every story above, checked as a whole (D9)
    pairs, groups = I.backlog(base, [load(n) for n in TIMELINE], SPEC)
    back = {'pairs': [{'a': r['pair'][0], 'b': r['pair'][1], 'independent': r['independent'], 'grade': r.get('grade'),
                       'why': (r.get('clashes') or []) + (r.get('needs') or []) + (r.get('interference') or [])}
                      for r in pairs],
            'groups': [{'members': g, 'clash': bad} for g, bad in groups]}
    # spec toggles on top of the applied spec (D6)
    tincs = [load(n) for n in TOGGLES]
    names = sorted({i.toggle for i in tincs})
    t_all, n_all, bad_all = I.toggles_at_once(text, tincs, SPEC)
    combos = []
    for on in [set(c) for k in range(len(names) + 1) for c in __import__('itertools').combinations(names, k)]:
        t = I.apply_all(text, [i for i in tincs if i.toggle in on])
        p, e = stats(t)
        combos.append({'on': sorted(on), 'proved': p, 'errors': e, 'changes': changed(text, t)})
    tog = {'increments': [{'id': i.name, 'toggle': i.toggle, 'story': i.story, 'source': src(i)} for i in tincs],
           'names': names, 'one_run': {'proved': n_all, 'errors': bad_all,
                                       'guarded': [l.strip() for l in t_all.split('\n') if 'toggle_' in l]},
           'combos': combos}
    data = {'spec': 'examples/room-booking.fll', 'steps': steps, 'backlog': back, 'toggles': tog, 'stories': rebuilds()}
    tpl = open(os.path.join(ROOT, 'site', 'increments.html')).read()
    out = os.path.join(ROOT, 'docs', 'increments', 'index.html')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w').write(tpl.replace('/*DATA*/null', json.dumps(data, ensure_ascii=False).replace('</', '<\\/')))
    print(f'wrote {os.path.relpath(out, ROOT)} ({len(steps)} steps, {len(pairs)} pairs, {len(combos)} toggle combinations, {len(data["stories"])} rebuilds)')

if __name__ == '__main__':
    main()
