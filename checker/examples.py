#!/usr/bin/env python3
"""FLL examples (Q8): generated from the rules, approved by a person, re-checked by the checker on every change.

  python3 examples.py gen   spec.fll     -> writes spec.examples.json (status "proposed"; a person sets "approved")
  python3 examples.py gen   spec.fll approve_increment:owner_only retire_in
                                         -> adds only those examples (command[:goal], default goal "accepted")
  python3 examples.py check spec.fll     -> checks every approved example against the current spec

An example is one concrete situation: a finite state (every record, field and opaque function value pinned), the
command's inputs, actor, now and settings (their defaults; a limit on how many may be lower, see limits.py), and the
expected outcome: the reasons it is rejected with, or the after-state when accepted. Checking asks Z3 whether the spec
*entails* that outcome.
"""
import functools, itertools, json, os, re, sys
import z3
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limits
from fllc import Spec, SpecError, check_text, link, read_spec

# ---------------------------------------------------------------- pins: concrete situation <-> json
def sorts_of(ch):
    return dict(ch.w.sorts)

def encode(m, z, universes):
    v = m.eval(z, model_completion=True)
    s = v.sort()
    if s == z3.IntSort():
        return v.as_long() if z3.is_int_value(v) else 0          # a symbolic default: pin it to 0
    if s == z3.BoolSort():
        return z3.is_true(v)
    for name, (S, els) in universes.items():
        if s == S:
            for i, e in enumerate(els):
                if z3.is_true(m.eval(v == e, model_completion=True)):
                    return {'el': name, 'i': i}
            return {'el': name, 'i': 0}
    return {'enum': str(v)}

def pins_from_model(ch, cmd, m):
    w = ch.w
    universes = {}
    for name, S in sorts_of(ch).items():
        u = m.get_universe(S)
        universes[name] = (S, list(u) if u else [z3.Const(f'dummy_{name}', S)])
    P = {'cmd': cmd, 'sizes': {n: len(e) for n, (_, e) in universes.items()}, 'state': {}, 'inputs': {},
         'now': encode(m, w.now, universes), 'actor': encode(m, w.actor, universes), 'lists': {}, 'opaque': {}}
    pre = w.state('pre')
    for T, d in ch.s.records.items():
        S = w.rsort(T)
        sname = next(n for n, (SS, _) in universes.items() if SS == S)
        els = universes[sname][1]
        P['state'][T] = []
        for e in els:
            rec = {'exists': encode(m, pre['exists'][T](e), universes)}
            for (TT, fk), fn in pre['f'].items():
                if TT == T:
                    rec[fk] = encode(m, fn(e), universes)
            P['state'][T].append(rec)
    for n, v in ch.inputs[cmd].items():
        if v.k == 'period' or v.k == 'range':
            P['inputs'][n] = [encode(m, v.z[0], universes), encode(m, v.z[1], universes)]
        else:
            P['inputs'][n] = encode(m, v.z, universes)
        if v.present is not None:
            P['inputs'][n + '?'] = encode(m, v.present, universes)
    for n, fn in w.lists.items():
        P['lists'][n] = [encode(m, fn(e), universes) for e in universes['Person'][1]]
    lower = {n: v for n, z in w.settings.items() if (v := encode(m, z, universes)) != ch.s.settings[n]['default']}
    if lower:
        P['settings'] = lower
    if w.texts:                                        # which text is "sick"
        P['texts'] = {t: encode(m, z, universes)['i'] for t, z in w.texts.items()}
    names = {d.name() for d in m.decls()}
    for name, fn in w.opaque.items():
        if fn.name() not in names:                     # unconstrained: pin to a fixed default
            P['opaque'][name] = {'entries': [], 'else': encode(m, z3.IntVal(0) if fn.range() == z3.IntSort() else
                                 z3.FreshConst(fn.range()), universes)}
            continue
        fi = m[fn]
        ent = []
        if isinstance(fi, z3.FuncInterp):
            for k in range(fi.num_entries()):
                en = fi.entry(k)
                ent.append([[encode(m, en.arg_value(j), universes) for j in range(en.num_args())],
                            encode(m, en.value(), universes)])
            P['opaque'][name] = {'entries': ent, 'else': encode(m, fi.else_value(), universes)}
        else:                                          # a function without inputs: the model has its one answer, not a table
            P['opaque'][name] = {'entries': [], 'else': encode(m, fn(), universes)}
    return P

