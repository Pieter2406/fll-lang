"""The backlog, the gate before an increment is applied, who may apply it, and the history of a spec (D4, D5, D7, D9)."""
import itertools, json, os, re
from .lines import IncError
from .doc import Doc, fields_of, spec_hash
from .apply import apply_all, revert
from .commuting import commute
from .independence import independent, touched_ids


def backlog(text, incs, path=None, deep=True):
    pairs, edges, clash = [], {}, set()
    for a, b in itertools.combinations(incs, 2):
        r = independent(text, a, b, path) if deep else dict(zip(('commute', 'clashes', 'needs'), commute(text, a, b, path)))
        pairs.append(r)
        dep = r.get('clashes') or r.get('needs') or r.get('interference')
        if r.get('clashes') or r.get('interference'):
            clash |= {a.name, b.name}
        if dep:
            edges.setdefault(a.name, set()).add(b.name)
            edges.setdefault(b.name, set()).add(a.name)
    for i in incs:                                    # explicit links count too
        for d in i.depends:
            edges.setdefault(i.name, set()).add(d)
            edges.setdefault(d, set()).add(i.name)
    seen, groups = set(), []
    for i in incs:
        if i.name in seen:
            continue
        stack, g = [i.name], set()
        while stack:
            x = stack.pop()
            if x in g:
                continue
            g.add(x)
            stack.extend(edges.get(x, ()))
        seen |= g
        groups.append((sorted(g), sorted(g & clash)))
    return pairs, groups


def gate(text, inc, applied, path=None, history=None):
    """the hard gate at apply (D5, D9): the spec it was written on must be the current one, or every increment
    applied since must be independent of it"""
    cur = spec_hash(text)
    if not inc.base or inc.base == cur:
        return True, [f'based on the current spec {cur}']
    problems = []
    if not applied:
        problems.append(f'based on {inc.base}, but the current spec is {cur}: give the increments applied since')
    hp = history_path(path) if path else None
    hist = history if history is not None else json.load(open(hp)) if hp and os.path.exists(hp) else None
    try:
        base = revert_all(text, applied, hist)        # the spec the story was written on
    except IncError as e:
        return False, [f'cannot rebuild the spec it was written on: {e}']
    if applied and spec_hash(base) != inc.base:
        problems.append(f'undoing the given increments gives {spec_hash(base)}, not its base {inc.base}')
    for a in applied:
        r = independent(base, a, inc, path)
        # needing an increment that is already applied is fine: that is what `depends on` is for
        needs = [n for n in r['needs'] if not n.startswith(f'{inc.name} needs ')
                 and not n.startswith(f'{inc.name} then {a.name} fails')]
        problems += [f'with {a.name}: {x}' for x in r['clashes'] + needs + r['interference']]
    return not problems, problems


def revert_all(text, applied, history=None):
    for a in reversed(applied):
        text, _ = revert(text, a, history)
    return text


def history_path(out):
    return re.sub(r'\.fll$', '.history.json', out)


STRONG = ('invariant', 'integrity', 'mandatory')


def strong_ids(text, inc):
    """the statements of rank invariant or mandatory that the increment adds, changes or retires (before or after)"""
    out = set()
    try:
        after = apply_all(text, [inc])
    except IncError:
        after = text
    for t in (text, after):
        doc = Doc(t)
        for i in touched_ids([inc]):
            f = doc.find(i)
            if f and fields_of(f[0], f[2]).get('rank', ('',))[0] in STRONG:
                out.add(i)
    return sorted(out)


def may_apply(text, inc, by, owners):
    """who may apply (D7): anyone, but only an owner when a statement of rank invariant or mandatory is touched"""
    strong = strong_ids(text, inc)
    if strong and by not in owners:
        return False, f'{inc.name} touches {", ".join(strong)} (invariant or mandatory): only an owner ({", ".join(owners)}) may apply it'
    return True, ''


def retired(undo):
    """what the history keeps of the items an increment retired, so that a revert can bring them back where they stood"""
    return {u.target: dict({'section': u.section, 'indent': u.item['indent'], 'lines': u.item['lines'], 'pos': u.pos},
                           **({'block': u.item['block']} if 'block' in u.item else {}))
            for u in undo if u.kind == 'unretire'}


def record(out, inc, before, after, undo, by=None, commit=None):
    hp = history_path(out)
    h = json.load(open(hp)) if os.path.exists(hp) else []
    h.append({'increment': inc.name, 'story': inc.story, 'by': by, 'commit': commit, 'based_on': inc.base, 'before': spec_hash(before),
              'after': spec_hash(after), 'toggle': inc.toggle, 'depends': inc.depends,
              'retired': retired(undo),
              'source': open(inc.path).read() if getattr(inc, 'path', None) else None})
    json.dump(h, open(hp, 'w'), indent=1, ensure_ascii=False)
