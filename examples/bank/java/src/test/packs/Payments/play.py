#!/usr/bin/env python3
"""Plays the tests that come from a spec on a real app, in whatever language it is written, and says which rules they show.

  python3 apptest/play.py app.fll [tests.json] [-o report.json] [--once] -- <the command that starts the adapter>

Without tests.json it makes the tests first: of every command that the adapter knows, also in fuller situations (fuller.py). That is the
part that takes long; --keep tests.json writes them down for the next time.

Every test that passes is played again with its things in other places (places.py); --once leaves that out.

The app gets an adapter: a small program in the app's own language. The two talk in lines of JSON, as README.md says. The adapter
never sees what must come out. This file compares, so what counts as right stands in one place for every app.
Ends with 1 when the app does something else than the spec in a test or when no test could be played, and with 2 when the tests could not be played.
"""
import collections, itertools, json, os, subprocess, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

STEPS = 20000              # so often a new thing gets a name, at most, before it is sure enough that no way fits
SHOWN = ('given', 'now', 'actor', 'settings', 'lists', 'functions', 'when')     # what an adapter gets of a test: not `then`, nor what it is about


def cannot(text):
    """end here: this could not do its work. 2, for 1 says that the app is wrong"""
    print(text, file=sys.stderr)
    sys.exit(2)


class Broken(Exception):
    """the adapter does not keep to the agreement: nothing it says can count"""


class Adapter:
    """the running adapter of one app"""
    def __init__(self, command, patience=60):
        self.err, self.patience, self.late = tempfile.TemporaryFile('w+', encoding='utf-8', errors='replace'), patience, False       # patience: seconds for one answer
        try:
            self.p = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err, text=True, encoding='utf-8')
        except OSError as e:
            self.err.close()
            raise Broken(f'the adapter does not start ({" ".join(command)}): {e.strerror}') from None
        try:
            self.hello = self.ask({'hello': 1})
        except Broken:
            self.close()
            raise
        odd = set(self.hello) - {'commands', 'reasons', 'words', 'doors', 'settings'}
        if odd or not doors_right(self.hello.get('doors', {})) or not isinstance(self.hello.get('commands'), list) or self.hello.get('reasons') not in ('all', 'one') \
                or not numbers_right(self.hello.get('settings')):
            self.close()
            raise Broken(no_number(self.hello.get('settings')) or f'hello is answered with {json.dumps(self.hello)[:300]}')
        self.words = self.hello.get('words', {})

    def stop(self):
        self.late = True
        self.p.kill()

    def rest(self):
        """what else it says, such as the other lines of a message that it cannot start"""
        end = threading.Timer(1, self.p.kill)
        end.start()
        try:
            return self.p.stdout.read(4000)
        finally:
            end.cancel()
            end.join()

    def ask(self, what):
        late = threading.Timer(self.patience, self.stop)
        late.start()
        try:
            self.p.stdin.write(json.dumps(what, ensure_ascii=False) + '\n')
            self.p.stdin.flush()
            line = self.p.stdout.readline()
        except BrokenPipeError:
            line = ''
        finally:
            late.cancel()
            late.join()                                        # no thread is left: what comes next may fork
        if not line:
            self.p.wait(timeout=20)
            if self.late:
                raise Broken(f'no answer after {self.patience} seconds')
            self.err.seek(0)
            raise Broken('the adapter stopped: ' + ends_of(self.err.read()))
        try:
            got = json.loads(line)
        except ValueError:
            raise Broken(f'the adapter says something that is no JSON: {(line + self.rest())[:900].strip()}') from None
        if not isinstance(got, dict):
            raise Broken(f'an answer is an object, not {line[:200].strip()}')
        return got

    def close(self):
        try:
            self.p.stdin.close()
        except BrokenPipeError:
            pass
        try:
            self.p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait()
        self.p.stdout.close()
        self.err.close()


def ends_of(said, first=900, last=600):
    """what a program wrote when it broke off. One language says what went wrong in its first line and another in its last, so of a long text both ends are shown"""
    said = said.strip()
    return said if len(said) <= first + last else f'{said[:first].rstrip()}\n  … {len(said) - first - last} characters more …\n{said[-last:].lstrip()}'