def pin_constraints(ch, P, ghosts=True):
    """rebuild the pinned situation in this checker's Z3 world: (facts, the things of each sort). ghosts: also the fields of things
    that are not there"""
    w, els, out = ch.w, {}, []
    sizes = dict(P['sizes'])
    for name in w.sorts:                               # a kind of thing the example predates: one, not existing
        sizes.setdefault(name, len(P['state'].get(name, [])) or 1)   # or one that was counted under another sort
    for name, n in sizes.items():
        if name not in w.sorts:
            continue
        S = w.sorts[name]
        es = [z3.Const(f'el_{name}_{i}', S) for i in range(n)]
        els[name] = es
        if n > 1:
            out.append(z3.Distinct(*es))
        x = z3.Const(f'all_{name}', S)
        out.append(z3.ForAll([x], z3.Or(*[x == e for e in es])))
    out += pin_state(ch, P, els, ghosts) + pin_inputs(ch, P, els)
    out.append(w.now == decode(P['now'], els))
    out.append(w.actor == decode(P['actor'], els))
    for n, d in ch.s.settings.items():
        out.append(w.settings[n] == P.get('settings', {}).get(n, d['default']))
    for n, vals in P['lists'].items():
        if n in w.lists:
            out += [w.lists[n](els['Person'][i]) == decode(b, els) for i, b in enumerate(vals)]
    out += [w.texts[t] == els['Text'][i] for t, i in P.get('texts', {}).items() if t in w.texts]
    return out + pin_functions(ch, P, els), els


def decode(val, els, sort=None):
    """a value of an example in the Z3 world: the other way round of `encode`. sort: what must come out. (A field that was a text may be a choice now)"""
    if sort is not None and not (els[val['el']][0].sort() == sort if isinstance(val, dict) and 'el' in val else sort.kind() == z3.Z3_DATATYPE_SORT if isinstance(val, dict)
                                 else sort == (z3.BoolSort() if isinstance(val, bool) else z3.IntSort())):
        raise SpecError('a value of this example is of another kind now')
    if isinstance(val, dict) and 'el' in val:
        return els[val['el']][val['i']]
    if isinstance(val, dict) and 'enum' in val:
        for c in range(sort.num_constructors()):
            if sort.constructor(c).name() == val['enum']:
                return sort.constructor(c)()
        raise SpecError(f'value {val["enum"]} no longer exists')
    if isinstance(val, bool):
        return z3.BoolVal(val)
    return z3.IntVal(val)


def sort_name(w, T):
    """the name of the sort that things of this kind have (every kind of person has one sort)"""
    return next(n for n, S in w.sorts.items() if S == w.rsort(T))


def pin_state(ch, P, els, ghosts):
    w, out, pre = ch.w, [], ch.w.state('pre')
    for T in ch.s.records:
        if T not in P['state']:
            out += [z3.Not(pre['exists'][T](e)) for e in els[sort_name(w, T)]]
    for T, recs in P['state'].items():
        if T not in ch.s.records:
            continue
        sname = sort_name(w, T)
        for i, rec in enumerate(recs):
            e = els[sname][i]
            out.append(pre['exists'][T](e) == decode(rec['exists'], els))
            for fk, val in rec.items():
                if not ghosts and not rec['exists']:
                    break
                if fk == 'exists' or (T, fk) not in pre['f']:
                    continue
                fn = pre['f'][(T, fk)]
                out.append(fn(e) == decode(val, els, fn.range()))
            for (TT, fk), fn in pre['f'].items():      # an optional field the example predates: empty
                if TT == T and fk.endswith('?') and fk not in rec:
                    out.append(z3.Not(fn(e)))
    return out


