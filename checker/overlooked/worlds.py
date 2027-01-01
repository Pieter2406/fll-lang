"""Small made-up worlds of one spec, in which commands are played by plain calculation (reference.py)."""
import random, re
import fllc, reference
from core.texts import can_be_read

EMPTY = 3                                                      # the text with nothing in it (0 to 2 have something)
MANY, LONG = 10000, 7 * 1440                                   # a number and a period that are surely too much, if there is a limit
SLOTS, KEEP = 5, 2                                             # places per kind (three stay free for new things), things there
QUIET = (reference.Skip, reference.Wrong, KeyError, IndexError, TypeError, StopIteration, ValueError, ZeroDivisionError, AttributeError)


class Watched(dict):
    """a state that keeps which kinds of things were looked at"""
    def __init__(self, state):
        super().__init__(state)
        self.looked = set()

    def __getitem__(self, T):
        self.looked.add(T)
        return super().__getitem__(T)

    def get(self, T, other=None):
        self.looked.add(T)
        return super().get(T, other)


class World:
    """small made-up worlds of one spec, in which commands are played by plain calculation (reference.py)"""
    spans = 30, 60, 90                                         # how long a period is, in minutes
    def __init__(self, spec, types, seed=0):
        self.s, self.types, self.r = spec, types, random.Random(seed)
        nums = {int(n) for r in spec.rules for n in re.findall(r'(?<![\w.])\d+(?![\w:])', r.get('text', ''))}
        self.edges = sorted({n for n in nums | {d['default'] for d in spec.settings.values() if isinstance(d.get('default'), int)} if 1 < n < 10**6})
        self.lists = self.lists_of()
        self.texts = {'text A': 0, 'text B': 1, 'text C': 2, '': EMPTY}             # words -> its number; reference.py adds what it meets
        for t in re.findall(r'"([^"]*)"', ' '.join([r.get('text', '') for r in spec.rules] + [b for *_, b, _ in spec.preds] + [d['body'] for d in spec.funcs.values()])):
            self.texts.setdefault(t, len(self.texts))                               # what the spec writes itself comes up too
        self.written = sorted(self.texts.items(), key=lambda x: x[1])[EMPTY + 1:]
        self.now, self.unread, self.pool = 1440 * 20000 + 600, set(), {}
        self.born = {T for r in spec.rules for T in re.findall(r'\bcreate (\w+)', r.get('text', ''))}     # the kinds that a command makes
        self.deal()

    def deal(self):
        """what no rule fixes, drawn again for every case: who is in a list, and what a function outside the spec says"""
        self.in_lists = {n: [self.r.random() < .5 for _ in range(SLOTS)] for n in self.lists}
        self.says = {'empty': {'entries': [[[{'el': 'Text', 'i': EMPTY}], True]], 'else': False}}
        for f, d in self.s.funcs.items():
            if d['how'] != 'means':
                ft = self.s._ftype(d['body'].split()[:1], f)
                self.says[f] = {'entries': [], 'else': self.r.random() < .7 if ft['k'] == 'bool' else self.value(ft)}

    def lists_of(self):
        texts = [b for *_, b, _ in self.s.preds] + [r.get('text', '') for r in self.s.rules]
        return sorted(set(re.findall(r'\bin (?!as\b|else\b)(\w+)', ' '.join(re.sub(r'"[^"]*"', '', t) for t in texts))))

    def value(self, ft, free=False):
        r = self.r
        if ft['k'] == 'bool':
            return r.random() < .4
        if ft['k'] == 'enum':
            return {'enum': r.choice(ft['vals'])}
        if ft['k'] == 'text':
            fit = [i for t, i in self.written if can_be_read(ft, t)]
            return {'el': 'Text', 'i': r.choice(fit) if fit and r.random() < .3 else EMPTY if r.random() < .1 else r.randrange(3)}
        if ft['k'] == 'ref':
            person = ft['T'] not in self.s.records or self.s.records[ft['T']]['person']
            return {'el': 'Person' if person else ft['T'], 'i': r.randrange(KEEP)}
        word = ft.get('word', '')
        if ft['k'] == 'period':
            a = self.now + r.choice([-120, -30, 0, 30, 60, 1440])
            return [a, a + (LONG if r.random() < .06 else r.choice(self.spans))]
        if word == 'date':
            return self.now // 1440 + r.choice([-2, -1, 0, 1, 1, 2, 3])
        if word == 'moment':
            return self.now + (r.choice([30, 120, 2880]) if r.random() < .12 else r.choice([-90, -45, -20, -10, -5, 0, 0]))
        if r.random() < .05:
            return MANY
        if r.random() < .25 and self.edges:
            return r.choice(self.edges) + r.choice([0, 0, 1])
        return r.choice([0, 1, 1, 2, 3, 4, 5, 6, 8])

    def thing(self, T):
        rec = {'exists': True}
        for f, ft in self.s.records[T]['fields'].items():
            v = self.value(ft)
            if ft['k'] == 'period':
                rec[f + '.start'], rec[f + '.end'] = v
            else:
                rec[f] = v
            if ft.get('opt'):
                rec[f + '?'] = self.r.random() < .5
        return rec

    def state(self, kinds):
        """two things of each of these kinds, and of what they point to"""
        kinds, more = set(), set(kinds)
        while more:
            kinds |= more
            more = {ft['T'] for T in kinds for ft in self.s.records[T]['fields'].values() if ft['k'] == 'ref' and ft['T'] in self.s.records} - kinds
        two = lambda T: [dict(self.thing(T), exists=T in kinds and i < KEEP and self.r.random() < .85 or self.s.records[T]['person'] and T not in self.born) for i in range(SLOTS)]
        out, holds = {T: two(T) for T in self.s.records}, {}
        for _ in range(60):                                    # another try for the kind whose limit does not hold
            other = self.mend(out)
            holds = {i: kinds for i, kinds in holds.items() if not kinds & other}           # the others say what they said
            broken = self.broken(self.situation(out, None, {}, 0), holds)
            if not broken:
                return out
            T, i = broken, self.r.randrange(KEEP)
            holds = {i: kinds for i, kinds in holds.items() if T not in kinds}
            out[T] = [rec if j != i and self.r.random() < .8 else new for j, (rec, new) in enumerate(zip(out[T], two(T)))]
        return None

    def mend(self, state):
        """what is there points to things that are there. Gives the kinds that it changed"""
        again, other = True, set()
        while again:
            again = False
            for T, recs in state.items():
                for f, ft in self.s.records[T]['fields'].items():
                    if ft['k'] != 'ref' or ft['T'] not in state:
                        continue
                    alive = [i for i, rec in enumerate(state[ft['T']]) if rec['exists']]
                    for j, rec in enumerate(recs):
                        there = [i for i in alive if i > j] if ft['T'] == T and ft.get('opt') else alive       # no circles
                        if rec['exists'] and rec[f]['i'] not in there:
                            other.add(T)
                            if there:
                                rec[f] = dict(rec[f], i=self.r.choice(there))
                            elif not rec.get(f + '?', True):
                                pass
                            elif ft.get('opt'):
                                rec[f + '?'] = False
                            else:
                                rec['exists'], again = False, True
        return other

    def as_known(self, P):
        """this situation in the words of this (older) spec, or None when it could not exist or be asked there"""
        types, state = self.types[P['cmd']], {}

        def fits(v, ft):                                       # the kind may be another one now: a text then, a choice since this story
            if ft['k'] == 'enum':
                return isinstance(v, dict) and v.get('enum') in ft['vals']
            if ft['k'] in ('text', 'ref'):
                person = ft['k'] == 'ref' and (ft['T'] not in self.s.records or self.s.records[ft['T']]['person'])
                return isinstance(v, dict) and v.get('el') == ('Text' if ft['k'] == 'text' else 'Person' if person else ft['T'])
            return not isinstance(v, dict) and isinstance(v, bool) == (ft['k'] == 'bool')
        for n, (ft, _) in types.items():
            if n not in P['inputs'] or P['inputs'].get(n + '?') is False and not ft.get('opt') or not fits(P['inputs'][n], ft):
                return None
        for T, d in self.s.records.items():
            state[T] = []
            for rec in P['state'].get(T, [{'exists': False}] * SLOTS):
                mine = {'exists': rec['exists']}
                for f, ft in d['fields'].items():
                    parts = [f + '.start', f + '.end'] if ft['k'] == 'period' else [f]
                    if rec['exists'] and (parts[0] not in rec or rec.get(f + '?') is False and not ft.get('opt') or not fits(rec[parts[0]], ft)):
                        return None
                    mine.update({k: rec[k] for k in parts if k in rec})
                    if ft.get('opt'):
                        mine[f + '?'] = rec['exists'] and rec.get(f + '?', True)
                state[T].append(mine)
        Q = dict(P, state=state)
        return None if self.broken(Q) else Q

    def some_state(self, kinds):
        """one of the last states made for these kinds, or a new one"""
        self.deal()
        pool = self.pool.setdefault(frozenset(kinds), [])
        if len(pool) < 60 or self.r.random() < .05:
            if made := self.state(kinds):
                pool.append((made, self.in_lists))
                return made
        if not pool:
            return None
        state, self.in_lists = self.r.choice(pool)             # (the limits of the spec hold with these lists)
        return state

    def situation(self, state, cmd, inputs, actor):
        return {'cmd': cmd, 'state': state, 'inputs': inputs, 'now': self.now, 'actor': {'el': 'Person', 'i': actor}, 'lists': self.in_lists,
                'opaque': self.says, 'first_free': True, 'lazy': True, 'sizes': {}, 'settings': {}, 'texts': self.texts}

    def inputs(self, cmd, state, near=()):
        """what goes into a command; `near`: things that it had better be about"""
        out = {}
        makes = {r['T'] for r in self.s.rules if r['cmd'] == cmd and r.get('tmpl') == 'Unique'}
        for n, (ft, _) in self.types[cmd].items():
            v = self.value(ft)
            if ft['k'] == 'ref':
                like = [i for el, i in sorted(near) if el == v['el']]
                if n == 'id' and ft['T'] in makes:
                    v['i'] = next((i for i, rec in enumerate(state[ft['T']]) if not rec['exists']), 0)
                elif like and self.r.random() < .75:
                    v['i'] = self.r.choice(like)
            out[n] = v
        about = [state[v['el']][v['i']] for v in out.values() if isinstance(v, dict) and v.get('el') in state and state[v['el']][v['i']]['exists']]
        for n, (ft, _) in self.types[cmd].items():
            same = [rec[n] for rec in about if n in rec and type(rec[n]) is type(out[n])]
            if ft['k'] != 'ref' and same and self.r.random() < .4:     # what a thing already says, once more
                out[n] = self.r.choice(same)
            if ft.get('opt'):
                out[n + '?'] = self.r.random() < .5
        return out

    def play(self, P):
        """(reasons, the state after) or None when plain calculation cannot say"""
        makes = {r['T'] for r in self.s.rules if r['cmd'] == P['cmd'] and r.get('tmpl') == 'Unique'}
        ft, v = self.types[P['cmd']].get('id', ({}, 0))[0], P['inputs'].get('id')
        # the place of the thing that the command makes by name (`new T id`): a thing that it makes without one must not take it
        kept = {ft['T']: {v['i']}} if ft.get('T') in makes and isinstance(v, dict) else {}
        P = dict(P, kept=kept)
        try:
            why = reference.reasons(self.s, self.types[P['cmd']], P)
            return (why, None) if why else ([], reference.after(self.s, self.types[P['cmd']], P))
        except QUIET:
            return None

    def events(self, P):
        """the names of the events that this command sends, once it is let through"""
        out, r = [], reference.Reading(self.s, P, self.types[P['cmd']])
        for x in self.s.rules:
            if x['cmd'] != P['cmd'] or x['kind'] != 'does':
                continue
            when = fllc.split_when(x['body'])
            many = None                                        # `for every …; emits …`: one for each that it is about
            for clause in fllc.split_top(when[1] if when else x['body'], ';'):
                each = re.match(r'\s*for every ([A-Z]\w*) (\w+)(?: with (.*?))?:', clause)
                m = re.search(r'\bemits (\w+(?:\.\w+)*)', clause)
                try:
                    if each:
                        T, var, cond = each.groups()
                        many = sum(1 for i in range(len(P['state'].get(T, ()))) if r.exists(T, i) and (
                            not cond or r.run(cond, {var: (reference.ty('ref', T), i)}, 'cond')))
                    if m and many != 0 and (not when or r.run(when[0], {}, 'cond')):
                        out.append(m.group(1) + (f' ({many} times)' if (many or 1) > 1 else ''))
                except QUIET:
                    pass
        return out

    def broken(self, P, holds=None):
        """a kind of things for which a limit of the spec does not hold in this state. holds: {a limit that is known to hold: the kinds that it looks at}, which grows here"""
        holds = {} if holds is None else holds
        for i in self.s.invariants:
            if i['id'] in holds:
                continue
            m = re.match(r'(?:every|no two|no|some) (?:[a-z]\w* )?([A-Z]\w*)', i['text'])
            if not m or m.group(1) not in self.s.records or i['id'] in self.unread:
                continue
            try:
                state = Watched(P['state'])
                if not reference.Reading(self.s, dict(P, state=state), {}).run(i['text'], {}, 'cond'):
                    return m.group(1)
                holds[i['id']] = state.looked
            except QUIET:
                self.unread.add(i['id'])                       # plain calculation cannot read this one: the case may break it
        return None


def changed(a, b):
    """{(kind, place, field)} that differ between two states; a thing that came is (kind, place, 'exists')"""
    out = set()
    for T, recs in b.items():
        for i, rec in enumerate(recs):
            was = a[T][i]
            if rec['exists'] != was['exists']:
                out.add((T, i, 'exists'))
            elif rec['exists']:
                for f in {k.rstrip('?').split('.')[0] for k in rec}:
                    if seen(rec, f) != seen(was, f):
                        out.add((T, i, f))
    return out


def seen(rec, f):
    """what a person sees in a field: nothing when it is empty"""
    if rec.get(f + '?', True) is False:
        return None
    v = rec[f] if f in rec else (rec.get(f + '.start'), rec.get(f + '.end'))
    return v['enum'] if isinstance(v, dict) and 'enum' in v else (v['el'], v['i']) if isinstance(v, dict) else v
