"""The `fll` command: it finds the tool and hands it what follows. Every tool can also be run as it is: python3 checker/fllc.py app.fll"""
import ast, difflib, os, re, subprocess, sys
from . import __version__
from .guide import guide
from .help import told
from .setting_up import setup

TOOLS = {
    'Write': {
        'guide': ('', 'the language, stories, building and testing an app, and a whole example: to read, for you or for your AI'),
        'new': ('', 'a small spec to start from: fll new app.fll; a story on it: fll new ONE.fli app.fll'),
        'setup': ('', 'FLL in your repository: a check for your pipeline, and what your AI has to know'),
        'grammar': ('checker/grammar.py', 'is every line well-formed FLL?'),
        'check': ('checker/plainly.py', 'is the spec right? What is wrong, where, a case that shows it, and what to do'),
        'ci': ('checker/ci.py', 'the same for a whole repository, with its stories and approved examples: one command for a pipeline'),
        'tidy': ('checker/tidy.py', 'lay a spec out neatly, and change nothing that it says'),
        'read': ('checker/english.py', 'a spec or a story in plain English, for the person who approves it'),
        'examples': ('checker/examples.py', 'examples of the rules, for a person to approve'),
        'answers': ('checker/answers.py', 'does every answer of an interview stand in the spec?'),
        'judge': ('checker/judge.py', 'the rules in plain words, which nothing can prove: ask an AI, or write down what a person decides'),
        'missing': ('checker/missing.py', 'what does a new spec leave out of the app it replaces?'),
        'optimize': ('checker/optimize.py', 'rules that the spec can do without'),
    },
    'A story': {
        'gaps': ('checker/gaps.py', 'what does the story do in the cases that are easily forgotten?'),
        'unsaid': ('checker/unsaid.py', 'what does the story not speak of?'),
        'page': ('checker/storypage.py', 'one web page for who approves the story: what changes, its cases and its questions'),
        'story': ('checker/story.py', 'which code must be built again, and the tests of the story'),
        'same': ('checker/same.py', 'do two versions of a spec behave the same?'),
        'toggles': ('checker/toggles.py', 'stories that can be switched on and off: does every mix hold, and what to do before a switch?'),
        'increments': ('checker/increments.py', 'apply a story, take it back, or see which stories get in each other\'s way'),
        'merge': ('checker/merging.py', 'two branches that each changed a spec: put them together, or say why that cannot be'),
        'rules': ('checker/rules.py', 'what an AI needs to read to build a story; look a rule up in many specs, with what is related to it'),
    },
    'Many specs': {
        'history': ('checker/history.py', 'what did a rule say on a day, from when until when, and which change brought it?'),
        'live': ('checker/live.py', 'which specs were live at a certain time: a fingerprint, and a record in git'),
        'flow': ('apptest/flow.py', 'several specs that act on what the others send: does it go right together?'),
        'law': ('checker/law.py', 'is a law carried out, article by article? An AI proposes, a person approves'),
    },
    'An app': {
        'adapter': ('apptest/starter.py', 'the start of the program that connects your app to the tests of its spec'),
        'dotnet': ('apptest/dotnet.py', 'specs as a .NET solution: a contract in C# for each, and its rules under `dotnet test`'),
        'java': ('apptest/java.py', 'specs as a Java project: a contract in Java for each, and its rules under `mvn test`'),
        'play': ('apptest/play.py', 'play the tests of a spec on a real app: which rules does it keep?'),
        'pack': ('apptest/pack.py', 'put those tests in the app, as a check that stops a release'),
        'bug': ('apptest/bug.py', 'something went wrong: is the app wrong, is the spec wrong, or did nobody ever say it?'),
        'drift': ('checker/drift.py', 'limits and words that several apps share, and where they differ'),
    },
    'Look': {
        'view': ('viz/fllviz.py', 'one web page that shows a spec with its proofs: fll view app.fll -o app.html'),
        'board': ('viz/storymap/board.py', 'one web page to plan and follow the stories of a product: fll board app.fll *.fli -o board.html'),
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
    out = [f'fll {__version__}: specs that a checker can prove and an AI can build from', '', '  fll <command> …            fll <command> --help says what to type', '', '  First time? fll new my-app.fll, and then fll check my-app.fll', '  An AI writes for you? Give it what fll guide language and fll guide stories print']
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


STORY = '''increment {id} for story "{title}", based on {base}
  # What this story changes in {file}. This one works as it is: look at it with the commands that `fll new` named, then write your own
{own}  # Other lines that a story can have:
  #   add rule to {command}: refuses … as a_reason  [{id}3]
  #   set <rule>.requires to "what must hold now", was "what the spec says"
  #   retire <rule or command>
'''
OWN = '''  add field to {T}: checked yes/no
  add command check_{t}(known {t})
    refuses {t}.checked as checked_already  [{rule}1]
    then {t}.checked becomes yes            [{rule}2]
'''


def new_story(args, changed=None):
    """a story to start from, on a spec that is there: `based on` is filled in, and the change in it is about a thing of that spec.
    changed: a copy of the spec in which somebody made the change; then the story says that change"""
    path, spec, *title = args
    sys.path.insert(0, os.path.join(home(), 'checker'))
    import fllc, increments
    from core import ends
    try:
        with open(spec, encoding='utf-8') as f:
            text = f.read()
        read, base = fllc.Spec(text, spec), increments.spec_hash(text)
    except (OSError, UnicodeDecodeError, fllc.SpecError, increments.IncError) as e:
        return f'✗ {ends.said(e)}' if isinstance(e, OSError) else f'✗ {spec}: {"it is no text (or not saved as UTF-8)" if isinstance(e, UnicodeDecodeError) else e}'
    id = os.path.basename(path)[:-4]
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]*(-[A-Za-z0-9]+)*', id):
        return f'✗ a story is called after letters, digits and dashes, and starts with a letter: ONE.fli or ROOM-12.fli, not {os.path.basename(path)}'
    rule, taken = re.sub(r'\W', '', id), {r['id'] for r in read.rules}
    while taken & {rule + n for n in '123'}:
        rule += 'x'
    T = next((T for T, d in read.records.items() if not d['person'] and not read.terms[T].get('from') and T.isalnum()
              and 'checked' not in d['fields'] and f'check_{T.lower()}' not in read.commands), None)
    own = OWN.format(T=T, t=T.lower(), rule=rule) if T else ''
    title = ' '.join(' '.join(title).split()).replace('"', "'") or 'What somebody can do after this story'
    if changed:
        import grammar, telling
        try:
            with open(changed, encoding='utf-8') as f:
                after = f.read()
            if odd := grammar.check(after):
                return f'✗ {changed} is not well-formed FLL, at line {odd[0][0]}. What to do about it: fll check {changed}'
            fllc.Spec(after, changed)
            said = telling.story(id, title, text, after, base, spec)
        except (OSError, UnicodeDecodeError, fllc.SpecError, increments.IncError) as e:
            return f'✗ {ends.said(e)}' if isinstance(e, OSError) else f'✗ {changed}: {"it is no text (or not saved as UTF-8)" if isinstance(e, UnicodeDecodeError) else e}'
    else:
        said = STORY.format(id=id, title=title, base=base, file=os.path.basename(spec),
                        own=own, command=next(iter(read.commands), 'a_command')).replace(f'[{id}3]', f'[{rule}3]')
    try:
        with open(path, 'x', encoding='utf-8') as f:
            f.write(said)
    except OSError as e:
        return f'✗ {path}: {e.strerror}'
    if changed and (stay := telling.remarks(text, after, said)):
        print(f'A remark is no part of a story, so {"this one stays" if len(stay) == 1 else f"these {len(stay)} stay"} in {changed}:\n' + '\n'.join(f'  {x}' for x in stay[:5]))
    print(f'{path} is there. Now: fll gaps {spec} {path}     what does it do in the cases that are easily forgotten?\n'
          f'          then fll unsaid {spec} {path}   what does it not speak of?\n'
          f'          or both on one page, for who approves it: fll page {spec} {path}')


def new(args):
    changed = None
    if '--from' in args:
        i = args.index('--from')
        changed, args = (args[i + 1:] or [''])[0], args[:i] + args[i + 2:]
        if not changed.endswith('.fll') or len(args) < 2 or not args[1].endswith('.fll'):
            return '--from names a copy of the spec in which you made the change: fll new ONE.fli app.fll "What somebody can do after this story" --from app.next.fll'
    if len(args) >= 2 and args[0].endswith('.fli') and args[1].endswith('.fll'):
        return new_story(args, changed)
    if args and args[0].endswith('.fli'):
        return 'a story changes a spec, so name that too: fll new ONE.fli app.fll "What somebody can do after this story"'
    if len(args) != 1 or not args[0].endswith('.fll'):
        return 'fll new takes the name of a file that is not there yet: fll new app.fll'
    word = ''.join(w[:1].upper() + w[1:] for w in ''.join(c if c.isalnum() and c.isascii() else ' ' for c in os.path.basename(args[0])[:-4]).split())
    try:
        with open(args[0], 'x', encoding='utf-8') as f:
            f.write(START.format(name=word if word[:1].isalpha() else 'App', file=args[0]))
    except OSError as e:
        return f'✗ {args[0]}: {e.strerror}'
    print(f'{args[0]} is there. Now: fll check {args[0]}\nLater, for every change: fll new ONE.fli {args[0]}')


def main():
    """what is typed, and a quiet end when who reads it stops (`fll guide language | head`). Always UTF-8, as the tools: Windows gives a pipe an old alphabet"""
    for out in (sys.stdout, sys.stderr):
        if hasattr(out, 'reconfigure') and not out.isatty():
            out.reconfigure(encoding='utf-8')
    try:
        code = typed()
        if sys.stdout:                                         # None: started with a closed output, and then nothing is printed
            sys.stdout.flush()
        return code
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())      # or Python tells of it once more when it ends
        return 141
    except OSError as e:
        if e.filename is not None:
            raise
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        print(f'✗ what fll has to say cannot be written: {e.strerror}', file=sys.stderr)
        return 2


