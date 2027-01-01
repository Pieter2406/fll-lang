"""The files among very many that fit a story, by a script: two word searches together, then all of those apps and what is related to them."""
import re
from .reading import spaced

BEST = 10                                                       # of 20 stories among 2,558 files: 10 brought every file that was needed, 5 missed one story


def ranked(db, story):
    """[the number of each file], the best first: its names and its whole text are searched apart, and the two orders count alike"""
    words = ' OR '.join(f'"{w}"' for w in dict.fromkeys(re.findall(r'\w{2,}', spaced(story).lower())))
    every, place = [i for i, in db.execute('select id from file order by name')], {}
    for table in ('names', 'whole') if words else ():
        got = [i for i, in db.execute(f'select rowid from {table} where {table} match ? order by bm25({table}), rowid', (words,))]
        place[table] = {i: n for n, i in enumerate(got)}
    score = lambda i: sum(1 / (10 + p[i]) for p in place.values() if i in p)
    return sorted(every, key=lambda i: -score(i))


def near(db, files):
    """the files with a rule that is related to a rule in one of these"""
    marks = ','.join('?' * len(files))
    q = f'''with mine as (select item.id from item join file on file.context = item.context where file.id in ({marks})),
                 far as (select dst as id from relation where src in mine union select src from relation where dst in mine)
            select distinct file.id from far join item on item.id = far.id join file on file.context = item.context'''
    return [i for i, in db.execute(q, files)]


def short(db, story, most):
    """(what `pick` shows of each file, what is said about the files that are left out)"""
    rows = {i: (name, app, text) for i, name, app, text in db.execute('select id, name, app, shown from file')}
    size = sum(len(t) for _, _, t in rows.values())
    if size <= most:
        return [t for _, _, t in sorted(rows.values())], ''
    best = ranked(db, story)[:BEST]
    apps = {rows[i][1] for i in best}
    take = [i for i, (_, app, _) in rows.items() if app in apps] + near(db, best)
    got = sorted({rows[i] for i in take})
    return [t for _, _, t in got], (f'\n\nThese are {len(got)} of the {len(rows)} spec files: those that fit the words of the story best, all others of the same apps, and '
                                    'those with a related rule. Is the one that the story needs not among them, then do not guess: answer `MISSING` and what you looked for.')
