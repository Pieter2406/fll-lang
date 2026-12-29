"""The spec before and after a story, as a command line names them (story.py, gaps.py, unsaid.py, slice.py, answers.py)."""
import os
import fllc, increments
from fllc import SpecError
from core import contexts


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
    for p in args[1:] or [args[1]]:
        inc = increments.load(p, new)
        old, (new, _) = new, increments.apply(new, inc)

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
