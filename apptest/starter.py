#!/usr/bin/env python3
"""Writes the start of an adapter: the small program that connects your app to the tests of its spec (F33). `fll adapter`.

  python3 apptest/starter.py app.fll -o adapter.py        in Python
  python3 apptest/starter.py app.fll -o adapter.mjs       in JavaScript

Everything that the spec tells is in it: each thing with its fields, each action with what is sent and how it may refuse, and the form that a value has in a test. It
runs at once. What you did not fill in yet counts as not played, and `fll play` names it. An app in another language that answers over HTTP is reached from either.
A file that is there is never written over: it is your work by then.
"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'checker')]
import fllc
from core import ends
from core.whole import page

FORMS = {'text': '"text1"', 'yes/no': 'true', 'count': '3', 'number': '-2', 'money': '1250', 'percent': '50', 'date': '19800 (days since 1970)', 'moment': '28800000 (minutes since 1970)',
         'period': '{"start": 28800000, "end": 28800060} (minutes)'}


def form(ft, people=()):
    """how a value of this kind looks in a test. people: the kinds that are persons: a test calls each of them person1, person2 …"""
    if ft['k'] == 'enum':
        out = ' or '.join(f'"{v}"' for v in ft['vals'])
    else:
        out = f'{{"ref": "{"person" if ft["T"] in people else ft["T"].lower()}1"}}' if ft['k'] == 'ref' else FORMS.get(ft.get('word'), 'a number')
    return out + (', or null when it is empty' if ft.get('opt') else '')


def told(path):
    """what the spec says: (its kinds with their fields, its commands with inputs and reasons, its events, its settings)"""
    text = fllc.read_spec(path)
    spec, checker = fllc.check_text(text, keep=True, light=True, path=path)
    if wrong := [m for level, _, m in spec.findings if level == 'error']:
        raise fllc.SpecError(f'{path} is not right yet, so first: fll check {path}\n  {wrong[0]}')
    people = {T for T, d in spec.terms.items() if d['person']} | {'Person'}
    kinds = {T: {f: form(ft, people) for f, ft in d['fields'].items()} for T, d in spec.terms.items() if T in spec.records}
    commands = {c: ({n: form(ft, people) for n, (ft, _) in checker.input_types.get(c, {}).items()},
                    sorted({r['reason'] for r in spec.rules if r['cmd'] == c and r['kind'] == 'reject'})) for c in spec.commands}
    events = sorted({e for r in spec.rules for e in re.findall(r'\bemits ([\w.]+)', r['text'])})
    return kinds, commands, events, ({n: s['default'] for n, s in spec.settings.items()}, sorted(spec.list_settings), [n for n, f in spec.funcs.items() if f['how'] == 'gives'])


def around(settings, of, key):
    """what a test says beside its things. of, key: how this language writes a part of `t`, and a part of that"""
    numbers, lists, functions = settings
    t = {n: of.format(n) for n in ('now', 'actor', 'settings', 'lists', 'functions')}
    return [f'{t["now"]}: {FORMS["moment"]}; let the app believe that it is that time', f'{t["actor"]}: "person1", who does it',
            *(f'{t["settings"]}{key.format(n)}: {v}' for n, v in numbers.items()), *(f'{t["lists"]}{key.format(n)}: ["person1"], who is in it' for n in lists),
            *(f'{t["functions"]}{key.format(n)}: what the spec leaves to the app; give these answers: {{"answers": [[[what is asked], answer]], "else": answer}}' for n in functions)]


def lines(said, mark, pad):
    return ''.join(f'{pad}{mark} {x}\n' for x in said)


def counted(settings):
    """the place for the numbers that the app starts with"""
    asked = ', '.join(f'"{n}": {v}' for n, v in settings[0].items())
    return lambda mark, line: f'''{mark} The numbers that the app itself starts with; the spec says {{{asked}}}. Read them from the app: a test gives it others, so only this shows a wrong one.
{mark} Left empty, nobody knows
{line}
''' if asked else ''


def python(path, name, kinds, commands, events, settings):
    numbers = counted(settings)
    shape = lambda fields: [f'{f}: {how}' for f, how in fields.items()]
    fn = lambda c: re.sub(r'\W', '_', c)
    out = [f'''#!/usr/bin/env python3
"""Connects the app to the tests of its spec. Play them: fll play {os.path.basename(path)} -- python3 {name}

