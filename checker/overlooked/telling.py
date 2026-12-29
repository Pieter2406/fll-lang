"""A case in words: what is there, the command as it is given, what changes, and what the spec works out from that."""
import re
from core.texts import says
from .looks import gives
from .worlds import EMPTY, QUIET, changed, seen


def name(el, i):
    return f'{el} {"ABCDEFG"[i]}'


def show(g, v, ft):
    now = g.w.now
    if v is None:
        return 'none'
    if ft['k'] == 'bool':
        return 'yes' if v else 'no'
    if ft['k'] == 'ref':
        return name(*v) if isinstance(v, tuple) else name(v['el'], v['i'])
    if ft['k'] == 'text':
        if (v[1] if isinstance(v, tuple) else v['i']) == EMPTY:
            return '""'
        return f'"text {"ABCDEFG"[v[1] if isinstance(v, tuple) else v["i"]]}"'
    if ft['k'] == 'enum':
        return v['enum'] if isinstance(v, dict) else v
    when = lambda m, unit, zero: zero if m == 0 else f'{zero} {"+" if m > 0 else "-"} {abs(m)} {unit}'
    if ft['k'] == 'period':
        return f'{when(v[0] - now, "min", "now")} to {when(v[1] - now, "min", "now")}'
    if ft.get('word') == 'date':
        return when(v - now // 1440, 'days', 'today') if v > 9999 else str(v)
    if ft.get('word') == 'moment':
        return when(v - now, 'min', 'now') if v > 999999 else str(v)
    return str(v)


def tell(g, P, more, here, full=False, old=None, brief=False, about=()):
    """one case in words. P: its first situation, more: those after it, here: (reasons, the state after the last one).
    full: also what a new thing looks like; old: what came out before the story; brief: without what lies behind it"""
    return Telling(g, [P, *more], here, gives(g.b, P['cmd']) if full else set(), set(about), brief).text(old)


class Telling:
    """a case of one or more commands. g: see cases.py; given: the (kind, field) of a new thing that are told"""
    def __init__(self, g, steps, here, given, about, brief):
        self.g, self.spec, self.steps, self.here, self.given = g, g.b, steps, here, given
        self.states = [*[Q['state'] for Q in steps], here[1]]
        self.used = {(v['el'], v['i']) for Q in steps for v in Q['inputs'].values() if isinstance(v, dict) and 'el' in v}     # the things to name
        for a, b in zip(self.states, self.states[1:]):
            if b is not None:
                self.used |= {(T, i) for T, i, _ in changed(a, b)}
        self.used |= about
        self.told = set()                                      # (word, kind, thing) of every worked-out value that a step tells
        self.works = [self.worked(a, b, Q) if b is not None else [] for a, b, Q in zip(self.states, self.states[1:], steps)]
        if not brief:
            self.used |= behind_it(g, steps, here, self.used)
        for f, T, i in sorted(self.told):                      # and what those values are worked out from, as it was at the start
            if self.states[0][T][i]['exists']:
                self.used |= {(T, i)} | self.counted(f, T, i, steps[0], self.states[0])

    def text(self, old):
        g, here, states = self.g, self.here, self.states
        out = ['Before: ' + ('; '.join(self.start()).replace(' ()', '') or 'nothing')]
        for k, Q in enumerate(self.steps):
            last = k == len(self.steps) - 1
            out.append(f'{self.call(Q)}: ' + (f'refused as {says(here[0])}' if last and here[0] else sent(
                ', '.join([self.diff(states[k], states[k + 1], self.spec, self.given), *self.works[k]]), g.w.events(Q))))
        if old:
            out.append('Before this story: ' + (f'refused as {says(old[0])}' if old[0] else sent(
                self.diff(old[2]['state'], old[1], g.a, gives(g.a, self.steps[0]['cmd'])), old[3])))
        return '. '.join(out) + '.'

    def start(self):
        """what is there before the first command, as far as these commands look at it"""
        g, spec, out = self.g, self.spec, []
        for T, i in sorted(self.used):
            if T in spec.records and self.states[0][T][i]['exists']:
                about = set().union(*[reads_of(g, Q['cmd'], T) for Q in self.steps]) | {x for f, *_ in self.told for x in g.worked[f][3]}
                fields = [f'{f} {show(g, seen(self.states[0][T][i], f), ft)}' for f, ft in spec.records[T]['fields'].items() if f in about]
                out.append(f'{name(T, i)} ({", ".join(fields)})')
        texts = ' '.join(r['text'] for r in spec.rules if r['cmd'] in {Q['cmd'] for Q in self.steps})
        for f, d in spec.funcs.items():
            if d['how'] != 'means' and re.search(rf'\b{f}\(', texts):
                out.append(f'{f}(…) is {show(g, self.steps[0]["opaque"][f]["else"], spec._ftype(d["body"].split()[:1], f))}')
        return out

    def call(self, Q):
        """a command as it is given: `book(Room A, seats 3) by Person A (in staff)`"""
        g, spec, ins = self.g, self.spec, []
        for n, (ft, _) in g.w.types[Q['cmd']].items():
            v = None if ft.get('opt') and not Q['inputs'].get(n + '?') else Q['inputs'][n]
            said = show(g, v, ft)
            ins.append(said if ft['k'] == 'ref' and v and n in (v['el'].lower(), 'id') else f'{n} {said}')
        ranks = [n for n, who in Q['lists'].items() if who[Q['actor']['i']] and (
            n not in g.plainly or any(re.search(rf'\bin {n}\b', r['text']) for r in spec.rules if r['cmd'] == Q['cmd']))]
        acts = spec.commands[Q['cmd']]['roles'] or any(re.search(r'\bactor\b', r['text']) for r in spec.rules if r['cmd'] == Q['cmd'])
        who = f' by {name("Person", Q["actor"]["i"])}' + (f' (in {says(ranks)})' if ranks else '') if acts else ''
        return f'{Q["cmd"]}({", ".join(ins)}){who}'

    def diff(self, a, b, spec, given):
        """what is another value in state b than in state a"""
        g, out = self.g, []
        for T, i, f in sorted(changed(a, b)):
            if f == 'exists':
                looks = ''
                if given and b[T][i]['exists']:
                    said = [(f, show(g, seen(b[T][i], f), ft)) for f, ft in spec.records[T]['fields'].items() if (T, f) in given]
                    rest = len(said) > 8 and any(v in ('none', 'no', '0') for _, v in said)
                    looks = ', '.join([f'{f} {v}' for f, v in said if not rest or v not in ('none', 'no', '0')] + ['the others it fills in none, no or 0'] * rest)
                out.append(f'{name(T, i)} {"is made" if b[T][i]["exists"] else "is gone"}' + (f' ({looks})' if looks else ''))
            elif f in spec.records[T]['fields']:
                ft = spec.records[T]['fields'][f]
                out.append(f'{name(T, i)}.{f} {show(g, seen(a[T][i], f), ft)} → {show(g, seen(b[T][i], f), ft)}')
        return ', '.join(out) or 'nothing changes'

    def worked(self, a, b, Q):
        """what the spec works out for the things of this case, when the step changed something that it reads"""
        g, spec, out, did = self.g, self.spec, [], changed(a, b)
        near = self.used | {seen(b[U][j], h) for U, j, _ in did for h, ht in spec.records[U]['fields'].items() if ht['k'] == 'ref'}     # and what a changed thing points to
        for f, (_, T, _, _, time) in g.worked.items():
            reads = g.reads(f, did)
            for i, rec in enumerate(b[T]):
                if not rec['exists'] or a[T][i]['exists'] and not reads:      # (a thing that the step made: always, what it is from then on)
                    continue
                try:
                    (ft, y), x = g.works(f, i, Q, b), g.works(f, i, Q, a)[1] if a[T][i]['exists'] else None
                except QUIET:
                    continue
                if ft['k'] not in ('int', 'bool', 'enum'):
                    continue
                late = any(isinstance(n, int) and n > 999999 for n in (x, y))      # (worked out from a day and from a moment: the size says which)
                ft = dict(ft, word=None if ft['k'] != 'int' or not time else 'moment' if time == {'moment'} or 'moment' in time and late else 'date')
                if not a[T][i]['exists']:
                    out.append(f'{f}({name(T, i)}) is {show(g, y, ft)}')
                elif x != y:
                    out.append(f'{f}({name(T, i)}) {show(g, x, ft)} → {show(g, y, ft)}')
                elif (T, i) in near:
                    out.append(f'{f}({name(T, i)}) stays {show(g, y, ft)}')
                else:
                    continue
                self.told.add((f, T, i))
        return out

    def counted(self, f, T, i, Q, state):
        """the things that this value is worked out from: without one of them it is another value"""
        g, out = self.g, set()
        try:
            was = g.works(f, i, Q, state)[1]
        except QUIET:                                          # (it cannot be worked out there: nothing to name)
            return out
        for U in self.spec.records:
            for j, rec in enumerate(state[U]):
                if rec['exists'] and (U, j) != (T, i):
                    try:
                        same = g.works(f, i, Q, {**state, U: [dict(r, exists=False) if k == j else r for k, r in enumerate(state[U])]})[1] == was
                    except QUIET:
                        same = False
                    out |= set() if same else {(U, j)}
        return out


def sent(words, events):
    return ', '.join([words, *[f'sends {e}' for e in events]]).replace('nothing changes, ', '')


def behind_it(g, steps, here, used):
    """the things that nobody names and that the outcome depends on: without them it is another one; and what the named ones point to"""
    out, state = set(), steps[0]['state']
    kinds = g.kinds(*[Q['cmd'] for Q in steps])
    for T in sorted(kinds):
        for i, rec in enumerate(state[T]):
            if not rec['exists'] or (T, i) in used:
                continue
            now, same = {**state, T: [dict(r, exists=False) if j == i else r for j, r in enumerate(state[T])]}, True
            for k, Q in enumerate(steps):
                got = g.w.play(dict(Q, state=now))
                full = (here[0], here[1]) if k == len(steps) - 1 else ([], steps[k + 1]['state'])
                if not got or sorted(got[0]) != sorted(full[0]) or not got[0] and changed(now, got[1]) != changed(Q['state'], full[1]):
                    same = False
                    break
                now = got[1]
            if not same:
                out.add((T, i))
    for T, i in sorted(used | out):
        if T in state and state[T][i]['exists']:
            about = set().union(*[reads_of(g, Q['cmd'], T) for Q in steps])
            for f, ft in g.b.records[T]['fields'].items():
                to = seen(state[T][i], f)
                if ft['k'] == 'ref' and f in about and to and to[0] in state and state[to[0]][to[1]]['exists'] and any(reads_of(g, Q['cmd'], to[0]) for Q in steps):
                    out.add(to)
    return out


def reads_of(g, cmd, T):
    return {f for S, f in g.now[cmd][0] | g.now[cmd][1] if S == T}
