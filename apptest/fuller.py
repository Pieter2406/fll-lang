#!/usr/bin/env python3
"""More tests for an app: the same commands in fuller situations.

  python3 apptest/fuller.py app.fll out/tests.json -o out/all.json [-- <the command that starts the adapter>]

The tests of `story.py` are found by a solver, one for each mistake that is planted in a rule, and it keeps every situation as small as it can. So
an app that forgets something the spec never speaks of is not seen: a secret goal whose budget the other still reads, a habit stored as
an ordinary step. This file takes those tests and fills them up by chance: other values, more things that hang under what is there or
stand beside it. It keeps a situation when all that must always hold holds in it and it shows something that no test before it did (`shows`). What must come
out is worked out from the spec by plain calculation (checker/reference.py), never by the app.
With an adapter, only situations that the app can be put in are kept. Of its answer nothing else is looked at.
The same spec and tests give the same tests again. out/all.json has the old ones too.
"""
import copy, json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play, shown
import fllc, reference
from core.patience import spread
from core.whole import page
from stories.turns import alone

TRIES = 1500                                                   # situations tried for one command, at most
WEEK = 'weekday('
QUIET = 500                                                    # and no more when so many in a row showed nothing new


def kinds(checker):
    return {T: r['fields'] for T, r in checker.s.records.items() if not r['person']}


def fields(checker):
    """the same, with the people who have something of their own (`Employee is a Person`)"""
    return {T: r['fields'] for T, r in checker.s.records.items()}


def edges(t):
    """the counts at which a limit of the spec may bite: the small settings, and one less"""
    return sorted({n for v in t.get('settings', {}).values() if type(v) is int and 0 < v <= 9 for n in (v - 1, v)})


def short(ft, v):
    """a value as far as it matters which one it is"""
    return 'none' if v is None else v if ft['k'] in ('bool', 'enum') else 'some'