Fill in each `raise Todo`, from the top down, and play the tests again after each one: what is not there yet counts as not played. A test lays things down as the app
keeps them, does one action by the app's own code, and tells what the app then holds. Never compute an answer here: then you test this file and not the app.
"""
import json, sys

# What the app says when it refuses, and which reason of the spec that is: {{'Room is full': ['too_small']}}. What is the same in both needs no line
WORDS = {{}}
{numbers('#', 'SETTINGS = None')}

class Todo(Exception):
    """not connected yet"""


class No(Exception):
    """the app refused: raise No('what the app says')"""


def start(t):
    """a new, empty app for one test: an empty database, and nothing sent yet. What you return is `app` in all that follows"""
{lines(around(settings, 't["{}"]', '["{}"]'), '#', '    ')}    raise Todo('start')


# ---------------------------------------------------------------- what was there before

''']
    for T, fields in kinds.items():
        out.append(f'''def lay_{T.lower()}(app, name, it):
    """put one {T} in the app. name: "{T.lower()}1", what the test calls it"""
{lines([f'it["{f}"]: {how}' for f, how in fields.items()], '#', '    ')}    raise Todo('lay_{T.lower()}')


''')
    out.append('# ---------------------------------------------------------------- what is done: call the code of the app\n\n')
    for c, (inputs, reasons) in commands.items():
        out.append(f'''def do_{fn(c)}(app, sent, actor):
{lines([f'sent["{n}"]: {how}' for n, how in inputs.items()] + ['it may refuse: ' + ', '.join(reasons)] * bool(reasons), '#', '    ')}    raise Todo('do_{fn(c)}')


''')
    out.append('# ---------------------------------------------------------------- what is there after it: everything, in the form that it was laid down in\n\n')
    for T, fields in kinds.items():
        out.append(f'''def all_{T.lower()}(app):
    """{{name: its fields}} of every {T} in the app. A new one may have the name that the app gives it"""
    raise Todo('all_{T.lower()}')


''')
    out.append(f'''def sent_by(app):
    """what the app sent, as [{{'event': name, 'with': {{…}}}}]{": " + ", ".join(events) if events else ". The spec speaks of nothing that is sent"}"""
    {"raise Todo('sent_by')" if events else "return []"}


# ---------------------------------------------------------------- from here on there is nothing to fill in

LAY = {{{", ".join(f"'{T}': lay_{T.lower()}" for T in kinds)}}}
DO = {{{", ".join(f"'{c}': do_{fn(c)}" for c in commands)}}}
ALL = {{{", ".join(f"'{T}': all_{T.lower()}" for T in kinds)}}}


def play(t):
    app = start(t)
    for kind, things in t['given'].items():
        for name, it in things.items():
            LAY[kind](app, name, it)
    try:
        DO[t['when']['command']](app, t['when']['inputs'], t['actor'])
        said = {{}}
    except No as no:
        said = {{'refused': [str(no)]}}
    return {{**said, 'state': {{kind: every(app) for kind, every in ALL.items()}}, 'events': sent_by(app)}}


def answer(ask):
    if 'hello' in ask:
        return {{'commands': list(DO), 'reasons': 'one', 'words': WORDS{', ' + chr(39) + 'settings' + chr(39) + ': SETTINGS' if settings[0] else ''}}}
    try:
        return play(ask['play'])
    except Todo as todo:
        return {{'cannot': f'{{todo}} is not filled in yet'}}
    except Exception as e:                                     # what the app does not expect is a crash of the app, and a test must see it
        return {{'crashed': f'{{type(e).__name__}}: {{e}}'}}


if __name__ == '__main__':
    for line in sys.stdin:
        print(json.dumps(answer(json.loads(line))), flush=True)
''')
    return ''.join(out)


def javascript(path, name, kinds, commands, events, settings):
    numbers = counted(settings)
    fn = lambda c: re.sub(r'\W', '_', c)
    out = [f'''// Connects the app to the tests of its spec. Play them: fll play {os.path.basename(path)} -- node {name}
//
// Fill in each `throw new Todo`, from the top down, and play the tests again after each one: what is not there yet counts as not played. A test lays things down as the
// app keeps them, does one action by the app's own code, and tells what the app then holds. Never compute an answer here: then you test this file and not the app.
import {{ createInterface }} from 'node:readline'

// What the app says when it refuses, and which reason of the spec that is: {{'Room is full': ['too_small']}}. What is the same in both needs no line
const WORDS = {{}}
{numbers('//', 'const SETTINGS = null')}
class Todo extends Error {{}} // not connected yet
class No extends Error {{}} // the app refused: throw new No('what the app says')

// A new, empty app for one test: an empty database, and nothing sent yet. What you return is `app` in all that follows
async function start(t) {{
{lines(around(settings, 't.{}', '.{}'), '//', '  ')}  throw new Todo('start')
}}

// ---------------------------------------------------------------- what was there before
''']
    for T, fields in kinds.items():
        out.append(f'''
// Put one {T} in the app. name: "{T.lower()}1", what the test calls it
async function lay_{T.lower()}(app, name, it) {{
{lines([f'it.{f}: {how}' for f, how in fields.items()], '//', '  ')}  throw new Todo('lay_{T.lower()}')
}}
''')
    out.append('\n// ---------------------------------------------------------------- what is done: call the code of the app\n')
    for c, (inputs, reasons) in commands.items():
        out.append(f'''
async function do_{fn(c)}(app, sent, actor) {{
{lines([f'sent.{n}: {how}' for n, how in inputs.items()] + ['it may refuse: ' + ', '.join(reasons)] * bool(reasons), '//', '  ')}  throw new Todo('do_{fn(c)}')
}}
''')
    out.append('\n// ---------------------------------------------------------------- what is there after it: everything, in the form that it was laid down in\n')
    for T in kinds:
        out.append(f'''
// {{name: its fields}} of every {T} in the app. A new one may have the name that the app gives it
async function all_{T.lower()}(app) {{
  throw new Todo('all_{T.lower()}')
}}
''')
    out.append(f'''
// What the app sent, as [{{event: name, with: {{…}}}}]{": " + ", ".join(events) if events else ". The spec speaks of nothing that is sent"}
async function sent_by(app) {{
  {"throw new Todo('sent_by')" if events else "return []"}
}}

// ---------------------------------------------------------------- from here on there is nothing to fill in

const LAY = {{ {", ".join(f"{T}: lay_{T.lower()}" for T in kinds)} }}
const DO = {{ {", ".join(f"'{c}': do_{fn(c)}" for c in commands)} }}
const ALL = {{ {", ".join(f"{T}: all_{T.lower()}" for T in kinds)} }}

async function play(t) {{
  const app = await start(t)
  for (const [kind, things] of Object.entries(t.given)) for (const [name, it] of Object.entries(things)) await LAY[kind](app, name, it)
  const said = {{}}
  try {{
    await DO[t.when.command](app, t.when.inputs, t.actor)
  }} catch (no) {{
    if (!(no instanceof No)) throw no
    said.refused = [no.message]
  }}
  const state = {{}}
  for (const [kind, every] of Object.entries(ALL)) state[kind] = await every(app)
  return {{ ...said, state, events: await sent_by(app) }}
}}

async function answer(ask) {{
  if (ask.hello) return {{ commands: Object.keys(DO), reasons: 'one', words: WORDS{', settings: SETTINGS' if settings[0] else ''} }}
  try {{
    return await play(ask.play)
  }} catch (e) {{
    return e instanceof Todo ? {{ cannot: `${{e.message}} is not filled in yet` }} : {{ crashed: String(e) }} // what the app does not expect is a crash of the app
  }}
}}

for await (const line of createInterface({{ input: process.stdin }})) console.log(JSON.stringify(await answer(JSON.parse(line))))
''')
    return ''.join(out)


WRITERS = {'.py': (python, 'python3'), '.mjs': (javascript, 'node')}


def main():
    args = sys.argv[1:]
    if len(args) != 3 or '-o' not in args[:2]:
        ends.usage(__doc__)
    k = args.index('-o')
    to, path = args[k + 1], (args[:k] + args[k + 2:])[0]
    write, runs = WRITERS.get(os.path.splitext(to)[1], (None, None))
    if not write:
        ends.cannot(f'{to}: an adapter is written in Python (.py) or JavaScript (.mjs). Is your app in another language? Give it one of these, and reach the app over HTTP')
    if os.path.lexists(to):
        ends.cannot(f'{to} is there already, and what somebody filled in is not written over. Give this one another name and take over what is new')
    try:
        got = told(path)
    except (OSError, UnicodeDecodeError, fllc.SpecError) as e:
        ends.stop(e)
    os.makedirs(os.path.dirname(to) or '.', exist_ok=True)
    page(to, write(path, os.path.basename(to), *got))
    print(f'{to} is there, with {len(got[0])} kinds of things and {len(got[1])} actions to connect. It runs already, and says what is still to fill in:\n\n  fll play {path} -- {runs} {to}')


if __name__ == '__main__':
    main()
