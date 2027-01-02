#!/usr/bin/env python3
"""Puts the tests of a spec in the repository of its app, as the check that every release must pass.

  python3 apptest/pack.py app.fll FOLDER [--stories DIR] [--all] -- <the command that starts the adapter>

FOLDER, in the repository of the app, gets the tests (kept.json.gz), what every rule is (rules.json), and gate.py with play.py, which play them there, and a README.md
when it has none.
Run it again when the spec changed or the adapter learned a command. Only the commands that changed get new tests; --all makes
them all again. --stories: a folder with one file per story, so that the app can see which stories its tests know.

It writes nothing and ends with 1 when
- the app does something else than the spec, for a reason that FOLDER/known.json does not name under "differences";
- the spec says something else now than the case of a bug that was mended (FOLDER/bugs/*.json, made by bug.py);
- the app runs with another number than a setting of the spec has, and known.json does not say why;
- the app can do something that no spec speaks of (`doors` in README.md);
- a rule that is new or changed is not shown by a test, and known.json does not name it under "gaps". An old gap may stay; when its rule changes it may not.
What stands in known.json says why, in words that a person can judge. What is no longer so is taken out here.
The tests it made are kept for the next run (in the folder for temporary files), so what stopped it is mended and tried again in a minute.
"""
import gzip, hashlib, io, json, os, re, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'checker')]
import cause, fuller, gate, places, play, shown
import fllc
from core.whole import put
from diffs.doc import spec_hash
from stories.making import tests_for
from stories.turns import alone

README = '''# The rules of this app, held to it

These files stop a release that breaks a rule of the spec. [FLL](https://github.com/Pieter2406/fll-lang) made them: `pack.py` writes all but the adapter.

| File | What it is |
|---|---|
| the adapter | the only part that knows this app: it lays a situation down, calls the app's own code and tells what came out |
| `kept.json.gz` | the tests, made from the spec |
| `rules.json` | every rule, and whether a test would notice it broken |
| `known.json` | what may be otherwise than the spec or without proof, each with why. A person writes these reasons |
| `bugs/` | the case of each bug that was mended, one file each, made by `fll bug app.fll bug.json -o bugs/one.json`. The check plays them too |
| `gate.py`, `play.py` | the check. They need Python and nothing else |

Before every release: `python3 gate.py -- <the command that starts the adapter>`. It ends with 1 when the release must stop.
When the spec changed, or the adapter learned a command: run `pack.py` again (`fll pack app.fll <this folder> -- <the same command>`).
'''
PROVEN = ('tested', 'partly', 'at the door')
OLD = 'not shown by a test when this check began'
MOST = 20                                                      # so many reasons to stop are shown


def made_of(text, cmd):
    """what the tests of a command are made of: it, the words, the settings and what must always hold. A sentence, a query or a remark changes no test"""
    own = re.split(r'^(axioms|queries)$', re.sub(r'(?m)(^|\s+)#.*$', '', alone(text, cmd)), flags=re.M)[0]
    return hashlib.sha256(re.sub(r'\n\s*\n', '\n', own).encode()).hexdigest()[:16]


def rule_name(r):
    return f'by of {r["command"]}' if r['rule'] == 'by' else r['rule']


def makers():
    """the text of all that makes tests: other tools, other tests"""
    checker = os.path.join(HERE, '..', 'checker')
    files = sorted(os.path.join(d, f) for top in (HERE, checker) for d, _, fs in os.walk(top) for f in fs if f.endswith('.py') and not f.startswith('test_') and f != 'pack.py')
    return ''.join(open(f, encoding='utf-8').read() for f in files)


def made_before(now, fresh, command):
    """{command: the file that holds its new tests, or will}: a run that stopped has made them already"""
    tools = makers()
    return {c: os.path.join(tempfile.gettempdir(), f'fll-tests-{hashlib.sha256(json.dumps([tools, now[c], c, command]).encode()).hexdigest()[:24]}.json') for c in fresh}