def pin_inputs(ch, P, els):
    inputs, out = ch.inputs[P['cmd']], []
    for n, val in P['inputs'].items():
        if n.endswith('?'):
            v = inputs.get(n[:-1])
            if v is not None and v.present is not None:
                out.append(v.present == decode(val, els))
            continue
        v = inputs.get(n)
        if v is None:
            continue
        if v.k in ('period', 'range'):
            out += [v.z[0] == decode(val[0], els), v.z[1] == decode(val[1], els)]
        else:
            out.append(v.z == decode(val, els, v.z.sort()))
    for n, v in inputs.items():                        # an optional input the example predates: not given
        if v.present is not None and n + '?' not in P['inputs']:
            out.append(z3.Not(v.present))
    return out


def pin_functions(ch, P, els):
    """what each function outside the spec answers"""
    w, out = ch.w, []
    for name, fi in P['opaque'].items():
        if name not in ch.s.funcs and name != 'empty':
            continue
        fn = w.opaque[name] if name in w.opaque else (w.opaque_fn(name) if name in ch.s.funcs else None)
        if fn is None:
            continue
        args = [z3.Const(f'oa_{name}_{j}', fn.domain(j)) for j in range(fn.arity())]
        body = decode(fi['else'], els, fn.range())
        for a, v in fi['entries']:
            body = z3.If(z3.And(*[x == decode(y, els, x.sort()) for x, y in zip(args, a)]), decode(v, els, fn.range()), body)
        out.append(z3.ForAll(args, fn(*args) == body) if args else fn() == body)
    return out


def grounder(els):
    """in a world with just these things, `every x: …` is the same as saying it about each of them (and `some x: …` as one of
    them): a function that writes a formula out like that, which makes it some 20 times faster to solve. That there are no
    other things must stay among the facts as it is (`closed`)."""
    by, memo = {es[0].sort(): es for es in els.values()}, {}

    def ground(e):
        if e.get_id() in memo:
            return memo[e.get_id()][1]
        r = e
        if z3.is_quantifier(e):
            sorts = [e.var_sort(i) for i in range(e.num_vars())]
            if all(S in by for S in sorts):
                parts = [ground(z3.substitute_vars(e.body(), *reversed(xs))) for xs in itertools.product(*[by[S] for S in sorts])]
                r = z3.And(*parts) if e.is_forall() else z3.Or(*parts)
        elif z3.is_app(e) and e.num_args():
            kids = [ground(k) for k in e.children()]
            if not all(a.eq(b) for a, b in zip(kids, e.children())):
                r = z3.And(*kids) if z3.is_and(e) else z3.Or(*kids) if z3.is_or(e) else \
                    z3.Distinct(*kids) if z3.is_distinct(e) else e.decl()(*kids)
        memo[e.get_id()] = (e, r)                       # e is kept: Z3 gives a number again once its formula is gone
        return r
    return ground

def grounder_of(ch, els):
    """the grounder of this checker for these things. It is kept with the checker: what was written out for one example (the
    rules of the spec are most of it) need not be written out again for the next one in the same world"""
    key = tuple(sorted((n, len(es)) for n, es in els.items()))
    kept = ch.__dict__.setdefault('grounders', {})
    if key not in kept:
        kept[key] = grounder(els)
    return kept[key]

def closed(e):
    """`there are only these things` (written by pin_constraints and generate): stays as it is"""
    return z3.is_quantifier(e) and e.num_vars() == 1 and e.var_name(0).startswith(('all_', 'gen_all_'))

def entails(base, c):
    s1 = z3.Solver(); s1.set(timeout=10000); s1.add(base + [c])
    if s1.check() == z3.unsat:
        return False
    s2 = z3.Solver(); s2.set(timeout=10000); s2.add(base + [z3.Not(c)])
    if s2.check() == z3.unsat:
        return True
    return None

