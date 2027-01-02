#!/usr/bin/env python3
"""The release check of an app: does it still do what the tests of its spec say?

  python3 gate.py [--spec app.fll] -- <the command that starts the adapter>

pack.py puts this file in the repository of the app, with play.py, the tests (kept.json.gz) and what is known (known.json). It needs Python and
nothing else: not the spec, not the checker. Ends with 0 when all is well, with 2 when the tests could not be played, and with 1, so that the
release stops as well, when
- a test that the app passed now comes out otherwise, and known.json does not say why that may be;
- not one test can be played: then it says nothing about the app;
- a test that was played cannot be played any more, or the adapter has lost a command: then nothing shows that its rules still hold;
- the case of a bug that was mended (bugs/*.json, one file for each: `fll bug app.fll bug.json -o bugs/one.json`) goes wrong again;
- the app can do something that no spec speaks of: a door that its adapter tells of and no command, query or reason to stand apart belongs to (README.md of apptest);
- the app runs with another number than a setting of the spec has (`settings` in README.md of apptest), and known.json does not say why;
- with --spec: the spec is another text than the one these tests were made of. Then a rule may be new, and nothing shows that the app keeps it.
"""
import collections, gzip, hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True                                 # no __pycache__ in somebody's repository
import play


def read(folder):
    """(what is kept, what is known); both empty when there is nothing yet"""
    kept, known = {'tests': [], 'cannot': [], 'rules': {}, 'made_of': {}, 'stories': []}, {'differences': {}, 'gaps': {}}
    if os.path.exists(path := os.path.join(folder, 'kept.json.gz')):
        with gzip.open(path, 'rt', encoding='utf-8') as f:
            kept = json.load(f)
    if os.path.exists(path := os.path.join(folder, 'known.json')):
        with open(path, encoding='utf-8') as f:
            known = json.load(f)
    return kept, known


def bugs(folder):
    """the cases of bugs that were mended, each with the name of its file"""
    out, there = [], os.path.join(folder, 'bugs')
    for name in sorted(n for n in (os.listdir(there) if os.path.isdir(there) else ()) if n.endswith('.json')):
        try:
            with open(os.path.join(there, name), encoding='utf-8') as f:
                out += [{**t, 'id': f'bugs/{name}', 'about': t['about'], 'when': t['when'], 'then': t['then']} for t in json.load(f)]
        except (ValueError, KeyError, TypeError) as e:
            sys.exit(f'✗ bugs/{name} is no test: make it with `fll bug … -o` ({e})')
    return out


def mark(path):
    """what a spec file is known by: what it says, without the lines that are only a remark or an answer to a question, and without empty ones"""
    with open(path, encoding='utf-8-sig') as f:
        return hashlib.sha256('\n'.join(x.rstrip() for x in f.read().split('\n') if x.strip() and not x.lstrip().startswith('#')).encode()).hexdigest()


def cause(test, said):
    """a difference by what the app does, not by the number of the test: those change when the tests are made again"""
    return f'{test["when"]["command"]}: {said}'


def nothing(played):
    """[why these tests say nothing about the app, when not one of them could be played]"""
    those = [(how, said) for t, how, said, *_ in played if not t['id'].startswith('bugs/')]
    if any(how in ('passed', 'otherwise') for how, _ in those):
        return []
    why = collections.Counter(said for _, said in those if said).most_common(1)
    return ['nothing could be played, so this says nothing about the app' + (f': {why[0][0]}' if why else ': the adapter knows no command of the spec')]


def stops(kept, known, played):
    """[why this version may not go live]"""
    out, before, bug = [], set(kept['cannot']), lambda t: t['id'].startswith('bugs/')
    if not kept['tests']:
        return ['there are no tests to play']
    out += nothing(played)
    for t, how, said, *_ in played:
        if bug(t) and how != 'passed':                         # nothing in known.json lets a bug come back
            out.append(f'{cause(t, said or how)}\n      a bug that was mended is back, {t["id"]}: {t["about"]}')
        elif how == 'otherwise' and cause(t, said) not in known['differences']:
            out.append(f'{cause(t, said)}\n      test {t["id"]}: {t["about"]}')
        elif how == 'cannot' and t['id'] not in before:
            out.append(f'{t["when"]["command"]}: this was tested and cannot be played any more ({said})\n      test {t["id"]}: {t["about"]}')
    for cmd in sorted({t['when']['command'] for t, how, *_ in played if how == 'not built'}):
        out.append(f'{cmd}: the adapter does not know this command any more, so nothing shows that its rules hold')
    return out


def beside(kept, hello, known):
    """[what the app can do and no spec speaks of, and where it runs with another number than the spec says]"""
    return [f'{x}\n      a setting: mend the number, or say in known.json under "differences" why it may be so' for x in play.other_numbers(kept.get('settings', {}), hello)
             if x not in known['differences']] * ('settings' in kept) + [f'{x}\n      write a story for it, or say in the adapter why it stands apart' for x in play.unspoken(hello.get('doors', {}), kept.get('knows'))]


def main():
    if '--' not in sys.argv:
        play.cannot(__doc__)
    ours = sys.argv[1:sys.argv.index('--')]
    if ours and (len(ours) != 2 or ours[0] != '--spec'):
        play.cannot(__doc__)
    kept, known = read(HERE)
    mended = bugs(HERE)
    try:
        if ours and kept.get('file') != mark(ours[1]):
            sys.exit(f'✗ {ours[1]} is not the text that these tests were made of: make them again with pack.py (README.md here)')
    except OSError as e:
        play.cannot(f'✗ the spec cannot be read: {e}')
    try:
        adapter = play.Adapter(sys.argv[sys.argv.index('--') + 1:])
        played = play.play(mended + kept['tests'], adapter)
        adapter.close()
    except play.Broken as e:
        play.cannot(f'✗ the tests of the spec could not be played: {e}')
    why = stops(kept, known, played) + beside(kept, adapter.hello, known)
    count = collections.Counter(how for _, how, *_ in played)
    print(f'the spec, played on this app: {len(played)} tests, {count["passed"]} passed, {count["cannot"]} cannot be played, {count["otherwise"]} otherwise'
          + (f'; {len(mended)} of them of a bug that was mended' if mended else ''))
    for w in why[:20]:
        print(f'  ✗ {w}')
    if why:
        print(f'  {len(why)} reasons to stop. The spec leads: mend the app. Is the rule itself to change, then first in the spec, and make the tests again (README.md here)')
    sys.exit(1 if why else 0)


if __name__ == '__main__':
    main()