def doors_right(doors):
    """{what the app calls it: a command or a query of the spec, a few of them, None when nobody knows, or {'apart': why}}"""
    names = lambda d: bool(d) and (isinstance(d, str) or isinstance(d, list) and all(isinstance(x, str) and x for x in d))
    return isinstance(doors, dict) and all(d is None or names(d) or isinstance(d, dict) and set(d) == {'apart'} and isinstance(d['apart'], str) and d['apart'].strip() for d in doors.values())


def numbers_right(told):
    """{setting: the number that the app runs with}; None: it does not tell"""
    return told is None or isinstance(told, dict) and all(type(v) is int for v in told.values())


def no_number(told):
    """what is wrong with the settings that an adapter tells"""
    if numbers_right(told):
        return ''
    odd = next((f'`{n}` of its settings is {json.dumps(v)}' for n, v in told.items() if type(v) is not int), '') if isinstance(told, dict) else f'its settings are {json.dumps(told)[:200]}'
    return f'the adapter answers hello, and {odd}. Each is a name and a whole number: money in cents, a time in minutes after midnight, 03-31 as 331. Leave a list out'


def other_numbers(spec, hello, who='spec'):
    """[where the app runs with another number than the spec says]. A test gives the app numbers of its own, so no test notices that. spec: {setting: its number}"""
    told = hello.get('settings') or {}
    return [f'{n}: the app runs with {v}, and the {who} says {spec[n]}' if n in spec else f'{n}: the adapter tells of this setting, and the {who} has none' for n, v in sorted(told.items()) if spec.get(n) != v]


def told_of_numbers(spec, hello, who='spec'):
    """what is said of it at the end"""
    if not spec:
        return []
    if left := sorted(set(spec) - set(hello.get('settings') or {})):
        return [f'Not known whether the app runs with the numbers of the {who} ({", ".join(left)}): the tests give it numbers of their own, and the adapter does not tell its `settings` (fll guide app)']
    return [f'{len(spec)} settings: {len(spec) - len(other_numbers(spec, hello))} as the {who} says']


def unspoken(doors, knows=None):
    """[what the app can do, and no spec speaks of]. knows: the commands and queries of the spec; without it a name of one is believed"""
    out = []
    for door, to in sorted(doors.items()):
        if to is None:
            out.append(f'{door}: the app can do this, and the spec does not speak of it')
        elif not isinstance(to, dict) and knows is not None and (odd := [x for x in ([to] if isinstance(to, str) else to) if x not in knows]):
            out.append(f'{door}: the adapter says that this is {" and ".join(odd)}, and the spec has no such command or query')
    return out


def same(a, b):
    """two values: yes is not 1, and a field that is left out is empty"""
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def unseen(v):
    """the app does not keep this value, or not here: {"unseen": why}"""
    return isinstance(v, dict) and set(v) == {'unseen'}


def renamed(v, names):
    if isinstance(v, dict):
        return {k: names.get(x, x) if k == 'ref' and isinstance(x, str) else renamed(x, names) for k, x in v.items()}
    return [renamed(x, names) for x in v] if isinstance(v, list) else v


def refusal(then, answer, one, words):
    """None when the app may refuse so, else what is wrong"""
    said = answer['refused']
    if not said:
        return 'refused without a reason'
    if 'rejected' not in then:
        return f'refused as {", ".join(said)}, must be accepted'
    sure, may, meant = set(then['rejected']), set(then['rejected']) | set(then.get('or_also', [])), []
    for r in said:
        means = set(words.get(r, [r]))
        if not means & may and (one or not means & set(then.get('behind', []))):      # who gives all reasons, gives those behind the first as well
            return f'refused as {r}, must be {" or ".join(sorted(sure))}'
        meant.append(means)
    if not one and (left := sorted(r for r in sure if not any(r in m for m in meant))):
        return f'not refused as {", ".join(left)}'
    return None


