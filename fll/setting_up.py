"""`fll setup`: what a repository needs to work with FLL, written down in it: a check for the pipeline, and how an AI keeps to the specs (F30)."""
import json, os, re, subprocess
from importlib import metadata
from . import __version__

SOURCE = 'https://github.com/Pieter2406/fll-lang'


def commit(told):
    """which commit pip installed this from, by what it wrote down of that (direct_url.json), or nothing: from a folder, or from elsewhere"""
    try:
        got = json.loads(told or '{}')
        return got['vcs_info']['commit_id'] if got['url'].lower().removesuffix('.git') == SOURCE.lower() else ''
    except (ValueError, KeyError, TypeError, AttributeError):
        return ''


def written_by_pip():
    try:
        return metadata.distribution('fll-lang').read_text('direct_url.json')
    except metadata.PackageNotFoundError:                      # run from a folder
        return None


def installs(at):
    """the commands that install this version in a pipeline. Without its commit: the newest, and stop when that is another version"""
    return [f'pip install "fll-lang @ git+{SOURCE}@{at or "main"}"'] + [f'test "$(fll --version)" = "fll {__version__}"'] * (not at)


PIPELINE = installs(commit(written_by_pip()))
INSTALL = PIPELINE[0]
GITHUB, GITLAB, AGENTS = os.path.join('.github', 'workflows', 'fll.yml'), '.gitlab-ci.yml', 'AGENTS.md'
WROTE = r'`fll setup` of FLL (\d+(?:\.\d+)*)'
FIRST, LAST = '<!-- fll: this piece is written by `fll setup`; run that again to renew it -->', '<!-- /fll -->'
ON_GITHUB = f'''# Written by `fll setup` of FLL {__version__}. Are all specs right, and does every story still fit? A newer FLL: run `fll setup` again
name: FLL
on:
  pull_request:
  push:
    branches: [{{branch}}]
permissions:
  contents: read
jobs:
  fll:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: '3.13'
{chr(10).join('      - run: ' + x for x in PIPELINE)}
      - run: fll ci
      # Does the app keep the rules? `fll ci` looks at the specs alone. Start the kept tests of your app here too (`fll guide app`), or in a pipeline of your own
'''
ON_GITLAB = f'''# Written by `fll setup` of FLL {__version__}. Are all specs right, and does every story still fit? A newer FLL: run `fll setup` again
fll:
  image: python:3.13
  script:
{chr(10).join('    - ' + x for x in PIPELINE)}
    - fll ci
    # Does the app keep the rules? `fll ci` looks at the specs alone. Start the kept tests of your app here too (`fll guide app`), or in a job of your own
'''
PIECE = f'''{FIRST}
## What this product does stands in FLL

The `.fll` files are the specs: what this product does, in rules that a checker proves. They lead and the code follows. The tool is `fll` (`{INSTALL}`).

- **Read first.** `fll guide language` is the whole language, `fll guide stories` how a change is written, `fll guide example` a whole spec. Don't write FLL from memory.
- **Every change of what the product does starts as a story**, a `.fli` file beside its spec: `fll new ID.fli app.fll "What somebody can do"`. Don't change the `.fll` for it by hand.
- **Ask what is missing before you build**: `fll gaps app.fll ID.fli` and `fll unsaid app.fll ID.fli`. Ask the person who decides, and write each answer in the `# Answers` of the story. What you
  chose yourself stands there as `assumed:`. Never leave a guess unsaid.
- **A person approves the story**: `fll page app.fll ID.fli` makes one page for that, without FLL on it.
- **Build what the story changes, and no more**: `fll story app.fll ID.fli -o out` names it and writes the tests; `fll play app.fll out/tests.json -- <the adapter>` plays them on the app
  (`fll adapter app.fll -o adapter.py` starts that one, `fll guide app`). A test that fails is mended in the code, never in the test.
- **The code is in: put the story in the spec**: `fll increments apply app.fll ID.fli -o app.fll`. With `fll dotnet` or `fll java` this comes before the code: the contract is made from the spec, so apply the
  story, make the contract again, and build what no longer compiles.
- **Two branches changed the same spec?** `fll merge --with <branch>` says beforehand whether they get along, and `fll merge` puts them together when git stops. Don't mend a `.fll` or its history by hand.
- **Before you commit**: `fll ci` ends with 0.
- **Axioms**, the rules in plain words that nothing can prove: `fll judge app.fll` writes the question for an AI other than you and keeps its answer. What stands behind `--by` is what a
  person really said.
- **A rule marked `mandatory` or `integrity`**, and the words and settings in it, is changed only by an owner (`fll-owners.txt`). Ask one, and never take their name yourself.
- **Something went wrong in the app?** `fll bug app.fll --start <action> -o bug.json` sorts out whether the app is wrong, the spec is wrong, or nobody ever said it.
{LAST}
'''


