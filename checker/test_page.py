#!/usr/bin/env python3
"""The GitHub page is clean and up to date: the rules G2 and G3 of self/repo.fll, as far as a script can see.

  python3 test_page.py      every check on the page, then stale pages made on purpose that must be caught

clean:   README.md is short, every link of the front documents leads somewhere, every folder is explained, only the newest version of a document is here
current: the piece of spec, the results behind the commands, the numbers and the case on the page are what the repository gives today;
         the visualizer's pages carry the reader of today (viz/fll-parse.js), so they read every spec that the grammar page teaches
Not seen: whether the words are clear and still true. Whoever makes the change reads the page for that.
"""
import glob, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MOST_LINES = 130
FRONT = {'README.md', 'VISION.md', 'LICENSE', 'CHANGELOG.md', 'lessons.md', 'related.md', 'frameworks.md', 'companies.md', 'SECURITY.md', 'requirements.txt', 'pyproject.toml', 'fll-owners.txt',
         '.gitignore'}   # and the newest version of each document
CLAIMS = [('9 of 10', 'loop/rooms/README.md'), ('629 p', 'self/fll.report.txt')]


def read(path):
    with open(os.path.join(ROOT, path), encoding='utf-8') as f:
        return f.read()


def tool(*args):
    got = subprocess.run([sys.executable, os.path.join(HERE, args[0]), *args[1:]], capture_output=True, text=True, cwd=ROOT)
    return got.stdout + got.stderr


def tracked():
    return subprocess.run(['git', 'ls-files', '-co', '--exclude-standard'], capture_output=True, text=True, cwd=ROOT, check=True).stdout.split('\n')[:-1]


def anchors(text):
    """the places in a document that GitHub makes a link to"""
    heads = re.findall(r'^#+ (.*)$', re.sub(r'^```.*?^```', '', text, flags=re.S | re.M), re.M)
    return {re.sub(r'[^\w\- ]', '', h.strip().lower()).replace(' ', '-') for h in heads}


def links(path, text):
    """the links in a document that lead nowhere"""
    for link in re.findall(r'\]\(([^)\s]+)\)', re.sub(r'^```.*?^```', '', text, flags=re.S | re.M)):
        if re.match(r'\w+:', link):
            continue
        name, _, part = link.partition('#')
        to = os.path.normpath(os.path.join(os.path.dirname(path), name)) if name else path
        if not os.path.exists(os.path.join(ROOT, to)):
            yield f'{path}: the link {link} leads nowhere'
        elif part and to.endswith('.md') and part not in anchors(read(to) if to != path else text):
            yield f'{path}: {to} has no part #{part}'


def newest(files):
    """the newest version of each document at the front, and the older ones"""
    kinds = {}
    for f in files:
        if m := re.fullmatch(r'(\w+)-v(\d+)\.(\d+)\.md', f):
            kinds.setdefault(m[1], []).append((int(m[2]), int(m[3]), f))
    new = {max(v)[2] for v in kinds.values()}
    return new, {f for v in kinds.values() for *_, f in v} - new


def clean(page, files):
    root = {f for f in files if '/' not in f}
    new, old = newest(root)
    if (n := page.count('\n')) > MOST_LINES:
        yield f'README.md has {n} lines, at most {MOST_LINES}: move detail to another document'
    for f in sorted(old):
        yield f'{f} is an old version: take it away'
    for f in sorted(root - FRONT - new - old):
        yield f'{f} does not belong at the front: give it a folder, or name it in FRONT'
    for f in sorted(new):
        if f'({f})' not in page:
            yield f'README.md does not link to {f}'
    for d in sorted({f.split('/')[0] for f in files if '/' in f and f[0] != '.'}):
        if f'`{d}/`' not in page:
            yield f'README.md does not explain the folder {d}/'
    yield from links('README.md', page)
    for f in sorted((root | {f for f in files if f.endswith('/README.md')}) - {'README.md'}):
        if f.endswith('.md') and os.path.exists(os.path.join(ROOT, f)):
            yield from links(f, read(f))


def results():
    """what the tools give today, for the results that the page shows"""
    out = {}
    out['proved'] = re.search(r'= (\d+ proved, \d+ errors)', tool('fllc.py', 'examples/docking.fll'))[1]
    with tempfile.TemporaryDirectory() as d:
        got = tool('story.py', 'examples/docking.fll', 'examples/docking.DOCK-7.fli', '-o', d)
        out['story'] = '{} to build again, {} can stay'.format(   # not how many tests: that varies a little between runs
            len(re.findall(r'^  - again: ', got, re.M)), len(re.findall(r'^  - \w', got.split('Can stay as it is, proved')[1].split('\n\n')[0], re.M)))
        spec = read('examples/docking.fll')
        cut = re.sub(r'\n[^\n]*\[V1\]', '', spec)
        assert cut != spec, 'V1 is no longer a rule of examples/docking.fll'
        os.makedirs(os.path.join(d, 'examples')); os.symlink(os.path.join(ROOT, 'kernel'), os.path.join(d, 'kernel'))
        with open(os.path.join(d, 'examples', 'docking.fll'), 'w', encoding='utf-8') as f:
            f.write(cut)
        out['steps'] = [' '.join(x.split()) for x in re.findall(r'(?m)^     (\d+\. .*(?:\n      +[^\s(].*)*)', tool('plainly.py', os.path.join(d, 'examples', 'docking.fll')))]
        out['broken'] = sorted(set(re.findall(r'✗.*?(I\d can be broken by \w+)', tool('fllc.py', os.path.join(d, 'examples', 'docking.fll')))))
    return out


