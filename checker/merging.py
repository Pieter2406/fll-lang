#!/usr/bin/env python3
"""Two branches that each brought stories into a spec, put together (F32). `fll merge`.

  python3 merging.py                       git stopped in the middle of a merge: mends every spec that both sides changed
  python3 merging.py app.fll               only this one
  python3 merging.py --with BRANCH         before the merge: does that branch get along with what is here now? Writes nothing
  python3 merging.py --look                in the middle of a merge, and writes nothing either

git puts the lines of two branches together and does not know what they say; and the history beside a spec (app.history.json) is in conflict each time. So the text
that git made is not looked at. The stories of the other branch are applied on the spec of this one, in their order, and the result is kept only when

  - each of them still fits, and applying them in the other order gives the same spec;
  - the checker finds no mistake in it that neither branch had.

A spec that builds on another one (`uses`) is checked with that one as the merge makes it, also when each branch changed only one of the two. The remarks (`# …`) of both
sides stay. Then the spec and its history are written, whole or not at all. Otherwise nothing is, and it says which stories clash. It works in a merge, a rebase and a
cherry-pick. It ends with 0 when all went together, 1 when somebody has to look, 2 when it could not do its work.
"""
import json, os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grammar, reader
from core import ends
from core.contexts import find_context
from core.repo import changes, git, unpacked
from core.whole import alone, put
from diffs.apply import apply
from diffs.doc import Doc, canonical_hash, spec_hash
from diffs.history import history_path, retired
from diffs.increment import Increment
from diffs.lines import IncError
from fllc import SpecError
from diffs.independence import findings

HEADS = (('MERGE_HEAD', ''), ('REBASE_HEAD', '^'), ('CHERRY_PICK_HEAD', '^'))      # what git is in the middle of, and where that side began
STORY = 'Change one of the stories on the branch that it came from: fll increments revert, change the .fli, fll increments apply, and merge again'


class No(Exception):
    """these do not go together, and why. todo: what to do about it"""
    def __init__(self, why, todo=STORY, ends=1):
        super().__init__(why)
        self.todo, self.ends = todo, ends


def sides(top, other):
    """(the commit here, or None for the files as they are now, the other one, where they parted)"""
    if other:
        there = git(top, 'rev-parse', '--verify', '--quiet', other + '^{commit}', must=False)
        if not there:
            ends.cannot(f'there is no branch or commit {other} here. Did you `git fetch`?')
        there, began = there.strip(), ''
    else:
        found = [(got.strip(), up) for head, up in HEADS if (got := git(top, 'rev-parse', '--verify', '--quiet', head, must=False))]
        if not found:
            ends.cannot('git is not in the middle of a merge here. To see beforehand whether a branch gets along with this one: fll merge --with <that branch>')
        there, began = found[0]
    base = git(top, 'rev-parse', there + '^', must=False) if began else git(top, 'merge-base', 'HEAD', there, must=False)
    if not base:
        ends.cannot('the two have no commit in common')
    return None if other else 'HEAD', there, base.strip()


class Side:
    """a spec as one commit has it (rev None: as it is on the disk), with the stories that it has beyond those of the other side"""
    def __init__(self, top, rev, path, name):
        self.name, self.path = name, path
        self.text, told = (shown(top, rev, p) for p in (path, history_path(path)))
        try:
            self.all = json.loads(told) if told else []
            self.stories = [x['increment'] for x in self.all]
        except (ValueError, TypeError, KeyError):
            raise No(f'{history_path(path)} is damaged {name}', 'Mend it there first, or take it back from git, and merge again', 2)

    def new(self, before, began):
        """its stories since they parted (before: the history there), without the ones that were taken back again. They must tell all that changed.
        Gives the spec as these stories alone make it: self.text can have more remarks in it"""
        known, out = [(x['increment'], x.get('source')) for x in before], []
        for x in self.all:
            if (x['increment'], x.get('source')) in known:     # in a rebase the same story stands here on another version of the spec
                known.remove((x['increment'], x.get('source')))
                continue
            back = x['increment'].removeprefix('revert ')
            if back != x['increment'] and back in [y['increment'] for y in out]:
                out = [y for y in out if y['increment'] != back]
            elif back != x['increment']:
                raise No(f'{back} was taken back {self.name}, and it was there before the two parted', f'Take the other side of this file first, and then take {back} back again: fll increments revert')
            elif not x.get('source'):
                raise No(f'the history does not keep the text of {x["increment"]} {self.name}', 'Put the two together by hand, and check the result: fll check')
            else:
                out.append(x)
        self.fresh = [(Increment(x['source'], x['increment'], grammar.several(self.text)), x) for x in out]
        text, hand = began, f'Write that change as a story on the branch where it was made (fll new), or put that spec back as its history tells it, and merge again'
        try:
            for inc, _ in self.fresh:
                text, _ = apply(text, inc)
        except IncError as e:
            raise No(f'the stories {self.name} do not give the spec that is there: {e}', hand)
        if canonical_hash(Doc(text)) != canonical_hash(Doc(self.text)):
            raise No(f'{self.path} was changed by hand {self.name}, without a story', hand)
        return text


