"""What the specs of a repository say otherwise than in an older version, in plain English (F34). This is `fll read --since`.

Usage: python3 english.py --since main                 every spec from this folder down that changed since this branch left main
       python3 english.py app.fll --since v1.2         one spec, since a tag, a branch or a commit

It writes out both versions of each spec, as changes.py does for a story, so nothing that is otherwise is missed. Above it stand the stories that came in since, and whether
something was changed without one. It ends with 0, or with 2 when it could not look at all of it: then it says at which spec, and why.
"""
import os, tempfile
import fllc, grammar
from changes import Changes, told
from core import ends
from core.repo import changes, git, unpacked
from diffs.apply import apply
from diffs.doc import Doc, canonical_hash, spec_hash
from diffs.history import history_path, stored
from diffs.increment import Increment
from diffs.lines import IncError
from english import fold, item, row, warned
from fllc import SpecError


def parted(top, since):
    """the commit to compare with: the older version, or where this branch left it when that went on by itself"""
    there = git(top, 'rev-parse', '--verify', '--quiet', since + '^{commit}', must=False) if not since.startswith('-') else None
    if not there:
        ends.cannot(f'there is no version, branch or commit {since} here. Did you `git fetch`, with its tags?')
    base = git(top, 'merge-base', 'HEAD', there.strip(), must=False)
    if not base:
        ends.cannot(f'this branch and {since} have no commit in common. Is it a clone without its history? Then `git fetch --unshallow`')
    return base.strip()


def specs(top, base, here, files):
    """[(the path then, or None, the path now, or None)] of the specs that are not the same"""
    moved, new = changes(top, base)
    out = [*moved.items(), *((None, p) for p in new)]
    ours = lambda p: p.endswith('.fll') and not p.endswith('.next.fll')
    out = sorted({(a if a and ours(a) else None, b if b and ours(b) else None) for a, b in out} - {(None, None)}, key=lambda x: x[1] or x[0])
    if files:
        return [next((x for x in out if x[1] == f), (f, f)) for f in files]
    return [x for x in out if here == '.' or (x[1] or x[0]).startswith(here + '/')]


def came(before, after, was, now):
    """([(name, title)] of the stories since, [names of those taken back], was something changed without a story?)"""
    known, new, back = [(x['increment'], x.get('source')) for x in before], [], []
    for x in after:
        if (x['increment'], x.get('source')) in known:
            known.remove((x['increment'], x.get('source')))
        else:
            new.append(x)
    names = []
    for x in new:
        name = x['increment'].removeprefix('revert ')
        if name == x['increment']:
            names.append((name, x.get('story') or ''))
        elif name in [n for n, _ in names]:
            names = [n for n in names if n[0] != name]
        else:
            back.append(name)
    return names, back, not followed(new, was, now)


