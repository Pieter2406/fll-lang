#!/usr/bin/env python3
"""What did a rule say on that day, from when until when, and which change brought it? Made from git, which stays the source.

  python3 checker/history.py FOLDER ID                   every version of a rule, word, limit or command: what it said, from when until when
  python3 checker/history.py FOLDER ID --on 2026-12-24   what it said at the end of that day (UTC), or --on 2026-12-24T09:30
  python3 checker/history.py FOLDER CONTEXT --on DAY     the whole spec of then
  python3 checker/history.py FOLDER --find WORDS [--on DAY]
                                                         search in everything that was ever written there, also in what is gone
  python3 checker/history.py FOLDER -o history.db        keep it as one file, which answers at once; again on the same file reads only what is new

In place of FOLDER that file works too. ID is a name (R4c, Owner, take_new) or Context.name (Shop.Orders.R4c).

It follows the commits of the branch that you are on, one after the other (the first parent of each merge): a version counts from the moment that
it came in this branch. That is not yet live: `live.py` says what was deployed. A remark, a space or another place in the file makes no new version.
Specs in the notation before v0.4 are in it as they were written. A file that could not be read is named, with the days that it was so.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import datetime, re, sqlite3, subprocess
import fllc, increments
from core import ends
from core.repo import git
from core.whole import keeps
from rulebook.reading import Ask, parts, spaced

TABLES = """
create table made(folder text, last text, by text);
create table moment(n integer primary key, sha text, at int, subject text);
create table version(id integer primary key, context text, kind text, name text, text text, file text, since int, until int);
create index named on version(name);
create index spec on version(context);
create table there(path text, context text, kind text, name text, text text, primary key(path, context, kind, name)) without rowid;
create index who on there(context, kind, name);
create table unread(path text, why text, since int, until int);
create virtual table words using fts5(body);
"""
MADE_BY = '1'                                                  # raise it when a version is read in another way: an old file is then made again
OLD_SECTIONS = {'glossary': 'word', 'rules': 'rule', 'commands': 'command', 'invariants': 'invariant', 'promises': 'promise', 'axioms': 'axiom', 'obligations': 'obligation',
                'queries': 'query'}


def said(body):
    """a statement without its remarks, each line without what is behind it"""
    lines = [increments.strip_comment(l).rstrip() for l in body.split('\n')]
    lines = [l for l in lines if l.strip()]
    pad = min((len(l) - len(l.lstrip()) for l in lines), default=0)
    return '\n'.join(l[pad:] for l in lines)


def old(text):
    """[(kind, name, text)] of a spec before v0.4: a statement is a line with the deeper lines under it, and it is called after its first word"""
    out, kind, depth = [], None, None
    for raw in text.split('\n'):
        line = increments.strip_comment(raw).rstrip()
        if not line.strip():
            continue
        ind = len(line) - len(line.lstrip())
        if ind == 0:
            kind, depth = OLD_SECTIONS.get(line.split()[0]), None
            continue
        if kind is None:
            continue
        depth = ind if depth is None else depth
        if ind <= depth:
            name = re.match(r'[^\s(:]+', line.strip())
            out.append([kind, line.strip().split(':')[0] if kind == 'word' else name[0], []] if name and not line.strip().startswith('apply ') else ['', '', []])
        out[-1][2].append(line)
    return [(k, n, '\n'.join(ls)) for k, n, ls in out if k]


def statements(text):
    """{(context, kind, name): what it says} of one spec; ValueError with why not"""
    m = re.search(r'(?m)^context +(\S+)', text)
    if not m:
        raise ValueError('it has no context')
    try:
        if fllc.is_old(text):
            got = old(text)
        else:
            got = [(kind, fllc.one_word(name) if kind == 'word' else name, body) for kind, name, body, _, _ in parts(text)]
            own = increments.Doc(text).section('settings')
            got += [('limit', p.text.split()[0], p.text) for i in (own[2] if own else []) for p in increments.setting_parts(i)]
    except Exception as e:                                     # whatever a file of long ago does to a reader of today: it is named, and the rest goes on
        raise ValueError(str(e).split('\n')[0] or type(e).__name__)
    out = {}
    for kind, name, body in got:
        key = (m[1], kind, name)
        out[key] = out[key] + '\n' + said(body) if key in out else said(body)
    return out


class Blobs:
    """the files of git, asked one after the other from one process"""
    def __init__(self, top):
        self.p = subprocess.Popen(['git', 'cat-file', '--batch'], cwd=top, stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def text(self, sha):
        self.p.stdin.write(sha.encode() + b'\n')
        self.p.stdin.flush()
        size = int(self.p.stdout.readline().split()[2])
        got = self.p.stdout.read(size)
        self.p.stdout.read(1)
        return got.decode('utf-8', errors='replace')

    def close(self):
        self.p.stdin.close()
        self.p.stdout.close()
        self.p.wait()


def changed(top, folder, last):
    """[(sha, when, subject, [(path, the blob of after it or None)])] of the commits that touched a spec here, the oldest first"""
    raw = git(top, 'log', '--first-parent', '-m', '--reverse', '--raw', '--no-abbrev', '--no-renames', '-z', '--format=%x01%H%x02%ct%x02%s', f'{last}..HEAD' if last else 'HEAD',
              '--', f':(glob){folder}**/*.fll' if folder else ':(glob)**/*.fll')
    out = []
    for one in raw.split('\x01')[1:]:
        head, _, rest = one.partition('\0')
        sha, at, subject = head.split('\x02')
        bits, files = [b for b in rest.split('\0') if b.strip()], []
        for what, path in zip(bits[::2], bits[1::2]):
            _, _, _, new, kind = what.strip().lstrip(':').split()
            files.append((path, None if kind[0] == 'D' else new))
        out.append((sha, int(at), subject, files))
    return out


def build(folder, dst=':memory:'):
    """the history of all specs in this folder; an index that is there is carried on when it is of this branch"""
    top = git(folder, 'rev-parse', '--show-toplevel').strip()
    inside = git(folder, 'rev-parse', '--show-prefix').strip()
    if git(folder, 'rev-parse', '--is-shallow-repository').strip() == 'true':
        raise Ask('git has only the last commits here, and the history would begin with those. First: git fetch --unshallow')
    db, last = None, None
    if dst != ':memory:' and os.path.exists(dst):
        db = opened(dst)
        made = db.execute('select folder, last, by from made').fetchone()
        if made and made[0] == inside and made[2] == MADE_BY and made[1] in git(top, 'rev-list', '--first-parent', 'HEAD').split():
            last = made[1]
        else:
            db.close()
            db = os.remove(dst)
    if db is None:
        db = sqlite3.connect(dst)
        db.executescript(TABLES)
    head = git(top, 'rev-parse', 'HEAD').strip()
    blobs = Blobs(top)
    try:
        with db:                                               # all of it, or as it was
            for commit in changed(top, inside, last):
                step(db, blobs, *commit)
            db.execute('delete from made')
            db.execute('insert into made values(?,?,?)', (inside, head, MADE_BY))
    finally:
        blobs.close()
    return db


def step(db, blobs, sha, at, subject, files):
    """one commit: what each file says now, and for each statement whether that is another text than before"""
    at = max(at, db.execute('select coalesce(max(at), 0) from moment').fetchone()[0])        # a clock that was wrong does not turn time back
    n = db.execute('insert into moment(sha, at, subject) values(?,?,?)', (sha, at, subject)).lastrowid
    keys = set()
    for path, blob in files:
        keys |= {tuple(k) for k in db.execute('select context, kind, name from there where path = ?', (path,))}
        db.execute('delete from there where path = ?', (path,))
        db.execute('update unread set until = ? where path = ? and until is null', (n, path))
        if blob:
            try:
                now = statements(blobs.text(blob))
            except ValueError as e:
                db.execute('insert into unread values(?,?,?,null)', (path, str(e), n))
                continue
            db.executemany('insert into there values(?,?,?,?,?)', [(path, *k, text) for k, text in now.items()])
            keys |= set(now)
    for k in keys:
        now = db.execute('select text, path from there where context = ? and kind = ? and name = ? order by path limit 1', k).fetchone()
        was = db.execute('select id, text from version where name = ? and context = ? and kind = ? and until is null', (k[2], k[0], k[1])).fetchone()
        if was and now and ' '.join(was[1].split()) == ' '.join(now[0].split()):
            db.execute('update version set file = ? where id = ?', (now[1], was[0]))
            continue
        if was:
            db.execute('update version set until = ? where id = ?', (n, was[0]))
        if now:
            i = db.execute('insert into version(context, kind, name, text, file, since) values(?,?,?,?,?,?)', (*k, now[0], now[1], n)).lastrowid
            db.execute('insert into words(rowid, body) values(?,?)', (i, spaced(f'{k[2]} {now[0]}')))


def opened(path):
    db = sqlite3.connect(path)
    try:
        db.execute('select 1 from made, version limit 1')
    except sqlite3.DatabaseError:
        db.close()
        raise Ask(f'{path} is no history made by `history.py`')
    return db


def source(place):
    if os.path.isdir(place):
        return build(place)
    if not os.path.isfile(place):
        raise Ask(f'there is no {place}')
    return opened(place)


# ---------------------------------------------------------------- questions

def moment(text):
    """a day or a minute, in seconds: the end of that day, or that minute (UTC)"""
    try:
        t = datetime.datetime.fromisoformat(text)
    except ValueError:
        raise Ask(f'{text} is no day: write it as 2026-12-24 or 2026-12-24T09:30')
    day = re.fullmatch(r'\d{4}-\d\d-\d\d', text)
    t = t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)
    return int(t.timestamp()) + (86399 if day else 0)


def shown(at):
    return datetime.datetime.fromtimestamp(at, datetime.timezone.utc).strftime('%Y-%m-%d %H:%M')


ROWS = '''select v.context, v.kind, v.name, v.text, v.file, a.at, a.sha, a.subject, b.at, b.sha, b.subject
          from version v join moment a on a.n = v.since left join moment b on b.n = v.until where '''
THEN = ' and a.at <= ? and (b.at is null or b.at > ?)'


def told(row, brief=False):
    context, kind, name, text, file, at, sha, subject, end, by, why = row
    when = f'{shown(at)} until {shown(end) if end else "now"}'
    if brief:
        return f'{context}.{name} ({kind})  {when}\n    ' + ' '.join(text.split())[:160]
    return '\n'.join([f'{context}.{name} ({kind})  {when}  {file}', *('  ' + l for l in text.split('\n')), f'  came with {sha[:7]}: {subject}', *([f'  went with {by[:7]}: {why}'] if end else [])])


def asked(db, name, on=None):
    """the versions of what this name can mean, the last first; or all of a context, as it was then"""
    then, at = (THEN, (on, on)) if on is not None else ('', ())
    order = ' order by a.at desc, a.n desc, v.id'
    got = db.execute(ROWS + 'v.name = ?' + then + order, (name, *at)).fetchall()
    if not got and '.' in name:
        got = db.execute(ROWS + 'v.context = ? and v.name = ?' + then + order, (*name.rsplit('.', 1), *at)).fetchall()
    if got:
        return '\n\n'.join(told(r) for r in got)
    if on is not None and (got := db.execute(ROWS + 'v.context = ?' + then + ' order by v.id', (name, *at)).fetchall()):
        return f'{name} on {shown(on)}: {len(got)} statements\n\n' + '\n\n'.join(told(r) for r in got)
    ever = db.execute('select count(*) from version where name = ? or context = ? or context || "." || name = ?'.replace('"', "'"), (name,) * 3).fetchone()[0]
    first = db.execute('select min(at) from moment').fetchone()[0]
    if on is not None and ever:
        raise Ask(f'{name} did not stand there at {shown(on)}; without --on you see when it did')
    if on is not None and first is not None and on < first:
        raise Ask(f'this history begins on {shown(first)}')
    raise Ask(f'{name} is a context: ask for a day too, with --on' if ever else f'nothing was ever called {name}; --find searches')


def find(db, text, on=None, most=20):
    ws = list(dict.fromkeys(re.findall(r'\w{2,}', spaced(text).lower())))
    if not ws:
        raise Ask('say what to search for')
    then, at = (THEN, (on, on)) if on is not None else ('', ())
    got = db.execute(ROWS.replace('where', 'join words on words.rowid = v.id where') + 'words match ?' + then + ' order by bm25(words) limit ?',
                     (' OR '.join(f'"{w}"' for w in ws), *at, most)).fetchall()
    return '\n'.join(told(r, True) for r in got) or 'nothing found'


def unread(db, on=None):
    """what the history does not hold, in a line for each file"""
    rows = db.execute('select u.path, u.why, a.at, b.at from unread u join moment a on a.n = u.since left join moment b on b.n = u.until order by a.at, u.path').fetchall()
    return [f'{path} could not be read from {shown(a)} until {shown(b) if b else "now"}: {why}' for path, why, a, b in rows if on is None or a <= on and (b is None or b > on)]


def main():
    args, opts = sys.argv[1:], {}
    while k := next((a for a in args if a in ('-o', '--on', '--find')), None):
        i = args.index(k)
        if i + 1 == len(args) or k in opts:
            ends.usage(__doc__)
        if k == '--find':                                      # all words up to the next option
            j = next((n for n, a in enumerate(args) if n > i and a in ('-o', '--on')), len(args))
            opts[k] = ' '.join(args[i + 1:j])
            del args[i:j]
        else:
            opts[k] = args[i + 1]
            del args[i:i + 2]
    if any(a.startswith('-') for a in args) or len(args) != (1 if '--find' in opts or '-o' in opts else 2) or '-o' in opts and len(opts) > 1:
        ends.usage(__doc__)
    try:
        if '-o' in opts:
            keeps(opts['-o'])
            db = build(args[0], opts['-o'])
            n, m, first = (db.execute(q).fetchone()[0] for q in ('select count(*) from version', 'select count(*) from version where until is null', 'select min(at) from moment'))
            print(f'{opts["-o"]}: {n} versions of statements' + (f' since {shown(first)}' if first else '') + f'; {m} stand there now')
            lost = unread(db)
            if lost:
                print(f'{len(lost)} times a file could not be read, so these are not in it:\n  ' + '\n  '.join(lost[:20]) + (f'\n  and {len(lost) - 20} more' if len(lost) > 20 else ''))
            return
        db, on = source(args[0]), moment(opts['--on']) if '--on' in opts else None
        try:
            print(find(db, opts['--find'], on) if '--find' in opts else asked(db, args[1], on))
        finally:
            if lost := unread(db, on):
                print(f'not in this history: {lost[0]}' + (f', and {len(lost) - 1} more times' if len(lost) > 1 else ''), file=sys.stderr)
    except (Ask, OSError, fllc.SpecError, increments.IncError) as e:
        ends.stop(e)


if __name__ == '__main__':
    main()
