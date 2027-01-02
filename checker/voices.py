"""What people said of the examples on two branches, put together (F38). Part of `fll merge` (merging.py).

Every yes and every no of both sides stays. A yes on one side and a no on the other: then it waits again, and both answers are told. What was approved is
tried on the spec as the merge makes it: one that comes out otherwise there stays approved, and somebody has to look."""
import json, os, re, shlex, subprocess, tempfile
import approved
from core.repo import git, shown
from core.whole import put
from fllc import SpecError

END = '.examples.json'
MARKS = re.compile(r'^(<<<<<<<|>>>>>>>)', re.M)


def what(e):
    """the example itself, whatever it is called and whatever somebody said of it"""
    return json.dumps([e['situation'], e['expect']], sort_keys=True)


def typed(m, path):
    """a file as somebody types it where they are now"""
    return shlex.quote(os.path.relpath(os.path.join(m.top, path)).replace(os.sep, '/'))


class together:
    """the examples of two sides as one list (all); renamed: {what an example of the other side was called: what it is called now}; both: [(id, said here, said there)]"""
    def __init__(self, base, ours, theirs):
        was, its = {what(e): e['status'] for e in base}, {what(e): e for e in theirs}
        mine = {what(e) for e in ours}
        self.all, self.renamed, self.both = [], {}, []
        for e in ours:
            self.take(e, was.get(what(e)), e['status'], its[what(e)]['status'] if what(e) in its else None)
        cases = {(e['situation']['cmd'], e['about']) for e in self.all}
        for e in theirs:
            if what(e) in mine or e['status'] == 'proposed' and (e['situation']['cmd'], e['about']) in cases:      # each side made one of the same case, and nobody said anything of this one
                continue
            taken = [x['id'] for x in self.all]
            new = e['id']
            if new in taken:
                last = max(int(n) for x in [*taken, *(y['id'] for y in theirs)] if (n := x.rpartition('-')[2]).isdecimal())
                new = f'{e["situation"]["cmd"]}-{last + 1}'
            if self.take({**e, 'id': new}, was.get(what(e)), None, e['status']) and new != e['id']:
                self.renamed[e['id']] = new

    def take(self, e, was, here, there):
        """one example, with what was said of it before the two parted and since; None: it is not on that side. True when it stays"""
        if here == there:
            now = here
        elif here == was or here == 'proposed' and there:      # only the other side said something
            now = there
        elif there == was or there == 'proposed' and here:
            now = here
        elif not here or not there:                            # taken out on one side, and the other one said something since
            now = here or there
        else:
            self.both.append((e['id'], here, there))
            now = 'proposed'
        if now:
            self.all.append({**e, 'status': now})
        return bool(now)


def read(text, path, where):
    if text is None:
        return []
    try:
        exs = json.loads(text)
    except ValueError as e:
        exs = f'it is damaged: {e}'
    if odd := approved.shape(exs):
        raise SpecError(f'{path} {where}: {odd}')
    return exs


def loose(text, path):
    """the examples as git left them: two with one name are no reason to stop, for that is what is mended here"""
    try:
        exs = json.loads(text)
        seen = set()
        return read(json.dumps([e for e in exs if not (e['id'] in seen or seen.add(e['id']))]), path, 'as it is now') and exs
    except (ValueError, TypeError, KeyError) as e:
        raise SpecError(f'{path} as it is now: it is damaged: {e}') from None


def decided(exs):
    return {(what(e), e['status']) for e in exs if e['status'] != 'proposed'}


def beside(spec):
    return spec[:-4] + END


