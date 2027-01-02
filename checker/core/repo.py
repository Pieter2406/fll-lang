"""What a tool asks of git: the files of another version, and the specs of then in their own folders."""
import io, os, subprocess, tarfile
from core import ends


def git(top, *args, must=True):
    """what git says; None when it cannot, or the tool ends there (must)"""
    r = subprocess.run(['git', *args], cwd=top, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode and must:
        ends.cannot(f'git {args[0]}: {r.stderr.strip()}')
    return r.stdout if not r.returncode else None


def shown(top, rev, path):
    """a file as this commit has it, or as it is on the disk; None when it is not there"""
    if rev:
        return git(top, 'show', f'{rev}:{path}', must=False)
    try:
        with open(os.path.join(top, path), encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return None


def unpacked(top, rev, folder):
    """the specs of this version, in their own folders, so that each finds the specs that it builds on"""
    os.makedirs(folder, exist_ok=True)
    files = [p for p in git(top, 'ls-tree', '-r', '-z', '--name-only', rev).split('\0') if p.endswith('.fll')]
    if files:
        r = subprocess.run(['git', 'archive', '--format=tar', rev, '--', ':(glob)**/*.fll'], cwd=top, capture_output=True)
        if r.returncode:
            ends.cannot(f'git archive: {r.stderr.decode(errors="replace").strip()}')
        with tarfile.open(fileobj=io.BytesIO(r.stdout)) as t:
            t.extractall(folder, filter='data')


def changes(top, base, rev=None):
    """({path then: path in this version, or None when it is gone}, {paths that are new}) of what changed since base. rev None: what is on the disk now"""
    got, moved, new = git(top, 'diff', '--name-status', '-z', '-M', base, *([rev] if rev else []), '--').split('\0'), {}, set()
    while got and got[0]:
        kind, was = got.pop(0), got.pop(0)
        now = got.pop(0) if kind[0] in 'RC' else was
        if kind[0] in 'AC':
            new.add(now)
        else:
            moved[was] = None if kind[0] == 'D' else now
    if not rev:
        new |= {p for p in git(top, 'ls-files', '-z', '--others', '--exclude-standard').split('\0') if p}
    return moved, new
