"""The pinned copy of the rules for an app's own repo, and what has changed since."""
import os
import fllc, increments
from . import beside
from .reading import Ask, Reader, specs
from .briefs import commit


def limits(s, text):
    """{name: value as written} of a spec's limits"""
    got = increments.Doc(text).section('settings')
    out = {}
    for it in got[2] if got else []:
        for p in increments.setting_parts(it):
            name, value = p.text.split(None, 1)
            out[name] = increments.norm(value)
    return out


def leans_on(s, r, values, text, prose):
    """what a rule's sentence leaves unsaid: the limits, meanings and functions it names, and those that these name"""
    out, todo = {}, [(text, prose)]
    while todo:
        t, p = todo.pop()
        for kind, n in sorted(r.direct(t, prose=p)):
            if kind == 'limit' and n not in out:
                out[n] = values.get(n, '')
            elif kind == 'function' and n not in out:
                out[n] = f'{n}({", ".join(" ".join(x) for x in s.funcs[n]["params"])}) {s.funcs[n]["how"]} {s.funcs[n]["body"]}'
                todo.append((s.funcs[n]['body'], False))
            elif kind == 'meaning' and f'is {n}' not in out:
                out[f'is {n}'] = ' or, of another thing: '.join(f'{T} is {n} means {b}' for ph, b, T in r.meanings if ph == n)
                todo += [(b, False) for ph, b, _ in r.meanings if ph == n]
    return dict(sorted(out.items()))


def pin(root, contexts):
    """every rule that binds the contexts, by id: {contexts: {context: {spec, rules}}, shared: {id: rule}}"""
    read = {s.context: (f, s, text) for _, f, s, text in specs(root)}
    out = {'made_by': f'checker/rules.py pin {os.path.basename(os.path.abspath(root))} {" ".join(contexts)}', 'commit': commit(root), 'contexts': {}, 'shared': {}}
    for c in contexts:
        if c not in read:
            raise Ask(f'there is no context {c}')
        f, s, text = read[c]
        bad = [m for lv, _, m in s.findings if lv == 'error']
        if bad:
            raise Ask(f'{f} has an error: {bad[0]}')
        r, values, rules_ = Reader(s), limits(s, text), {}
        who = {o['id']: by for by, those in beside.sorted_out(f, s.inherited).items() for o, _ in those}
        for group, kind in ((s.rules + s.undone, None), (s.invariants, 'invariant'), (s.promises, 'promise'), (s.axioms, 'axiom'), (s.obligations + s.inherited, 'obligation')):
            for x in group:
                if '@' in x['id'] or x.get('inherited') and (kind == 'axiom' or who[x['id']] == 'does not apply'):
                    continue
                into = out['shared'] if x.get('inherited') else rules_
                one = into.get(x['id'])
                if one and kind is None:                              # one line for several commands
                    one['commands'] = sorted({*one['commands'], x['cmd']})
                    continue
                said = ' '.join(x['text'].split())
                into[x['id']] = one = {'kind': kind or {'reject': 'refusal', 'does': 'effect', 'undone': 'undo'}[x['kind']], 'rank': x['rank'],
                                       'commands': [x['cmd']] if kind is None else [], 'text': said}
                if x.get('inherited') and who[x['id']] != beside.HANDLES[0]:
                    one['by'] = who[x['id']]
                if not x.get('inherited'):
                    one['with'] = leans_on(s, r, values, said, kind in ('axiom', 'obligation'))
        out['contexts'][c] = {'spec': increments.spec_hash(text), 'rules': rules_}
    for one in [x for c in out['contexts'].values() for x in c['rules'].values()] + [*out['shared'].values()]:
        for k in ('commands', 'with'):
            if not one.get(k):
                one.pop(k, None)
    return out


def flat(pinned):
    return {**{f'{c}.{i}': x for c, d in pinned['contexts'].items() for i, x in d['rules'].items()}, **pinned['shared']}


def behind(root, pinned):
    """[what an app that has this pinned copy has not seen]"""
    old, new, out = flat(pinned), flat(pin(root, list(pinned['contexts']))), []
    for i in [*old, *(k for k in new if k not in old)]:
        a, b = old.get(i), new.get(i)
        if a is None or b is None:
            out.append(f'{i} is {"new" if a is None else "gone"}: {(a or b)["text"]}')
        elif a != b:
            before, after = ([x['text'], *(['by: ' + x['by']] if 'by' in x else []), *(f'{k}: {v}' for k, v in (x.get('with') or {}).items()), x['rank'], x['kind'], *x.get('commands', [])] for x in (a, b))
            out.append(f'{i} changed\n  was {"; ".join(t for t in before if t not in after) or "(less)"}\n  now {"; ".join(t for t in after if t not in before) or "(less)"}')
    return out
