"""The same tests again, with their things in other places.

A test has one or two things of a kind, and they always come first. So an app that is right for the first thing of a list and wrong for the
third passes. `play.py` therefore plays every test again: with its things the other way round, with one, two and three
others of each kind before them, and with those others behind them. The others are made by chance and change nothing: by plain calculation (checker/reference.py) the same comes out,
for the same reasons. What an adapter gets first in `given` is what it lays down first; it needs nothing new.
And once with every moment a year of whole weeks later: the moments of a test are often on the first day there is, where a time of day and a moment
are the same number. An app that mixes them up passes there.

  kept(text, tests, command) -> for each test up to three of these situations, as tests to keep: with the most others before it, behind it, and later
  again(text, played, command) -> ({test id: what the app does otherwise in another place}, how many were played)
"""
import random
import fuller, play, shown
import fllc
from core.patience import spread
from stories.turns import alone

FRONT = 3                                                      # so many others stand before the things of the test, at most
LATER = 56 * 7                                                 # days: whole weeks, so a weekday stays that weekday
TRIES = 12                                                     # others that are tried for one place


def comes_out(checker, t, others=()):
    """what comes out by plain calculation, told without the others; None when it cannot be told, or when it changes one of them"""
    try:
        if not fuller.held(checker, shown.situation(checker, t)[1], checker.input_types[t['when']['command']]):
            return None
        got = shown.as_app(checker, {**t, 'then': {}})
    except shown.CANNOT:
        return None
    if 'refused' in got:
        return sorted(got['refused'])
    out = {}
    for T, things in got['state'].items():
        made = []
        for i, rec in things.items():
            if (T, i) in others:
                if not play.same(rec, t['given'][T][i]):
                    return None
            elif i.startswith('made '):
                made.append(rec)
            else:
                out[f'{T} {i}'] = rec
        if made:
            out[f'{T} made'] = made
    gone = any(i not in got['state'].get(T, {}) for T, i in others)
    return None if gone else out


def later(checker, t):
    """the same test LATER days later, with what must come out; None when it has no moment, or when plain calculation does not give the same"""
    s, inputs, found = checker.s, checker.input_types[t['when']['command']], []

    def moved(v, ft):
        by = LATER * 1440 if ft['k'] == 'period' or ft.get('word') == 'moment' else LATER if ft.get('word') == 'date' else 0
        if not by or v is None:
            return v
        found.append(v)
        return {k: x + by for k, x in v.items()} if ft['k'] == 'period' else v + by

    def things(state):
        return {T: {i: {f: moved(v, s.records[T]['fields'][f]) for f, v in rec.items()} for i, rec in its.items()} for T, its in state.items()}
    if t.get('functions') or any(type(v) is int or isinstance(v, dict) and 'start' in v for e in t['then'].get('events') or [] for v in e.get('with', {}).values()):
        return None                                            # which of these numbers is a moment is not known here
    new = {**t, 'given': things(t['given']), 'now': t['now'] + LATER * 1440,
           'when': {**t['when'], 'inputs': {n: moved(v, inputs[n][0]) for n, v in t['when']['inputs'].items()}}}
    if 'after' in t['then']:
        new['then'] = {**t['then'], 'after': things(t['then']['after'])}
    try:
        if not found or not fuller.held(checker, shown.situation(checker, new)[1], inputs) or play.judge(new, shown.as_app(checker, new))[0]:
            return None
    except shown.CANNOT:
        return None
    return new


def elsewhere(checker, t, can):
    """the situations of a test with its things in other places: [(what is otherwise, given)]"""
    out, right = [], comes_out(checker, t)
    if right is None:
        return out
    turned = {T: dict(reversed(things.items())) for T, things in t['given'].items()}
    if any(len(things) > 1 for things in turned.values()):
        out.append(('the other way round', turned))
    kinds = fuller.kinds(checker)
    about = [T for T in kinds if t['given'].get(T) or any(ft.get('T') == T for ft, _ in checker.input_types[t['when']['command']].values())]
    now, others, rnd = t, set(), random.Random(t['id'])
    for n in range(1, FRONT + 1):
        for T in about:
            for _ in range(TRIES):
                filler = fuller.Filler(checker, now, rnd)
                try:
                    i = filler.add(T)
                except ValueError:
                    break
                if sum(map(len, filler.given.values())) != sum(map(len, now['given'].values())) + 1:
                    continue                                   # it needed another new thing: that one gets its own turn
                given = {K: things for K, things in filler.given.items() if things or K in t['given']}
                given[T] = {i: given[T].pop(i), **given[T]}
                new = {**now, 'given': given}
                if comes_out(checker, new, others | {(T, i)}) == right and can(new):
                    now, others = new, others | {(T, i)}
                    break
        if others and (not out or now["given"] is not out[-1][1]):
            out.append((f'with {len(others)} others before them', now['given']))
    if others:
        behind = {T: {**{i: rec for i, rec in things.items() if (T, i) not in others}, **things} for T, things in now['given'].items()}
        out.append((f'with {len(others)} others behind them', behind))
    return out


def _command(piece):
    text, cmd, tests, command = piece
    checker, adapter = fllc.check_text(alone(text, cmd), keep=True, light=True)[1], play.Adapter(command)
    wrong, n, made, one = {}, 0, [], adapter.hello['reasons'] == 'one'
    ask = lambda t: adapter.ask({'play': {k: t[k] for k in play.SHOWN if k in t}})
    try:
        for t in tests:
            own = {**t, 'given': {T: things for T, things in t['given'].items() if T in checker.s.records}}
            can = lambda x: 'cannot' not in ask(x)
            there = [(how, {**own, 'given': given}) for how, given in elsewhere(checker, own, can)]
            if after := later(checker, own):
                there.append((f'{LATER} days later', after))
            most = [n for n, (how, _) in enumerate(there) if 'before' in how][-1:]
            made += [{**x, 'id': f'{t["id"]}-{n + 1}', 'about': f'{t["about"]}, {how}', 'place': True} for n, (how, x) in enumerate(there)
                     if n in most or how.endswith(('behind them', 'later'))]
            for how, there in there:
                answer = ask(there)
                if 'cannot' in answer:
                    continue
                n += 1
                if (said := play.judge(there, answer, one, adapter.words)[0]) and t['id'] not in wrong:
                    wrong[t['id']] = f'{how}: {said}'
    finally:
        adapter.close()
    return wrong, n, made


def again(text, played, command):
    """plays the tests that the app passed again, in other places"""
    got = _places(text, [t for t, how, *_ in played if how == 'passed'], command)
    return {i: said for wrong, *_ in got for i, said in wrong.items()}, sum(n for _, n, _ in got)


def kept(text, tests, command):
    return [t for *_, made in _places(text, tests, command) for t in made]


def _places(text, tests, command):
    by = {}
    for t in tests:
        by.setdefault(t['when']['command'], []).append(t)
    pieces = [(text, cmd, its[k:k + 40], command) for cmd, its in by.items() for k in range(0, len(its), 40)]
    return spread('playing the tests in other places', _command, pieces)
