#!/usr/bin/env python3
"""Is the story complete? The tests of a story (story.py) come from the spec, so they cannot see a story that says the wrong thing or
too little. This shows a person, before anything is built, what the story does in the cases that are easily overlooked:

  python3 checker/gaps.py spec.fll [earlier.fli …] story.fli      the spec, and an increment on it (after earlier ones)
  python3 checker/gaps.py --from old.fll new.fll                  the spec before and after
  … story.fli --others DIR     a story over several spec files: DIR holds the other files as their part of the story leaves them
  --all shows every case (else the first 8), --json gives them as data
  --minutes 10 stops looking for cases after so long, and says so. A large story can take an hour

For every command that is new or behaves differently:
- `does`: a few cases, first the ones in which it did something else before the story; `refused`: a case of every new refusal;
  `also`: what it lets through, at least in one case, that a rule could have stopped.
And cases with more commands, where a story most often forgets something:
- `along`: a command of the story sets a field together with another one; other commands change that other one too, and leave the field.
- `alone`: a new field is set by one command only, the one that uses it.
- `after`: two commands one after the other, in a small world, where the second one ends otherwise because of the first: it is refused,
  or what it makes of a field is neither what was there nor what the first one made of it.
- `back`: a command that undoes another one no longer does when something else came in between.
Nothing here is an error. Who knows what is wanted (or what the product does) says of each case: right, or not."""
import json, os, sys, textwrap
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import increments, story as st
from core import ends, patience, proved
from fllc import SpecError
from core.texts import low, says, sentence
from overlooked.sequences import Sequences
from overlooked.single import OneCommand
from overlooked.wording import PLAIN

WIDE = 118
NOTHING = 'No action does anything else after this story, so there is no case to show.'
TIME_WAS_UP = 'The time was up before everything was played: a case that is not shown here may still be there.'
SHOWN = 8                                                      # so many a person still reads


class Gaps(Sequences):
    """every case of a story. each: what the commands do by themselves; unseen: the pairs of commands that no case came up for"""
    every = False                                              # --all: also a case for each refusal of a new command

    def plain(self, cmd):
        return OneCommand(self, cmd).told()

    def cases(self):
        """every case, the ones that most often show something forgotten first"""
        pairs = self.pairs()
        global GAPS
        GAPS = self                                            # (the workers are forks: they have it already)
        at = lambda what, kind, jobs: patience.spread(what, play, [(kind, j) for j in jobs], how='fork')
        self.each = at('playing each command by itself', 'plain', sorted(self.touched, key=lambda c: c in self.was))   # first: what a person needs most
        self.each.sort(key=lambda c: 'the_same' in c)          # and the new ones before the changed ones
        answers = at('playing one command after another', 'after', pairs)
        undoes = [p for p, (_, u, _) in zip(pairs, answers) if u]
        jobs = [(x, v, z) for x, z in undoes for v in self.b.commands if v not in (x, z) and self.now[v][1] & (self.now[z][0] | self.now[z][1])]
        thirds = at('playing three commands in a row', 'back', jobs)
        self.unseen = [p for p, (_, _, n) in zip(pairs, answers) if not n]
        found = gathered([(p[0], a[0]) for p, a in zip(pairs, answers)] + [(j[1], t) for j, t in zip(jobs, thirds)])
        out = [(0, 0, q) for q in self.along() + self.alone()]
        for (kind, then, *what), (firsts, cost, case) in found.items():
            plain = kind == 'value' and (what[1] == 'adds' or self.empties(then, *what[0].split('.')) and not any((c, then) in undoes for c in firsts))
            out.append((2 if plain or kind == 'again' else 1, cost, {
                'kind': kind, 'commands': [then, *firsts], 'text': in_words(self.say, kind, then, what, firsts), 'example': case}))
        return [q for *_, q in sorted(out, key=lambda x: x[:2])]


def play(what):
    return getattr(GAPS, what[0])(what[1])


def gathered(answers):
    """{what: [the first commands that bring it about, cost, case]} of [(first command, {what: (cost, case)})]"""
    found = {}
    for first, got in answers:
        for key, (cost, case) in got.items():
            row = found.setdefault(key, [[], cost, case])
            row[0].append(first)
            if cost < row[1]:
                row[1:] = cost, case
    for (kind, then, *what), (firsts, _, _) in list(found.items()):     # told once, with three steps, is enough
        if kind == 'back' and ('refused', then, what[1]) in found:
            row = found['refused', then, what[1]]
            row[0] = [c for c in row[0] if c not in firsts]
            if not row[0]:
                del found['refused', then, what[1]]
    return found