def differences(given, then, state, names):
    """(what is otherwise, the fields that the app does not show although this test is about them). names: what the app calls the things it named itself"""
    after = {T: {names.get(i, i): renamed(rec, names) for i, rec in things.items()} for T, things in then.get('after', {}).items()}
    free = {f'{T} {names.get(rest.split(".")[0], rest.split(".")[0])}.{rest.split(".", 1)[1]}' for T, rest in (x.split(' ', 1) for x in then.get('open', []))}
    wrong, hidden = [], []
    for T in sorted({*given, *after, *state}):
        was, must, now = given.get(T, {}), after.get(T, {}), state.get(T, {})
        if unseen(now):                                        # the app has no such things at all
            hidden += [f'{T} {i}.{f}' for i, rec in must.items() for f in rec]
            continue
        for i in sorted({*was, *must, *now}):
            if i not in now:
                wrong.append(f'{T} {i} is not there')
            elif i not in was and i not in must:
                wrong.append(f'{T} {i} should not be made')
            else:
                want = {**was.get(i, {}), **must.get(i, {})}
                for f in sorted({*want, *now[i]}):
                    v, place = now[i].get(f), f'{T} {i}.{f}'
                    if unseen(v):
                        hidden += [place] * (f in must.get(i, {}))
                    elif place not in free and not same(v, want.get(f)):
                        wrong.append(f'{place} is {json.dumps(v, ensure_ascii=False)}, must be {json.dumps(want.get(f), ensure_ascii=False)}')
    return wrong, hidden


def about(v):
    """the things that a value names"""
    if isinstance(v, dict):
        return set().union(*({x} if k == 'ref' and isinstance(x, str) else about(x) for k, x in v.items()))
    return set().union(*map(about, v)) if isinstance(v, list) else set()


def which(given, then, state, sent=()):
    """what the app may have called the things that it names itself, as {name in the test: name in the app}, one way after the other.
    A thing can only be one of its kind that says the same, and of which the same is sent, so a few hundred new things take no longer than
    two. First those that fit wholly; when nothing does, one way that is as near as it gets, to tell what is otherwise"""
    after = then.get('after', {})
    kind = {i: next((T for T in after if i in after[T]), None) for i in then.get('new', [])}
    made = [i for i in kind if not unseen(state.get(kind[i], {}))]              # of a kind the app does not keep there is nothing to find
    own = {T: [i for i in things if i not in given.get(T, {}) and i not in after.get(T, {})] for T, things in state.items() if not unseen(things)}
    free = {tuple(x.split(' ', 1)[1].split('.', 1)) for x in then.get('open', [])}
    fields = lambda i: after[kind[i]][i] if kind[i] else {}

    def fits(i, o, may):
        """can the app's o be the test's i, when each other new thing can be one of `may`?"""
        rec = state[kind[i]][o]
        for f in {*fields(i), *rec}:
            if (i, f) not in free and not unseen(rec.get(f)) and not like(fields(i).get(f), rec.get(f), may):
                return False
        return True

    def like(want, has, may):
        if isinstance(want, dict) and isinstance(want.get('ref'), str) and want['ref'] in may:
            return isinstance(has, dict) and {**want, 'ref': None} == {**has, 'ref': None} and has.get('ref') in may[want['ref']]
        if isinstance(want, list) and isinstance(has, list):
            return len(want) == len(has) and all(like(a, b, may) for a, b in zip(want, has))
        return same(want, has)

    def told(may, whole):
        """is what must be sent of the things in `whole` among what is sent, and as often?"""
        asked = [(m, [e for e in sent if e['event'] == m['event'] and all(like(v, (e.get('with') or {}).get(a), may) for a, v in m.get('with', {}).items())])
                 for m, about in tells if about <= whole]
        return all(len(there) >= sum(there == more for _, more in asked) for _, there in asked)

    tells = [(m, about(m) & set(made)) for m in then.get('events', [])] if isinstance(sent, list) else []
    named = set().union(*(a for _, a in tells))
    may = {i: list(own.get(kind[i], [])) for i in made}
    while True:                                                # what one thing can be says what the things that point to it can be
        less = {i: [o for o in may[i] if fits(i, o, may)] for i in made}
        if less == may:
            break
        may = less

    def ways(left, got, steps, events=True):
        if not left:
            yield got
            return
        i = min(left, key=lambda i: (i not in named, len(may[i])))
        for o in may[i]:
            if o in got.values():
                continue
            if next(steps, None) is None:
                return
            now = {**may, **{k: [v] for k, v in got.items()}, i: [o]}
            if all(fits(j, p, now) for j, p in [*got.items(), (i, o)]) and (not events or i not in named or told(now, {*got, i})):
                yield from ways([j for j in left if j != i], {**got, i: o}, steps, events)

    found = False
    for names in itertools.chain(ways(made, {}, iter(range(STEPS))), itertools.islice(ways(made, {}, iter(range(STEPS)), False), 1)):
        found = True
        yield names
    if not found:
        got = {}
        for i in sorted(made, key=lambda i: len(may[i]) or len(made) + 1):      # those that fit somewhere first
            left = [o for o in own.get(kind[i], []) if o not in got.values()]
            if best := [o for o in may[i] if o in left] or left:
                got[i] = best[0]
        yield got


