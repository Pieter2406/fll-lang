#!/usr/bin/env python3
"""The rules of all apps in one place to ask, and the brief for one task. It only reads: a rule changes in its spec, in git.

  A story in words, the way every story starts (checker/README.md, "From a story to code"):
  python3 checker/rules.py pick APP story.md -o pick.md    step 1, for an AI: which spec files does the story change? It answers with names
  python3 checker/rules.py build APP story.md FILE.fll … [--contract FILE] -o build.md
                                                           step 2, for one AI: story, contract and those files whole. In place of the names:
                                                           a .txt file with the answer of step 1
  APP may also be a folder with the specs of many apps, or its index (rules.db). When their index is too long to read, `pick` shows the
  files that fit the story best, with the rest of those apps and every related file. `build` then gets the folder.

  python3 checker/rules.py index FOLDER -o rules.db        every rule, word, limit and command of the specs, and what speaks of what
  python3 checker/rules.py rule rules.db ID                what a rule, word, limit or command says, and where it stands
  python3 checker/rules.py uses rules.db ID                who speaks of it, directly or through a word: what to look at when it changes
  python3 checker/rules.py find rules.db WORDS             search; for looking around, never to pick the rules that bind a task
  python3 checker/rules.py relations FOLDER                are the relations beside the specs right? Exit 1 when one is not (rulebook/beside.py)
  python3 checker/rules.py relations FOLDER --missing      what looks like a relation and stands in no such file: somebody decides
  python3 checker/rules.py shared FOLDER CONTEXT           which shared rules apply to this app, and who handles each
  python3 checker/rules.py brief FOLDER CONTEXT [story.fli …] [--with CONTEXT …] [-o brief.md]
                                                           what an AI (or a person) gets before it builds something in CONTEXT
  python3 checker/rules.py pin FOLDER CONTEXT … [-o pinned.json]
                                                           the rules an app follows, as one file for the app's own repo: its gate reads it
  python3 checker/rules.py behind FOLDER pinned.json       which pinned rules changed, went or came since; exit 1 when some did

APP is a folder of specs (specs/shop, with specs/shop.fll when that is there) or one spec.
ID is a name (R4, Owner, open_from, land) or, when several specs have it, Context.name (Docking.R4).
In place of FOLDER and rules.db either works: a folder is read again each time (a few seconds), so it is never out of date.

The brief is put together by fixed steps, not by a search, so nothing that binds is left out because it was not found:
  1. the obligations of every context this one uses       2. the whole spec of the context, after the story, with the words it takes
  3. of each context named by --with: its words, commands and events       4. the ids to satisfy, by what shows that they hold
Which other context a task touches cannot be read from a spec; contexts whose text names this app are listed on stderr as a hint.
"""

import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import collections, json, re
import drift, fllc, increments, sqlite3
from core import ends
from core.whole import keeps, page as save
from rulebook import beside, relations
from rulebook.reading import Ask, Reader, spaced, specs
from rulebook.index import build
from rulebook.briefs import CONTRACT, TOO_LONG, app_specs, brief, build_brief, face, paths_of, pick, strip   # noqa: F401
from rulebook.pinned import behind, pin


def source(where):
    """the index: a file made by `index`, or a folder that is read now"""
    if os.path.isdir(where):
        return build(where)
    if not os.path.isfile(where):
        raise Ask(f'there is no {where}')
    db = sqlite3.connect(f'file:{os.path.abspath(where)}?mode=ro', uri=True)
    try:
        db.execute('select 1 from item, file limit 1')
    except sqlite3.DatabaseError:
        raise Ask(f'{where} is no index made by this version of `rules.py index`')
    return db


def too_long(app):
    """is there so much that `pick` may not show all? One app (specs/shop with specs/shop.fll) is always shown whole"""
    return os.path.isdir(app) and not os.path.isfile(os.path.normpath(app) + '.fll') and sum(os.path.getsize(f) for f in paths_of(app).values()) > TOO_LONG


