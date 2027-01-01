"""fll optimize: look for rules a spec can do without, and for rules that ask more than its proofs need.

usage: python3 checker/optimize.py <file.fll> [<file.fll> ...] [--json out.json]

It runs fllc on each file first (so the spec must check), then adds six analyses:

  O1 implied invariant   an invariant that follows from the other invariants and the glossary: drop it, or keep it
                         as a documented consequence (it costs a proof per command).
  O2 guard wider than    a reject rule that some invariant proof relies on, but that also refuses cases in which
     its proofs need     accepting the command would keep every invariant: the rule carries a business reason as
                         well as a safety one, or it can be narrowed. The weakest safe guard is printed.
  O3 unprotected rule    a reject rule no invariant proof relies on (fllc's M1 counts them): either a business
                         rule that only examples test, or a sign that the invariant it protects is missing.
  O4 repeated guard      the same condition (after renaming the command's inputs) in several commands: one glossary
                         predicate would say it once, and the application can check it in one function.
  O5 same rule twice     the same refusal reason in more than one context file: two places own one rule.
  O6 forgotten limit     a command changes a thing into one that the command that makes such things would refuse to make:
                         `book` refuses a slot too far ahead, and `move` moves a booking there. Perhaps meant so, perhaps
                         forgotten: nothing is wrong with the proofs, so a person decides. The case is printed.

O1, O2 and O6 are proved with Z3 over the same state model fllc uses; O3 comes from fllc's unsat cores; O4 and O5
compare text. What was found is told in plain words, with these codes behind it; --json gives it as data.
"""
import json, os, re, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc  # noqa: E402
from core import ends
from core.whole import page as save
from core.effort import Solver
from core.texts import low, says
from english import Page, a, fold
from plainly import case_of
z3 = fllc.z3


def solver(t=10000):
    return Solver(t)


def others(e, x):
    """the same formula, in which `some T b: …` and `every T b: …` are about the other things: x itself is not one of them"""
    if z3.is_quantifier(e):
        vs = [z3.FreshConst(e.var_sort(i)) for i in range(e.num_vars())]
        body = others(z3.substitute_vars(e.body(), *reversed(vs)), x)
        away = [v != x for v in vs if v.sort() == x.sort()]
        return z3.ForAll(vs, z3.Implies(z3.And(*away), body)) if e.is_forall() else z3.Exists(vs, z3.And(*away, body))
    if z3.is_app(e) and e.num_args():
        kids = [others(k, x) for k in e.children()]
        return z3.And(*kids) if z3.is_and(e) else z3.Or(*kids) if z3.is_or(e) else z3.Distinct(*kids) if z3.is_distinct(e) else e.decl()(*kids)
    return e


def forgotten(ch, only=None):
    """[{cmd, reason, id, maker, case}]: limits that hold when a thing is made and that another command can break later.
    only: names of commands to look at"""
    w, out = ch.w, []
    pre, post = w.state('pre'), w.state('post')
    for maker, data in ch.cmd_data.items():
        ch.effects(maker)
        made = {(str(k), T): k for rid, g, k, T in ch.makes}
        for (_, T), key in made.items():
            x = z3.Const(f'made_{T}', w.rsort(T))
            kept = {}                                          # an input that is kept in a field -> that field
            for (U, fk), lst in ch.assigns.items():
                for _, _, k, val, bound in lst:
                    if U == T and fk != '__exists' and bound is None and k.eq(key) and z3.is_const(val) \
                            and val.decl().name().startswith(f'!{maker}!'):
                        kept[val.decl().name()] = (fk, val, pre['f'][(T, fk)](x))
            for r, c, _ in data['rejects']:
                names = ch.reads(c)
                used = {n: kept[n] for n in kept if n in names}
                if r.get('tmpl') or not used or 'actor' in names or any(
                        n.startswith((f'!{maker}!', 'abstract_')) and n not in kept or '!inside!' in n for n in names):
                    continue                                   # it is about more than what is kept in the thing
                # would the maker refuse a thing with these values, at the moment before the command? With the old ones not, with the new ones yes
                rule = others(c, x)
                before = z3.substitute(rule, *[(val, at) for _, val, at in used.values()])
                after = z3.substitute(rule, *[(val, post['f'][(T, fk)](x)) for fk, val, _ in used.values()])
                fields = {(T, fk) for fk, _, _ in used.values()}
                for cmd, d in ch.cmd_data.items():
                    if cmd == maker or only is not None and cmd not in only or not fields & ch.assigned.get(cmd, set()):
                        continue
                    s = solver()
                    s.add(ch.base() + d['inv_pre'] + d['sides'] + [z3.Not(q) for _, q, _ in d['rejects']] + [q for _, q in d['eff']])
                    s.add(pre['exists'][T](x), post['exists'][T](x), z3.Not(before), after,
                          z3.Or(*[pre['f'][(T, fk)](x) != post['f'][(T, fk)](x) for fk, _, _ in used.values()]))
                    if s.check() == z3.sat:
                        ch.case_reads, ch.touched, ch.changes = names | ch.reads(after), {T: [x]}, set()
                        out.append({'cmd': cmd, 'reason': r['reason'], 'id': r['id'], 'maker': maker, 'thing': T,
                                    'case': ch.cex(s.model(), cmd).replace('counterexample with ', '')})
    return out


