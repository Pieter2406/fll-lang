"""One command by itself: a few cases of what it does and refuses, and what it lets through that a rule could have stopped."""
import collections, re
from core.patience import over
from core.texts import says
from . import solved, telling
from .cases import TRIES
from .looks import pointing
from .worlds import EMPTY, LONG, MANY, changed, seen

MANY_WORDS = 5                                                 # names in one line
EACH = 3                                                       # examples of one command, at most
PROBES = 12                                                    # cases in which a number that a command keeps is pushed further, at most


def least(where, key, case):
    """keep the case that reads most easily"""
    if key not in where or case[0] < where[key][0]:
        where[key] = case


def clearest(vals):
    return min(vals.values(), key=lambda c: c[0])


class OneCommand:
    """samples of one command of a story, played, and what they show. g: see cases.py. A case is (cost, situation, (reasons, state
    after), what it did before the story, the things to name)"""
    def __init__(self, g, cmd):
        self.g, self.cmd, self.w, self.ins, self.word = g, cmd, g.world(cmd), g.types[cmd], lambda n: g.say.given(n, g.types[cmd]) if n in g.types[cmd] else g.say.word(n)
        self.best, self.let, self.refused = {}, {}, {}         # what it changes -> a case; what it lets through -> a case; a new refusal -> a case
        self.stopped, self.unread, self.moved = collections.Counter(), 0, set()      # refusals counted; samples that cannot be played; (kind, field, value) that it changes
        self.seen_in, self.sizes = collections.defaultdict(dict), {}     # (input, field) -> {value: a case}, and how many values it can have
        self.behind = collections.defaultdict(dict)            # (input, kind, field) of a thing that stays as it was -> {value: a case}
        self.more, self.shared = collections.defaultdict(dict), collections.defaultdict(set)     # one more of a kind that nothing counts -> a case
        self.limits, self.probes = set(), collections.Counter()          # (kind, field, kind that is made) where a number that it keeps does stop it
        self.forks = []                                        # what it changes, in the cases that the solver found
        self.added = {r['reason'] for r in g.fresh[cmd] if r['kind'] == 'reject'} - g.asked if cmd in g.was else set()
        self.ours = {r['reason'] for r in g.fresh[cmd] if r['kind'] == 'reject'} - g.asked if g.every and cmd not in g.was else self.added     # refusals that get a case
        self.whens = [r['id'] for r in g.fresh[cmd] if r['kind'] == 'does' and r['body'].startswith('when ')]

    def told(self):
        """{'command', 'does', 'refused', 'also', …}: what gaps.py shows of this command"""
        g, cmd = self.g, self.cmd
        self.play()
        self.find()
        self.lets_more_of_a_kind()
        self.lets_whatever_it_is()
        self.lets_things_stay()
        if self.best:
            self.lets_everywhere(clearest(self.best))
        does, left = self.examples()
        rules = [r for r in g.b.rules if r['cmd'] == cmd and r['kind'] == 'reject']
        otherwise = {'the_same': True} if cmd in g.was and not self.refused and not any(before for _, before in self.best) else {}
        return {'command': cmd, **otherwise, 'does': does, 'refused': {r: self.words(c) for r, c in sorted(self.refused.items())},
                'unshown': sorted(self.added - set(self.refused)), 'refuses': [] if cmd in g.was else sorted({r['reason'] for r in rules} - g.asked - set(self.refused)),
                'also': [{'what': k, 'example': self.words(c), **({'show': True} if k in self.shown else {})} for k, c in sorted(self.let.items())],
                'also_changes': sorted('.'.join(x).strip('.') for x in left),
                'stops': [] if self.best else [x for x, _ in self.stopped.most_common() if x not in g.asked][:3],
                'unread': not self.best and self.unread > 0}

    def words(self, case):
        _, P, got, old, *more = case
        return telling.tell(self.g, P, [], got, True, old, about=more[0] if more else ())

    # ---------------------------------------------------------------- the samples
    def play(self):
        g, w, cmd, records = self.g, self.w, self.cmd, self.g.b.records
        about = {ft['T'] for ft, _ in self.ins.values() if ft['k'] == 'ref'}
        near = {U for U, d in records.items() if any(gt['k'] == 'ref' and gt['T'] in about and gt['T'] in records for gt in d['fields'].values())}
        kinds = near | g.kinds(cmd) | {T for T in about if T in records}
        for _ in range(TRIES):
            if over():
                break
            state = w.some_state(kinds)
            if state is None:
                continue
            P = w.situation(state, cmd, w.inputs(cmd, state), w.r.randrange(2))
            got = w.play(P)
            if not got:
                self.unread += 1
                continue
            old = g.earlier(P, got)
            if not got[0]:
                self.accepted(P, got, old)
                continue
            self.stopped.update(got[0])
            if len(got[0]) == 1 and (got[0][0] in self.ours or old and not old[0] and got[0][0] not in g.asked):   # or it was let through before
                least(self.refused, got[0][0], (g.cost(P, [], got) + (0 if old else 1000), P, got, old))

    def find(self):
        """what no sample showed: how it is let through, a new refusal, and where it does something else than before"""
        same = self.cmd in self.g.was and not self.refused and not any(before for _, before in self.best)
        for P in solved.cases(self.g, self.cmd, not self.best, self.whens, sorted(self.ours - set(self.refused)), same):
            got = self.w.play(P)
            old = got and self.g.earlier(P, got)
            if got and not got[0]:
                self.forks.append(self.accepted(P, got, old))
            elif got and len(got[0]) == 1 and (got[0][0] in self.ours or old and not old[0]):
                least(self.refused, got[0][0], (self.g.cost(P, [], got), P, got, old))
            elif got and old and old[0]:                       # several hold, and another one goes first now
                now, was = self.g.b.first(got[0])[0], self.g.a.first(old[0])[0]
                if now != was and set(now) | set(was) <= set(got[0]) & set(old[0]):
                    least(self.refused, ' and '.join(now), (self.g.cost(P, [], got), P, (now, *got[1:]), (was, *old[1:])))

    def accepted(self, P, got, old):
        g, w, cmd, state = self.g, self.w, self.cmd, P['state']
        did = changed(state, got[1])
        case = g.cost(P, [], got), P, got, old
        what = {(T, f) for T, _, f in did} | {('', e) for e in w.events(P)} | {('', f'{f}(…)') for f in g.shifts(P, got[1], did)}
        key = frozenset(what), old is not None
        least(self.best, key, case)
        for what in self.odd(P):
            if isinstance(what, tuple):
                least(self.seen_in[what[0]], what[1], case)
            else:
                least(self.let, what, case)
        self.moved |= {(T, f, seen(state[T][i], f)) for T, i, f in did if f != 'exists' and state[T][i]['exists']}
        for n, U, j, f, x in self.left_behind(P, did):
            least(self.behind[n, U, f], x, (*case, {(U, j)}))
        again = w.play(dict(P, state=got[1], inputs=g.anew(cmd, P['inputs'], got[1])))
        for T in g.free[cmd]:
            self.one_more(T, P, got, did, case, again)
        if again and not again[0]:                             # what the second time really makes, which may be nothing
            new = sorted({T for T, i, f in changed(got[1], again[1]) if f == 'exists' and again[1][T][i]['exists']})
            made = says(map(self.word, new)) if new else ''
            least(self.let, f'the same once more, which makes another {made}' if made else 'a second time, just the same', case)
        return key

    def one_more(self, T, P, got, did, case, again):
        """one more of a kind, and nothing counts them"""
        state = P['state']
        came = [i for U, i, f in did if U == T and f == 'exists' and got[1][T][i]['exists']]
        there = [j for j, rec in enumerate(state[T]) if rec['exists']]
        for U, f, j in [(U, f, j) for U, f in self.g.keeps[self.cmd] for X, j, x in sorted(did) if (X, x) == (U, f)] if came else ():
            if (U, f, T) not in self.limits and self.probes[U, f, T] < PROBES:       # unless a number that it keeps stops it
                self.probes[U, f, T] += 1
                once = bool(again and not again[0] and any(again[1][T][i]['exists'] for X, i, x in changed(got[1], again[1]) if (X, x) == (T, 'exists')))
                self.limits |= {(U, f, T)} if self.stops(P, got, once, T, U, j, f) else set()
        if came and there:
            born = got[1][T][came[0]]                          # of the same thing as the new one: both point to it, none is not a thing
            same = lambda j: {f for f in self.belongs(T) if seen(born, f) is not None and seen(state[T][j], f) == seen(born, f)}
            own = [j for j in there if same(j)]
            self.shared[T] |= set().union(*map(same, there))
            least(self.more[T], bool(own), (case[0] - 1000 * len(there), *case[1:], {(T, j) for j in own or there}))

    def stops(self, P, got, once, T, U, j, f):
        """is one more T stopped once what the command keeps on this thing has gone further? Played, not read from the rule: the
        same case with the number further along the way the step took it (a mark or a thing that it names: as the step leaves it).
        Stopped is: refused or no T made, then or the time after (`once`: the second time made one in the case as it was); a play
        that cannot be worked out counts as stopped, so that in doubt the line stays away. A number that only has to agree with
        another one stops nothing, so it has to hold in every one of these plays: the number alone; with one number that was sent
        moved as far; with all of those, and every other number of the case that had its value, moved along"""
        old, new = seen(P['state'][U][j], f), seen(got[1][U][j], f)
        if not all(isinstance(x, int) and not isinstance(x, bool) for x in (old, new)):
            further, ways = [None], [((), ())]
        else:
            sent = [n for n, (ft, _) in self.ins.items() if ft['k'] == 'int' and isinstance(P['inputs'].get(n), int)]
            alike = [(X, k, g) for X, recs in P['state'].items() if X in self.g.b.records for k, rec in enumerate(recs) if rec['exists']
                     for g, gt in self.g.b.records[X]['fields'].items() if gt['k'] == 'int' and seen(rec, g) == old]
            ways = [((), ())] + [((n,), ()) for n in sent] + [(tuple(sent), tuple(alike))]
            further = [v for v in sorted({e + d for e in self.w.edges for d in (-1, 0, 1)} | {0, 1, MANY}) if (v > old if new > old else v < old)]

        def halts(state, ins):
            """(is one more stopped in this play, the state after it)"""
            then = self.w.play(dict(P, state=state, inputs=ins))
            if then is None or then[0] or not any(then[1][T][i]['exists'] for X, i, x in changed(state, then[1]) if (X, x) == (T, 'exists')):
                return True, None
            return False, then[1]

        def stopped(v, moved, along):
            put = {(U, j): {f: v} if v is not None else {k: x for k, x in got[1][U][j].items() if k in (f, f + '?')}}
            for X, k, g in along:
                put[X, k] = {**put.get((X, k), {}), g: v}
            state = {X: [dict(rec, **put.get((X, k), {})) for k, rec in enumerate(recs)] for X, recs in P['state'].items()}
            ins = {n: x + v - old if n in moved else x for n, x in P['inputs'].items()}
            halt, then = halts(state, ins)
            return halt or once and halts(then, self.g.anew(self.cmd, ins, then))[0]
        return any(all(stopped(v, *way) for way in ways) for v in further)

    def belongs(self, T):
        """the fields that say of which other thing a T is one"""
        return [f for f, ft in self.g.b.records[T]['fields'].items() if ft['k'] == 'ref' and ft['T'] in self.g.b.records and not self.g.b.records[ft['T']]['person']]

    def left_behind(self, P, did):
        """a thing goes to another state (or away): (input, kind, place, field, value) of the things that point to it and stay as they were"""
        for n, (ft, _) in self.ins.items():
            i = P['inputs'][n]['i'] if ft['k'] == 'ref' else None
            turned = {f for T, j, f in did if (T, j) == (ft.get('T'), i) and (f == 'exists' or self.g.b.records[T]['fields'][f]['k'] in ('bool', 'enum') and f in self.g.weighed)}
            if not turned or not P['state'][ft['T']][i]['exists']:
                continue
            for U, d in self.g.b.records.items():
                if U == ft['T'] or not any((ft['T'], f) in self.g.now[c][0] for c in self.g.b.commands if any(S == U for S, _ in self.g.now[c][1]) for f in turned):
                    continue                                   # nothing of a U depends on it
                for j, rec in enumerate(P['state'][U]):
                    if rec['exists'] and not any((T, k) == (U, j) for T, k, _ in did) and any(seen(rec, g) == (ft['T'], i) for g, gt in d['fields'].items() if gt['k'] == 'ref'):
                        for f, gt in d['fields'].items():
                            if gt['k'] == 'enum' and f in self.g.weighed and seen(rec, f):
                                yield n, U, j, f, seen(rec, f)

    # ---------------------------------------------------------------- what is remarkable about a case
    def odd(self, P):
        """what is remarkable about a case: words, or ((input, field), value) of the things it is about"""
        word, now, times = self.word, P['now'], lambda ft, v: v if ft['k'] == 'period' else [v * 1440, v * 1440 + 1440] if ft.get('word') == 'date' else [v, v]
        for n, (ft, _) in self.ins.items():
            v = P['inputs'][n]
            if ft.get('opt') and not P['inputs'].get(n + '?'):
                yield f'without {word(n)}'
            elif ft['k'] == 'text' and v['i'] == EMPTY:
                yield f'with an empty {word(n)}'
            elif ft['k'] == 'int' and ft.get('word') not in ('date', 'moment') and v in (0, MANY):
                yield f'with {word(n)} {v}'
            elif ft['k'] == 'period' and v[1] - v[0] == LONG:
                yield f'with a {word(n)} of {LONG // 1440} days'
            elif ft['k'] == 'period' or ft.get('word') in ('date', 'moment'):
                a, b = times(ft, v)
                if b < now:
                    yield f'with {self.word(n)} in the past'
                elif a > now and ft.get('word') == 'moment':
                    yield f'with {self.word(n)} in the future'
            elif ft['k'] == 'ref' and ft['T'] in self.g.b.records and P['state'][ft['T']][v['i']]['exists']:
                yield from self.odd_thing(P, n, '', ft['T'], v['i'])

    def odd_thing(self, P, n, path, T, i, root=None):
        word, now, rec = self.word, P['now'], P['state'][T][i]
        for f, gt in self.g.b.records[T]['fields'].items():
            x, g = seen(rec, f), path + f
            if x is None:
                continue
            if gt['k'] == 'ref' and not path and gt['T'] in self.g.b.records and not self.g.b.records[gt['T']]['person'] and gt['T'] != T:
                yield from self.odd_thing(P, n, f + '.', *x, root=T)
            if f not in self.g.weighed or path and (root, T, f) not in self.g.minded:
                continue
            if gt['k'] in ('bool', 'enum'):
                self.sizes[n, g] = 2 if gt['k'] == 'bool' else len(gt['vals'])
                yield (n, g), 'yes' if x is True else 'no' if x is False else x
            elif gt['k'] == 'ref' and x[0] == 'Person' and self.g.b.commands[self.cmd]['roles'] and not path:
                yield (n, g), 'self' if x[1] == P['actor']['i'] else tuple(n for n, who in P['lists'].items() if who[P['actor']['i']] and n not in self.g.plainly)
            elif gt.get('word') == 'date' and x < now // 1440:
                yield f'when the {word(g)} of the {word(n)} is past'
            elif gt['k'] == 'period':
                if x[1] <= now:
                    yield f'when the {word(g)} of the {word(n)} is over'
                elif x[0] <= now:
                    yield f'when the {word(g)} of the {word(n)} has begun'

    # ---------------------------------------------------------------- what it lets through, over all samples
    def lets_more_of_a_kind(self):
        spec, gone = self.g.b, set()
        for U, f, T in sorted(self.limits):                    # it counts what points to its thing; a number, when nothing does, anything
            if T in pointing(spec, set(self.more), U) or spec.records[U]['fields'][f]['k'] == 'int' and not pointing(spec, set(self.more), U):
                gone.add(T)
        for T, by in [(T, by) for T, by in self.more.items() if T not in gone]:      # "with the same shelf" only when that was let through
            also = says([self.word(f) for f in self.belongs(T) if f in self.shared[T]] or [''], 'or')
            self.let[f'however many {self.g.say.plural(T)} there are already' + (f', also with the same {also}' if also else '') + ': no rule counts them'] = by.get(True) or by[False]
        for n in self.ins:
            if f'with {self.word(n)} in the past' not in self.let:        # then it has to be: nothing to let through
                self.let.pop(f'with {self.word(n)} in the future', None)

    def lets_whatever_it_is(self):
        """every value of a field of a thing that it is about, or more than one"""
        word, any_, other = self.word, collections.defaultdict(dict), collections.defaultdict(dict)
        for (n, f), vals in self.seen_in.items():
            if any(isinstance(v, tuple) or v == 'self' for v in vals):
                if ranks := [set(v) for v in vals if v != 'self']:
                    common = sorted(set.intersection(*ranks))
                    other[n, says(common) if common else ''][f] = clearest({v: c for v, c in vals.items() if v != 'self'})
            elif len(vals) == self.sizes[n, f]:
                any_[n][f] = clearest(vals)
            elif len(vals) > 1:
                self.let[f'with a {word(n)} whose {word(f)} is {says(map(word, sorted(vals)), "or")}'] = clearest(vals)
        for (n, rank), fs in other.items():
            self.let[f'by someone{" in " * bool(rank)}{word(rank)} who is not the {says(map(word, sorted(fs)), "or")} of the {word(n)}'] = clearest(fs)
        for n, fs in any_.items():
            names = sorted(fs, key=lambda f: (f.count('.'), f))
            some = list(map(word, names[:MANY_WORDS])) + ([f'{len(names) - MANY_WORDS} more'] if len(names) > MANY_WORDS else [])
            self.let[self.g.say.whatever(some, word(n))] = clearest(fs)

    def lets_things_stay(self):
        """self.shown: the lines that need their case beside them. In other cases the command does change that field, so a case has to show
        when it does not"""
        self.shown = set()
        for (n, U, f), vals in self.behind.items():
            for turns in (False, True):
                if some := {v: c for v, c in vals.items() if ((U, f, v) in self.moved) == turns}:
                    what = f'with a {self.word(U)} of the {self.word(n)} whose {self.word(f)} is {says(map(self.word, sorted(some)), "or")}, which stays as it was'
                    self.let[what] = clearest(some)
                    self.shown |= {what} if turns else set()

    def lets_everywhere(self, some):
        """what holds in every case, so any case shows it"""
        g, cmd, spec = self.g, self.cmd, self.g.b
        by = spec.commands[cmd]['roles']
        if g.who and 'forbidden' not in self.stopped and not any(re.search(r'\bactor\b', r['text']) for r in spec.rules if r['cmd'] == cmd and r['kind'] == 'reject'):
            self.let['by anybody' if by else 'by anybody (it does not say who)'] = some
        for n in self.ins:                                     # an input that is named after a field, and does nothing with it
            for m, (mt, _) in self.ins.items():
                if n != m and mt['k'] == 'ref' and mt['T'] in spec.records and mt['T'] not in g.makers[cmd] \
                        and n in spec.records[mt['T']]['fields'] and (mt['T'], n) not in g.now[cmd][0] | g.now[cmd][1]:
                    self.let[f'while the {self.word(n)} of the {self.word(m)} stays as it was'] = some
        if not any(d for d, _ in self.best):
            self.let['although it changes nothing'] = some

    def examples(self):
        """(a few cases, first those that went otherwise before the story, then what shows most of what is not shown yet; what no case shows)"""
        best, does, told = self.best, [], set()
        while len(does) < EACH and (more := [k for k in best if not does or k[0] - told]):
            k = min(more, key=lambda k: (not k[1], -len(k[0] - told), best[k][0], sorted(k[0])))
            does.append(self.words(best[k]))
            told |= k[0]
        for k in self.forks:                                   # with and without a `when …` of it
            if len(does) < EACH and (case := self.words(best[k])) not in does:
                does.append(case)
        return does, set().union(*[d for d, _ in best]) - told