def proved(base, c):
    """does c hold in every case of base? For a base that has a case, this is `entails(base, c) is True` with half the asking"""
    s = z3.Solver(); s.set(timeout=10000); s.add(base + [z3.Not(c)])
    return s.check() == z3.unsat

FLIPS = [('≤', '<'), ('<', '≤'), ('≥', '>'), ('>', '≥')]
SIZE = 3          # things of each kind in a generated example
_CACHE = {}
def concrete(text, P):
    """a light checker for this spec text whose counts and sums run over the example's own things"""
    spec0 = Spec(text)
    names = {'Person', 'Text'} | {T for T, d in spec0.records.items() if not d['person']}
    sizes = {n: P['sizes'].get(n, len(P['state'].get(n, [])) or 1) for n in names}
    key = (hash(text), tuple(sorted(sizes.items())))
    if key not in _CACHE:
        if len(_CACHE) > 64:
            _CACHE.clear()
        _CACHE[key] = check_text(text, keep=True, finite=sizes, light=True)[1]
    return _CACHE[key]

def sent(ch, base, events, els, m):
    """the events an accepted command sends in this one situation: [(name, {argument: value or None (it is empty)})]; an
    argument the spec leaves open is not in it. None where it is undecided whether an event is sent.
    m: one case of base. Everything is read in that case and then proved for all cases at once; only when that fails
    (something is left open) each argument is asked about by itself"""
    sets = {n: (ch.w.sorts[n], es) for n, es in els.items()}
    ground, out, sure = grounder_of(ch, els), [], []
    def value(z):
        got = encode(m, z, sets)                                # a thing by its own name here, not by the model's
        return els[got['el']][got['i']] if isinstance(got, dict) and 'el' in got else m.eval(z, True)
    for name, guard, each, args, _ in events:
        for x in next(es for es in els.values() if es[0].sort() == each.sort()) if each is not None else [None]:
            at = lambda e: ground(e if x is None else z3.substitute(e, (each, x)))
            on = z3.is_true(m.eval(at(guard), True))
            sure.append(at(guard) == z3.BoolVal(on))
            if not on:
                continue
            read = []                                           # (argument, what fixes it, its value)
            for a, v in args:
                there = v.present is None or z3.is_true(m.eval(at(v.present), True))
                zs = [at(z) for z in (v.z if isinstance(v.z, (tuple, list)) else [v.z])]
                fixed = ([] if v.present is None else [at(v.present) == z3.BoolVal(there)]) + \
                    ([z == value(z) for z in zs] if there else [])
                vals = [encode(m, z, sets) for z in zs]
                read.append((a, fixed, None if not there else vals[0] if len(vals) == 1 else vals))
            out.append((name, read))
    facts = sure + [c for _, read in out for _, fixed, _ in read for c in fixed]
    if not facts or proved(base, z3.And(*facts)):               # the usual case: the spec fixes all of it
        return [(name, {a: v for a, _, v in read}) for name, read in out]
    out = [(name, {a: v for a, fixed, v in read if not fixed or proved(base, z3.And(*fixed))}) for name, read in out]
    return out if not sure or proved(base, z3.And(*sure)) else None