def shown(top, rev, path):
    """a file as this commit has it, or as it is on the disk; None when it is not there"""
    if rev:
        return git(top, 'show', f'{rev}:{path}', must=False)
    try:
        with open(os.path.join(top, path), encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return None


def together(ours, theirs, base):
    """(the spec with the stories of both, its history)"""
    told = theirs.new(base.all, base.text)
    key = lambda x: (x['increment'], x.get('source'))
    picked = any(key(x) not in map(key, ours.all) for x in base.all)          # one commit of a branch whose earlier stories are not here: nothing says that this side is that one and more
    if picked:
        ours.fresh = [(None, x) for x in ours.all]
    else:
        ours.new(base.all, base.text)
    mine = {x['increment']: x['source'] for _, x in ours.fresh if x.get('source')}
    came = [(inc, x) for inc, x in theirs.fresh if mine.get(inc.name) != x['source']]
    if same := [inc.name for inc, _ in came if inc.name in mine]:
        raise No(f'{same[0]} is a different story on each side', 'Give one of them another name on its own branch: fll increments revert, change the .fli, fll increments apply, and merge again')
    text, history = ours.text, list(ours.all)
    for inc, x in came:
        try:
            new, undo = apply(text, inc)
        except IncError as e:
            raise No(f'{inc.name} (the other side) does not fit on the spec here: {e}. Does it need a story of that side that is not here?' if picked else clash(inc, ours, base.text, e))
        history.append({**x, 'before': spec_hash(text), 'after': spec_hash(new), 'retired': retired(undo)})
        text = new
    if not picked:
        other = theirs.text
        for inc, x in ours.fresh:
            if (inc.name, x['source']) in [(i.name, y['source']) for i, y in theirs.fresh]:
                continue
            try:
                other, _ = apply(other, inc)
            except IncError as e:
                raise No(f'{inc.name} (here) does not fit any more after the stories of the other side: {e}')
        if canonical_hash(Doc(text)) != canonical_hash(Doc(other)):
            raise No(f'{names(ours.fresh)} first, or {names(theirs.fresh)} first: that gives two different specs, so the two change the same thing')
    text = with_remarks(text, told, theirs.text)
    if came:
        history[-1]['after'] = spec_hash(text)
    return text, history, came


def with_remarks(text, told, there):
    """the remarks that somebody wrote on the other side (there), beyond what its stories make of it (told), put in this text too"""
    if told == there:
        return text
    with tempfile.TemporaryDirectory() as d:
        for name, t in (('a', text), ('o', told), ('b', there)):
            with open(os.path.join(d, name), 'w', encoding='utf-8', newline='') as f:
                f.write(t if t.endswith('\n') else t + '\n')
        r = subprocess.run(['git', 'merge-file', '-p', '-q', 'a', 'o', 'b'], cwd=d, capture_output=True)
    got = r.stdout.decode('utf-8', 'replace')
    if r.returncode == 0 and canonical_hash(Doc(got)) == canonical_hash(Doc(text)):
        return got
    remarks = lambda t: [m[0].strip() for m in re.finditer(r'#.*', t)]
    lost = [x for x in remarks(there) if x not in remarks(told) + remarks(text)]
    if lost:
        raise No('the other side also wrote remarks, and there is no place to put these:\n' + '\n'.join(f'      {x}' for x in lost[:5]),
                 'Write them in the spec on this side (in a rebase: on the branch that you go onto), commit that, and merge again')
    return text


def mistakes(folder, path):
    """{(code, what is wrong)} of a spec, with the specs beside it in this folder"""
    from stories.files import cut
    full = os.path.join(folder, path)
    if not os.path.exists(full):
        return set()
    with open(full, encoding='utf-8') as f:
        return {(code, cut(m).replace(folder + os.sep, '')) for level, code, m in findings(f.read(), full)[1] if level == 'error'}


def clash(inc, ours, began, e):
    """which story here is in the way of this one: the first after which it does not fit"""
    text, why = began, str(e)
    try:
        apply(began, inc)
        for mine, _ in ours.fresh:
            text, _ = apply(text, mine)
            try:
                apply(text, inc)
            except IncError as e:
                return f'{mine.name} (here) and {inc.name} (the other side) do not go together: {e}'
    except IncError:
        pass
    return f'{inc.name} (the other side) does not fit on the spec here: {why}'


def names(fresh):
    return ' and '.join(i.name for i, _ in fresh if i)


def uses(folder, path):
    """the specs in this folder that a spec builds on, straight or through another one"""
    out, todo = set(), [path]
    while todo:
        full = os.path.join(folder, todo.pop())
        try:
            with open(full, encoding='utf-8') as f:
                wanted = {n for n, _ in reader.file(f.read()).uses}
        except (OSError, UnicodeDecodeError, SpecError):
            continue
        for n in wanted:
            src = not n.startswith('Kernel.') and find_context(n, full)
            at = src and os.path.relpath(src, folder).replace(os.sep, '/')
            if at and not at.startswith('..') and at not in out and at != path:
                out.add(at)
                todo.append(at)
    return out


class Merge:
    """all the specs of two sides. here, there: {path where they parted: path on that side, or None}; folders: the specs of each side, and as the merge makes them"""
    def __init__(self, top, commits, folder):
        self.top, (self.ours, self.theirs, self.base) = top, commits
        (self.here, new), (self.there, came) = changes(top, self.base, self.ours), changes(top, self.base, self.theirs)
        self.a, self.b, self.ab = (os.path.join(folder, x, 'repository') for x in ('here', 'there', 'both'))     # a spec looks for others beside its folder too, and there is nothing
        if self.ours:
            unpacked(top, self.ours, self.a)
        else:
            os.makedirs(self.a)
            for p in set(git(top, 'ls-files', '-z', '-co', '--exclude-standard').split('\0')):
                if p.endswith('.fll') and os.path.isfile(os.path.join(top, p)):
                    self.write(self.a, p, shown(top, None, p))
        unpacked(top, self.theirs, self.b)
        shutil.copytree(self.a, self.ab)
        spec = lambda p: p[:-len('.history.json')] + '.fll' if p.endswith('.history.json') else p if p.endswith('.fll') and not p.endswith('.next.fll') else None
        self.mine, self.its = {spec(p) for p in self.here} - {None}, {spec(p) for p in self.there} - {None}
        self.new = {p for p in new & came if spec(p) == p}                                             # new on both sides
        for p in self.its - self.mine:                                                                 # only the other side changed it: git takes that
            self.write(self.ab, p, None)
            if self.there.get(p, p):
                self.write(self.ab, self.there.get(p, p), shown(top, self.theirs, self.there.get(p, p)))
        for p in came - new:
            if spec(p) == p:
                self.write(self.ab, p, shown(top, self.theirs, p))
        self.at = {p: self.called(p) for p in self.mine & self.its if self.here.get(p, p) or self.there.get(p, p)}                                    # the specs to put together, and what they are called after it
        self.changed = ({self.here.get(p, p) for p in self.mine} | new | set(self.at.values())) - {None}, ({self.there.get(p, p) for p in self.its} | came | set(self.at.values())) - {None}
        self.out, self.wrong = {}, {}

    @staticmethod
    def write(folder, path, text):
        full = os.path.join(folder, path)
        if text is None:
            if os.path.exists(full):
                os.remove(full)
            return
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'w', encoding='utf-8') as f:
            f.write(text)

    def called(self, p):
        """the name after the merge: the new one, when one side gave it one"""
        a, b = self.here.get(p, p), self.there.get(p, p)
        return a if b == p or a == b else b if a == p else None

    def order(self, paths):
        """first the specs that others build on"""
        deep = {p: uses(self.ab if os.path.exists(os.path.join(self.ab, p)) else self.a, p) for p in paths}
        return sorted(paths, key=lambda p: (len(deep[p]), p))

    def one(self, p):
        """puts one spec together, in self.ab and self.out. p: its path where the two parted"""
        mine, its, now = self.here.get(p, p), self.there.get(p, p), self.at[p]
        if not mine or not its:
            raise No(f'it is gone {"on the other side" if mine else "here"}, and {"here" if mine else "on the other side"} a story changed it', 'Take the side that you want: git checkout --ours or --theirs, or git rm')
        if not now:
            raise No(f'it got another name on each side: {mine} here, {its} there', 'Give it one name on one of the two branches, and merge again')
        a, b, began = Side(self.top, self.ours, mine, 'here'), Side(self.top, self.theirs, its, 'on the other side'), Side(self.top, self.base, p, 'where the two parted')
        text, history, came = together(a, b, began)
        if now != mine:
            self.write(self.ab, mine, None)
        self.write(self.ab, now, text)
        self.out[now] = text, history, a, came

    def check(self, now, sides):
        """No when the merge makes a mistake in this spec that neither side has"""
        got = mistakes(self.ab, now)
        if got and (wrong := got - mistakes(self.a, sides[0]) - mistakes(self.b, sides[1])):
            raise No('each side is right, and the two together are not:\n' + '\n'.join(f'      {w}' for _, w in sorted(wrong)[:5]))
        if blind := [w for code, w in sorted(got) if code in ('READ', 'L1', 'L2')]:
            raise No(f'nobody can say whether this is right, for it could not be checked on either side: {blind[0]}', f'Mend that first: fll check {now}', 2)

    def versions(self, path):
        """the texts of this file, a spec or its history, on both sides and where they parted, whatever it was called there"""
        of = history_path if path.endswith('.history.json') else lambda x: x
        old = next((p for p, now in self.at.items() if now and of(now) == path), path)
        return [shown(self.top, c, of(p)) for c, p in ((self.ours, self.here.get(old, old)), (self.theirs, self.there.get(old, old)), (self.base, old))]

    def run(self, only):
        """only: the paths that were asked for, or nothing for all. Gives the paths to tell of, in order: those put together, and those that build on what both sides changed"""
        asked = [p for p in self.at if not only or {p, self.at[p], self.here.get(p, p), self.there.get(p, p)} & set(only)]
        for p in self.new:
            if (not only or p in only) and shown(self.top, self.ours, p) != shown(self.top, self.theirs, p):
                self.wrong[p] = No('it is new on both sides, so nothing says where the two parted', 'Take one side, and bring in what the other one has as a story')
        for p in self.order(self.at):
            now = self.at[p] or self.here.get(p, p) or p
            try:
                self.one(p)
            except (No, SpecError, IncError) as e:
                self.wrong[now] = e if isinstance(e, No) else No(str(e))
        todo = {self.at[p]: (self.here.get(p, p), self.there.get(p, p)) for p in self.at if self.at[p] in self.out}
        back = [{v: k for k, v in side.items() if v} for side in (self.here, self.there)]
        for root, _, files in os.walk(self.ab):
            for f in files:
                p = os.path.relpath(os.path.join(root, f), self.ab).replace(os.sep, '/')
                if p in todo or p in self.wrong or p.endswith('.next.fll') or not (deep := uses(self.ab, p)):
                    continue
                if all(({p} | deep) & side for side in self.changed):           # each side changed something of what it says
                    was = back[0].get(p) or back[1].get(p) or p
                    todo[p] = self.here.get(was, was) or p, self.there.get(was, was) or p
        for now in self.order(todo):
            if only and now not in only and now not in [self.at[p] for p in asked]:
                continue
            bad = sorted(uses(self.ab, now) & set(self.wrong))
            try:
                if bad:
                    raise No(f'it builds on {bad[0]}, which is not put together, so this one was not looked at', f'First {bad[0]}, and then again')
                self.check(now, todo[now])
            except No as e:
                self.wrong[now] = e
        keep = {self.at[p] or self.here.get(p, p) or p for p in asked} | set(self.new if not only else set(only) & self.new) | (set(todo) if not only else set(todo) & set(only))
        return self.order([p for p in keep if p in self.out or p in self.wrong or p in todo])