def in_words(say, kind, then, what, firsts):
    named = lambda what: say.field_of(*what.split('.')) if '.' in what else say.quoted(what)
    then, firsts, first = say.word(then), list(map(say.word, firsts)), say.word(what[0]) if kind == 'back' else None
    if kind == 'refused':
        return f'{then} is {say.refusal(what[0])} after {says(firsts, "or")}.'
    if kind == 'again':
        return f'{then} is {say.refusal(what[0])} the second time.'
    if kind == 'back' and '.' not in what[1]:
        return f'{then} takes back what {first} did, but is {say.refusal(what[1])} when {says(firsts, "or")} came in between.'
    if kind == 'back':
        return f'{then} takes back what {first} did, but {named(what[1])} does not get its old value when {says(firsts, "or")} came in between.'
    return f'{then} changes {named(what[0])} that {says(firsts, "or")} just changed.'


def told(case, pad):
    """a case, line by line; what is too long goes on under itself"""
    for line in case.split('\n'):
        print(textwrap.fill(line, WIDE, initial_indent=pad, subsequent_indent=pad + ' ' * (2 if line.startswith('- ') else 11), break_long_words=False, break_on_hyphens=False))


def beside(c):
    """what there is to say of a command beside its cases"""
    quoted = lambda reasons: says([PLAIN.quoted(r) for r in reasons], 'or')
    if c['also_changes']:
        named = ['the ' + PLAIN.word(x.split('.')[1]) + ' of a ' + low(x.split('.')[0]) if '.' in x else low(x) for x in c['also_changes']]
        yield f'In other cases it also changes: {says(named)}.'
    if not c['does'] and c['unread']:
        yield 'Not shown: this could not be worked out by plain calculation.'
    elif not c['does']:
        yield 'No case came up in which it is let through' + (f'; most often it is refused: {quoted(c["stops"])}' if c['stops'] else '') + '.'
    if c['unshown']:
        yield f'Also new, but no case came up: refused, {quoted(c["unshown"])}.'
    if c['refuses']:
        yield f'It can be refused: {quoted(c["refuses"])}. A case of each: --all.'


def state(g, c):
    """what the story makes of a command"""
    return 'new' if c['command'] not in g.was else 'built again, but no case came up in which it does something else than before' if c.get('the_same') else 'changed'


def show_command(g, c):
    print(f'\n{sentence(low(c["command"]))} ({state(g, c)})')
    for case in [*c['does'], *c['refused'].values()]:
        told(case, '   ')
        print()
    for line in beside(c):
        told(line, '   ')
    if c['also']:
        print('   It also lets through, in at least one case:')
    for a in c['also']:
        told('- ' + a['what'], '     ')
        if a.get('show'):
            told(a['example'], '       ')


def untried(g):
    return 'Not tried, no case came up: ' + ', '.join(f'{low(b)} after {low(a)}' for a, b in g.unseen) + '.'


def show(g, cases, every, again):
    """again: the names behind the command, for the line that says what comes next"""
    print(NOTHING if not g.each and not cases else 'Is this what you want? Say of each case: right, or not. The things and people in it are made up.')
    same = [c for c in g.each if c.get('the_same') and not c['unshown'] and not c['unread']]
    short = len(same) < len(g.each) and not every              # there is something else to look at first
    for c in g.each:
        if not (short and c in same):
            show_command(g, c)
    if short and same:
        how = state(g, same[0]).replace('it does', 'it does' if len(same) == 1 else 'they do')
        print()
        told(f'{sentence(says([low(c["command"]) for c in same]))} ({how}). {"Its" if len(same) == 1 else "Their"} cases: --all.', '')
    shown = cases if every else [q for q in cases if q['kind'] != 'again'][:SHOWN]
    if shown:
        print('\nEasily overlooked')
    for n, q in enumerate(shown, 1):
        print(f'\n{n}. {sentence(q["text"])}')
        if q.get('example'):
            told(q['example'], '   ')
    if len(cases) > len(shown):
        print(f'\n{len(cases) - len(shown)} more with --all.')
    if g.unseen:
        print('\n' + untried(g))
    if g.each and '--from' not in again:
        print(f'\nSomething is not right? Change the story and ask again. All of it is right? Then: fll unsaid {" ".join(again)}')


def main():
    proved.use()
    flags = {f for f in ('--all', '--json') if f in sys.argv}
    try:
        args = patience.taken([a for a in sys.argv[1:] if a not in flags])
        old, new, path, _ = st.versions(args)
    except (OSError, UnicodeDecodeError, increments.IncError, SpecError) as e:
        ends.stop(e)
    except (IndexError, ValueError):
        ends.usage(__doc__)
    try:
        g = Gaps(old, new, path)
        g.every = '--all' in flags
        g.say = g.say if '--json' in flags else PLAIN
        cases = g.cases()
    except SpecError as e:
        ends.stop(e, st.broken(e, args))
    if '--json' in flags:
        print(json.dumps({'commands': g.each, 'cases': cases, 'not_tried': g.unseen, **({'time_was_up': True} if patience.over() else {})}, indent=1, ensure_ascii=False))
        return
    show(g, cases, '--all' in flags, args)
    if patience.over():
        print(f'\n{TIME_WAS_UP}')


if __name__ == '__main__':
    main()