def outcome(ch, P, plain=False, ghosts=True):
    """the reasons this spec rejects the example with (or accepted + after-state); None where undecided.
    plain: also `fixed`, the same after-state with its things written as in P, and `events`: see `sent`.
    ghosts=False: say nothing about the fields of things that are not there: a reason that hangs on those is undecided.
    Then also `holds`: the ids of the rules that refuse"""
    cmd = P['cmd']
    if cmd not in ch.cmd_data:
        return {'error': f'command {cmd} is gone'}
    d = ch.cmd_data[cmd]
    pins, els = pin_constraints(ch, P, ghosts)
    ground = grounder_of(ch, els)
    base = [b if closed(b) else ground(b) for b in ch.base('texts' in P) + pins + d['sides']]          # (an old example does not say which text is which)
    rejects = [(r, ground(c)) for r, c, _ in d['rejects']]
    sol = z3.Solver(); sol.set(timeout=10000); sol.add(base)
    first = sol.check()
    if first == z3.unsat:                               # else every question about it would be answered "no"
        return {'error': 'its situation is not possible: a value breaks its type (a count below 0, a list that is broken)'}
    reasons, undecided, holds = set(), [], []
    known = {}
    if first == z3.sat:                                 # read every answer in one possible case, then prove them all at once
        m = sol.model()
        says = [z3.is_true(m.eval(c, True)) for _, c in rejects]
        if proved(base, z3.And(*[c == z3.BoolVal(v) for v, (_, c) in zip(says, rejects)])):
            known = dict(enumerate(says))
    for n, (r, c) in enumerate(rejects):
        e = known[n] if n in known else entails(base, c)
        if e is None:
            undecided.append(r['id'])
        elif e:
            reasons.add(r['reason']); holds.append(r['id'])
    if not reasons and not undecided:
        effs = [ground(c) for _, c in d['eff']] + [z3.Not(c) for _, c in rejects]
        after = accepted(ch, cmd, els, ground, base, effs, plain)
        if after is None:
            return {'reasons': [], 'after': 'contradiction'}
    else:
        after = {}
    return {'reasons': sorted(reasons), 'undecided': undecided, **({} if ghosts else {'holds': holds}), **after}


def accepted(ch, cmd, els, ground, base, effs, plain):
    """what the spec fixes of the state after an accepted command, see `outcome`; None when it says two things at once"""
    d = ch.cmd_data[cmd]
    sol = z3.Solver(); sol.set(timeout=10000); sol.add(base + effs)
    if sol.check() != z3.sat:
        return None
    m = sol.model()
    new = name_new(ch, d['made'], els, ground, m) if plain else []
    facts = base + effs + [c for _, c in new]
    cand = candidates(ch, cmd, els, m)
    every, after = [k for k, *_ in cand], {}
    while cand:                                         # only what the spec fixes: a second case shows what may differ
        sol = z3.Solver(); sol.set(timeout=10000)
        sol.add(facts + [z3.Not(z3.And(*[c for _, c, _, _ in cand]))])
        got = sol.check()
        if got == z3.unsat:
            after = {k: v for k, _, v, _ in cand}
            break
        other = sol.model() if got == z3.sat else None
        keep = [x for x in cand if z3.is_true(other.eval(x[1], True))] if other is not None else []
        if other is None or len(keep) == len(cand):     # the solver could not tell: one by one
            after = {k: v for k, c, v, _ in cand if proved(facts, c)}
            break
        cand = keep
    if not plain:
        return {'after': after}
    return {'after': after, 'new': sorted({x for x, _ in new}), 'open': [k for k in every if k not in after],
            'events': sent(ch, facts, d['events'], els, m), 'fixed': {k: v for k, _, _, v in cand if k in after}}


def name_new(ch, made, els, ground, m):
    """[((kind, place), fact)]: which free name a `new` thing gets does not matter, so each takes the one it has in this case"""
    out = []
    for T, g, key, each in made:
        mine = els[sort_name(ch.w, T)]
        for x in next(es for es in els.values() if es[0].sort() == each.sort()) if each is not None else [None]:
            at = lambda e: e if x is None else z3.substitute(e, (each, x))
            if z3.is_true(m.eval(ground(at(g)), True)):
                i = next(i for i, e in enumerate(mine) if z3.is_true(m.eval(at(key) == e, True)))
                out.append(((T, i), at(key) == mine[i]))
    return out


