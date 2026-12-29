#!/usr/bin/env python3
"""What does one story change? Which code must be built again, and what must the tests of the story say?

  python3 checker/story.py spec.fll [earlier.fli …] story.fli [-o DIR]   the spec, and an increment on it (after earlier ones)
  python3 checker/story.py --from old.fll new.fll [-o DIR]               the spec before and after
  … story.fli --others DIR     a story over several spec files: DIR holds the other files as their part of the story leaves them
  … --minutes 10               stop trying mistakes after so long: what is left is named as not tried. A large story can take an hour

A product team changes its spec story by story, and only the code a story touches is built again; all other code stays as it
is. That is safe only when nobody has to guess what a story touches. For every command this says one of
  new      it was not there
  gone     its code can go
  rebuild  it behaves differently, or it may: with the reason
  keep     PROVED to behave the same, in every situation that can come up after the story. Its code can stay as it is
and the same for every query. When it is not sure it says rebuild, never keep.

`keep` is more than "the text of its rules did not change". A command is built again too when a field it reads or sets has
other values now, when it makes a thing that got a new field, and when it reads something that a guarantee was about that
no longer holds (its code may lean on that). A query has no rules to prove: it is kept when nothing its words speak of changed.
A command whose rules were only written differently is kept.

With -o DIR it writes DIR/story.json (all of this as data) and DIR/tests.json: the tests of the story, for every command that is new,
rebuilt, or uses a setting that is another number now, as plain data that a test in any programming language can play (see checker/README.md). `was` in a test says how
the command answered before the story, where that differs: those are the ones a person looks at.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json
import fllc, increments
from core import patience
from fllc import SpecError
from stories.files import versions
from stories.compare import Beside, Story
from stories.situation import as_before
from stories.turns import alone, turns
from stories.making import tests_for, tests_of


def forgotten(old, new):
    """limits of one command that another can break since this story (see optimize.py, O6), as questions: the proofs are fine with them"""
    import optimize
    hits = [{(o['cmd'], o['reason'], o['maker'], o['thing']): o['case'] for o in optimize.forgotten(fllc.check_text(t, keep=True, light=True)[1])}
            for t in (old, new)]
    return [f'{cmd} can make of a {T} what {maker} refuses as {reason}: is that meant? {case}'
            for (cmd, reason, maker, T), case in hits[1].items() if (cmd, reason, maker, T) not in hits[0]]


def story(old, new, path=None, tests=True):
    """{'errors'} or {'commands', 'queries', 'data', 'read', 'tests'}"""
    s = Story(old, new, path).run()
    if s.bad and not s.commands:
        return {'errors': s.bad}
    out = {'commands': {c: {'do': d, 'why': w, **({'tests': True} if c in s.tuned else {})} for c, (d, w) in s.commands.items()},
           'queries': {q: {'do': d, 'why': w} for q, (d, w) in s.queries.items()}, 'data': s.data, 'read': s.people,
           'ask': s.asks + forgotten(old, new)}
    if tests:
        jobs = [(new, old if d != 'new' else None, c) for c, (d, _) in s.commands.items() if d in ('new', 'rebuild') or c in s.tuned]
        made = tests_for(jobs)
        out['tests'] = [t for _, ts, _ in made for t in ts]
        out['unshown'] = [c for (c, ts, _), (_, before, _) in zip(made, jobs) if s.commands[c][0] == 'rebuild' and not any('was' in t or 'new_situation' in t for t in ts)]
        out['uncaught'] = {c: slip for c, _, slip in made if slip}
    return out


def show(got):
    """what `story` gives, for a person"""
    for kind, table in (('command', got['commands']), ('query', got['queries'])):
        for n, d in table.items():
            if d.get('tests'):
                print(f'  test     {kind} {n}\n             its code can stay; a setting it uses is another number now')
            if d['do'] != 'keep':
                print(f'  {d["do"]:8} {kind} {n}' + ''.join(f'\n             {w}' for w in d['why']))
    for t in got['data']:
        print(f'  data     {t}')
    for t in got['ask']:
        print(f'  ask      {t}')
    for t in got['read']:
        print(f'  read     {t}')
    keep = [[n for n, d in got[t].items() if d['do'] == 'keep'] for t in ('commands', 'queries')]
    print(f'  keep     {len(keep[0])} commands, proved the same: {", ".join(keep[0])}' if keep[0] else '  keep     no command')
    if keep[1]:
        print(f'  keep     {len(keep[1])} queries, nothing they speak of changed: {", ".join(keep[1])}')
    n = sum('was' in t for t in got['tests'])
    print(f'  = {len(got["tests"])} tests for this story; {n} of them get another answer than before')
    for c in got['unshown']:
        print(f'  ! {c}: no test found that the old code fails, so its tests do not show that it was built again')
    for c, slip in got['uncaught'].items():
        print(f'  ! {c}: no test shows this mistake (it makes no difference with three things of a kind, unless more is said): ' + '; '.join(slip))


def main():
    args = sys.argv[1:]
    dst = None
    try:
        patience.taken(args)
        if '-o' in args:
            k = args.index('-o'); dst = args[k + 1]; del args[k:k + 2]
        old, new, path, name = versions(args)
    except (OSError, UnicodeDecodeError, increments.IncError, SpecError) as e:
        print(f'✗ {e}', file=sys.stderr); sys.exit(1)
    except (IndexError, ValueError):
        print(__doc__, file=sys.stderr); sys.exit(1)
    try:
        got = story(old, new, path)
    except SpecError as e:
        got = {'errors': [str(e)]}
    print(f'story: {name}')
    if 'errors' in got:
        print('\n'.join(f'  ✗ {t}' for t in got['errors']))
        sys.exit(1)
    show(got)
    if patience.over():
        print('  ! the time was up: every command has its tests, but not every mistake was tried on them (named above as not tried)')
    if dst:
        os.makedirs(dst, exist_ok=True)
        tests = got.pop('tests')
        for f, d in (('story.json', got), ('tests.json', tests)):
            with open(os.path.join(dst, f), 'w') as out:
                json.dump(d, out, indent=1, ensure_ascii=False)
        print(f'  wrote {dst}/story.json and {dst}/tests.json')


if __name__ == '__main__':
    main()