def analyse(path):
    spec, ch = fllc.check_text(fllc.read_spec(path), keep=True, path=path)
    errors = [f for f in spec.findings if f[0] == 'error']
    out = {'file': path, 'context': spec.context, 'errors': len(errors), 'O1': [], 'O2': [], 'O3': [], 'O4': [], 'O6': []}
    if errors:
        return out, spec
    invs = []
    for inv in spec.invariants:
        pre, ps = ch.invariant_expr(inv, 'pre')
        post, qs = ch.invariant_expr(inv, 'post')
        invs.append((inv, pre, post, ps + qs))
    refs = ch.ref_invariants()
    base = ch.base()

    # O1: an invariant that the others imply (in the same state, with the glossary's facts)
    for i, (inv, pre, _, sd) in enumerate(invs):
        others = [p for j, (_, p, _, _) in enumerate(invs) if j != i] + [p for _, p, _, _ in refs]
        others += [x for j, (*_, d) in enumerate(invs) if j != i for x in d]
        s = solver()
        s.add(base + others + sd + [z3.Not(pre)])
        if s.check() == z3.unsat:
            out['O1'].append({'id': inv['id'], 'rank': inv['rank']})

    inv_pre = [p for _, p, _, _ in refs + invs] + [x for *_, sd in refs + invs for x in sd]
    for cmd, data in ch.cmd_data.items():
        rejects, eff, sides = data['rejects'], data['eff'], data['sides']
        allpost = z3.And(*[q for _, _, q, _ in refs + invs]) if refs + invs else z3.BoolVal(True)
        exist_ok = [z3.Not(c) for r, c, _ in rejects if str(r.get('tmpl')).startswith('Exists')]
        for r, c, sd in rejects:
            rid = r['id']
            if rid.startswith('by@') or r.get('tmpl'):
                continue
            if rid not in ch.protected:
                out['O3'].append({'cmd': cmd, 'id': rid, 'reason': r['reason'], 'rank': r['rank']})
                continue
            # O2: can this rule refuse a case where every other rule accepts and accepting keeps every invariant?
            rest = [z3.Not(c2) for r2, c2, _ in rejects if r2 is not r]
            s = solver(20000)
            s.add(base + inv_pre + sides + sd + rest + exist_ok + [c] + [e for _, e in eff] + [allpost])
            if s.check() == z3.sat:
                out['O2'].append({'cmd': cmd, 'id': rid, 'reason': r['reason'], 'rank': r['rank'],
                                  'cond': r.get('cond', ''), 'case': ch.cex(s.model(), cmd)})
    # O4: the same condition in several commands, inputs renamed to their types
    seen = defaultdict(list)
    for r in spec.rules:
        if r['kind'] != 'reject' or r.get('tmpl') or r['id'].startswith('by@'):
            continue
        cond = r.get('cond', '')
        cmd = r.get('cmd') or (r.get('cmds') or [''])[0]
        for name, (ft, v) in ch.input_types.get(cmd, {}).items():
            cond = re.sub(r'\b%s\b' % re.escape(name), '<%s>' % (ft.get('ref') or ft.get('k') or name), cond)
        seen[re.sub(r'\s+', ' ', cond).strip()].append((cmd, r['id']))
    for cond, hits in seen.items():
        # a bare flag or an empty-text test is too small to be a shared rule; and a rule written for two commands stands there once already
        if len({c for c, _ in hits}) > 1 and len({i for _, i in hits}) > 1 and ('.' in cond or 'some ' in cond or len(cond) >= 25):
            out['O4'].append({'cond': cond, 'rules': [f'{i} ({c})' for c, i in hits]})
    out['O6'] = forgotten(ch)
    return out, spec


