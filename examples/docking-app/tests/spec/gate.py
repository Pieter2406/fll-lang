#!/usr/bin/env python3
"""The release check of an app: does it still do what the tests of its spec say?

  python3 gate.py [--spec app.fll] -- <the command that starts the adapter>

pack.py puts this file in the repository of the app, with play.py, the tests (kept.json.gz) and what is known (known.json). It needs Python and
nothing else: not the spec, not the checker. Ends with 1, so that the release stops, when
- a test that the app passed now comes out otherwise, and known.json does not say why that may be;
- a test that was played cannot be played any more, or the adapter has lost a command: then nothing shows that its rules still hold;
- with --spec: the spec is another text than the one these tests were made of. Then a rule may be new, and nothing shows that the app keeps it.
"""
import collections, gzip, hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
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


def mark(path):
    """what a spec file is known by: its text, whatever the ends of its lines"""
    with open(path, encoding='utf-8') as f:
        return hashlib.sha256(f.read().encode()).hexdigest()


def cause(test, said):
    """a difference by what the app does, not by the number of the test: those change when the tests are made again"""
    return f'{test["when"]["command"]}: {said}'


def stops(kept, known, played):
    """[why this version may not go live]"""
    out, before = [], set(kept['cannot'])
    if not kept['tests']:
        return ['there are no tests to play']
    for t, how, said, *_ in played:
        if how == 'otherwise' and cause(t, said) not in known['differences']:
            out.append(f'{cause(t, said)}\n      test {t["id"]}: {t["about"]}')
        elif how == 'cannot' and t['id'] not in before:
            out.append(f'{t["when"]["command"]}: this was tested and cannot be played any more ({said})\n      test {t["id"]}: {t["about"]}')
    for cmd in sorted({t['when']['command'] for t, how, *_ in played if how == 'not built'}):
        out.append(f'{cmd}: the adapter does not know this command any more, so nothing shows that its rules hold')
    return out


def main():
    if '--' not in sys.argv:
        sys.exit(__doc__)
    ours = sys.argv[1:sys.argv.index('--')]
    if ours and (len(ours) != 2 or ours[0] != '--spec'):
        sys.exit(__doc__)
    kept, known = read(HERE)
    try:
        if ours and kept.get('file') != mark(ours[1]):
            sys.exit(f'✗ {ours[1]} is not the text that these tests were made of: make them again with pack.py (README.md here)')
    except OSError as e:
        sys.exit(f'✗ the spec cannot be read: {e}')
    try:
        adapter = play.Adapter(sys.argv[sys.argv.index('--') + 1:])
        played = play.play(kept['tests'], adapter)
        adapter.close()
    except play.Broken as e:
        sys.exit(f'✗ the tests of the spec could not be played: {e}')
    why = stops(kept, known, played)
    count = collections.Counter(how for _, how, *_ in played)
    print(f'the spec, played on this app: {len(played)} tests, {count["passed"]} passed, {count["cannot"]} cannot be played, {count["otherwise"]} otherwise')
    for w in why[:20]:
        print(f'  ✗ {w}')
    if why:
        print(f'  {len(why)} reasons to stop. The spec leads: mend the app. Is the rule itself to change, then first in the spec, and make the tests again (README.md here)')
    sys.exit(1 if why else 0)


if __name__ == '__main__':
    main()
