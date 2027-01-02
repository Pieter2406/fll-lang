"""Which rules do the tests show that an app passed?

A rule counts as tested only when an app that breaks it fails a test that this app passed. So every rule is broken on purpose, in the
spec and not in the code (checker/mistakes.py: the rule forgotten, a part of it forgotten, `<` for `≤`). The spec with that mistake is
then played as if it were the app, seen the way this app is seen: with one reason at a time if the app gives one, and without
the fields that the app does not show. That needs nothing of the language the app is written in.

  of(spec file, what play.play gave, one, words) -> [{"rule", "command", "is", "why", "mistakes", "noticed"}]

`is`: tested      the rule forgotten fails a test that the app passed, and so does every other mistake in it that these tests can show
      partly      the rule forgotten does, but a mistake in a part of it only shows in a test that was not passed
      otherwise   every test of it that was played came out otherwise: the app breaks the rule, or something else in that test
      no proof    the tests that show it could not be played on this app
      at the door it says who may use the app at all, which an app looks at before its rules run: the front door shows it
      no test     none of the tests shows it
      not built   the app does not have the command
"""
import collections, datetime, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'checker'), os.path.join(HERE, '..', 'loop')]
import cases, fllc, mistakes, reader, reference
from core import order as order_of
from core.patience import spread
from stories.turns import alone
import play

CANNOT = (ValueError, KeyError, TypeError, AttributeError, IndexError, StopIteration, reference.Skip, reference.Wrong, reference.Full, fllc.SpecError)


def knows(path):
    """the names of all that this spec speaks of doing or asking: its commands and queries"""
    spec = fllc.Spec(fllc.read_spec(path))
    return sorted({*spec.commands, *(reader.query(q)[0] for q in spec.queries)})


def numbers(path):
    """{setting: its number in the spec}, as a test writes it: a time in minutes"""
    return {n: d['default'] for n, d in fllc.Spec(fllc.read_spec(path)).settings.items()}


PUT = re.compile(r'refused, and yet (?P<T>.+) (?P<i>\S+?)(?:\.(?P<f>\w+) is .*, must be .*| is not there)$', re.S)


def unheld(path, played):
    """[what to say when the app refused, as it should, and then did not hold what the test had put there], and what can be behind it"""
    spec, out = fllc.Spec(fllc.read_spec(path)), {}
    for t, how, said, *_ in played:
        if how == 'otherwise' and (m := PUT.match(said or '')):
            out.setdefault((m['T'], m['f']), []).append(t['given'].get(m['T'], {}).get(m['i'], {}).get(m['f']))
    lines = []
    for (T, f), was in out.items():
        kind = spec.records.get(T, {}).get('fields', {}).get(f, {})
        v = next((v for v in was if v is not None), None)
        seen = f', such as {(datetime.date(1970, 1, 1) + datetime.timedelta(days=v)).isoformat()} (the day {v})' if kind.get('word') == 'date' and isinstance(v, int) else ''
        lines.append(f'{T}{"." + f if f else ""}: the app said no, as it should, and after that does not hold what the test had put there{seen} ({len(was)} tests)')
    return lines + ['  What can be behind it, and look in this order:',
                    '  1. the app changes it before it says no: then the app is wrong, for a refusal changes nothing',
                    '  2. the adapter does not put it there, or does not read it back',
                    '  3. your app can never hold it: then the spec lacks a guarantee. Say under `invariants` what always holds, such as `every Team t: t.deputy is not none or t.deputy_from is none`,',
                    '     and the tests stop making it (fll guide existing)'] * bool(lines)


def whole(path):
    """the text of a spec without mistakes. With one in it, nothing can be worked out of the rule that it stands in, and its tests would prove nothing"""
    text = fllc.read_spec(path)
    if wrong := [m for level, _, m in fllc.check_text(text, keep=True, light=True, path=path)[0].findings if level == 'error']:
        play.cannot(f'✗ {path} is not right yet, so first: fll check {path}\n  {wrong[0]}')
    return text


def situation(checker, t, asks=True):
    """the situation of a test, as the plain calculation takes it: (the case, the situation). asks=False: only what is there, and nothing is asked"""
    st = {'command': t['when']['command'], 'inputs': t['when']['inputs']}
    lists = {n: ps for n, ps in t.get('lists', {}).items() if re.search(rf'\bin {n}\b', checker.s.text)}      # (a list that only other commands look at)
    c = cases.Case(checker, {'name': t['id'], 'given': t['given'], 'now': t['now'], 'actor': t['actor'], 'lists': lists,
                             'functions': t.get('functions', {}), 'steps': [st]})
    return c, {'cmd': st['command'], 'state': c.state, 'inputs': c.inputs(st) if asks else {}, 'now': t['now'], 'lists': c.lists, 'opaque': c.opaque,
               'actor': {'el': 'Person', 'i': c.names['Person', t['actor']][1]}, 'first_free': True, 'strangers': True, 'texts': c.texts,
               'kept': {T: {i for (kind, _), (_, i) in c.names.items() if kind == c.sort(T) and not c.state[T][i]['exists']} for T in c.s.records},
               'lazy': True, 'sizes': {}, 'settings': t.get('settings', {})}


def as_app(checker, t):
    """what a spec does in the situation of a test, told as an adapter tells it"""
    c, P = situation(checker, t)
    made = {T: [i for i in things if i in t['then'].get('new', [])] for T, things in t['then'].get('after', {}).items()}
    types = checker.input_types[P['cmd']]
    if why := reference.reasons(checker.s, types, P):
        return {'refused': why}
    done = reference.worked_out(checker.s, types, P)
    c.state = done.post
    seen = lambda T, i, rec, f: None if f in done.unset.get((T, i), ()) else c.seen(T, rec, f)       # an app that forgets a field leaves it empty
    name = {(kind, i): n for (kind, n), (_, i) in c.names.items()}
    return {'state': {T: {name.get((c.sort(T), i), f'made {T} {i}'): {f: seen(T, i, rec, f) for f in c.s.records[T]['fields']}
                          for i, rec in enumerate(recs) if rec['exists']} for T, recs in c.state.items()},
            'events': {'unseen': 'plain calculation does not say what is sent'}, 'made': made}