def followed(new, was, now):
    """do these stories give the spec of now from the one of then?"""
    at = spec_hash(was)
    for x in new:
        if x['before'] != at:
            break
        at = x['after']
    else:
        if at == spec_hash(now):
            return True
    try:
        text = was
        for x in new:
            text, _ = apply(text, Increment(x['source'], x['increment'], grammar.several(now)))
        return canonical_hash(Doc(text)) == canonical_hash(Doc(now))
    except (IncError, KeyError, TypeError, AttributeError):
        return False


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def one(top, folder, was, now, shown, since):
    """the lines of one spec, or none when it says the same"""
    if not now:
        return [f'# {os.path.basename(was)}', '', f'This spec is gone: {was}.', '']
    text = read(os.path.join(top, now))
    page = Changes(new := fllc.whole(text, os.path.join(top, now)), new, shown).b
    if not was or not os.path.exists(os.path.join(folder, was)):
        return [f'# {new.context}', '', f'This spec is new, with {len(new.commands)} action{"s" * (len(new.commands) != 1)}: `fll read {shown}` tells all of it.', '']
    before = read(os.path.join(folder, was))
    try:
        old = fllc.whole(before, os.path.join(folder, was))
    except SpecError as e:
        raise SpecError(f'as it was then, this version of FLL cannot read it: {str(e).replace(folder + os.sep, "")}')
    got = list(Changes(old, new, shown).lines())
    taken = lambda s: [(x['id'], item(x['text'], x)) for x in s.axioms + s.obligations if x.get('inherited')]
    got += page.chapter('Taken from other specs, and written there', told(taken(old), taken(new)))
    if not got and was == now:
        return []
    out = [f'# {new.context}', '']
    if was != now:
        out += [f'It was called {was}, and is {now} now.', '']
    hp = history_path(os.path.join(folder, was))
    here = history_path(os.path.join(top, now))
    if got or os.path.exists(here):
        then = git(top, 'show', f'{since}:{history_path(was)}', must=False)
        with open(hp, 'w', encoding='utf-8') as f:
            f.write(then or '[]')
        names, back, beside = came(stored(hp), stored(here), before, text)
        out += ['Stories since then:', '', *[fold(f'{n}{": " + t if t else ""}', '- ') for n, t in names], ''] if names else []
        out += [fold(f'Taken back since then: {row(back)}.', ''), ''] if back else []
        if beside and got:
            out += [fold('**Not all of this came with a story.** Somebody changed the spec by hand, and no story says why.' if names or back else
                         '**No story brought this.** Somebody changed the spec by hand, and no story says why.', ''), '']
    return out + (got or ['It says the same as then.', ''])


def tell(argv):
    """(the whole text, could it look at everything?)"""
    k = argv.index('--since')
    since, files = (argv[k + 1:] or [''])[0], argv[:k] + argv[k + 2:]
    if not since:
        ends.cannot('--since what? A version, a branch or a commit: fll read --since main')
    if odd := [f for f in files if not f.endswith('.fll')]:
        ends.cannot(f'with --since only specs (.fll) can be named, and {odd[0]} is none')
    for f in files:
        open(f, encoding='utf-8').close()
    here = os.path.realpath(os.path.dirname(files[0]) or '.' if files else '.')
    top = git(here, 'rev-parse', '--show-toplevel', must=False)
    if not top:
        ends.cannot(f'{here} is not in a git repository')
    top = os.path.realpath(top.strip())
    inside = lambda p: os.path.relpath(os.path.realpath(p), top).replace(os.sep, '/')
    if away := [f for f in files if inside(f).startswith('../')]:
        ends.cannot(f'{away[0]} is in another repository')
    base = parted(top, since)
    out, missed = [f'What the specs say otherwise since {since} ({git(top, "show", "-s", "--format=%h, %cs", base).strip()}).', ''], []
    with tempfile.TemporaryDirectory() as t:
        folder = os.path.join(os.path.realpath(t), 'then', 'repository')      # what stands beside it is ours too: a spec also looks there for others
        os.makedirs(folder)
        unpacked(top, base, folder)
        told_ = []
        for was, now in specs(top, base, inside('.'), [inside(f) for f in files]):
            shown = os.path.relpath(os.path.join(top, now or was))
            try:
                lines = one(top, folder, was, now, shown, base)
                told_ += warned('\n'.join(lines), os.path.join(top, now)).replace(top + os.sep, '').split('\n') if lines and now else lines
            except (SpecError, IncError, UnicodeDecodeError) as e:
                missed.append(shown)
                e = 'it is no text (or not saved as UTF-8)' if isinstance(e, UnicodeDecodeError) else e
                told_ += [f'# {shown}', '', fold(f'**This one is not told.** {str(e).replace(top + os.sep, "").replace(folder + os.sep, "")}', ''), '']
    if not told_ and not files and not any(p.endswith('.fll') for p in git(here, 'ls-files', '-co', '--exclude-standard').split('\n')):
        ends.cannot('there is no spec (.fll) in this folder or below it, so there is nothing to compare')
    out += told_ or ['They say the same as then.', '']
    if told_ and not missed:
        out.append('What is not named here stayed as it was.')
    return '\n'.join(out).rstrip() + '\n', not missed