def told(res, spec, path):
    """what was found in one spec, in plain words"""
    if res['errors']:
        yield f'✗ {path} has {res["errors"]} mistake{"s" * (res["errors"] > 1)}. Mend that first: fll check {path}'
        return
    n = sum(len(res[k]) for k in ('O1', 'O2', 'O3', 'O4', 'O6'))
    yield f'✓ {path}: ' + (f'{n} thing{"s" * (n > 1)} that could be shorter or that you may want to look at. Nothing of it is a mistake' if n else 'nothing that could be shorter')
    texts = {(c, k): re.sub(r'^- |\. (Otherwise|Then): .*$', '', ' '.join(line.split()))
             for c in spec.commands if res['O4'] for _, said in Page(spec, path).told(c)[1] for k, line in said}
    rule = lambda o: f'“{low(o["reason"])}” ({o["id"]})'

    def case(text):
        for w, what in case_of('x: counterexample with ' + text.replace('counterexample with ', ''), spec)[1]:
            yield fold(f'{w + ":":9} {what}', ' ' * 6).replace('\n      ', '\n' + ' ' * 16)

    def part(title, found, say, show=False):
        if found:
            yield from ['', title]
        for o in found:
            yield fold(say(o), '  - ')
            yield from case(o['case']) if show else ()
    yield from part('Can go. It follows from the other guarantees, so it holds without being written (O1)', res['O1'], lambda o: o['id'])
    yield from part('Refuses more than the guarantees ask for. Right when you want it so; else it can be less strict (O2)', res['O2'],
                    lambda o: f'{low(o["cmd"])}: {rule(o)}. For example this, which would break nothing:', True)
    yield from part('No guarantee leans on these. Each is a wish of its own, or the guarantee behind it is not written yet (O3)',
                    [(c, [o for o in res['O3'] if o['cmd'] == c]) for c in dict.fromkeys(o['cmd'] for o in res['O3'])], lambda x: f'{low(x[0])}: {says(map(rule, x[1]))}')
    yield from part('The same condition in several rules. A word in the glossary says it once (O4)', res['O4'],
                    lambda o: says(f'{r.split(" ")[0]} of {low(r.split("(")[1][:-1])}' for r in o['rules']) + next(
                        (f': {texts[k]}' for r in o['rules'] if (k := (r.split('(')[1][:-1], r.split(' ')[0])) in texts), ''))
    yield from part('One action can bring about what another one refuses. Meant so, or forgotten? (O6)', res['O6'],
                    lambda o: f'{low(o["cmd"])} can make of {a(low(o["thing"]))} what {low(o["maker"])} refuses: {rule(o)}. For example:', True)


def main():
    args = sys.argv[1:]
    jpath = None
    if '--json' in args:
        k = args.index('--json')
        if k + 1 == len(args):
            ends.usage(__doc__)
        jpath = args[k + 1]; del args[k:k + 2]
    if not args or any(a.startswith('-') for a in args):
        ends.usage(__doc__)
    results, reasons = [], defaultdict(set)
    for path in args:
        res, spec = analyse(path)
        results.append(res)
        for r in spec.rules:
            if r['kind'] == 'reject' and not r.get('tmpl') and not r['id'].startswith('by@'):
                reasons[r['reason']].add(spec.context)
        print('\n'.join(told(res, spec, path)))
    shared = {r: sorted(c) for r, c in reasons.items() if len(c) > 1}
    if len(args) > 1:
        for r, cs in sorted(shared.items()):
            print(f'\n“{low(r)}” is refused in {says(cs)}: two specs that own one rule? (O5)')
    if jpath:
        save(jpath, json.dumps({'files': results, 'O5': shared}, indent=1, ensure_ascii=False))
    sys.exit(1 if any(r['errors'] for r in results) else 0)


if __name__ == '__main__':
    main()
