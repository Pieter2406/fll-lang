#!/usr/bin/env python3
"""fllc against a second reading of FLL (reference.py): for every example situation next to a spec, the reasons fllc's
formulas give must be the reasons plain calculation gives. Run: python3 test_reference.py [spec.fll …] (about a minute).
With `--make spec.fll` it first makes fresh situations for that spec (one per rule, edge and effect) in a temp folder."""
import copy, json, multiprocessing, os, random, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import z3
import examples, reference

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SPECS = ['examples/leave.fll', 'examples/room-booking.fll', 'self/fll.fll']


def shaken(P, rnd):
    """the same situation with some optional fields and inputs emptied: their old values stay behind, and must not count"""
    Q = copy.deepcopy(P)
    for holder in [Q['inputs']] + [rec for recs in Q['state'].values() for rec in recs]:
        for k in holder:
            if k.endswith('?') and rnd.random() < 0.4:
                holder[k] = False
    return Q


def same_after(ch, P, post):
    """does fllc's formula for the effects give exactly the state `post` after the accepted command? True, False, None"""
    w, d = ch.w, ch.cmd_data[P['cmd']]
    pins, els = examples.pin_constraints(ch, P)
    facts = []
    for T, recs in post.items():
        if T not in ch.s.records:
            continue
        S = w.rsort(T)
        mine = els[next(n for n, SS in w.sorts.items() if SS == S)]
        st = w.state('post')
        for i, rec in enumerate(recs):
            facts.append(st['exists'][T](mine[i]) == z3.BoolVal(rec['exists']))
            for fk, val in rec.items():
                if fk == 'exists' or (T, fk) not in st['f']:
                    continue
                fn = st['f'][(T, fk)]
                if isinstance(val, dict) and 'el' in val:
                    z = els[val['el']][val['i']]
                elif isinstance(val, dict):
                    so = fn.range()
                    z = next(so.constructor(c)() for c in range(so.num_constructors()) if so.constructor(c).name() == val['enum'])
                else:
                    z = z3.BoolVal(val) if isinstance(val, bool) else z3.IntVal(val)
                if fk.rstrip('?') != fk or rec.get(fk + '?', True):      # an empty field's old value says nothing
                    facts.append(fn(mine[i]) == z)
    base = ch.base('texts' in P) + pins + d['sides'] + [z3.Not(c) for _, c, _ in d['rejects']] + [c for _, c in d['eff']]
    ground = examples.grounder(els)
    return examples.entails([b if examples.closed(b) else ground(b) for b in base], z3.And(*facts))


def compare(path):
    """(same, skipped, differences) over the examples of one spec, each as it is and once shaken"""
    text = examples.read_spec(path)
    same, skipped, effects, diff = 0, 0, 0, []
    rnd = random.Random(7)
    with open(path[:-4] + '.examples.json') as f:
        exs = json.load(f)
    for e in exs + [dict(x, id=x['id'] + ' shaken', situation=shaken(x['situation'], rnd)) for x in exs]:
        P = e['situation']
        ch = examples.concrete(text, P)
        got = examples.outcome(ch, P)
        if got.get('undecided') or 'error' in got:
            diff.append((e['id'], 'fllc cannot decide it', got.get('undecided') or got['error']))
            continue
        try:
            mine = reference.reasons(ch.s, ch.input_types[P['cmd']], P)
        except reference.Skip:                    # a text between quotes, a division by zero: not pinned by a situation
            skipped += 1
            continue
        if mine != got['reasons']:
            diff.append((e['id'], f'fllc: {got["reasons"]}', f'by calculation: {mine}'))
            continue
        same += 1
        if not mine:                              # accepted: the state afterwards must be the same too
            try:
                ok = same_after(ch, P, reference.after(ch.s, ch.input_types[P['cmd']], P))
            except reference.Skip:
                continue
            if ok:
                effects += 1
            else:
                diff.append((e['id'], 'the state after it differs' if ok is False else 'fllc cannot decide the state after it'))
    return path, same, skipped, effects, diff


def make(path):
    d = tempfile.mkdtemp()
    dst = os.path.join(d, os.path.basename(path))
    shutil.copy(path, dst)
    examples.generate(dst)
    return dst


if __name__ == '__main__':
    args = sys.argv[1:]
    fresh = '--make' in args
    paths = [a for a in args if a != '--make'] or [os.path.join(ROOT, p) for p in SPECS]
    with multiprocessing.Pool() as pool:
        if fresh:
            paths = pool.map(make, paths)
        results = pool.map(compare, paths)
    bad = 0
    for path, same, skipped, effects, diff in results:
        print(f'{os.path.basename(path):24s} {same} the same ({effects} with the state afterwards), {skipped} skipped, '
              f'{len(diff)} different')
        for d in diff:
            bad += 1
            print('   ', *d)
    print('OK' if not bad else f'FAILED: {bad} situations read differently')
    sys.exit(1 if bad else 0)