def tests_now(text, kept, command, commands, every):
    """({command: what its tests are made of}, the tests that stay, the new ones)"""
    built = [c for c in fllc.Spec(text).commands if c in commands]
    now = {c: made_of(text, c) for c in built}
    fresh = [c for c in built if every or kept['made_of'].get(c) != now[c]]
    print(f'{len(built)} commands to play, new tests for {len(fresh)}: {", ".join(fresh) or "none"}', flush=True)
    files = made_before(now, fresh, command)
    missing = [c for c in fresh if every or not os.path.exists(files[c])]
    if len(missing) < len(fresh):
        print(f'{len(fresh) - len(missing)} of them were made in a run before this one', flush=True)
    made = [t for _, ts, _ in tests_for([(text, None, c) for c in missing]) for t in ts] if missing else []
    made += fuller.of(text, made, command) if made else []
    made += places.kept(text, made, command) if made else []
    for c in missing:
        put({files[c]: json.dumps([t for t in made if t['when']['command'] == c])})
    made = []
    for c in fresh:
        with open(files[c], encoding='utf-8') as f:
            made += json.load(f)
    old = [t for t in kept['tests'] if t['when']['command'] in now and t['when']['command'] not in fresh]
    return now, old, made


def lost(rules, texts, kept):
    """the tests from before of each command with a rule that they showed, that says the same still, and that no new test shows: finding tests is
    a search, and another word in the spec sends it another way. They are played like all others, so one that is no longer true stops the run"""
    was = lambda n: kept['rules'].get(n) or {}
    of = {r['command'] for r in rules if r['is'] not in PROVEN and was(rule_name(r)).get('is') in PROVEN and was(rule_name(r))['text'] == texts.get(rule_name(r), '')}
    return [t if t['id'].startswith('before-') else {**t, 'id': 'before-' + t['id']} for t in kept['tests'] if t['when']['command'] in of]


def turned(text, folder):
    """[a bug that was mended, and what the spec says of its case now is not what it said then]"""
    out = []
    for t in gate.bugs(folder):
        case = {k: v for k, v in t.items() if k in cause.KEYS}
        try:
            now, was = cause.Cause(text, {**case, 'expected': {'accepted': True}}).test()['then'], t['then']
        except cause.Unread as e:
            out.append(f'{t["id"]}: {t["about"]}\n      the spec cannot read it any more: {e}')
            continue
        if not play.same(told(t, now), told(t, was)):
            out.append(f'{t["id"]}: {t["about"]}\n      the spec says otherwise now. Was that the meaning, then take this file away; else mend the spec')
    return out


def told(t, then):
    """what must come out, and a field that is empty in a new thing left out: a field that came to the spec since says nothing about the bug"""
    return {**then, 'after': {T: {i: rec if i in t['given'].get(T, {}) else {f: v for f, v in rec.items() if v is not None} for i, rec in its.items()}
                              for T, its in then.get('after', {}).items()}}


def open_ends(rules, texts, kept, known):
    """[a rule without proof that may not be left so], and the gaps that stay: {rule: why}"""
    out, gaps = [], {}
    for r in rules:
        name = rule_name(r)
        if r['is'] in PROVEN:
            continue
        was = kept['rules'].get(name)
        same = was and was['text'] == texts.get(name)
        if name in known['gaps'] and (same or not was or known['gaps'][name] != OLD):
            gaps[name] = known['gaps'][name]
        elif not kept['rules']:
            gaps[name] = OLD
        else:
            out.append(f'{name} of {r["command"]} has no proof ({r["is"]}): {texts.get(name, "who may do this")}')
    return out, gaps