# ---------------------------------------------------------------- questions
FIELDS = 'id, app, context, kind, name, rank, text, file, line'
Item = collections.namedtuple('Item', FIELDS)


def named(db, name):
    """every item an ID can mean"""
    got = [Item(*r) for r in db.execute(f'select {FIELDS} from item where name = ? order by context, id', (name,))]
    if not got and '.' in name:
        context, last = name.rsplit('.', 1)
        got = [Item(*r) for r in db.execute(f'select {FIELDS} from item where context = ? and name = ? order by id', (context, last))]
    if not got:
        raise Ask(f'nothing is called {name}; `find` searches')
    return got


def where(x):
    return f'{x.context}.{x.name}' + (f' ({x.kind}' + (f', {x.rank}' if x.rank else '') + ')') + f'  {x.file}' + (f':{x.line}' if x.line else '')


def rule(db, name):
    return '\n\n'.join(where(x) + '\n' + '\n'.join('  ' + l for l in x.text.split('\n')) for x in named(db, name))


def users(db, x):
    """([who speaks of it], [who speaks of it through one of those]); a context has all that stands in it only as `uses`"""
    seen, steps, now = {x.id}, [], [x.id]
    while now:
        found = [i for j in now for i, in db.execute('select src from link where dst = ?', (j,)) if i not in seen]
        now = list(dict.fromkeys(found))
        seen |= set(now)
        steps.append([Item(*db.execute(f'select {FIELDS} from item where id = ?', (i,)).fetchone()) for i in now])
        # a word that holds this one, a rule or a command does not make what speaks of *that* depend on it
        now = [y.id for y in steps[-1] if y.kind in ('meaning', 'function')]
    return steps[0], [y for s in steps[1:] for y in s]


def uses(db, name):
    out = []
    for x in named(db, name):
        first, then = users(db, x)
        apps = sorted({y.app for y in first + then})
        out.append(f'{where(x)}\n  used by {len(first) + len(then)} items in {len(apps)} apps' + (': ' + ', '.join(apps) if apps else ''))
        for title, group in (('', first), ('through a meaning or function', then)):
            if group and title:
                out[-1] += f'\n  {title}:'
            for y in sorted(group, key=lambda y: (y.context, y.kind, y.line, y.name)):
                out[-1] += '\n    ' + where(y)
        if rel := relations.of(db, x.id, lambda i: where(Item(*db.execute(f'select {FIELDS} from item where id = ?', (i,)).fetchone()))):
            out[-1] += '\n  related:\n    ' + '\n    '.join(rel)
    return '\n\n'.join(out)


def find(db, text, most=20):
    ws = dict.fromkeys(re.findall(r'\w{2,}', spaced(text).lower()))
    if not ws:
        raise Ask('say what to search for')
    got = db.execute(f'select {", ".join("item." + f for f in FIELDS.split(", "))} from words join item on item.id = words.rowid where words match ? '
                     'order by bm25(words) limit ?', (' OR '.join(f'"{w}"' for w in ws), most))
    return '\n'.join(where(x) + '\n    ' + drift.cell(' '.join(x.text.split()), 160) for x in (Item(*r) for r in got)) or 'nothing found'


def related(place, missing):
    """(the lines of `relations`, how it ends)"""
    if missing:
        got = relations.may_be(specs(place))
        return '\n'.join(f'{at}\n    {says}' for at, says in got) or 'nothing that looks like a relation is missing', 0
    db = source(place)
    bad = relations.wrong(db)
    n = relations.told(db)
    return '\n'.join([f'✗ {f}: {says}' for f, says in bad] + [f'{"✗" if bad else "✓"} {sum(k for _, k in n)} relations are right' + (': ' + ', '.join(f'{k} {kind}' for kind, k in n) if n else '')
                                                            + (f'; {len(bad)} things are wrong' if bad else '')]), 1 if bad else 0