def git(folder, *args):
    try:
        r = subprocess.run(['git', *args], cwd=folder, capture_output=True, text=True)
    except OSError:                                            # no git here
        return ''
    return r.stdout.strip() if r.returncode == 0 else ''


def main_branch(top):
    """the branch that everybody works towards: what the repository was cloned with, or a usual name that is here, or the one we are on"""
    if name := git(top, 'symbolic-ref', '--short', 'refs/remotes/origin/HEAD').removeprefix('origin/'):
        return name
    there = {n.removeprefix('origin/') for n in git(top, 'for-each-ref', '--format=%(refname:short)', 'refs/heads', 'refs/remotes').split()}
    return next((n for n in ('main', 'master') if n in there), '') or git(top, 'symbolic-ref', '--short', 'HEAD') or 'main'


def read(path):
    """the text of a file, or None when it is not there. Its line ends stay as they are"""
    if not os.path.lexists(path):
        return None
    with open(path, encoding='utf-8', newline='') as f:
        return f.read()


def renewed(text, piece=PIECE):
    """AGENTS.md with our piece in it: in the place of the old one, or behind what others wrote. ValueError when a mark of the piece is gone"""
    if text is None:
        return piece
    nl = '\r\n' if '\r\n' in text else '\n'
    piece = piece.replace('\n', nl)
    marks = [text.count(FIRST), text.count(LAST)]
    if marks == [0, 0]:
        return text.rstrip() + nl * 2 * bool(text.strip()) + piece
    start, end = text.find(FIRST), text.find(LAST)
    if marks != [1, 1] or end < start:
        raise ValueError
    return text[:start] + piece.rstrip() + text[end + len(LAST):]


def older(a, b):
    return [int(n) for n in a.split('.')] < [int(n) for n in b.split('.')]


def raised(text):
    """a pipeline that an older `fll setup` wrote, with this version in it: only the lines that install it and the one that names it. None when those lines
    are not as we wrote them, once each"""
    ours = re.compile(rf'(?m)^([ \t]*-[ \t]+(?:run:[ \t]+)?)pip install "fll-lang @ git\+{re.escape(SOURCE)}@(?:main|[0-9a-f]{{40}})"[ \t]*(\r?)$')
    test = re.compile(r'(?m)^[ \t]*-[ \t]+(?:run:[ \t]+)?test "\$\(fll --version\)" = "fll (\d+(?:\.\d+)*)"[ \t]*\r?\n')
    if len(ours.findall(text)) != 1 or text.count('fll-lang') != 2 or len(re.findall(WROTE, text)) != 1 or any(older(__version__, v) for v in test.findall(text)):
        return None
    text = ours.sub(lambda m: f'{m[2]}\n'.join(m[1] + line for line in PIPELINE) + m[2], test.sub('', text))
    return re.sub(WROTE, lambda m: m[0].replace(m[1], __version__), text).replace('A newer FLL: take this file away and run', 'A newer FLL: run').replace(
        'A newer FLL: take this piece away and run', 'A newer FLL: run')


