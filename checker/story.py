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
import json, re
import fllc, increments
from core import ends, patience, proved, whole
from core.texts import low
from fllc import SpecError
from spoken import Spoken, tell
from stories.files import broken, versions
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


def doubts(s):
    """what the checker did not prove, so what this comparison did not lean on: `rebuild` can then be too much, `keep` never"""
    text = {i['id']: ' '.join(i['text'].split()) for s_ in (s.a, s.b) for i in s_.invariants}
    where = {('old', 'new'): 'before and after the story', ('old',): 'before the story', ('new',): 'after the story'}
    said = {}
    for what, names in s.doubts.items():
        said.setdefault(where[tuple(names)], []).append(f'{what} ({text[what]})' if what in text else what)
    return [f'not proved {w}: {"; ".join(x[:4])}{f" and {len(x) - 4} more" * (len(x) > 4)}. `fll check` says why. Nothing here leans on it, so when a command '
            'is called `rebuild`, it may do the same as it did' for w, x in said.items()]


def story(old, new, path=None, tests=True):
    """{'errors'} or {'commands', 'queries', 'data', 'read', 'tests'}"""
    s = Story(old, new, path).run()
    if s.bad and not s.commands:
        return {'errors': s.bad}
    out = {'commands': {c: {'do': d, 'why': w, **({'tests': True} if c in s.tuned else {})} for c, (d, w) in s.commands.items()},
           'queries': {q: {'do': d, 'why': w} for q, (d, w) in s.queries.items()}, 'settings': {n: d['default'] for n, d in s.b.settings.items()}, 'data': s.data, 'read': s.people,
           'ask': s.asks + forgotten(old, new), 'doubts': doubts(s)}
    if tests:
        jobs = [(new, old if d != 'new' else None, c) for c, (d, _) in s.commands.items() if d in ('new', 'rebuild') or c in s.tuned]
        made = tests_for(jobs)
        out['tests'] = [t for _, ts, _ in made for t in ts]
        out['unshown'] = [c for (c, ts, _), (_, before, _) in zip(made, jobs) if s.commands[c][0] == 'rebuild' and not any('was' in t or 'new_situation' in t for t in ts)]
        out['uncaught'] = {c: slip for c, _, slip in made if slip}
    return out


def part(title, lines):
    """a part of the report; nothing when it has no lines"""
    if lines:
        print(f'\n{title}')
    for line in lines:
        tell(line, '  - ')


def show(got, say):
    """what `story` gives, for a person"""
    named = [(('the list ' if kind == 'queries' else '') + low(n), d) for kind in ('commands', 'queries') for n, d in got[kind].items()]
    print('\nTo build')
    for do, called in (('new', 'new'), ('rebuild', 'again'), ('gone', 'its code can go')):
        for n, d in named:
            if d['do'] == do:
                tell(f'{called}: {n}', '  - ')
                for w in d['why']:
                    tell(say(w), '      because ' if w == d['why'][0] else '      and     ')
    if all(d['do'] == 'keep' for _, d in named):
        print('  nothing')
    part('Can stay as it is, proved to do the same', [n for n, d in named[:len(got['commands'])] if d['do'] == 'keep'])
    part('Can stay as it is: nothing that these lists speak of changed', [n for n, d in named[len(got['commands']):] if d['do'] == 'keep'])
    part('Its code can stay, but it gives other answers: a setting that it uses is another number now', [n for n, d in named if d.get('tests')])
    part('Changes in what is stored and set', [say(t.removeprefix('setting ')) for t in got['data']])
    part('To decide before it is built', [say(t) for t in got['ask']])
    part('To read again: this is in plain words, and no proof looks at it', [say(t) for t in got['read']])
    n = sum('was' in t for t in got['tests'])
    print(f'\nTests\n  {len(got["tests"])} {"test" if len(got["tests"]) == 1 else "tests"} for this story; {n} of them get another answer than before.')
    part('Good to know', [say(t).replace('a command is called `rebuild`', 'something is to be built again') for t in got['doubts']]
         + [f'{low(c)}: no test found that the old code fails, so its tests do not show that it was built again' for c in got['unshown']]
         + [f'{low(c)}: no test shows this mistake (it makes no difference with three things of a kind, unless more is said): {say("; ".join(slip))}' for c, slip in got['uncaught'].items()]
         + ['the time was up: every action has its tests, but not every mistake was tried on them (named above as not tried)'] * bool(patience.over()))


def main():
    proved.use()
    args = sys.argv[1:]
    dst = None
    try:
        patience.taken(args)
        if '-o' in args:
            k = args.index('-o'); dst = args[k + 1]; del args[k:k + 2]
        old, new, path, name = versions(args)
    except (OSError, UnicodeDecodeError, increments.IncError, SpecError) as e:
        ends.stop(e)
    except (IndexError, ValueError):
        ends.usage(__doc__)
    try:
        got = story(old, new, path)
    except SpecError as e:
        got = {'errors': [str(e)]}
    print(re.sub(r'^(\S+) \((.*)\)$', r'\1: \2', name))
    if 'errors' in got:
        print('\n'.join(f'  ✗ {broken(t, args)}' for t in got['errors']))
        sys.exit(1)
    show(got, Spoken(*(fllc.check_text(t, keep=True, light=True, path=path)[0] for t in (old, new))))
    if dst:
        os.makedirs(dst, exist_ok=True)
        tests = got.pop('tests')
        whole.put({os.path.join(dst, f): json.dumps(d, indent=1, ensure_ascii=False) for f, d in (('story.json', got), ('tests.json', tests))})
        print(f'\nWritten: {dst}/story.json (all of this) and {dst}/tests.json (the tests).')
    elif '--from' not in args:
        print(f'\nReady to build? This writes the tests and all of the above as files: fll story {" ".join(args)} -o out')


if __name__ == '__main__':
    main()