def shared(root, context):
    """who handles which shared rule of an app"""
    got = next(((f, s) for _, f, s, _ in specs(root) if s.context == context), None)
    if not got:
        raise Ask(f'there is no context {context}')
    f, s = got
    groups, out = beside.sorted_out(f, s.inherited + s.obligations), []
    for by, title in (('builder', 'For who builds a story'), ('release check', 'For the check before a release'), ('platform', 'The platform takes care'), ('does not apply', 'Does not apply')):
        if groups[by]:
            out.append(f'{title}:')
            out += [f'  {o["id"]}: {o["text"]}' + (f'\n      {"not so" if by == "does not apply" else "nobody said of this app whether it is so"}: {", ".join(why)}' if why else '') for o, why in groups[by]]
    return '\n'.join(out) or f'no shared rule binds {context}'


def main():
    args, opts = sys.argv[1:], collections.defaultdict(list)
    while True:
        k = next((i for i, a in enumerate(args) if a in ('-o', '--with', '--contract')), None)
        if k is None:
            break
        if k + 1 == len(args):
            ends.cannot(f'{args[k]} needs a value')
        opts[args[k]].append(args[k + 1])
        del args[k:k + 2]
    try:
        mode, place, *rest = args
        if mode == 'index' and not rest and opts['-o']:
            keeps(opts['-o'][-1])
            db = build(place, opts['-o'][-1])
            n, m = (db.execute(f'select count(*) from {t}').fetchone()[0] for t in ('item', 'link'))
            print(f'{opts["-o"][-1]}: {n} items, {m} links')
        elif mode in ('rule', 'uses') and len(rest) == 1:
            print({'rule': rule, 'uses': uses}[mode](source(place), rest[0]))
        elif mode == 'find' and rest:
            print(find(source(place), ' '.join(rest)))
        elif mode == 'relations' and rest in ([], ['--missing']):
            text, end = related(place, bool(rest))
            print(text)
            sys.exit(end)
        elif mode == 'shared' and len(rest) == 1:
            print(shared(place, rest[0]))
        elif mode == 'brief' and rest:
            text, hint = brief(place, rest[0], rest[1:], opts['--with'])
            if hint:
                print('these name the app too; add with --with what the task talks to: ' + ', '.join(hint), file=sys.stderr)
            if opts['-o']:
                save(opts['-o'][-1], text)
            else:
                print(text)
        elif mode == 'pick' and len(rest) == 1 or mode == 'build' and rest:
            many = mode == 'pick' and (os.path.isfile(place) and not place.endswith('.fll') or too_long(place))
            text = pick(place, rest[0], source(place) if many else None) if mode == 'pick' else build_brief(place, rest[0], rest[1:], (opts['--contract'] or [CONTRACT])[-1])
            if mode == 'pick' and not many and len(paths_of(place)) == 1:
                print('this app has one spec file: there is nothing to pick, go on with `rules.py build`', file=sys.stderr)
            if opts['-o']:
                save(opts['-o'][-1], text)
            else:
                print(text, end='')
        elif mode == 'pin' and rest:
            text = json.dumps(pin(place, rest), ensure_ascii=False, indent=1) + '\n'
            if opts['-o']:
                save(opts['-o'][-1], text)
            else:
                print(text, end='')
        elif mode == 'behind' and len(rest) == 1:
            with open(rest[0], encoding='utf-8') as h:
                old = json.load(h)
            if not isinstance(old, dict) or 'contexts' not in old or 'shared' not in old:
                raise Ask(f'{rest[0]} is not made by `rules.py pin`')
            got = behind(place, old)
            print('\n'.join(got) or 'nothing changed')
            sys.exit(1 if got else 0)
        else:
            raise ValueError
    except json.JSONDecodeError as e:
        ends.cannot(f'no JSON: {e}')
    except (Ask, OSError, UnicodeDecodeError, fllc.SpecError, increments.IncError) as e:
        ends.stop(e)
    except ValueError:
        ends.usage(__doc__)


if __name__ == '__main__':
    main()