def by_hand(top, path, was):
    """did somebody already work on this file in the middle of the merge? Then it is not ours to write over"""
    full = os.path.join(top, path)
    if not os.path.exists(full):
        return False
    with open(full, encoding='utf-8') as f:
        now = f.read()
    if now in was:
        return False
    lines = {line for t in was if t for line in t.splitlines()}
    return any(line not in lines and not line.startswith(('<<<<<<<', '|||||||', '=======', '>>>>>>>')) for line in now.splitlines())


def tell(m, now, look, anyway):
    """says of one spec how it went, and writes it. True when it is right"""
    shown_ = os.path.relpath(os.path.join(m.top, now))
    try:
        if now in m.wrong:
            raise m.wrong[now]
        if now not in m.out:
            print(f'✓ {shown_}: the specs that it builds on were changed on both sides, and it is still right')
            return True
        text, history, ours, came = m.out[now]
        full, told = os.path.join(m.top, now), json.dumps(history, indent=1, ensure_ascii=False)
        what = f'{names(ours.fresh)} (here) and {names(came) or "nothing new"} (the other side) go together' if names(ours.fresh) else \
            f'{names(came) or "nothing new"} (the other side) goes on what is here'
        if look:
            print(f'✓ {shown_}: {what}')
            return True
        if (shown(m.top, None, now), shown(m.top, None, history_path(now))) == (text, told):
            print(f'✓ {shown_}: {what}, and that was written already')
            return True
        if not anyway and (odd := [p for p in (now, history_path(now)) if by_hand(m.top, p, m.versions(p))]):
            raise No(f'{os.path.relpath(os.path.join(m.top, odd[0]))} was changed by hand since the merge began, and that would be lost', 'fll merge --anyway writes over it')
    except No as e:
        print(f'{"?" if e.ends == 2 else "✗"} {shown_}: {e}\n  {e.todo}')
        m.wrong[now] = e
        return False
    with alone(full):
        put({history_path(full): told, full: text})
    print(f'✓ {shown_}: {what}, and that is written')
    return True