def candidates(ch, cmd, els, m):
    """[(`Box#1.shelf`, fact, value in words, value as in P)]: every field that this command can change, as it is in this case"""
    post, out = ch.w.state('post'), []
    sets = {n: (ch.w.sorts[n], es) for n, es in els.items()}
    named = {str(es[0].sort()): n for n, es in els.items()}

    def read(z):                                        # (the value as a term of this situation, in words)
        v = m.eval(z, True)
        if str(v.sort()) in named:                      # a thing: a value of one model means nothing in the next
            got = encode(m, z, sets)
            return els[got['el']][got['i']], f'{got["el"]}#{got["i"]}'
        return v, str(v)
    touched = ch.assigned.get(cmd, set())
    for T in ch.s.records:
        for i, e in enumerate(els[sort_name(ch.w, T)]):
            if not z3.is_true(m.eval(post['exists'][T](e), True)):
                continue
            for (TT, fk), fn in post['f'].items():
                if TT == T and (T, fk) in touched:      # only what this command changes
                    v, said = read(fn(e))
                    out.append((f'{T}#{i}.{fk}', fn(e) == v, said, encode(m, v, sets)))
    return out


# ---------------------------------------------------------------- generation
def generate(path, want=None):
    """writes the examples of a spec next to it: see `propose`"""
    dst = re.sub(r'\.fll$', '.examples.json', path)
    kept = json.load(open(dst)) if want is not None and os.path.exists(dst) else []
    out = propose(read_spec(path), want, start=len(kept))
    with open(dst, 'w') as f:
        f.write(json.dumps(kept + out, indent=1))
    return dst, out

@functools.lru_cache(maxsize=8)
def _small(text, brings):
    """(spec, its checker over a few things of each kind, the things). Kept, because all the mistakes in one command are tried on the same
    spec. brings: (the texts between quotes, the text) of another spec that is read beside it and may add to this checker; or None"""
    ch = check_text(text, keep=True, light=True)[1]
    sizes = {n: SIZE for n in ch.w.sorts}
    if quoted := set(ch.w.texts).union(*(brings or ())[:1]):
        sizes['Text'] = max(SIZE, len(quoted) + 1)                # every text between quotes, and another one
    spec, ch = check_text(text, keep=True, finite=sizes, light=True)   # examples are small, finite worlds
    return spec, ch, {n: [z3.Const(f'el_{n}_{i}', S) for i in range(sizes[n])] for n, S in ch.w.sorts.items()}


def small_world(text, first):
    """(spec, its checker over a few things of each kind, what says that there are no others, the things)"""
    spec, ch, els = _small(text, first and first.brings)
    w, closure = ch.w, []
    if first:
        first(ch, None)                                     # it may bring texts of its own: before anything is said about texts
    for n, S in w.sorts.items():
        x = z3.Const(f'gen_all_{n}', S)
        closure += [z3.Distinct(*els[n]), z3.ForAll([x], z3.Or(*[x == e for e in els[n]]))]
    if len(w.texts) > 1:
        closure.append(z3.Distinct(*w.texts.values()))
    if 'empty' in w.opaque:                                 # there is one empty text: ""
        empty = w.opaque['empty']
        closure += [z3.Not(z3.And(empty(a), empty(b))) for a, b in itertools.combinations(els['Text'], 2)]
        closure += [z3.Not(empty(z)) for t, z in w.texts.items() if t.strip('"')]
    return spec, ch, closure, els


