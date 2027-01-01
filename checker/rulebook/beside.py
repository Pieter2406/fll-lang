"""What stands beside a spec: `shop.meta.json` next to shop.fll, or next to the folder shop/ for all specs in it. Four things can be in it:

  {"relations": [{"from": "put", "kind": "reacts to", "to": "Till.pay", "why": "a paid box goes on the shelf"}],
   "app":       {"website": true, "keeps personal data": false},
   "shared":    {"KEEP": {"when": ["keeps personal data"], "by": "release check"}},
   "remarks":   ["anything for who reads this file"]}

relations: how rules of this spec relate to rules of another one, when no tool can read that from the rules. `from` is a name in this spec.
app: facts of the app. shared: of the obligations of this spec, when one applies (all of these facts; "not website" too) and who handles it.
"""
import json, os
from core import contexts
from .reading import Ask

END = '.meta.json'
PARTS = {'relations': list, 'app': dict, 'shared': dict, 'remarks': list}
KINDS = {'reacts to': 'is set off by', 'exception to': 'has the exception', 'carries out': 'is carried out by', 'replaces': 'is replaced by'}
TO_A_LAW = ('carries out', 'need not carry out', 'leaves open')    # the last two only to an article: see law.py
HANDLES = ('builder', 'platform', 'release check')


def path_of(spec):
    return (spec[:-4] if spec.endswith('.fll') else os.path.normpath(spec)) + END


def load(path):
    """the data of one file, with every part there; or Ask, for a word that nobody reads would be passed over"""
    def wrong(what):
        raise Ask(f'{path}: {what}')
    try:
        with open(path, encoding='utf-8') as f:
            got = json.load(f, object_pairs_hook=lambda ps: once(ps, wrong))
    except json.JSONDecodeError as e:
        wrong(f'no JSON: {e}')
    if not isinstance(got, dict):
        wrong('it must hold {"relations": […], "app": {…}, "shared": {…}}')
    for k, v in got.items():
        if k not in PARTS:
            wrong(f'"{k}" means nothing here; it can hold {", ".join(PARTS)}')
        if not isinstance(v, PARTS[k]):
            wrong(f'"{k}" must be a {"list" if PARTS[k] is list else "{name: …}"}')
    got = {k: got.get(k, kind()) for k, kind in PARTS.items()}
    for r in got['relations']:
        relation(r, wrong)
    for fact, v in got['app'].items():
        if not isinstance(v, bool):
            wrong(f'app: "{fact}" must be true or false')
        if fact.startswith('not '):
            wrong(f'app: write "{fact[4:]}": {"false" if v else "true"} in place of "{fact}"')
    for name, l in got['shared'].items():
        label(name, l, wrong)
    return got


def once(pairs, wrong):
    """JSON takes the last of two that are called the same, and nobody would know of the first"""
    if twice := [k for i, (k, _) in enumerate(pairs) if k in [x for x, _ in pairs[:i]]]:
        wrong(f'"{twice[0]}" stands there twice')
    return dict(pairs)


def relation(r, wrong):
    if not isinstance(r, dict) or not all(isinstance(r.get(k), str) and r[k].strip() for k in ('from', 'kind', 'to')):
        wrong(f'a relation is {{"from": a name here, "kind": …, "to": Context.name, "why": …}}, and this is not: {json.dumps(r, ensure_ascii=False)[:120]}')
    kinds = [*KINDS, *TO_A_LAW[1:]]
    if r['kind'] not in kinds:
        wrong(f'"{r["kind"]}" is no kind of relation; it is one of: {", ".join(kinds)}')
    if odd := set(r) - {'from', 'kind', 'to', 'why', 'proposed', 'approved'}:
        wrong(f'the relation from {r["from"]} to {r["to"]} has a "{sorted(odd)[0]}", which means nothing')


def label(name, l, wrong):
    if not isinstance(l, dict) or set(l) - {'when', 'by', 'why'}:
        wrong(f'shared: {name} must be {{"when": [facts], "by": {" | ".join(HANDLES)}}}')
    when = l.get('when', [])
    if not isinstance(when, list) or not all(isinstance(w, str) and w.strip() for w in when):
        wrong(f'shared: {name}: "when" must be a list of facts')
    if l.get('by', HANDLES[0]) not in HANDLES:
        wrong(f'shared: {name}: "{l["by"]}" handles nothing; it is one of: {", ".join(HANDLES)}')


def of(spec):
    """what stands beside one spec; nothing is an empty one"""
    p = path_of(spec)
    return load(p) if os.path.isfile(p) else {k: kind() for k, kind in PARTS.items()}


def facts(spec):
    """{fact: yes or no} of the app of this spec: what stands beside it, and beside each folder that it is in; the nearest one counts"""
    out, at = {}, os.path.abspath(spec)
    got = [of(at)]
    while os.path.dirname(at) != at:
        at = os.path.dirname(at)
        if os.path.isfile(at + END):
            got.append(load(at + END))
    for g in reversed(got):
        out.update(g['app'])
    return out


def sorted_out(path, duties, found=None):
    """the obligations that bind the spec at this path, by who has to do something: {'builder': [(duty, [facts nobody stated])],
    'platform': [(duty, …)], 'release check': […], 'does not apply': [(duty, [the facts that are not so])]}"""
    have, out, seen = facts(path), {k: [] for k in (*HANDLES, 'does not apply')}, {} if found is None else found
    for o in duties:
        owner = o.get('inherited')
        if owner not in seen:
            src = contexts.find_context(owner, path) if owner else path
            seen[owner] = of(src)['shared'] if src else {}
        l = seen[owner].get(o['id'][len(owner) + 1:] if owner else o['id'], {})
        ask = [(w.removeprefix('not '), not w.startswith('not ')) for w in l.get('when', [])]
        no = [w if want else f'not {w}' for w, want in ask if w in have and have[w] != want]
        out['does not apply' if no else l.get('by', HANDLES[0])].append((o, no or [w for w, _ in ask if w not in have]))
    return out


def duties_told(groups):
    """the lines for a builder: the obligations that are theirs, and in short which others there are"""
    out = []
    for o, unsaid in groups['builder']:
        out.append(f'- **{o["id"]}** ({o["rank"]}): {o["text"]}' + (f' (Nobody said of this app whether it is so: {", ".join(unsaid)}.)' if unsaid else ''))
    for by, said in (('platform', 'The platform takes care of'), ('release check', 'A check before the release looks at')):
        if groups[by]:
            out.append(f'- {said}: {", ".join(o["id"] for o, _ in groups[by])}. Build nothing for it.')
    return out
