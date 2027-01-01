#!/usr/bin/env python3
"""Every check of this repository in one command. It says which ones fail and ends with 1 if any does.

  python3 checker/check_all.py            everything (about 15 minutes on 4 cores)
  python3 checker/check_all.py --fast     without the two slow ones (cross-check, tree tests), and it names them

What it runs: the checker on every spec, compared with its stored report (the list after "relies on" may differ between
runs); the approved examples of every spec that has them; every test file in checker/, quint/ and patterns/; the seeded bugs.
"""
import glob, os, re, shutil, subprocess, sys, time
from multiprocessing.pool import ThreadPool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import ends                                          # noqa: E402
ROOT = os.path.normpath(os.path.join(HERE, '..'))
SLOW = ('test_cross.py', 'test_tree.py')


def norm(text):
    """a report without what varies between runs: the rules a proof relies on, and how many of them"""
    out = []
    for line in text.split('\n')[1:]:
        line = re.sub(r'(proved|kept)?;? ?\(?(proved; )?relies on.*', '', line).strip()
        if line and '[M1]' not in line:
            out.append(line)
    return sorted(out)


def report(f):
    got = subprocess.run([sys.executable, os.path.join(HERE, 'fllc.py'), f], capture_output=True, text=True, cwd=ROOT)
    old, new = norm(open(f[:-4] + '.report.txt').read()), norm(got.stdout)
    diff = [' - ' + l for l in old if l not in new] + [' + ' + l for l in new if l not in old]
    return f, diff, re.sub(r'(?m)^ *… .*$', '', got.stderr).strip()[-300:]          # not how far it was


def run(cmd, cwd):
    t0 = time.time()
    got = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    out = (got.stdout + got.stderr).strip().split('\n')
    bad = got.returncode != 0 or any(re.search(r'\b[1-9]\d* fail|FAILED|Traceback', l) for l in out)
    return ' '.join(os.path.basename(c) for c in cmd[1:]), bad, out[-1][:100], time.time() - t0, out[-12:]


def left_out(fast):
    """the line that says what was not run: nobody may think that all was looked at"""
    return f'left out, for they are slow: {", ".join(SLOW)}. Run check_all.py without --fast for those' if fast else None


if __name__ == '__main__':
    if {'-h', '--help'} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    if set(sys.argv[1:]) - {'--fast'}:
        ends.usage(__doc__)
    fast, failed = '--fast' in sys.argv, []
    specs = [f for f in sorted(glob.glob(os.path.join(ROOT, '**', '*.fll'), recursive=True))
             if os.path.exists(f[:-4] + '.report.txt')]
    specs.sort(key=lambda f: -os.path.getsize(f))
    jobs = [([sys.executable, os.path.join(HERE, 'examples.py'), 'check', f[:-14] + '.fll'], ROOT)
            for f in sorted(glob.glob(os.path.join(ROOT, '**', '*.examples.json'), recursive=True))]
    jobs += [([sys.executable, t], os.path.dirname(t)) for t in sorted(glob.glob(os.path.join(HERE, 'test_*.py')))
             if not (fast and os.path.basename(t) in SLOW)]
    jobs += [([sys.executable, os.path.join(HERE, 'mutations.py')], HERE)]
    jobs += [([sys.executable, os.path.join(ROOT, 'patterns', 'test_patterns.py')], ROOT)]
    if shutil.which('quint'):
        jobs += [([sys.executable, os.path.join(ROOT, 'quint', 'test_fll2qnt.py')], os.path.join(ROOT, 'quint'))]
    else:
        print('skipped: the Quint tests (quint is not installed here)')
    if shutil.which('node'):
        jobs += [([sys.executable, os.path.join(ROOT, 'viz', 'test_parse.py')], ROOT)]
        jobs += [([sys.executable, os.path.join(ROOT, 'viz', 'test_explorer.py')], ROOT)]
        jobs += [([sys.executable, os.path.join(ROOT, 'viz', 'test_storymap.py')], ROOT)]
    else:
        print('skipped: the viewer\'s reader against the checker\'s (node is not installed here)')
    with ThreadPool(4) as pool:
        same = 0
        for f, diff, err in pool.imap_unordered(report, specs):
            if diff or err:
                failed.append(os.path.relpath(f, ROOT))
                print(f'DIFFERENT  {os.path.relpath(f, ROOT)}\n' + '\n'.join(d[:240] for d in diff[:12]) + ('\n' + err if err else ''))
            else:
                same += 1
        print(f'reports: {same} of {len(specs)} the same as stored')
        for name, bad, last, secs, tail in pool.imap(lambda j: run(*j), jobs):
            print(f'{"FAILED" if bad else "ok    "}  {name:44} {secs:5.0f} s  {last}')
            if bad:
                failed.append(name); print('\n'.join('    ' + l[:200] for l in tail))
    if fast:
        print('\n' + left_out(fast))
    print('\nALL GOOD' if not failed else f'\n{len(failed)} FAILED: ' + ', '.join(failed))
    sys.exit(1 if failed else 0)