def goals_of(ch, cmd, base, ground, many):
    """[(name, facts)]: the kinds of example that a command gets, in the order in which they are tried.
    many: also with as many reasons at once as can be"""
    d = ch.cmd_data[cmd]
    rej = d['rejects']
    others = lambda r: [z3.Not(c) for r2, c, _ in rej if r2['reason'] != r['reason']]
    fine = [z3.Not(c) for _, c, _ in rej] + [c for _, c in d['eff']]
    goals = [('accepted', fine)]
    for r, c, _ in rej:
        if not r['id'].startswith('by@'):
            goals.append((f'only {r["reason"]} ({r["id"]})', [c] + others(r)))
            goals.append((f'{r["reason"]} ({r["id"]})', [c]))
    for r, c, _ in rej:                          # boundary examples: one per comparison, at its edge
        for old, new in FLIPS if 'cond' in r else []:
            for pos in [m.start() for m in re.finditer(re.escape(old), r['cond'])]:
                variant = r['cond'][:pos] + new + r['cond'][pos + len(old):]
                try:
                    cv, _ = ch.rule_cond(dict(r, cond=variant))
                except SpecError:
                    continue
                goals.append((f'edge of {r["id"]} at "{old}" #{pos}', [z3.Xor(c, cv)] + others(r)))
    for r, c, _ in [(None, None, None)] + [x for x in rej if x[0].get('tmpl')] if many else []:
        sol = z3.Solver(); sol.set(timeout=5000); sol.add(base)     # as many reasons at once as can be: none may hide another
        at_once = [ground(c)] if r else []
        for _, c2, _ in rej:
            if sol.check(at_once + [ground(c2)]) == z3.sat:
                at_once.append(ground(c2))
        if len(at_once) > 1:
            goals.append((f'many reasons at once{", with " + r["reason"] if r else ""}', at_once))
    for r in ch.cmd_rules[cmd]:
        if r['kind'] == 'does' and r['body'].startswith('when '):
            goals.append((f'accepted with {r["id"]}', [ch.does_guard(r)[0]] + fine))
    return goals


def case(base, facts, wishes, unsure):
    """a case of these facts in which as many of the wishes hold as can be, those in front first; None when there is no case.
    When the solver does not know, `unsure` gets a line"""
    def ask(more):
        sol = z3.Solver(); sol.set(timeout=20000); sol.add(base + facts + more)
        got = sol.check()
        return sol.model() if got == z3.sat else None if got == z3.unsat else unsure.append(sol.reason_unknown())
    found = ask([c for w in wishes for c in w])                 # the usual case: all of them
    if found is None and any(wishes) and (found := ask([])) is not None:
        kept = []
        for w in wishes:
            if w and (better := ask(kept + w)) is not None:
                found, kept = better, kept + w
    return found


def situations(text, only=None, first=None, rest=True, pick=None, unsure=None):
    """(command, name of the goal, situation) one by one, for each goal that has one. For the rest see `propose`.
    pick: a function (command, goals) -> those to try; unsure: a list that gets a line for each goal the solver gave no answer to"""
    spec, ch, closure, els = small_world(text, first)
    ground, unsure = grounder_of(ch, els), [] if unsure is None else unsure
    plain = lambda cs: [c if closed(c) else ground(c) for c in cs]
    for cmd, d in ch.cmd_data.items():
        if only is not None and cmd not in only:
            continue
        goals = first(ch, cmd) if first else []
        read = [c for _, c, _ in d['rejects']] + [c for _, c in d['eff']] + [g for _, g, *_ in d['events']] + [c for _, gs, *_ in goals for c in gs]
        settings, own = limits.lowered(ch.w, spec.settings, read, SIZE)
        base = plain(ch.base() + d['inv_pre'] + d['sides'] + settings + closure + [ch.w.now >= 1440 * 20000])
        if rest:
            goals = goals + goals_of(ch, cmd, base, ground, many=only is not None and not pick)
        seen = set()
        for name, facts, *wishes in pick(cmd, goals) if pick else goals:
            key = name.replace('only ', '')
            if key not in seen and (m := case(base, plain(facts), [plain(w) for w in wishes] + [[c] for c in own], unsure)) is not None:
                seen.add(key)
                yield cmd, name, pins_from_model(ch, cmd, m)