def events(then, answer, names):
    if 'events' not in then:
        return None
    if unseen(answer.get('events')):
        return None if then['events'] else ''
    left = [renamed(e, names) for e in then['events']]
    for e in answer.get('events', []):
        k = next((k for k, m in enumerate(left) if m['event'] == e['event'] and all(same((e.get('with') or {}).get(a), v) for a, v in m.get('with', {}).items())), None)
        if k is None:
            return f'sent {json.dumps(e, ensure_ascii=False)}'
        left.pop(k)
    return f'did not send {json.dumps(left[0], ensure_ascii=False)}' if left else None


def judge(test, answer, one=False, words={}):
    """(None or what the app does otherwise than the test says, the fields of this test that the app does not show).
    dotnet/Judge.cs says the same in C# and java/spec/Judge.java in Java, and checker/test_dotnet.py and test_java.py hold them to this one: change the three together"""
    given, then = test['given'], test['then']
    if 'crashed' in answer:
        return f'crashed: {answer["crashed"]}', []
    if 'wrong' in answer:
        return answer['wrong'], []
    if 'refused' in answer:
        if said := refusal(then, answer, one, words):
            return said, []
        changed, _ = differences(given, {}, answer.get('state', given), {})
        return ('refused, and yet ' + changed[0] if changed else 'refused, and yet something was sent' if answer.get('events') else None), []
    if 'state' not in answer:
        raise Broken(f'an answer has a state, a refusal, cannot, wrong or crashed: {json.dumps(answer)[:200]}')
    if 'rejected' in then:
        return f'accepted, must be refused as {" or ".join(then["rejected"])}', []
    made, first = then.get('new', []), None                    # things that the app names itself: try which is which
    for names in which(given, then, answer['state'], answer.get('events', [])) if made else [{}]:
        wrong, hidden = differences(given, then, answer['state'], names)
        sent = events(then, answer, names)
        if not wrong and sent is None and unseen(answer.get('events')) and then.get('events'):
            hidden = hidden + ['what is sent']
        said = '; '.join([*wrong, *([sent] if sent else [])]) or None
        if said is None:
            return None, hidden
        first = first or said
    return first, []


def play(tests, adapter):
    """[(test, 'passed' | 'otherwise' | 'cannot' | 'not built', what is said of it, hidden fields, the answer)]"""
    out = []
    for t in tests:
        if t['when']['command'] not in adapter.hello['commands']:
            out.append((t, 'not built', t['when']['command'], [], None))
            continue
        answer = adapter.ask({'play': {k: t[k] for k in SHOWN if k in t}})
        if 'cannot' in answer:
            out.append((t, 'cannot', answer['cannot'], [], None))
            continue
        said, hidden = judge(t, answer, adapter.hello['reasons'] == 'one', adapter.words)
        out.append((t, 'otherwise' if said else 'passed', said, hidden, answer))
    return out


def read_or_make(ours, adapter, command):
    if len(ours) == 2:
        with open(ours[1], encoding='utf-8') as f:
            return json.load(f)
    import fuller, shown
    from stories.making import tests_for
    text = shown.fllc.read_spec(ours[0])
    made = [t for _, ts, _ in tests_for([(text, None, c) for c in shown.fllc.Spec(text).commands if c in adapter.hello['commands']]) for t in ts]
    return made + fuller.of(text, made, command)


def of_story(ours):
    """{setting: its number after the story}, for tests that `fll story … -o DIR` wrote: the app is built before the story is in the spec. Else None"""
    beside = os.path.join(os.path.dirname(os.path.abspath(ours[1])), 'story.json') if len(ours) == 2 else None
    if not beside or not os.path.exists(beside):
        return None
    with open(beside, encoding='utf-8') as f:
        return json.load(f).get('settings')


