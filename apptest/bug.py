#!/usr/bin/env python3
"""Something went wrong in an app. Is the app wrong, is the spec wrong, or did nobody ever say what must happen?

  python3 apptest/bug.py app.fll --start land -o bug.json              a case to fill in, of the action `land`
  python3 apptest/bug.py app.fll bug.json [-o test.json] [--json]      sort it out
  python3 apptest/bug.py app.fll bug.json … -- <the command that starts the adapter>    and ask the app itself what it does (README.md)
  python3 apptest/bug.py app.fll ONE.fli bug.json …                    the same, with the spec as this story leaves it: does the story mend it?

The case holds what was there, what was done, what was expected and what came instead:

  {"says": "a ship with medicine is refused at night",
   "given": {"Dock": {"A1": {"length": 100}}, "Ship": {"Aurora": {"length": 80, "cargo": "medicine"}}},
   "now": "2026-12-31 02:00", "actor": "ann",
   "when": {"command": "land", "inputs": {"id": {"ref": "s1"}, "dock": {"ref": "A1"}, "ship": {"ref": "Aurora"}, "slot": {"start": "2026-12-31 03:00", "end": "2026-12-31 05:00"}}},
   "expected": {"accepted": true},
   "got": {"refused": "closed"}}

- `given`, `now`, `actor`, `lists`, `functions`, `settings` and `when` are those of a test (checker/README.md); a moment or a day may be written as a date. A setting
  that is not named has the value of the spec.
- `expected` and `got`: {"accepted": true}; {"refused": true}, or with the reason; {"after": {"Stay": {"s1": {"status": "left"}}}} for what is there afterwards
  (`"*"` for a thing that got no name); and "events": ["medics.called"] for all that is sent. Only what you write is compared.
- With an adapter the app is asked, and `got` is not read. Without one and without `got`, only the spec and what was expected are compared.

It says one of these, with the rules that decide the case and whether a person ever decided them (the `# Answers` of the spec):
  app      the app does something else than the spec: change the app, no story is needed
  spec     the spec says something else than what was expected: a story, when the spec is wrong
  unsaid   the spec never spoke of it: a story, once somebody decided
  earlier  by the rules this situation can never be there: the mistake was made before
  right    nothing to mend in this case
-o writes the case as a test, once the spec says what was expected: `fll play app.fll test.json -- …` plays it on the app from then on.
With FOLDER/bugs/one.json as its place, beside what `fll pack` wrote, the release check of the app plays it every time.
What comes out by the spec is worked out by plain calculation (checker/reference.py). Of what is sent only the names are compared.
It ends with 0 (right), 1 (something to mend) or 2 (the case cannot be read or worked out).
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'checker')]
import cause, play
import answers, english, fllc, increments
from core import ends
from core.whole import page as save
from core.hints import meant
from core.plain import left_out
from core.texts import low, says
from stories.files import versions

HEAD = {'app': '✗ The app breaks the spec.', 'earlier': '✗ It went wrong before this: by the rules this situation can never be there.', 'right': '✓ Nothing to mend in this case.',
        'unsaid': '✗ Nobody ever said what must happen here: the spec does not speak of it.', 'spec': '✗ The spec says something else than what was expected.'}


def shown_value(v, ft):
    """a value as a person reads it"""
    if v is None:
        return 'nothing'
    if isinstance(v, bool):
        return 'yes' if v else 'no'
    if isinstance(v, dict) and 'ref' in v:
        return v['ref']
    try:
        if isinstance(v, dict) and set(v) == {'start', 'end'}:
            return f'{cause.date(v["start"])} to {cause.date(v["end"])}'
        if ft.get('word') in ('moment', 'date'):
            return cause.date(v, ft['word'] == 'date')
    except (OverflowError, TypeError):
        pass
    return f'“{v}”' if isinstance(v, str) else json.dumps(v, ensure_ascii=False)


class Telling:
    def __init__(self, c, own):
        """own: the spec and its stories as they were written: the answers stand in them"""
        self.c, self.own, self.kinds = c, own, c.spec.records
        self.page = english.Page(c.spec, '')
        self.lines = {i: line for _, its in self.page.told(c.cmd)[1] for i, line in its} if c.result is not None else {}

    def rule(self, r):
        """a rule in plain English, with its id"""
        id = r['id'] if not r.get('tmpl') else f'{r["tmpl"]} {r["T"] or r["arg"]}'
        said = self.lines.get(id)
        return '  - ' + ' '.join(said.lstrip('- ').split()) if said else f'  - {r["id"]}: {r["text"]}'

    def ft(self, T, f):
        return self.kinds.get(T, {'fields': {}})['fields'].get(f, {})

    def fields(self, T, rec):
        return ', '.join(f'{low(f)} {shown_value(v, self.ft(T, f))}' for f, v in rec.items() if v is not None)

    def came(self, d, whose):
        """one difference in a sentence. whose: `the app did`, `you expected`"""
        what, T, i, f, ours, claim = d
        reasons = lambda v: says([f'“{low(x)}”' for x in v]) if isinstance(v, list) else 'no reason named'
        who = {'app': 'the app', 'you': 'expected'}[whose]
        thing = f'a new {low(T)}' if i == cause.NEW else i
        return {
            'command': lambda: f'The spec has no action “{low(str(self.c.cmd))}”.',
            'broke': lambda: f'The app broke down: {claim}',
            'left': lambda: f'The app refused, and yet something changed: {claim}',
            'accepted': lambda: f'The spec refuses it as {reasons(ours)}; ' + ('the app lets it through.' if whose == 'app' else 'expected was that it is let through.'),
            'refused': lambda: 'The spec lets it through; ' + ('the app refuses it' if whose == 'app' else 'expected was that it is refused') + (f' as {reasons(claim)}.' if isinstance(claim, list) else '.'),
            'reason': lambda: f'The spec refuses it as {reasons(ours)}; {who}: {reasons(claim)}.',
            'made': lambda: f'{who[:1].upper()}{who[1:]}: {thing} is there' + (f' with {self.fields(T, claim)}' if claim else '') + '. By the spec ' + (
                f'the new one has {self.fields(T, ours[0])}.' if ours else 'it is not.'),
            'not made': lambda: f'By the spec there is a new {low(T)} with {self.fields(T, ours)}; the app made none like it.',
            'gone': lambda: f'{i} is no longer there in the app; no rule takes it away.',
            'events': lambda: f'The spec sends {says(ours) if ours else "nothing"}; {who}: {says(claim) if claim else "nothing"}.',
            'field': lambda: self.of_field(T, i, f, ours, claim, who)}[what]()

    def of_field(self, T, i, f, ours, claim, who):
        if f not in self.kinds.get(T, {'fields': {}})['fields']:
            return f'{who[:1].upper()}{who[1:]}: “{low(f)}” of {i} is {shown_value(claim, {})}. In the spec a {low(T)} has no “{low(f)}”.'
        was = self.c.t['given'].get(T, {}).get(i, {}).get(f)
        stays = i in self.c.t['given'].get(T, {}) and play.same(was, ours)
        ft = self.ft(T, f)
        return f'“{low(f)}” of {i} {"stays" if stays else "becomes"} {shown_value(ours, ft)} by the spec; {who}: {shown_value(claim, ft)}.'

    # ------------------------------------------------------------ what decides it
    def because(self, d, want):
        """the lines under a difference: the rules that decide it, or that nothing does"""
        how, rules = self.c.decide(d)
        if how == 'says':
            door = 'forbidden' in (d[4] or []) and d[0] in ('accepted', 'reason', 'broke') and not any(r.get('reason') == 'forbidden' for r in rules)
            return ['What decides it:', *map(self.rule, rules), *(['  - ' + self.page.told(self.c.cmd)[0][0][1]] if door else []), *self.set_to(rules), *self.asked(rules)]
        if how == 'near':
            return ['The spec speaks of it, and this case falls outside:', *map(self.rule, rules), *self.set_to(rules), *self.asked(rules)]
        if d[0] == 'command' or not want and d[0] in ('left', 'gone', 'broke'):
            return []
        out = [{'refused': f'No rule of “{low(self.c.cmd)}” stops this.', 'events': 'No rule says that this is sent.', 'made': f'No rule of “{low(self.c.cmd)}” makes it.',
                'field': f'No rule of “{low(self.c.cmd)}” changes it, and what no rule changes stays as it was.'}.get(d[0], 'No rule says so.')]
        if d[0] == 'refused' and isinstance(d[5], list):
            there = sorted({low(r['cmd']) for r in self.c.spec.rules if r['kind'] == 'reject' and r['reason'] in d[5]})
            out += [f'Another action does refuse for that reason: {says(there)}.'] if there else []
        return out

    def set_to(self, rules):
        """the settings that these rules look at, with what they are in this case"""
        named = [n for n in self.c.t['settings'] if any(re.search(rf'\b{n}\b', r['text']) for r in rules)]
        clock = lambda n, v: f'{v // 60:02}:{v % 60:02}' if re.match(r'\d+:\d\d', str(self.c.spec.values.get(n, ''))) else v
        return ['  In this case: ' + ', '.join(f'“{low(n)}” is {clock(n, self.c.t["settings"][n])}' for n in named)] if named else []

    def asked(self, rules):
        """did a person ever decide these rules?"""
        ids, out = {r['id'] for r in rules}, []
        for text in self.own:
            for n, line in answers.block(text):
                ask, answer, where = ([p.strip('| ') for p in line.split(' | ')] + ['', ''])[:3]
                if ids & set(re.split(r'[,\s]+', where)):
                    how = answers.state(answer)
                    out.append({'answered': f'  Decided: “{ask}” {answer}', 'open': f'  Never answered: “{ask}”',
                                'assumed': f'  Nobody decided this, the writer assumed it: “{ask}” {re.sub(r"^assumed:? *", "", answer)}'}[how])
        return out

    def report(self, path, story):
        kind, app, want = self.c.sort()
        out = [HEAD[kind], '']
        if kind == 'earlier':
            out += [f'Before anything is done this does not hold: {" ".join(line.lstrip("- ").split())}' for i, line in self.page.statements()[0][1] if i in {b['id'] for b in self.c.breaks}]
            out += [f'A {low(T)} is inside itself.' for T in self.c.loops]
            out += ['', 'Then: look for the action that made it so, or for data from before this rule, and make a case of that one.', '']
            out += ['What the spec says of this case all the same:', ''] if app or want else []
        for d in app:
            out += [self.came(d, 'app'), *self.because(d, False), '']
        both = {d[:4] for d in app}
        for d in want:
            if not (app and d[:4] in both and self.c.agree()):
                out += [self.came(d, 'you'), *self.because(d, True), '']
        if kind == 'right':
            out += ['The spec, the app and what was expected agree. Is this the case that went wrong?' if self.c.told else
                    'The spec says what was expected. What the app does was not told: put it in `got`, or ask the app with `-- <your adapter>`.', '']
        return '\n'.join(out + self.then(kind, app, want, path, story)).rstrip()

    def then(self, kind, app, want, path, story):
        """what to do next"""
        new = f'fll new BUG-1.fli {path} "{(self.c.t["about"]).replace(chr(34), chr(39))}"'
        if kind == 'app':
            return ['Then: change the app' + (', it does not do yet what the story says.' if story else ', not the spec.') + (
                ' What was expected is something else again: that needs a story.' if want else ' `-o test.json` keeps this case as a test.')]
        if kind == 'spec':
            does = 'The app does what was expected. ' if app else 'The app does what the spec says. ' if self.c.told else ''
            rule = next((r for d in want for r in self.c.decide(d)[1] if not r.get('tmpl')), None)
            line = rule and self.line_of(rule['id'], self.c.spec.text)
            return [f'Then: {does}Who knows what is wanted says which is right. When it is the spec, change it with a story:', f'  {new}'] + (
                [f'  and in it: {line}'] if line else [])
        if kind == 'unsaid':
            nots = [f'  - {id}: {" ".join(said.split())}' for id, said in self.on_purpose()]
            return [*(['What the product does not do, on purpose. Is it one of these, then it was decided and there is nothing to mend:', *nots, ''] if nots else []), f'Then: ask who knows what is wanted, and write the answer in a story: {new}']
        return []


    def on_purpose(self):
        """[(id, sentence)]: what the spec says it does not do, about the things in this case"""
        there = {T for T, its in self.c.t['given'].items() if its} | {ft['T'] for ft, _ in self.c.ch.input_types.get(self.c.cmd, {}).values() if ft['k'] == 'ref'}
        return [(id, said) for id, said, about in left_out(self.c.spec) if not (names := {*about, *re.findall(r'\b[A-Z]\w*', said)} & set(self.c.spec.terms)) or names & there]

    @staticmethod
    def line_of(id, text):
        """the line of a story that changes this rule, to finish"""
        it = next((it for it in increments.Doc(text).section('rules')[2] if it['key'] == id), None)
        fields = increments.fields_of('rules', it) if it else {}
        name = next((n for n in ('requires', 'refuses', 'then') if n in fields), None)
        return name and f'set {id}.{name} to "…", was "{" ".join(fields[name][0].split())}"'


def main():
    args = sys.argv[1:]
    command = args[args.index('--') + 1:] if '--' in args else None
    ours = args[:args.index('--')] if '--' in args else args
    take = lambda o: (ours.pop(ours.index(o) + 1), ours.remove(o))[0] if o in ours[:-1] else None
    to, first, data = take('-o'), take('--start'), '--json' in ours
    ours = [a for a in ours if a != '--json']
    try:
        if first and len(ours) == 1:
            checker = fllc.check_text(fllc.read_spec(ours[0]), keep=True, light=True)[1]
            if first not in checker.input_types:
                raise cause.Unread(f'the spec has no action {first}{meant(first, checker.input_types, many=30)}')
            text = json.dumps(cause.start(checker, first), indent=1, ensure_ascii=False)
            if to:
                with open(to, 'x', encoding='utf-8') as f:
                    f.write(text + '\n')
            print(f'{to} is there. Put in it what went wrong, then: fll bug {ours[0]} {to}' if to else text)
            return 0
        if len(ours) < 2 or first or any(a.startswith('-') and a != '--others' for a in ours) or command == []:
            ends.usage(__doc__)
        *spec, case = ours
        text = versions(spec)[1] if len(spec) > 1 else fllc.read_spec(spec[0])
        own = [open(p, encoding='utf-8').read() for p in spec if p.endswith(('.fll', '.fli'))]
        with open(case, encoding='utf-8') as f:
            c = cause.Cause(text, json.load(f))
        if command and c.result:
            c.ask(command)
        kind, app, want = c.sort()
        if data:
            print(json.dumps({'is': kind, **{k: [{'what': d[0], 'where': [x for x in d[1:4] if x], 'spec': d[4], 'said': d[5], 'how': c.decide(d)[0], 'rules': [r['id'] for r in c.decide(d)[1]]}
                                                 for d in ds] for k, ds in (('app', app), ('expected', want))}, 'broken_before': [i['id'] for i in c.breaks]}, indent=1, ensure_ascii=False))
        else:
            print(Telling(c, own).report(spec[0], len(spec) > 1))
        if to and (want or kind in ('earlier', 'unsaid')):
            print(f'{to} is not written: a test holds what the spec says, and that is not yet what was expected.', file=sys.stderr)
        elif to:
            os.makedirs(os.path.dirname(os.path.abspath(to)), exist_ok=True)
            save(to, json.dumps([c.test()], indent=1, ensure_ascii=False))
            print(f'{to} is there: fll play {spec[0]} {to} -- <your adapter>', file=sys.stderr if data else sys.stdout)
        return 0 if kind == 'right' else 1
    except json.JSONDecodeError as e:
        print(f'✗ {ours[-1]} is no JSON: {e}')
    except (OSError, UnicodeDecodeError) as e:
        ends.stop(e)
    except (cause.Unread, play.Broken, fllc.SpecError, increments.IncError) as e:
        print(f'✗ {e}')
    return 2


if __name__ == '__main__':
    sys.exit(main())