def propose(text, want=None, only=None, start=0, first=None, rest=True):
    """want: [(command, goal)] to make only those examples (goal: a part of its name, e.g. "accepted" or
    "owner_only"), added to the examples already there; None makes every example and replaces the file.
    only: names of commands, to make all examples of just these
    first: a function (checker, command) -> goals [(name, facts, wishes …)] to try before all others: a situation in which the facts
    hold, and as many of the wishes (lists of facts too) as can be; rest=False: to try alone"""
    named = lambda cmd, n: any(c == cmd and (n == k or n.startswith(k + ' ') or k != 'accepted' and k in n) for c, k in want)
    pick = want is not None and (lambda cmd, goals: [g for g in goals if named(cmd, g[0])][:1])
    wanted = None if want is None else {c for c, _ in want}
    out = []
    for cmd, name, P in situations(text, wanted if only is None else set(only) & (wanted or set(only)), first, rest, pick):
        exp = outcome(concrete(text, P), P)
        if exp.get('undecided'):
            exp['note'] = 'outcome depends on an abstracted count/sum'
        out.append({'id': f'{cmd}-{start + len(out) + 1}', 'about': name, 'status': 'proposed', 'expect': exp, 'situation': P})
    return out


def check(path, text=None, approved_only=True, first_only=False):
    """returns (n_checked, failures) for the examples next to path, checked against text (default: the file)"""
    src = re.sub(r'\.fll$', '.examples.json', path)
    exs = json.load(open(src))
    text = link(text, path) if text is not None else read_spec(path)
    fails, n = [], 0
    for ex in exs:
        if approved_only and ex['status'] != 'approved':
            continue
        n += 1
        try:
            got = outcome(concrete(text, ex['situation']), ex['situation'])
        except (SpecError, z3.Z3Exception, KeyError, IndexError) as e:
            fails.append((ex['id'], f'cannot be replayed: {e}'))
            continue
        exp = ex['expect']
        if got.get('error'):
            fails.append((ex['id'], got['error']))
        elif got.get('undecided') and not exp.get('undecided'):       # an example that decides nothing checks nothing
            fails.append((ex['id'], f'no longer says enough to decide {", ".join(got["undecided"][:4])}: make it again'))
        elif exp['reasons'] != got['reasons'] and not got.get('undecided') and not exp.get('undecided'):
            fails.append((ex['id'], f'expected {exp["reasons"] or "accepted"}, now {got["reasons"] or "accepted"}'))
        elif 'after' in exp and 'after' in got and exp['after'] != got['after']:
            now = got['after'].items() if isinstance(got['after'], dict) else []
            had = {(T, fk) for T, recs in ex['situation']['state'].items() for fk in (recs[0] if recs else {})}
            # a field the example predates says nothing in it
            now = [(k, v) for k, v in now if (k.split('#')[0], k.split('.', 1)[1]) in had or k in exp['after']]
            if not any(re.search(r'#\d+$', v) for v in exp['after'].values()):    # made before an example said to which thing a field points
                now = [(k, v) for k, v in now if not re.search(r'#\d+$', v)]
            diff = sorted(set(exp['after'].items()) ^ set(now))
            if not diff:
                continue
            fails.append((ex['id'], f'after-state differs: {diff[:3]}'))
        if first_only and fails:
            break
    return n, fails

if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    mode, path = sys.argv[1], sys.argv[2]
    if mode == 'gen':
        want = [tuple(a.split(':', 1)) if ':' in a else (a, 'accepted') for a in sys.argv[3:]] or None
        dst, out = generate(path, want)
        print(f'{len(out)} examples proposed -> {dst}')
        for e in out:
            print(f'  {e["id"]:22s} {e["about"]:45s} expect {e["expect"].get("reasons") or "accepted"}')
    elif mode == 'approve':          # a person reviewed them: mark all approved
        src = re.sub(r'\.fll$', '.examples.json', path)
        exs = json.load(open(src))
        for e in exs:
            e['status'] = 'approved'
        json.dump(exs, open(src, 'w'), indent=1)
        print(f'{len(exs)} approved')
    else:
        n, fails = check(path)
        print(f'{n} approved examples checked, {len(fails)} fail')
        for i, f in fails:
            print(f'  ✗ {i}: {f}')