def typed():
    args = sys.argv[1:]
    if not args or args[0] in ('-h', '--help', 'help') and len(args) == 1:
        print(usage())
        return 0
    if args[0] in ('-V', '--version', 'version'):
        print(f'fll {__version__}')
        return 0
    if args[0] == 'help':
        args = [args[1], '--help', *args[2:]]
    name, rest = args[0], args[1:]
    tool = next((tools[name] for tools in TOOLS.values() if name in tools), None)
    if tool is None:
        near = difflib.get_close_matches(name, [n for tools in TOOLS.values() for n in tools], n=1)
        more = f'. Did you mean "fll {near[0]}"?\n`fll` alone shows everything it can do' if near else f'\n\n{usage()}'
        print(f'✗ fll has no command "{name}"{more}', file=sys.stderr)
        return 2
    if name == 'new' and not {'-h', '--help'} & set(rest):
        wrong = new(rest)
        if wrong:
            print(wrong, file=sys.stderr)
        return 2 if wrong else 0
    if name == 'guide' and not {'-h', '--help'} & set(rest):
        text, wrong = guide(rest, home(), {n: p for tools in TOOLS.values() for n, (p, _) in tools.items() if p})
        print(text or wrong, file=sys.stderr if wrong else sys.stdout)
        return 2 if wrong else 0
    if name == 'setup' and not {'-h', '--help'} & set(rest):
        sys.path.insert(0, os.path.join(home(), 'checker'))
        from core import whole
        text, wrong = setup(rest, whole.put)
        print(text or wrong, file=sys.stderr if wrong else sys.stdout)
        return 2 if wrong else 0
    path = os.path.join(home(), *tool[0].split('/'))
    ours = rest[:rest.index('--')] if '--' in rest else rest      # what stands behind `--` is for the adapter
    if not ours and name not in ('ci', 'merge') or {'-h', '--help'} & set(ours):        # these two alone: this folder
        if '--all' in ours:
            print(tell(name, path) if tool[0] else told(name))
        else:
            print(told(name) + (f'\nMore about how it works: fll {name} --help --all' if tool[0] else ''))
        return 0 if ours else 2
    try:
        return subprocess.call([sys.executable, path, *rest], env={**os.environ, 'PYTHONUTF8': '1', 'FLL_HELP': f'✗ {name} is not typed like that\n\n{told(name)}'})
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    sys.exit(main())