def left(m, done):
    """what git still has in conflict beside the specs that were told of"""
    open_ = sorted(set((git(m.top, 'diff', '--name-only', '--diff-filter=U', '-z') or '').split('\0')) - {''} - set(done) - {x for p in m.wrong for x in (p, history_path(p))})
    old = {history_path(x): history_path(now) for p, now in m.at.items() if now in m.out for x in (p, m.here.get(p, p), m.there.get(p, p)) if x != now}
    for p in open_:
        if p in old:
            print(f'· {os.path.relpath(os.path.join(m.top, p))} is called {old[p]} now: git rm {os.path.relpath(os.path.join(m.top, p))}')
            continue
        way = 'take one side, then `fll examples gen` adds what is missing; what the other side approved has to be approved again' if p.endswith('.examples.json') \
            else 'take one side; `fll judge` asks again what is then open' if p.endswith('.verdicts.json') else 'no spec, so that one is for you'
        print(f'· {os.path.relpath(os.path.join(m.top, p))} is in conflict too: {way}')


def main(argv):
    args, other = list(argv), None
    if '--with' in args:
        k = args.index('--with')
        if k + 1 == len(args):
            ends.usage(__doc__)
        other = args[k + 1]
        del args[k:k + 2]
    flags, files = {a for a in args if a.startswith('-')}, [a for a in args if not a.startswith('-')]
    if odd := flags - {'--look', '--anyway'}:
        ends.cannot(f'merge does not know {", ".join(sorted(odd))}, so nothing was done')
    here = os.path.dirname(os.path.abspath(files[0])) if files else os.getcwd()
    if not os.path.isdir(here) or not (top := git(here, 'rev-parse', '--show-toplevel', must=False)):
        ends.cannot(f'{here} is not in a git repository')
    top = top.strip()
    commits = sides(top, other)
    paths = [os.path.relpath(os.path.realpath(f), os.path.realpath(top)).replace(os.sep, '/') for f in files]
    look = bool(other or '--look' in flags)
    with tempfile.TemporaryDirectory() as t:
        m = Merge(top, commits, os.path.realpath(t))
        found = m.run(paths)
    if not found:
        print('✓ no spec was changed on both sides, and none builds on specs that were')
        return 0
    good = [p for p in found if tell(m, p, look, '--anyway' in flags)]
    done = [q for p in good if p in m.out for q in (p, history_path(p))]
    if not look:
        left(m, done)
        if done:
            print(f'\nThen: fll ci, and git add {" ".join(os.path.relpath(os.path.join(top, p)) for p in done)}')
    if len(good) < len(found):
        n = len(found) - len(good)
        print(f'\n{n} spec{"s" * (n > 1)} not right yet' + ('' if look else f', and left as {"it was" if n == 1 else "they were"}'))
        return max(m.wrong[p].ends for p in found if p in m.wrong)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
