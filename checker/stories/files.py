"""The spec before and after a story, as a command line names them (story.py, gaps.py, unsaid.py, slice.py, answers.py)."""
import os, re, sys
import fllc, increments
from fllc import SpecError
from core import contexts
from diffs import standing


def versions(args):
    """(the spec before, the spec after, its path, the name of the story) that a command line speaks of. `--others <folder>`:
    the story is one of several files; the other spec files, as their part of it leaves them, stand in that folder, and the
    words this spec takes after the story are read from the files of that folder. Before the story they are read next to the
    spec, as always; only when an earlier story of the same line took a word that is not given there, from the folder too"""
    args, others = list(args), None
    if '--others' in args:
        k = args.index('--others'); others = args[k + 1]; del args[k:k + 2]
        if not os.path.isdir(others):
            raise OSError(f'--others {others}: no such folder')
        if '--from' in args:
            raise OSError('--others goes with a story (.fli): with --from, each spec is read next to its own file')
    if '--from' in args:
        before, path = [a for a in args if a != '--from'][:2]
        return fllc.read_spec(before), fllc.read_spec(path), path, os.path.basename(path)
    path = args[0]
    with open(path) as f:
        old = new = f.read()
    versions = [increments.spec_hash(old)]                      # as it is, and after each of the stories: they may be written side by side
    for p in args[1:] or [args[1]]:
        inc = increments.load(p, new)
        if inc.base not in versions:
            if standing.stands(new, inc, path):
                raise SpecError(standing.already(inc, path))
            print(f'! {inc.name} was not written on this version of {os.path.basename(path)}: it says "based on {inc.base}", and this one is {versions[0]}. It is read on the spec as it '
                  f'is. See whether it still says what you want, then write {versions[0]} there', file=sys.stderr)
        old, (new, _) = new, increments.apply(new, inc)
        versions.append(increments.spec_hash(new))

    def linked(text, folder):
        with contexts.beside(folder):
            try:
                return fllc.link(text, path)
            except SpecError as e:
                raise SpecError(contexts.not_given(e, folder)) if ' does not publish ' in str(e) else e
    after = linked(new, others)
    try:
        before = linked(old, None)
    except SpecError:
        if not others:
            raise
        before = linked(old, others)
    return before, after, path, f'{inc.name} ({getattr(inc, "story", None) or "no title"})'


def broken(errors, args):
    """what to tell of a story after which the spec is wrong: what, in short, and how to see it in plain words"""
    said = str(errors)
    was = re.match(r'the old version has (\d+ errors?), so nothing can be proved about it: (?:\[\w+\] )?(.*?)(?:; the new version has \d+ error.*)?$', said, re.S)
    if was:                                                    # then the story is not the first thing to look at
        first = 'the first is: ' if not was[1].startswith('1 ') else ''
        return f'Without this story the spec has {was[1]} already: {first}{cut(was[2])}\nPut that right first. To see it in plain words: fll check {args[args.index("--from") + 1] if "--from" in args else args[0]}'
    got = re.match(r'the new version has (\d+ errors?), so nothing can be proved about it: (?:\[\w+\] )?(.*)', said, re.S)
    if not got:
        return said
    after = args[args.index('--from') + 2] if '--from' in args else 'next.fll'
    make = '' if '--from' in args else f'fll increments apply {" ".join(args)} -o next.fll && '
    first = 'the first is: ' if not got[1].startswith('1 ') else ''
    return f'With this story the spec has {got[1]}: {first}{cut(got[2])}\nTo see it in plain words, with a case: {make}fll check {after}'


def cut(said):
    """a finding without its case"""
    return re.split(r': counterexample|; before:', said)[0]


def mistakes(text, path):
    """what the quick checks find wrong in a spec, no proof is run: [what is said of it]"""
    return [said for level, _, said in fllc.check_text(text, light=True, path=path).findings if level == 'error']


def not_right(old, new, path, args):
    """[the line that says that the spec is wrong before this story, or with it]: what is told of such a story may not be what it does"""
    for text, which in ((old, 'the old'), (new, 'the new')):
        if wrong := mistakes(text, path):
            said = f'{which} version has {len(wrong)} error{"s" * (len(wrong) > 1)}, so nothing can be proved about it: {wrong[0]}'
            return ['**Not right yet.** ' + '. '.join(broken(said, args).split('\n')) + '.']
    return []
