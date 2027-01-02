"""An example in plain words, for the person who approves it (`fll examples show`, F35).

  book-7: refused: “too small”, and nothing else is wrong
    Before:    room 1 (seats 0)
    Asked:     book, by person 1: a new booking 1, room 1, slot day 1 at 10:00 to 11:00, people 1
    Comes out: refused: “too small”

What an example says stands beside the spec as data (app.examples.json), with every thing of its small world. Here only the things are told that make a difference: without one of
them, something else comes out. That is found by plain calculation (reference.py); where that cannot say, every thing is told.
"""
import functools, re
import fllc
from approved import fault, said
from core.texts import low, says
from english import a
from lives import Told
from overlooked.worlds import QUIET, World, changed


@functools.lru_cache(maxsize=4)
def looked(text):
    """(the spec, the fields that each action fills in, its small world)"""
    spec, ck = fllc.check_text(text, keep=True, light=True)
    return spec, ck.assigned, World(spec, ck.input_types)


class Shown(Told):
    """one example of a spec. text: that spec, with the words of other specs in it"""
    def __init__(self, text, ex):
        self.spec, self.assigned, self.world = looked(text)
        self.ex, P = ex, ex['situation']
        self.lives, self.numbers, self.named = self, {}, []                                  # (Told asks these of a life)
        self.letters = {i: t.strip('"') for t, i in P.get('texts', {}).items()}
        self.empty = [x['i'] for (x,), v in P['opaque'].get('empty', {}).get('entries', ()) if v is True]
        self.P = {'first_free': True, 'lazy': True, 'settings': {}, 'texts': {}, **P}
        self.step_ = {'cmd': P['cmd'], 'inputs': {n: v for n, v in P['inputs'].items()}, 'actor': P['actor']['i'], 'now': P['now']}
        self.reads = self.read(None)
        days = [x for its in [P['inputs'], *(r for recs in P['state'].values() for r in recs if r['exists'])] for v in its.values() for x in (v if isinstance(v, list) else [v])]
        days = [x // 1440 for x in days if isinstance(x, int) and x > 1440 * 365] + [v[0] // 1440 for v in P['inputs'].values() if isinstance(v, list)]
        days += [r[f] // 1440 for recs in P['state'].values() for r in recs if r['exists'] for f in r if f.endswith('.start')]
        # a rule that looks at the clock asks how long ago; for all others it is the first day, the second …
        self.first = None if re.search(r'\b(now|today)\b', self.reads) else min(days, default=0)

    def read(self, _):
        self.text, self.steps = {None: ''}, [self.step_]
        return super().read(None)

    def thing(self, T, v):
        if v['el'] == 'Text' and v['i'] not in self.letters:
            return 'an empty text' if v['i'] in self.empty else f'“{"ABCDEFGH"[v["i"] % 8]}”'
        return super().thing(T, v)

    @staticmethod
    def day(n):
        return Told.day(n) if abs(n) < 3650 else 'long ago' if n < 0 else 'far from now'

    def when(self, m, now):
        if self.first is None:
            return super().when(m, now) + (f' ({m % 1440 // 60:02}:{m % 60:02})' if m == now else '')
        return f'day {m // 1440 - self.first + 1} at {m % 1440 // 60:02}:{m % 60:02}'

    def looks(self, T, rec, which):
        """` (seats 2, room 1)`: these fields of a thing"""
        out = []
        for f, ft in self.spec.records[T]['fields'].items():
            if (f in rec or f + '.start' in rec) and which(f):           # (a field that came into the spec after this example says nothing in it)
                said = self.field(T, f, rec, self.P['now'])
                out.append(said if ft['k'] == 'ref' and low(ft['T']) == low(f) and said != 'nothing' else f'{low(f)} {said}')
        return f' ({", ".join(out)})' if out else ''

    def after(self, state):
        """the state after it, or None when it is refused or plain calculation cannot say"""
        got = self.world.play({**self.P, 'state': state})
        return got and (sorted(got[0]), got[1])

    def needed(self):
        """[(kind, number)] of the things that are there and make a difference"""
        state, out = self.P['state'], []
        was = self.after(state)
        for T, its in state.items():
            for i, rec in enumerate(its):
                if rec['exists']:
                    less = {**state, T: [dict(r, exists=False) if k == i else r for k, r in enumerate(its)]}
                    now = was and self.after(less)
                    if not now or now[0] != was[0] or not was[0] and changed(less, now[1]) != changed(state, was[1]):
                        out.append((T, i))
        return out

    def lines(self):
        P = self.P
        call = self.step(self.step_)
        call = call[0].lower() + call[1:]
        there = self.needed() + [x for x in self.named if x[0] in P['state'] and x[1] < len(P['state'][x[0]]) and P['state'][x[0]][x[1]]['exists']]
        before, done = [], []
        for T, i in there:                                       # a thing can name one more
            if (T, i) in done:
                continue
            done.append((T, i))
            said = self.looks(T, P['state'][T][i], lambda f: self.matters(T, f))
            there += [x for x in self.named if x not in there and x[0] in P['state'] and x[1] < len(P['state'][x[0]]) and P['state'][x[0]][x[1]]['exists']]
            if said or T != 'Person':
                before.append(self.thing(T, {'el': T, 'i': i}) + (f', {a(low(T))}' if self.spec.records[T]['person'] and T != 'Person' else '') + said)
        gone = [f'{self.thing(ft["T"], v)} is no {low(ft["T"])}' if self.spec.records[ft['T']]['person'] else f'there is no {self.thing(ft["T"], v)}' for n, (ft, _) in self.world.types[P['cmd']].items() for v in [P['inputs'].get(n)]
                if n != 'id' and ft['k'] == 'ref' and ft['T'] in P['state'] and ft['T'] != 'Person' and P['inputs'].get(n + '?', True) and not P['state'][ft['T']][v['i']]['exists']]
        out = [('Before', '; '.join(before + gone) or 'nothing that matters here')]
        out += [('Asked', call), ('Comes out', self.comes_out())]
        return out + [('Where', x) for x in self.where()]

    def comes_out(self):
        exp = self.ex['expect']
        if exp['reasons']:
            front, behind = self.spec.first([r for r in exp['reasons']])
            return f'refused: {says([f"“{low(r)}”" for r in front])}' + (f' ({says([f"“{low(r)}”" for r in behind])} holds too, and comes after it)' if behind else '')
        if exp.get('undecided'):
            return f'it is done, or refused: {says([f"“{low(r)}”" for r in exp["undecided"]], "or")}. That hangs on a number that the example does not fix'
        got, was, out = self.after(self.P['state']), self.P['state'], []
        if not got or got[1] is None:
            return 'it is done'
        for T, i, f in sorted(changed(was, got[1])):
            rec = got[1][T][i]
            if f == 'exists':
                sets = self.assigned[self.P['cmd']]
                one = self.thing(T, {'el': T, 'i': i})
                out.append((f'{one} is {a(low(T))} now' if self.spec.records[T]['person'] else f'there is a new {one}') + self.looks(T, rec, lambda x: {(T, x), (T, x + ".start")} & set(sets)) if rec['exists'] else f'{self.thing(T, {"el": T, "i": i})} is gone')
            elif f in self.spec.records[T]['fields']:
                out.append(f'{self.thing(T, {"el": T, "i": i})} gets{self.looks(T, rec, lambda x: x == f)}'.replace('gets (', 'gets ')[:-1])
        out += [f'others are told “{low(e.replace(".", " "))}”' for e in self.world.events(self.P)]
        return '; '.join(out) or 'it is done, and nothing is otherwise'

    def where(self):
        """what else decides this case: who is on a list, a number that is set otherwise, what a function says"""
        P, spec = self.P, self.spec
        for n, on in P['lists'].items():
            if re.search(rf'\bin {n}\b', self.reads):
                who = [f'person {k + 1}' for k, i in enumerate(self.numbers.get('Person', ())) if i < len(on) and on[i]]
                yield f'on the list “{low(n)}”: {says(who) if who else "none of them"}'
        for n, v in P['settings'].items():
            if n in spec.settings and v != spec.settings[n]['default'] and re.search(rf'\b{n}\b', self.reads):
                yield f'“{low(n)}” is {v}'
        for f, d in spec.funcs.items():
            if d['how'] != 'means' and f'{f}(' in self.reads and f in P['opaque']:
                told = P['opaque'][f]
                ft = spec._ftype(d['body'].split()[:1], f)
                value = lambda v: self.value(ft, v, P['now'])
                own = {value(v) for _, v in told['entries']}
                yield f'“{low(f)}” is {value(told["else"])}' + (f', or {says(sorted(own - {value(told["else"])}), "or")}' if own - {value(told['else'])} else '')


def show(text, ex):
    """an example as lines of text"""
    try:
        s = Shown(text, ex)
        wrong = ex['status'] != 'proposed' and fault(text, ex)
        return [f'{ex["id"]}: {said(ex)}'] + [f'  {w + ":":10} {t}' for w, t in s.lines() + ([('But now', wrong)] if wrong else [])]
    except QUIET:
        return [f'{ex["id"]}: this spec has not all that the example speaks of any more. For a new one: fll examples reject, and then fll examples gen']