class Files:
    """the files with examples of a merge. put: {its name after the merge: (its name where the two parted, here, on the other side)}, of those that changed on
    both sides; aside: {…: the same} of those that only one side changed, or none, while another side changed what the spec says; names: {any name of one: the name after}"""
    def __init__(self, m, only):
        self.m, self.names = m, {}
        revs = (m.base, m.ours, m.theirs)
        moved = [{beside(p): beside(q) for p, q in side.items() if p.endswith('.fll') and q and q != p} for side in (m.here, m.there)]
        here, there = ({p: q for p, q in side.items() if shown(m.top, rev, q) is not None} for side, rev in zip(moved, revs[1:]))
        changed = []
        for rev, side in ((m.ours, here), (m.theirs, there)):
            back = {q: p for p, q in side.items()}
            got = git(m.top, 'diff', '--name-only', '--no-renames', '-z', m.base, *([rev] if rev else []), '--', f'*{END}').split('\0')
            changed.append({back.get(p, p) for p in got if p})
        self.put, self.aside = {}, {}
        specs = {p for p in (beside(os.path.relpath(os.path.join(d, f), m.ab).replace(os.sep, '/')) for d, _, files in os.walk(m.ab) for f in files if f.endswith('.fll'))}
        before = {q: p for side in (there, here) for p, q in side.items()}
        for p in sorted({before.get(q, q) for q in specs} | changed[0] & changed[1]):
            a, b = here.get(p, p), there.get(p, p)
            now = a if b == p else b
            if only and not {x[:-len(END)] + '.fll' for x in (p, a, b)} & set(only) and not {p, a, b} & set(only):
                continue
            if p in changed[0] and p in changed[1]:
                self.put[now] = p, a, b
                self.names |= {x: now for x in (p, a, b)}
                continue
            spec = now[:-len(END)] + '.fll'
            deep = {spec} | m.uses(spec)
            if all(p in changed[k] or deep & m.changed[k] for k in (0, 1)) and any(shown(m.top, rev, x) is not None for rev, x in zip(revs[1:], (a, b))):
                self.aside[now] = p, a, b

    def texts(self, names):
        return [shown(self.m.top, rev, p) for rev, p in zip((self.m.base, self.m.ours, self.m.theirs), names)]


class Begun:
    """which files this merge wrote already: from then on what stands in them is the work of people, whatever it is the same as. Kept with git, for this one merge"""
    def __init__(self, m, heads):
        at = lambda name: os.path.join(m.top, git(m.top, 'rev-parse', '--git-path', name).strip())
        self.file = at('fll-merge.json')
        self.now = next(([name, m.theirs, os.stat(at(name)).st_mtime_ns] for name in heads if os.path.exists(at(name))), None)
        try:
            with open(self.file, encoding='utf-8') as f:
                got = json.load(f)
            self.paths = got['paths'] if got['merge'] == self.now else []
        except (OSError, ValueError, KeyError, TypeError):
            self.paths = []

    def add(self, path):
        if path not in self.paths:
            self.paths.append(path)
            put({self.file: json.dumps({'merge': self.now, 'paths': self.paths})})


def made_by_git(m, path, texts):
    """what git itself can have put there"""
    out = [*texts, git(m.top, 'show', f'AUTO_MERGE:{path}', must=False)]
    with tempfile.TemporaryDirectory() as d:
        for name, text in zip('oab', texts):
            with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                f.write(text or '')
        r = subprocess.run(['git', 'merge-file', '-p', '-q', 'a', 'o', 'b'], cwd=d, capture_output=True, text=True, encoding='utf-8')
    return [*out, r.stdout]


