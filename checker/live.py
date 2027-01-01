#!/usr/bin/env python3
"""Which specs were live at a certain time? Every deployment is a line in live.jsonl, in the folder with the specs, and that file is kept in git.

  python3 checker/live.py record FOLDER APP [--at TIME]   APP goes live with its specs as they are now: call this in the deployment itself
  python3 checker/live.py at FOLDER APP [TIME]            what was live then, and since when; without a time: now
  python3 checker/live.py at FOLDER APP TIME ID …         the same, with what these rules said in it (ID as in history.py)
  python3 checker/live.py check FOLDER                    does every line still match git, and is no earlier line gone or changed?
  python3 checker/live.py print FOLDER APP                only the fingerprint of the specs as they are now

APP is a spec or a folder of specs in FOLDER (done is done.fll and all in done/). TIME is 2026-12-24T09:30 (UTC) or a day: the end of it. A line also
says when it was written, so a deployment that somebody added long after shows as that.

The fingerprint is over the text of every spec of the app, every spec that it takes words or shared rules from, and what stands beside those
(relations, facts, labels): another character gives another fingerprint. A line also holds the commit, so the text itself can be shown, and is
looked at again each time it is asked for. `record` refuses specs that are not committed: nobody could show later what they said.

What it does not prove: nothing is signed or kept outside, so who may write in this repository can also write another history. And it says what
somebody recorded as live: that the code does what the spec says is for the tests of the app (`fll pack`).
It ends with 0, with 1 when a line does not match or nothing was live, and with 2 when it could not look.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import datetime, hashlib, json, subprocess
import fllc, increments, reader
from core import contexts, ends
from core.repo import git
from core.whole import alone, put
from history import moment, shown, statements
from rulebook import beside
from rulebook.briefs import paths_of
from rulebook.reading import Ask

FILE = 'live.jsonl'
KEYS = {'app', 'from', 'recorded', 'commit', 'fingerprint', 'files', 'fll'}


def mark(data):
    return hashlib.sha256(data.replace(b'\r\n', b'\n')).hexdigest()


def belongs(folder, app):
    """the files that say what this app must do: its specs, those that they use, all of these in turn, and what stands beside each"""
    at = os.path.join(folder, app[:-4] if app.endswith('.fll') else app)
    todo = list(paths_of(at if os.path.isdir(at) else at + '.fll').values())
    if not os.path.isdir(at) and not os.path.isfile(at + '.fll'):
        raise Ask(f'there is no spec or folder {app} in {folder}')
    got = set()
    while todo:
        f = os.path.abspath(todo.pop())
        if f in got:
            continue
        got.add(f)
        for name, _ in reader.file(fllc.read_spec(f)).uses:
            if src := contexts.find_context(name, f):
                todo.append(src)
            else:
                raise Ask(f'{f} uses {name}, and there is no such spec')
        up = f[:-4]
        while up != os.path.dirname(up) and len(up) >= len(os.path.abspath(folder)):
            if os.path.isfile(up + beside.END):
                got.add(up + beside.END)
            up = os.path.dirname(up)
    return sorted(got)


def fingerprint(files):
    """one mark over the marks of all files: as `sha256sum` writes them, sorted, so that anybody can work it out without FLL"""
    return hashlib.sha256(''.join(f'{h}  {name}\n' for name, h in sorted(files.items())).encode()).hexdigest()


def now(folder, app):
    """({name: mark} of the files of this app, [their paths in the repository]). What comes with FLL itself (Kernel.…) is called fll:…"""
    top, files, mine = os.path.realpath(git(folder, 'rev-parse', '--show-toplevel').strip()), {}, []
    kernel = os.path.realpath(contexts.KERNEL)
    for f in belongs(folder, app):
        real = os.path.realpath(f)
        with open(f, encoding='utf-8', newline='') as h:
            data = h.read().encode()
        if os.path.dirname(real) == kernel:
            files['fll:' + os.path.basename(f)] = mark(data)
            continue
        name = os.path.relpath(real, top).replace(os.sep, '/')
        if name.startswith('../'):
            raise Ask(f'{f} stands outside this repository, so its text cannot be kept with it')
        files[name] = mark(data)
        mine.append(name)
    return files, mine


def lines(text, name):
    """the deployments in this text, in the order of the file"""
    out = []
    for n, l in enumerate(text.split('\n'), 1):
        if l.strip():
            try:
                x = json.loads(l)
                if not isinstance(x, dict) or not KEYS <= x.keys() or not isinstance(x['files'], dict):
                    raise ValueError
                x['time'], x['late'] = moment(x['from']), moment(x['recorded']) - moment(x['from']) > 86400
            except (ValueError, TypeError, Ask):
                raise Ask(f'{name}, line {n}: this is no deployment as `live.py record` writes it')
            out.append(x)
    return out


def read(folder):
    path = os.path.join(folder, FILE)
    if not os.path.isfile(path):
        return []
    with open(path, encoding='utf-8') as f:
        return lines(f.read(), path)


def called(app):
    return os.path.normpath(app).replace(os.sep, '/').removesuffix('.fll')


def record(folder, app, at=None):
    """adds the line, and gives it"""
    from core.ends import version
    app = called(app)
    files, mine = now(folder, app)
    if dirty := git(folder, 'status', '--porcelain', '--', *(f':(top,literal){m}' for m in mine)).strip():
        raise Ask(f'not committed yet, so nobody could show later what it said: {", ".join(l.split(maxsplit=1)[-1] for l in dirty.splitlines())}')
    clock = int(datetime.datetime.now(datetime.timezone.utc).timestamp())
    stamp = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    x = {'app': app, 'from': stamp(moment(at) if at else clock), 'recorded': stamp(clock), 'commit': git(folder, 'rev-parse', 'HEAD').strip(),
         'fingerprint': fingerprint(files), 'fll': version(), 'files': files}
    path = os.path.join(folder, FILE)
    with alone(folder):
        read(folder)                                           # a damaged file is mended first
        text = ''
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                text = f.read()
        put({path: text + '\n' * bool(text and not text.endswith('\n')) + json.dumps(x, ensure_ascii=False) + '\n'})
    return x


def wrong(folder, x):
    """what does not match of one deployment: its own sum, and each file against git at its commit"""
    out = []
    if fingerprint(x['files']) != x['fingerprint']:
        out.append('the fingerprint is not that of its files')
    for name, h in sorted(x['files'].items()):
        if not name.startswith('fll:'):
            data = blob(folder, x['commit'], name)
            if data is None:
                out.append(f'git has no {name} at {x["commit"][:7]}')
            elif mark(data) != h:
                out.append(f'{name} says something else at {x["commit"][:7]}')
    return out


def blob(folder, commit, name):
    got = subprocess.run(['git', 'cat-file', 'blob', f'{commit}:{name}'], cwd=folder, capture_output=True)
    return got.stdout if got.returncode == 0 else None


def live(folder, app, when):
    """the deployment that was live at this moment, or None. Of two at the same moment the last line counts"""
    app = called(app)
    got = [x for x in read(folder) if x['app'] == app]
    if not got:
        raise Ask(f'no deployment of {app} was ever recorded' + (f'; there are of {", ".join(sorted({x["app"] for x in read(folder)}))}' if read(folder) else ''))
    got = [(x['time'], n, x) for n, x in enumerate(got) if x['time'] <= when]
    return max(got)[2] if got else None


def then(folder, x):
    """{(context, kind, name): what it says} in the specs of this deployment"""
    out = {}
    for name in x['files']:
        if name.endswith('.fll') and not name.startswith('fll:'):
            try:
                out.update(statements(blob(folder, x['commit'], name).decode()))
            except ValueError as e:
                raise Ask(f'{name} at {x["commit"][:7]} cannot be read: {e}')
    return out


def at(folder, app, when=None, ids=()):
    """(the lines, how it ends)"""
    t = moment(when) if when else int(datetime.datetime.now(datetime.timezone.utc).timestamp())
    x = live(folder, app, t)
    if x is None:
        return [f'✗ nothing of {app} was recorded as live at {shown(t)}'], 1
    bad = wrong(folder, x)
    later = min((y['time'] for y in read(folder) if y['app'] == x['app'] and y['time'] > t), default=None)
    out = [f'{"✗" if bad else "✓"} {x["app"]} at {shown(t)}: live from {shown(x["time"])} until {shown(later) if later else "now"}', f'  fingerprint {x["fingerprint"]}',
           f'  commit {x["commit"]}, {len(x["files"])} files, ' + ('and they do not match:' if bad else 'each the same as in git'), *(f'    {b}' for b in bad)]
    if x['late']:
        out.append(f'  written down only on {shown(moment(x["recorded"]))}, more than a day later')
    if bad:
        return out, 1
    said, end = then(folder, x) if ids else {}, 0
    for i in ids:
        got = [(k, text) for k, text in said.items() if i in (k[2], f'{k[0]}.{k[2]}')]
        for k, text in got:
            out += ['', f'{k[0]}.{k[2]} ({k[1]})', *('  ' + l for l in text.split('\n'))]
        if not got:
            out, end = [*out, '', f'✗ {i} was not in it'], 1
    return out, end


def check(folder):
    """(the lines, how it ends)"""
    have, out = read(folder), []
    for n, x in enumerate(have, 1):
        out += [f'✗ {FILE}, deployment {n} ({x["app"]}, {shown(x["time"])}): {b}' for b in wrong(folder, x)]
    path = git(folder, 'rev-parse', '--show-prefix').strip() + FILE
    lost, same = {}, {json.dumps(x, sort_keys=True) for x in have}
    for sha in git(folder, 'log', '--format=%H', '--', FILE).split():
        data = blob(folder, sha, path)
        for x in lines(data.decode(), f'{FILE} at {sha[:7]}') if data else ():
            if json.dumps(x, sort_keys=True) not in same:
                lost[json.dumps(x, sort_keys=True)] = (x, sha)
    out += [f'✗ the deployment of {x["app"]} at {shown(x["time"])} stood there at {sha[:7]}, and is gone or changed' for x, sha in lost.values()]
    return out or [f'✓ {len(have)} deployments, and every file of each is the same as in git'], 1 if out else 0


def main():
    args, when = sys.argv[1:], None
    if '--at' in args and args.index('--at') + 1 < len(args):
        i = args.index('--at')
        when = args[i + 1]
        del args[i:i + 2]
    mode, folder, *rest = args if len(args) > 1 and not any(a.startswith('-') for a in args) else ('', '')
    if when and mode != 'record' or (mode, len(rest)) not in (('record', 1), ('print', 1), ('check', 0)) and not (mode == 'at' and rest):
        ends.usage(__doc__)
    try:
        if not os.path.isdir(folder):
            ends.cannot(f'{folder}: there is no such folder')
        if mode == 'record':
            x = record(folder, rest[0], when)
            print(f'{x["app"]} is live from {shown(moment(x["from"]))} with {len(x["files"])} files, fingerprint {x["fingerprint"]}\nNow commit {os.path.join(folder, FILE)}')
        elif mode == 'print':
            print(fingerprint(now(folder, rest[0])[0]))
        else:
            out, end = at(folder, rest[0], rest[1] if len(rest) > 1 else None, rest[2:]) if mode == 'at' else check(folder)
            print('\n'.join(out))
            sys.exit(end)
    except (Ask, OSError, UnicodeDecodeError, fllc.SpecError, increments.IncError) as e:
        ends.stop(e)


if __name__ == '__main__':
    main()