def main():
    args = sys.argv[1:]
    if '--' not in args:
        play.cannot(os.environ.get('FLL_HELP') or __doc__)
    ours, command = args[:args.index('--')], args[args.index('--') + 1:]
    stories = ours.pop(ours.index('--stories') + 1) if '--stories' in ours else None
    every, ours = '--all' in ours, [a for a in ours if a not in ('--stories', '--all')]
    if len(ours) != 2 or not command:
        play.cannot(os.environ.get('FLL_HELP') or __doc__)
    text, folder = fllc.read_spec(ours[0]), ours[1]
    kept, known = gate.read(folder)
    if back := turned(text, folder):
        sys.exit('\n'.join(f'  ✗ {w}' for w in back) + '\nNothing is written')
    shown.whole(ours[0])
    try:
        adapter = play.Adapter(command)
    except play.Broken as e:
        play.cannot(f'✗ the tests could not be played: {e}')
    now, old, made = tests_now(text, kept, command, adapter.hello['commands'], every)
    tests = sorted(old + made, key=lambda t: t['when']['command'])
    played = play.play(tests, adapter)
    show = lambda played: shown.of(ours[0], [p for p in played if not p[0].get('place')], adapter.hello['reasons'] == 'one', adapter.words)
    rules, texts = show(played), {r['id']: r['text'] for r in fllc.Spec(text).rules}
    again = [t for t in lost(rules, texts, kept) if t['id'] not in {x['id'] for x in tests}]
    if again:
        print(f'{len(again)} tests from before stay beside the new ones: {", ".join(sorted({t["when"]["command"] for t in again}))}', flush=True)
        tests, played = sorted(tests + again, key=lambda t: t['when']['command']), played + play.play(again, adapter)
        of = {t['when']['command'] for t in again}
        better = {(r['command'], r['rule']): r for r in show([p for p in played if p[0]['when']['command'] in of]) if r['command'] in of}
        rules = [better.get((r['command'], r['rule']), r) for r in rules]
    adapter.close()
    if none := gate.nothing(played):
        sys.exit(f'  ✗ {none[0]}\nNothing is written. Fill in the adapter first, and see what it does with: fll play {ours[0]} -- {" ".join(command)}')
    wrong = {gate.cause(t, said): t for t, how, said, *_ in played if how == 'otherwise'}
    stops = [f'{c}\n      test {t["id"]}: {t["about"]}' for c, t in wrong.items() if c not in known['differences']]
    knows = shown.knows(ours[0])
    numbers = shown.numbers(ours[0])
    stops += gate.beside({'knows': knows, 'settings': numbers}, adapter.hello, known)
    odd = play.other_numbers(numbers, adapter.hello)
    ends, gaps = open_ends(rules, texts, kept, known)
    count = {k: sum(r['is'] == k for r in rules) for k in ('tested', 'partly', 'at the door', 'otherwise', 'no proof', 'no test')}
    print(f'{len(tests)} tests; {len(rules)} rules: ' + ', '.join(f'{n} {k}' for k, n in count.items()))
    print(''.join(x + '\n' for x in play.told_of_numbers(numbers, adapter.hello) + shown.order(ours[0], played, adapter.hello['reasons'] == 'one')), end='')
    if stops or ends:
        print('\n'.join([f'  ✗ {w}' for w in (stops + ends)[:MOST]] + [f'  … and {len(stops + ends) - MOST} more'] * (len(stops + ends) > MOST) + [f'  {x}' for x in shown.unheld(ours[0], played)]))
        sys.exit(f'Nothing is written. Mend the app, the spec or the adapter; what may stay so goes into {os.path.join(folder, "known.json")} with why')
    write(folder, {'spec': spec_hash(text), 'file': gate.mark(ours[0]), 'stories': sorted(os.path.splitext(f)[0] for f in os.listdir(stories) if f.endswith('.fli')) if stories else [],
                   'made_of': now, 'knows': knows, 'settings': numbers, 'cannot': [t['id'] for t, how, *_ in played if how == 'cannot'],
                   'rules': {rule_name(r): {'is': r['is'], 'text': texts.get(rule_name(r), '')} for r in rules}, 'tests': tests},
          {'differences': {c: why for c, why in known['differences'].items() if c in wrong or c in odd}, 'gaps': gaps})


def write(folder, kept, known):
    os.makedirs(folder, exist_ok=True)
    small = io.BytesIO()
    with gzip.GzipFile(fileobj=small, mode='wb', filename='', mtime=0) as z:       # the same tests, the same file
        z.write(json.dumps(kept, ensure_ascii=False, separators=(',', ':')).encode())
    files = {'kept.json.gz': small.getvalue()}
    for name, what in (('rules.json', {k: v for k, v in kept.items() if k in ('spec', 'stories', 'rules')}), ('known.json', known)):
        files[name] = json.dumps(what, ensure_ascii=False, indent=1) + '\n'
    for name in ('gate.py', 'play.py'):
        with open(os.path.join(HERE, name), 'rb') as f:
            files[name] = f.read()
    if not os.path.exists(os.path.join(folder, 'README.md')):
        files['README.md'] = README
    put({os.path.join(folder, name): what for name, what in files.items()})            # all of them or none: these files belong together
    print(f'written in {folder}')


if __name__ == '__main__':
    main()