def told_of_doors(hello, knows):
    """what the app can do next to what the spec speaks of"""
    if 'doors' not in hello:
        return ['What this app can do beside this is not known: the adapter does not tell its `doors` (fll guide app)']
    doors, extra = hello['doors'], unspoken(hello['doors'], knows)
    reached = {x for d in doors.values() if not isinstance(d, dict) and d for x in ([d] if isinstance(d, str) else d)}
    apart = [f'{door}: {d["apart"]}' for door, d in sorted(doors.items()) if isinstance(d, dict)]
    return [f'{len(doors)} things that this app can do: {len(doors) - len(extra) - len(apart)} stand in the spec, {len(apart)} apart on purpose, {len(extra)} that no spec speaks of',
            *(f'  no rule    {x}' for x in extra), *(f'  apart      {x}' for x in apart),
            *(f'  no door    {c}: the spec has it and the adapter plays it, and nothing that the app can do leads to it' for c in hello['commands'] if c not in reached)]


def main():
    args = sys.argv[1:]
    if '--' not in args:
        cannot(os.environ.get('FLL_HELP') or __doc__)
    ours, command = args[:args.index('--')], args[args.index('--') + 1:]
    to = ours.pop(ours.index('-o') + 1) if '-o' in ours else None
    keep = ours.pop(ours.index('--keep') + 1) if '--keep' in ours else None
    once, ours = '--once' in ours, [a for a in ours if a not in ('-o', '--once', '--keep')]
    if len(ours) not in (1, 2) or not command:
        cannot(os.environ.get('FLL_HELP') or __doc__)
    import places, shown
    from core.whole import page as save
    shown.whole(ours[0])                                       # is it there, and right? Only then the app is started
    try:
        adapter = Adapter(command)
        tests = read_or_make(ours, adapter, command)
        if keep:
            save(keep, json.dumps(tests, ensure_ascii=False))
        played = play(tests, adapter)
    except Broken as e:
        cannot(f'✗ the tests could not be played: {e}')
    if not once:
        wrong, n = places.again(shown.fllc.read_spec(ours[0]), played, command)
        played = [(t, 'otherwise', wrong[t['id']], hidden, answer) if t['id'] in wrong else (t, how, said, hidden, answer) for t, how, said, hidden, answer in played]
        print(f'played again {n} times with the things in other places: {len(wrong)} of the tests that passed come out otherwise there')
    rules = shown.of(ours[0], played, adapter.hello['reasons'] == 'one', adapter.words)
    adapter.close()
    count = collections.Counter(how for _, how, *_ in played)
    print(f'{len(tests)} tests: ' + ', '.join(f'{count[h]} {h}' for h in ('passed', 'otherwise', 'cannot', 'not built')))
    for t, how, said, *_ in played:
        if how == 'otherwise':
            print(f'  otherwise  {t["id"]} ({t["about"]}): {said}')
    for x in shown.unheld(ours[0], played):
        print(f'  {x}')
    for said, n in collections.Counter(said for _, how, said, *_ in played if how == 'cannot').most_common():
        print(f'  cannot     {n} x {said}')
    print(f'\n{len(rules)} rules of commands: ' + ', '.join(f'{n} {s}' for s, n in collections.Counter(r['is'] for r in rules).most_common()))
    for r in rules:
        if r['is'] not in ('tested', 'not built', 'at the door'):
            print(f'  {r["is"]:11} {r["rule"]} of {r["command"]}' + (f': {r["why"]}' if r.get('why') else ''))
    numbers, who = of_story(ours), 'story'
    if numbers is None:
        numbers, who = shown.numbers(ours[0]), 'spec'
    odd = other_numbers(numbers, adapter.hello, who)
    print('\n' + '\n'.join(told_of_numbers(numbers, adapter.hello, who) + [f'  otherwise  {x}' for x in odd] + shown.order(ours[0], played, adapter.hello['reasons'] == 'one') + told_of_doors(adapter.hello, shown.knows(ours[0]))))
    if to:
        save(to, json.dumps({'counts': count, 'rules': rules, **({'settings': odd} if odd else {}), 'tests': [{'id': t['id'], 'about': t['about'], 'is': how, **({'said': said} if said else {}),
                      **({'hidden': hidden} if hidden else {})} for t, how, said, hidden, _ in played]}, indent=1, ensure_ascii=False))
    if not count['passed'] and not count['otherwise']:
        print('\n✗ nothing was played, so this says nothing about the app')
    sys.exit(0 if count['passed'] and not count['otherwise'] and not odd else 1)


if __name__ == '__main__':
    main()