class Filler:
    """one test, filled up by chance"""
    def __init__(self, checker, t, rnd):
        self.kinds, self.rnd, self.t = {T: fs for T, fs in fields(checker).items() if T in kinds(checker) or fs}, rnd, copy.deepcopy(t)
        self.given, self.ch = self.t['given'], checker
        for T in self.kinds:
            self.given.setdefault(T, {})
        self.edges = edges(t)
        self.people = sorted({p for ps in t.get('lists', {}).values() for p in ps} | {t['actor']})

    def value(self, ft, deep=0):
        rnd, k = self.rnd, ft['k']
        if ft.get('opt') and rnd.random() < 0.5:
            return None
        if k == 'bool':
            return rnd.random() < 0.5
        if k == 'enum':
            return rnd.choice(ft['vals'])
        if k == 'text':
            return f'text{rnd.randint(1, 4)}'
        if k == 'int':
            if ft.get('word') == 'count' and self.edges and rnd.random() < 0.3:
                return rnd.choice(self.edges)
            now = self.t['now']
            return {'date': now // 1440, 'moment': now}.get(ft.get('word'), 1) + rnd.randint(0, 3) * (1440 if ft.get('word') == 'moment' else 1)
        if k == 'period':                                      # near the periods that are there: before one, over it, right behind it
            near = [v for x in (*self.given.values(), {'': self.t['when']['inputs']}) for rec in x.values() for v in rec.values() if isinstance(v, dict) and 'start' in v]
            start = max(0, rnd.choice([n for v in near for n in (v['start'], v['end'])] or [self.t['now']]) + rnd.randint(-2, 2))
            return {'start': start, 'end': start + rnd.randint(0, 3)}
        if k == 'ref' and ft['T'] in self.kinds:               # (a person without what its kind has is there too: a test may be about that)
            there = list(self.given[ft['T']])
            if not there and deep < 3:
                there = [self.add(ft['T'], deep + 1)]
            if there or ft.get('opt'):
                return {'ref': rnd.choice(there)} if there else None
        elif k == 'ref' and ft['T'] == 'Person' or k == 'ref' and self.ch.s.records.get(ft['T'], {}).get('person') is not False:
            return {'ref': rnd.choice(self.people)}
        raise ValueError(f'no value for {ft}')

    def add(self, T, deep=0):
        taken = {i for things in self.given.values() for i in things} | {v['ref'] for v in self.t['when']['inputs'].values() if isinstance(v, dict) and 'ref' in v}
        if self.ch.s.records[T]['person']:                     # somebody is one person, whatever they are: person2 can be an Employee and ask for something
            taken = set(self.given[T])
        name = next(n for n in (f'{"person" if self.ch.s.records[T]["person"] else T.lower()}{k}' for k in range(1, 99)) if n not in taken)
        thing = {f: self.value(ft, deep) for f, ft in self.kinds[T].items()}
        self.given[T][name] = thing
        return name

    def change(self):
        """one step: a value of a thing or of an input is another one, or there is one thing more"""
        rnd, things = self.rnd, [(T, i) for T in self.given if self.kinds.get(T) for i in self.given[T]]
        what = rnd.random()
        if what < 0.45 and things:
            T, i = rnd.choice(things)
            f = rnd.choice(list(self.kinds[T]))
            self.given[T][i][f] = self.value(self.kinds[T][f])
        elif what < 0.6 and things:                             # one that is nearly the same: is the right one changed?
            T, i = rnd.choice(things)
            j = self.add(T)
            self.given[T][j] = {**copy.deepcopy(self.given[T][i]), **{f: self.given[T][j][f] for f in rnd.sample(list(self.kinds[T]), min(2, len(self.kinds[T])))}}
        elif what < 0.85:
            here = {T for T, _ in things}                       # mostly something that hangs under what is there
            near = [T for T, fs in self.kinds.items() if any(ft['k'] == 'ref' and ft['T'] in here for ft in fs.values())]
            self.add(rnd.choice(near or list(self.kinds)))
        else:
            types = self.ch.input_types[self.t['when']['command']]
            new = [n for n, v in self.t['when']['inputs'].items() if isinstance(v, dict) and v.get('ref') and not any(v['ref'] in th for th in self.given.values())]
            own = [n for n in self.t['when']['inputs'] if n not in new and n in types and types[n][0]['k'] != 'period']
            if own:
                n = rnd.choice(own)
                self.t['when']['inputs'][n] = self.value(types[n][0])


def held(checker, P, types):
    """does all that must always hold, hold in this situation?"""
    r = reference.Reading(checker.s, P, types)
    if any(r.inside(T, i, i) for T in checker.s.trees for i in range(len(P['state'][T]))):
        return False                                           # a thing inside itself
    return all(r.run(i['text'], {}, 'cond') for i in checker.s.invariants)


def outcome(checker, t):
    """what must come out, as a test says it: {kind: {thing: {field: value}}} of what changes, or the one reason it is refused for; None when
    this is no situation for a test"""
    try:
        _, P = shown.situation(checker, t)
        if not held(checker, P, checker.input_types[P['cmd']]):
            return None
        got = shown.as_app(checker, {**t, 'then': {}})
    except shown.CANNOT:
        return None
    if 'refused' in got:                                       # with two reasons it shows neither of them
        front, behind = checker.s.first(got['refused'])         # (or with an order in the spec: which of them comes first)
        return {'rejected': front, **({'behind': behind} if behind else {})} if len(front) == 1 else None
    out, named = {}, {v['ref'] for v in t['when']['inputs'].values() if isinstance(v, dict) and 'ref' in v}
    for T, things in got['state'].items():
        for i, rec in things.items():
            was = t['given'].get(T, {}).get(i)
            if was is None and i not in named:
                return None                                    # a thing without a name of its own: story.py has tests for those
            new = {f: v for f, v in rec.items() if was is None or not play.same(v, was.get(f))}
            if new:
                out.setdefault(T, {})[i] = new
    return {'accepted': True, 'after': out}


def under(fs, given, T, i, deep=2):
    """what hangs under a thing, and what hangs under that: a step in the goal, a turn of the step; with what is chosen in it"""
    for K, others in given.items():
        for j, o in others.items():
            for g, v in o.items():
                if fs[K][g]['k'] == 'ref' and fs[K][g]['T'] == T and v == {'ref': i}:
                    yield K, g
                    yield from ((K, g, f, o[f]) for f, ft in fs[K].items() if ft['k'] in ('bool', 'enum'))
                    if deep > 1:
                        yield from ((K, g, *way) for way in under(fs, given, K, j, deep - 1) if len(way) == 2)


def moments(checker, t):
    """(the name, the moment) of each moment that is sent"""
    types = checker.input_types[t['when']['command']]
    for n, v in t['when']['inputs'].items():
        if n in types and v is not None and (types[n][0]['k'] == 'period' or types[n][0].get('word') == 'moment'):
            yield n, v['start'] if isinstance(v, dict) else v


def shows(checker, t, then):
    """what this test shows: a value that becomes another, a field of a thing that is made, and what hangs under a thing that changes"""
    fs, things_, out = fields(checker), kinds(checker), set()
    asked = {n: (T, t['given'][T][v['ref']]) for n, v in t['when']['inputs'].items() for T in fs if isinstance(v, dict) and v.get('ref') in t['given'][T]}
    if WEEK in checker.s.text:
        out |= {('weekday', n, (m // 1440 + 3) % 7, *then.get('rejected', ())) for n, m in moments(checker, t)}
    if 'rejected' in then:                                     # and how the thing stood: a closed goal may be refused for another reason first
        return out | {('first', then['rejected'][0], r) for r in then.get('behind', ())} | {('refused', *then['rejected'], *how) for how in [()] + [(n, f, rec[f]) for n, (T, rec) in asked.items() for f, ft in fs[T].items() if ft['k'] == 'enum'
                                                                          or rec[f] in edges(t) and ft.get('word') == 'count']}
    for T, things in then['after'].items():
        for i, new in things.items():
            was = t['given'][T].get(i)
            for f, v in new.items():
                step = (T, f, short(fs[T][f], was.get(f)) if was else 'new', short(fs[T][f], v))
                out.add(step)
                if was:                                        # and one beside it that stands otherwise: is it left alone?
                    out |= {(T, 'beside', g, h) for j, o in t['given'][T].items() if j != i for g, gt in fs[T].items() if gt['k'] == 'ref' and o[g] and o[g] == was[g]
                            for h, ht in fs[T].items() if ht['k'] in ('bool', 'enum') and o[h] != was[h]}
                    out |= {(step, *way) for way in under(fs, t['given'], T, i)}
    out |= {('asks', n, f, rec[f] == {'ref': t['actor']}, *(t['actor'] in ps for ps in t.get('lists', {}).values()))        # is it their own, and what else are they?
            for n, (T, rec) in asked.items() for f, ft in fs[T].items() if ft['k'] == 'ref' and ft['T'] not in things_ and rec[f]}
    for n, v in t['when']['inputs'].items():                   # and of what is asked: which one it is about, and with what
        T, rec = asked.get(n, (None, None))
        out |= {(n, f, short(ft, rec.get(f))) for f, ft in fs[T].items()} if T else {(n, v if isinstance(v, bool) else v is None)}
    return out


def on_days(checker, t, days):
    """the same situation so many days later, all of it; None when there is no moment in it"""
    fs, inputs, found = fields(checker), checker.input_types[t['when']['command']], []

    def moved(v, ft):
        by = days * 1440 if ft['k'] == 'period' or ft.get('word') == 'moment' else days if ft.get('word') == 'date' else 0
        if not by or v is None:
            return v
        found.append(v)
        return {k: x + by for k, x in v.items()} if ft['k'] == 'period' else v + by

    def things(state):
        return {T: {i: {f: moved(v, fs[T][f]) for f, v in rec.items()} for i, rec in its.items()} for T, its in state.items()}
    new = {**t, 'given': things(t['given']), 'now': t['now'] + days * 1440,
           'when': {**t['when'], 'inputs': {n: moved(v, inputs[n][0]) if n in inputs else v for n, v in t['when']['inputs'].items()}}}
    if 'after' in t['then']:
        new['then'] = {**t['then'], 'after': things(t['then']['after'])}
    return new if found else None


def each_day(checker, t):
    """[(the same situation on another day of the week, what it shows)]: when the day alone makes the difference, each day and what comes of it is something to show,
    also when a test that is wrong for its hour shows the same reason on that day"""
    days = [(n, day, outcome(checker, day)) for n in range(7) if (day := on_days(checker, t, n))]
    said = [None if then is None else (*then.get('rejected', ()),) for _, _, then in days]
    decides = len(set(said) - {None}) > 1
    return [(day, {('the day alone', n, (m // 1440 + 3) % 7, *r) for n, m in moments(checker, day)} if decides and r is not None else set())
            for (_, day, _), r in zip(days, said)]


def by_whom(t):
    """the same situation with somebody else who asks, and with who asks put on each list of people or taken off it: may this one do it?"""
    there = {v['ref'] for things in t['given'].values() for rec in things.values() for v in rec.values() if isinstance(v, dict) and str(v.get('ref')).startswith('person')}
    for who in sorted({t['actor'], 'person1', 'person2'} | there):
        lists = t.get('lists', {})
        for name in [None, *lists]:
            new = {**t, 'actor': who, 'lists': {n: sorted({*ps} ^ {who}) if n == name else ps for n, ps in lists.items()}}
            if new['actor'] != t['actor'] or name:
                yield copy.deepcopy(new)


def each_choice(checker, t):
    """the same situation with each other choice that stands in it, such as every kind of condition: by chance alone some never come. Of what is asked too, and
    then also with nothing said that may be left out, and with the one who asks wherever a person may be named"""
    fs, types = fields(checker), checker.input_types[t['when']['command']]
    asked = {n: types[n][0] for n in t['when']['inputs'] if n in types}
    for at, ft in [((T, i, f), ft) for T, things in t['given'].items() for i in things for f, ft in fs[T].items()] + [((n,), ft) for n, ft in asked.items()]:
        for other in ft['vals'] if ft['k'] == 'enum' else ():
            full = copy.deepcopy(t)
            place = full['when']['inputs'] if len(at) == 1 else full['given'][at[0]][at[1]]
            if place[at[-1]] == other:
                continue
            place[at[-1]] = other
            yield full
            left_out = {n: None for n, a in asked.items() if a.get('opt')}
            me = {n: {'ref': t['actor']} for n, a in asked.items() if a['k'] == 'ref' and a['T'] not in fs}
            for said in ({**left_out}, {**left_out, **me}) if len(at) == 1 else ():
                more = copy.deepcopy(full)
                more['when']['inputs'].update(said)
                yield more


def switched(checker, t):
    """[(the same situation with a switch of `fll toggles` the other way, or with all of them on, what it shows)]: also an action that a toggle does not
    speak of must do the same as before, whatever is on"""
    on = {n: v for n, v in t.get('settings', {}).items() if n.startswith('toggle_') and v in (0, 1)}
    out = []
    for mix in [{**on, n: 1 - v} for n, v in on.items()] + [dict.fromkeys(on, 1)] * (len(on) > 1):
        new = {**copy.deepcopy(t), 'settings': {**t['settings'], **mix}}
        then = outcome(checker, new)
        if then:
            out.append((new, {('with', ' and '.join(sorted(n for n in mix if mix[n])) or 'every toggle off', *then.get('rejected', ('it is done',)))}))
    return out


def by_chance(checker, t, rnd):
    """one to four steps away from this test; None when a step cannot be made"""
    filler = Filler(checker, t, rnd)
    try:
        for _ in range(rnd.randint(1, 4)):
            filler.change()
    except ValueError:
        return None
    return filler.t


def _command(piece):
    """the fuller tests of one command"""
    text, cmd, tests, command = piece
    checker = fllc.check_text(alone(text, cmd), keep=True, light=True)[1]
    seeds = [t for t in tests if not t['id'].endswith('-id')]  # one that makes a thing without a name of its own counts too: what is refused close to it can be told
    seeds = [{**t, 'given': {T: things for T, things in t['given'].items() if T in checker.s.records}} for t in seeds]
    if not any(t['then'].get('accepted') for t in seeds):
        return []
    adapter = play.Adapter(command) if command else None
    if adapter and cmd not in adapter.hello['commands']:
        adapter.close()
        return []
    can = lambda t: not adapter or 'cannot' not in adapter.ask({'play': {k: t[k] for k in play.SHOWN if k in t}})
    seen, out, quiet, rnd = set(), [], 0, random.Random(cmd)
    for t in seeds:
        full = Filler(checker, t, rnd).t
        if (then := outcome(checker, full)) is not None and can(full):
            seen |= shows(checker, full, then)
    chosen = [(full, set()) for t in seeds for full in (*each_choice(checker, t), *by_whom(t))]
    if WEEK in text:                                           # a rule may hold on one day of the week and not on another
        chosen += [x for t in seeds for x in each_day(checker, t)]
    chosen += [x for t in seeds for x in switched(checker, t)]
    seeds = [t for t in seeds if t['then'].get('accepted')]
    for n in range(len(chosen) + TRIES):
        if quiet > QUIET:
            break
        quiet, more = quiet + 1, set()
        if n < len(chosen):
            (t, more), quiet = chosen[n], 0
        elif (t := by_chance(checker, rnd.choice(seeds + [t for t in out if 'accepted' in t['then']]), rnd)) is None:
            continue
        if sum(map(len, t['given'].values())) > 9 or (then := outcome(checker, t)) is None:
            continue
        if not (new := (shows(checker, t, then) | more) - seen) or not can(t):
            continue
        seen |= new
        quiet = 0
        first = min(new, key=str)
        out.append({**t, 'id': f'{cmd}-full-{len(out) + 1}', 'about': 'a fuller situation: ' + ' '.join(map(str, first)).replace("'", ''),
                    'then': then})
    if adapter:
        adapter.close()
    return out


def of(text, tests, command=None):
    by = {}
    for t in tests:
        by.setdefault(t['when']['command'], []).append(t)
    pieces = [(text, cmd, its, command) for cmd, its in by.items()]
    return [t for ts in spread('looking for fuller situations, by command', _command, pieces) for t in ts]


def main():
    args = sys.argv[1:]
    command = args[args.index('--') + 1:] if '--' in args else None
    ours = args[:args.index('--')] if '--' in args else args
    if len(ours) != 4 or ours[2] != '-o':
        play.cannot(__doc__)
    with open(ours[1], encoding='utf-8') as f:
        tests = json.load(f)
    more = of(fllc.read_spec(ours[0]), tests, command)
    page(ours[3], json.dumps(tests + more, ensure_ascii=False))
    print(f'{len(tests)} tests, and {len(more)} in fuller situations: {ours[3]}')


if __name__ == '__main__':
    main()