def current(page, now):
    spec = read('examples/docking.fll')
    blocks = re.findall(r'^```text\n(.*?)^```', page, re.S | re.M)
    if not any(b in spec for b in blocks):
        yield 'the piece of spec on the page is not in examples/docking.fll as it is now'
    steps = [' '.join(x.split()) for x in re.findall(r'(?m)^     (\d+\. .*(?:\n      +[^\s(].*)*)', page)]
    if steps != now['steps']:
        yield f'the page shows the steps {steps} without V1, fll check says {now["steps"]}'
    shown = re.findall(r'I\d can be broken by \w+', page)
    if shown != now['broken']:
        yield f'the page shows {shown} without V1, the checker says {now["broken"]}'
    for command, result in (('fllc.py examples/docking.fll', now['proved']), ('story.py examples/docking.fll', now['story'])):
        line = next((l for l in page.split('\n') if command in l), None)
        if line is None or line.split('# ')[-1].strip() != result:
            yield f'{command} gives "{result}", the page says: {line}'
    for path in re.findall(r'^python3 (\S+)', page, re.M):
        if not os.path.exists(os.path.join(ROOT, path)):
            yield f'the page runs {path}, which is not there'
    for claim, source in CLAIMS:
        if claim not in page or claim not in read(source):
            yield f'"{claim}" does not stand both on the page and in {source}'
    caught = re.search(r'(\d+)/(\d+) seeded bugs caught', read('checker/mutations.report.txt'))
    if f'{caught[1]} of {caught[2]}' not in page:
        yield f'checker/mutations.report.txt says {caught[0]}, the page does not'
    guide = read('checker/README.md') + page
    for f in sorted(os.path.basename(p) for p in glob.glob(os.path.join(HERE, '*.py'))):
        if not f.startswith('test_') and f not in guide:
            yield f'checker/README.md does not explain {f}'


def viewer(reader):
    """the pages that carry the visualizer's reader were built with the one of today"""
    for f, build in (('docs/viz/index.html', 'sh site/build.sh'),):
        if reader.replace('</', '<\\/') not in read(f):
            yield f'{f} was built with another viz/fll-parse.js than the one of today: build it again ({build})'
    explorer = read('docs/explore/index.html')
    for part, text in (('fll-parse.js', reader), *((n, read('viz/' + n)) for n in ('structure.js', 'explorer.js'))):
        if text not in explorer:
            yield f'docs/explore/index.html was built with another viz/{part} than the one of today: build it again (sh site/build.sh)'


if __name__ == '__main__':
    page, files, now = read('README.md'), tracked(), results()
    found = [*clean(page, files), *current(page, now), *viewer(read('viz/fll-parse.js'))]
    for f in found:
        print('FAILED ', f)
    # a page that is stale or unclean on purpose: each must be found
    first = next(f for f in newest(files)[0])
    bad = {
        'old steps': [*current(page.replace('Move: stay 1, dock 2', 'Move: stay 2, dock 2'), now)],
        'a broken link': [*clean(page.replace('(VISION.md)', '(VISIE.md)'), files)],
        'a broken part of a link': [*clean(page.replace('#next-milestone', '#next-mile'), files)],
        'a folder nobody explains': [*clean(page, files + ['tools/x.py'])],
        'a stray file at the front': [*clean(page, files + ['notes.txt'])],
        'an old version at the front': [*clean(page, files + [re.sub(r'v[\d.]+\.md', 'v0.0.md', first)])],
        'a new version not linked': [*clean(page, files + [re.sub(r'v[\d.]+\.md', 'v99.0.md', first)])],
        'a page that is too long': [*clean(page + '\n' * MOST_LINES, files)],
        'an old result': [*current(page.replace(now['proved'], '1 proved, 0 errors'), now)],
        'an old story result': [*current(page.replace(now['story'], '1 to build again, 5 can stay'), now)],
        'an old piece of spec': [*current(page.replace('else dock_taken', 'else taken'), now)],
        'an old case': [*current(page.replace('broken by move', 'broken by land'), now)],
        'an old number': [*current(page.replace('9 of 10', '8 of 10'), now)],
        'a tool that is gone': [*current(page.replace('checker/gaps.py', 'checker/holes.py'), now)],
        'a visualizer built with an older reader': [*viewer(read('viz/fll-parse.js').replace('const SHAPE', 'const SHAPES'))],
    }
    missed = [name for name, seen in bad.items() if set(seen) <= set(found)]
    for name in missed:
        print('FAILED  not caught:', name)
    print(f'{len(found)} faults on the page; {len(bad) - len(missed)} of {len(bad)} stale pages caught')
    sys.exit(1 if found or missed else 0)