def as_seen(got, answer):
    """the outcome of the spec with the fields left out that the app does not show"""
    if 'refused' in got or 'state' not in (answer or {}):
        return got
    state = {}
    for T, things in got['state'].items():
        seen = answer['state'].get(T, {})
        state[T] = seen if play.unseen(seen) else {i: {f: seen.get(i, {}).get(f) if play.unseen(seen.get(i, {}).get(f)) else v for f, v in rec.items()}
                                                   for i, rec in things.items()}
    return {**got, 'state': state}


def notices(checker, t, answer, one, words):
    """would an app with this mistake fail the test? None when that cannot be worked out"""
    try:
        got = as_seen(as_app(checker, t), answer)
    except CANNOT:
        return None
    if 'refused' in got and one and 'rejected' in t['then']:   # it gives one of its reasons, and any of them may do
        may = {*t['then']['rejected'], *t['then'].get('or_also', [])}
        word_of = lambda r: [w for w, means in words.items() if r in means] or [r]
        return not any({*words.get(w, [w])} & may for r in checker.s.first(got['refused'])[0] for w in word_of(r))
    if 'refused' in got and one:
        got = {**got, 'refused': checker.s.first(got['refused'])[0][:1]}
    return play.judge(t, got)[0] is not None


def order(path, played, one):
    """[what the tests say about which refusal comes first when more than one holds]"""
    spec = fllc.Spec(fllc.read_spec(path))
    if not one or not any(len({r['reason'] for r in spec.rules if r['cmd'] == c and r['kind'] == 'reject'}) > 1 for c in spec.commands):
        return []
    if not spec.refusals:
        return ['Which refusal comes first when several hold is not in the spec, so it is not tested either. Does it matter to who calls? Then write a section `refusals` (fll guide language)']
    seen = {(t['when']['command'], a, b) for t, how, *_ in played if how == 'passed' and len(t['then'].get('rejected', [])) == 1 for a in t['then']['rejected'] for b in t['then'].get('behind', [])}
    built = {t['when']['command'] for t, how, *_ in played if how != 'not built'}
    pairs = [(c, *pair) for c in spec.commands if c in built for pair in order_of.pairs(spec, c)]
    left = collections.defaultdict(list)
    for c, a, b in pairs:
        if (c, a, b) not in seen:
            left[c].append(f'{a} before {b}')
    return [f'Which refusal comes first: {sum(p in seen for p in pairs)} of {len(pairs)} times that one goes before another are shown by a test'] \
        + ['  not shown, because both never hold at once or no test was found: ' + '; '.join(f'{c}: {", ".join(x[:4])}{f" and {len(x) - 4} more" * (len(x) > 4)}' for c, x in left.items())] * bool(left)


def _command(piece):
    """[{rule, command, is, …}] of one command. played: [(test, how, answer)] of it"""
    text, cmd, played, one, words = piece
    own, out = alone(text, cmd), []
    build = any(how != 'not built' for _, how, _ in played)
    base = fllc.check_text(own, keep=True, light=True)[1]
    sure = [(t, how, answer) for t, how, answer in played if notices(base, t, None, False, {}) is False]    # both readings of the spec agree on it
    kinds = {r['id']: r for r in fllc.Spec(own).rules if r['cmd'] == cmd}
    for rule, its in {**mistakes.in_rules(own, cmd), **mistakes.in_roles(own, cmd)}.items():
        seen, left = 0, []                                     # per mistake: which kinds of test show it
        by = {}
        for what, bent in its:
            try:
                wrong = fllc.check_text(bent, keep=True, light=True)[1] if bent else None
            except fllc.SpecError:
                wrong = None
            if wrong is None or not build:
                by[what] = set()
                continue
            wrong.input_types.setdefault(cmd, base.input_types.get(cmd))       # without its rule nothing says what kind of thing an input is
            by[what] = {how for t, how, answer in sure if ('passed' not in by.get(what, ())) and notices(wrong, t, answer if how == 'passed' else None, one, words)}
        gone = by.get(f'{rule} forgotten', set())
        seen = sum('passed' in hows for hows in by.values())
        left = [w for w, hows in by.items() if hows and 'passed' not in hows]
        is_ = 'not built' if not build else 'tested' if 'passed' in gone and not left else 'partly' if 'passed' in gone else \
            'otherwise' if 'otherwise' in gone else \
            'at the door' if rule == 'by' and one else 'no proof' if 'cannot' in gone else 'no test'
        why = f'{"; ".join(left)}' if is_ == 'partly' else 'it only sends something, and that is not worked out here' \
            if is_ == 'no test' and 'emits' in str(kinds.get(rule, {}).get('then') or kinds.get(rule, {}).get('text', '')) else None
        out.append({'rule': rule, 'command': cmd, 'is': is_, 'mistakes': len(by), 'noticed': seen, **({'why': why} if why else {})})
    return out


def of(path, played, one, words):
    text = fllc.read_spec(path)
    by = {}
    for t, how, _, _, answer in played:
        by.setdefault(t['when']['command'], []).append((t, how, answer))
    pieces = [(text, cmd, its, one, words) for cmd, its in by.items()]
    return [r for rs in spread('looking which rules the tests show, by command', _command, pieces) for r in rs]