def one(m, path, names, texts, begun, anyway):
    """(the lines to tell of this file, is it right, was it written). begun: None to look only"""
    if texts[1] is None or texts[2] is None:
        if begun and not git(m.top, 'ls-files', '-u', '--', *set(names)):
            return [f'✓ {path}: one side took it away, and what you chose stays'], True, False
        return [f'✗ {path}: it is gone {"here" if texts[1] is None else "on the other side"}, and on the other branch somebody said something of it' if texts[1] is None else
                f'✗ {path}: it is gone on the other side, and here somebody said something of it', f'  Keep what was said: git add {typed(m, path)}. Or let it go: git rm {typed(m, path)}'], False, False
    base, ours, theirs = (read(t, path, w) for t, w in zip(texts, ('where the two parted', 'here', 'on the other side')))
    got, disk, written = together(base, ours, theirs), shown(m.top, None, path), False
    text, still = json.dumps(got.all, indent=1), got.both
    if begun:
        fresh = disk is None or MARKS.search(disk) or anyway or path not in begun.paths and disk in [text, *made_by_git(m, path, texts)]
        if not fresh:
            now = loose(disk, path)
            open_ = {what(e) for e in now if e['status'] == 'proposed'}
            still = [(id, a, b) for id, a, b in got.both if any(e['id'] == id and what(e) in open_ for e in got.all)]
            if path not in begun.paths and decided(got.all) - decided(now):
                return [f'✗ {path} was changed by hand since the merge began, and not all that was said of the examples stands in it', '  fll merge --anyway writes over it'], False, False
            if not still:
                return [f'✓ {path}: what was said since the merge began stays as it is'], True, False
        elif disk != text:
            put({os.path.join(m.top, path): text})
            written = True
        begun.add(path)
    n = lambda exs: len(decided(exs) - decided(base))
    lines = [f'{"✗" if still else "✓"} {path}: what was said of {n(ours)} here and of {n(theirs)} on the other side goes together' + ', but for what the two do not agree on' * bool(still)
             + (', and that is written' if written else '')]
    for id, here, there in still:
        lines.append(f'  ✗ {id} was {here} here and {there} on the other side: {approved.said(next(e for e in got.all if e["id"] == id))}. So it waits again')
    if still:
        lines.append(f'  Decide on that together: fll examples show {typed(m, path[:-len(END)] + ".fll")}, then `fll examples approve` or `reject`')
    lines += [f'  · {a} of the other side is called {b} now' for a, b in got.renamed.items()]
    return lines, not still, written


def as_merged(path, texts):
    """the examples as the merge will have them, as text"""
    base, ours, theirs = texts
    if None in (ours, theirs) or base in (ours, theirs):         # one side alone did something
        return (theirs if ours == base else ours) or '[]'
    return json.dumps(together(*(read(t, path, '') for t in texts)).all)


def tried(m, path, text):
    """[an approved example that comes out otherwise by the spec as the merge makes it]. text: the examples, when nothing is written; None: as they stand there now"""
    spec = path[:-len(END)] + '.fll'
    if spec in m.wrong:
        return []
    folder = m.ab if text is not None else m.top
    at = os.path.join(folder, spec)
    if text is not None:
        m.write(folder, path, text)
    if not os.path.exists(at) or not os.path.exists(os.path.join(folder, path)):
        return []
    try:
        return approved.check(at)[1]
    except SpecError as e:
        return [(spec, f'cannot be read, so nothing was tried: {e}')]


def run(m, heads, only, look, anyway):
    """tells of every file with examples; gives (the files that were written, is all of it right, was there something to tell, {any name of such a file: its name now})"""
    done, good, any_, files = [], True, False, Files(m, only)
    begun = None if look else Begun(m, heads)
    for path, names in {**files.put, **files.aside}.items():
        texts, lines, right, written = files.texts(names), [], True, False
        try:
            if path in files.put:
                lines, right, written = one(m, path, names, texts, begun, anyway)
            otherwise = tried(m, path, as_merged(path, texts) if look else None)
        except SpecError as e:
            lines, right, written, otherwise = [f'✗ {e}', '  Mend it on that side first, and merge again'], False, False, []
        if otherwise and not lines:
            lines = [f'✗ {path}: one side approved an example, and the other one changed the spec']
        print('\n'.join(lines) + '\n' * bool(lines), end='')
        for id, why in otherwise:
            print(f'  ✗ {id} is approved, and comes out otherwise by the specs of both sides together: {why}')
        if otherwise:
            print(f'  Is the spec right? Then: fll examples reject {typed(m, path[:-len(END)] + ".fll")} <that one>, and fll examples gen makes a new one. Else change a story')
        good, any_ = good and right and not otherwise, any_ or bool(lines)
        done += [path] if written else []
    return done, good, any_, files.names
