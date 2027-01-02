"""The backlog, the gate before an increment is applied, and the history of a spec (D4, D5, D9)."""
import itertools, json, os, re
from .lines import IncError
from .doc import spec_hash
from .apply import apply, revert
from .commuting import commute
from .increment import Increment
from .independence import independent
from core.whole import put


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
        try:
            apply(text, inc)                          # "may be applied" is only said when that is so
        except IncError as e:
            return False, [str(e)]
        return True, [f'based on the current spec {cur}']
    problems = []
    if not applied:
        problems.append(f'based on {inc.base}, but the current spec is {cur}: give the increments applied since')
    hp = history_path(path) if path else None
    hist = history if history is not None else stored(hp) if hp and os.path.exists(hp) else None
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


def retired(undo):
    """what the history keeps of the items an increment retired, so that a revert can bring them back where they stood"""
    return {u.target: dict({'section': u.section, 'indent': u.item['indent'], 'lines': u.item['lines'], 'pos': u.pos},
                           **({'block': u.item['block']} if 'block' in u.item else {}), **({'below': u.below} if getattr(u, 'below', None) else {}))
            for u in undo if u.kind == 'unretire'}


def stored(hp):
    """the history in this file; nothing when it is not there. IncError when somebody changed it into something else"""
    if not os.path.exists(hp):
        return []
    try:
        with open(hp, encoding='utf-8') as f:
            text = f.read()
        h = json.loads(text)
    except ValueError as e:
        if '<<<<<<<' in text:
            raise IncError(f'{hp} has the lines of two branches in it, for git stopped in the middle of a merge. `fll merge` puts the two together') from None
        raise IncError(f'{hp} is damaged: {e}') from None
    if isinstance(h, list) and all(isinstance(x, dict) and {'increment', 'before', 'after'} <= x.keys() for x in h):
        return h
    raise IncError(f'{hp} is no history as `fll increments apply` writes it')


def since(path, base, now):
    """the stories that came since the spec was `base`, from the history beside it, in order; None when it does not tell them all"""
    hp = history_path(path)
    if not os.path.exists(hp):
        return None
    h = stored(hp)
    first = next((n for n in range(len(h) - 1, -1, -1) if h[n]['before'] == base), None)
    if first is None or h[-1]['after'] != now or any(a['after'] != b['before'] or not b.get('source') for a, b in zip(h[first:], h[first + 1:])) or not h[first].get('source'):
        return None
    return None if any(x['increment'].startswith('revert ') for x in h[first:]) else [Increment(x['source'], x['increment']) for x in h[first:]]


def record(out, inc, before, after, undo, by=None, commit=None):
    put(dict([recorded(out, inc, before, after, undo, by, commit)]))


def recorded(out, inc, before, after, undo, by=None, commit=None):
    """(the file of the history, its text with this change in it)"""
    hp = history_path(out)
    h = stored(hp)
    h.append({'increment': inc.name, 'story': inc.story, 'by': by, 'commit': commit, 'based_on': inc.base, 'before': spec_hash(before),
              'after': spec_hash(after), 'toggle': inc.toggle, 'depends': inc.depends,
              'retired': retired(undo),
              'source': open(inc.path).read() if getattr(inc, 'path', None) else None})
    return hp, json.dumps(h, indent=1, ensure_ascii=False)
