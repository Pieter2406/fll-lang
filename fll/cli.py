"""The `fll` command: it finds the tool and hands it what follows. Every tool can also be run as it is: python3 checker/fllc.py app.fll"""
import ast, os, subprocess, sys
from . import __version__

TOOLS = {
    'Write': {
        'new': ('', 'a small spec to start from: fll new app.fll'),
        'grammar': ('checker/grammar.py', 'is every line well-formed FLL?'),
        'check': ('checker/fllc.py', 'prove what the spec says, and show a case where it goes wrong'),
        'examples': ('checker/examples.py', 'examples of the rules, for a person to approve'),
        'answers': ('checker/answers.py', 'does every answer of an interview stand in the spec?'),
        'missing': ('checker/missing.py', 'what does a new spec leave out of the app it replaces?'),
        'optimize': ('checker/optimize.py', 'rules that the spec can do without'),
    },
    'A story': {
        'gaps': ('checker/gaps.py', 'what does the story do in the cases that are easily forgotten?'),
        'unsaid': ('checker/unsaid.py', 'what does the story not speak of?'),
        'story': ('checker/story.py', 'which code must be built again, and the tests of the story'),
        'same': ('checker/same.py', 'do two versions of a spec behave the same?'),
        'increments': ('checker/increments.py', 'apply a story, take it back, or see which stories get in each other\'s way'),
        'rules': ('checker/rules.py', 'what an AI needs to read to build a story; look a rule up in many specs'),
    },
    'An app': {
        'play': ('apptest/play.py', 'play the tests of a spec on a real app: which rules does it keep?'),
        'pack': ('apptest/pack.py', 'put those tests in the app, as a check that stops a release'),
        'drift': ('checker/drift.py', 'limits and words that several apps share, and where they differ'),
    },
    'Look': {
        'view': ('viz/fllviz.py', 'one web page that shows a spec with its proofs: fll view app.fll -o app.html'),
        'map': ('viz/explorer.py', 'one web page with a map of many specs: fll map *.fll -o map.html'),
    },
}
START = '''context {name}
uses Kernel.Templates
# What this app must do. Check it with: fll check {file}

glossary
  Room: a room that people can book.
    name text, seats count
  Booking: a Room that is taken by a Person for a while.
    room Room fixed, who Person fixed, slot period fixed, people count fixed

commands
  add_room(new Room id, name, seats)
    then create Room id with name, seats                                     [A1]

  book(new Booking id, known room, slot, people)
    requires slot.end > slot.start else ends_too_soon                        [B1]
    requires people ≤ room.seats else too_small                              [B2]
    refuses some Booking b: b has same room and b.slot overlaps slot
      as taken                                                               [B3 integrity]
    then create Booking id with room, slot, people, who = actor              [B4]

invariants
  I1 integrity  no two Booking a, b: a.room = b.room and a.slot overlaps b.slot
  I2 functional every Booking b: b.people ≤ b.room.seats
'''


def home():
    """the folder that holds checker/ and the rest: inside this package when it is installed, beside it in the repository"""
    here = os.path.dirname(os.path.abspath(__file__))
    return here if os.path.isdir(os.path.join(here, 'checker')) else os.path.dirname(here)


def usage():
    out = [f'fll {__version__}: specs that a checker can prove and an AI can build from', '', '  fll <command> …            fll <command> --help says more']
    for group, tools in TOOLS.items():
        out += ['', group] + [f'  {name:11} {what}' for name, (_, what) in tools.items()]
    return '\n'.join(out)


def tell(name, path):
    """what a tool says of itself, with the commands as they are typed here"""
    with open(path, encoding='utf-8') as f:
        said = ast.get_docstring(ast.parse(f.read())) or ''
    for n, (p, _) in ((n, t) for tools in TOOLS.values() for n, t in tools.items() if t[0]):
        for old in (f'python3 {p}', f'python3 {os.path.basename(p)}'):
            said = said.replace(old, f'fll {n}')
    return said


def new(args):
    if len(args) != 1 or not args[0].endswith('.fll'):
        return 'fll new takes the name of a file that is not there yet: fll new app.fll'
    word = ''.join(w[:1].upper() + w[1:] for w in ''.join(c if c.isalnum() and c.isascii() else ' ' for c in os.path.basename(args[0])[:-4]).split())
    try:
        with open(args[0], 'x', encoding='utf-8') as f:
            f.write(START.format(name=word if word[:1].isalpha() else 'App', file=args[0]))
    except OSError as e:
        return f'✗ {args[0]}: {e.strerror}'
    print(f'{args[0]} is there. Now: fll check {args[0]}')


def main():
    args = sys.argv[1:]
    if not args or args[0] in ('-h', '--help', 'help') and len(args) == 1:
        print(usage())
        return 0
    if args[0] in ('-V', '--version', 'version'):
        print(f'fll {__version__}')
        return 0
    if args[0] == 'help':
        args = [args[1], '--help']
    name, rest = args[0], args[1:]
    tool = next((tools[name] for tools in TOOLS.values() if name in tools), None)
    if tool is None:
        print(f'✗ fll has no command "{name}"\n\n{usage()}', file=sys.stderr)
        return 2
    if name == 'new' and not {'-h', '--help'} & set(rest):
        return new(rest)
    path = os.path.join(home(), *tool[0].split('/'))
    ours = rest[:rest.index('--')] if '--' in rest else rest      # what stands behind `--` is for the adapter
    if not ours or {'-h', '--help'} & set(ours):
        print(tell(name, path) if tool[0] else tool[1])
        return 0 if ours else 2
    try:
        return subprocess.call([sys.executable, path, *rest], env={**os.environ, 'PYTHONUTF8': '1'})
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    sys.exit(main())