def plan(top):
    """({file: its new text}, what is said of each file, what is left to do by hand)"""
    write, said, left = {}, [], []
    gitlab = os.path.exists(os.path.join(top, GITLAB)) or 'gitlab' in git(top, 'remote', 'get-url', 'origin') and not os.path.isdir(os.path.join(top, '.github'))
    branch = main_branch(top)
    name = GITLAB if gitlab else GITHUB
    want, have = ON_GITLAB if gitlab else ON_GITHUB.replace('{branch}', f"'{branch}'" if re.search(r'[^\w./-]', branch) else branch), read(os.path.join(top, name))
    if have is None:
        write[name] = want
        said.append(f'+ {name}: the check for your pipeline, held to version {__version__}' + f'. It runs on every pull request and every push to {branch}' * (not gitlab))
    elif re.search(r'(?m)^(?!\s*#)(?:[^#\n]|(?<=\S)#)*\bfll ci\b', have):
        other = re.search(WROTE, have)
        new = raised(have) if other and older(other[1], __version__) else None
        if new:
            write[name] = new
            said.append(f'+ {name}: from FLL {other[1]} to {__version__}, and the rest of it stays as it is')
        else:
            said.append(f'  {name}: runs `fll ci` already, so it stays as it is')
        if other and older(__version__, other[1]):
            left.append(f'{name} was written for FLL {other[1]}, which is newer than your {__version__}: {INSTALL} brings you the newest')
        elif other and not new and other[1] != __version__:
            left.append(f'{name} was written for FLL {other[1]} and you have {__version__}. Is that on purpose? Else take it away and run `fll setup` again')
    else:
        said.append(f'  {name}: has other work in it, so it stays as it is')
        left.append(f'put this in {name}:\n\n' + '\n'.join('    ' + x for x in want.split('\n')[1:]).rstrip())
    have = read(os.path.join(top, AGENTS))
    try:
        new = renewed(have)
        if new == have:
            said.append(f'  {AGENTS}: has the newest piece about FLL already')
        else:
            write[AGENTS] = new
            said.append(f'+ {AGENTS}: how an AI works with the specs' + ('' if have is None else ', renewed' if FIRST in have else ', behind what stands there'))
    except ValueError:
        said.append(f'  {AGENTS}: the piece about FLL lost its first or last line, so it stays as it is')
        left.append(f'take what is left of that piece out of {AGENTS}, and run `fll setup` again')
    agents, claude = (os.path.realpath(os.path.join(top, n)) for n in (AGENTS, 'CLAUDE.md'))
    if agents != claude and '@AGENTS.md' not in (read(os.path.join(top, 'CLAUDE.md')) or ''):
        left.append('Claude Code reads CLAUDE.md and not AGENTS.md. Do you use it? Put the line `@AGENTS.md` in CLAUDE.md')
    return write, said, left


def setup(args, put):
    """(what to print, None) or (None, what is wrong). put: writes {file: text} whole or not at all"""
    look, names = '--look' in args, [a for a in args if a != '--look']
    if len(names) > 1 or any(n.startswith('-') for n in names):
        return None, f'✗ fll setup does not know "{" ".join(names)}", so nothing was written. It takes a folder, or nothing for this one, and --look'
    here = names[0] if names else '.'
    if not os.path.isdir(here):
        return None, f'✗ {here}: there is no such folder'
    top = git(here, 'rev-parse', '--show-toplevel') or os.path.abspath(here)
    try:
        write, said, left = plan(top)
        if write and not look:
            for name in write:
                os.makedirs(os.path.dirname(os.path.join(top, name)), exist_ok=True)
            put({os.path.join(top, name): text for name, text in write.items()})
    except UnicodeDecodeError:
        return None, f'✗ a file in {top} that `fll setup` reads is no text (or not saved as UTF-8), so nothing was written'
    except OSError as e:
        return None, f'✗ {e.filename or top}: {e.strerror}. Nothing was written'
    out = [f'In {top}, with --look: nothing was written' if look else f'In {top}' if write else f'In {top} nothing had to be written', '', *said]
    if look:
        out += [x for name, text in write.items() for x in ('', f'--- {name}', '', text.rstrip())]
    if left:
        out += ['', 'For you:'] + [f'  - {x}' for x in left]
    return '\n'.join(out + ['', f'Then: fll ci     and commit what was written' if write else 'Then: fll ci']), None
