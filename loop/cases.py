#!/usr/bin/env python3
"""Does a spec say what the product does? Plays cases of the product on a spec, by plain calculation (checker/reference.py).

  python3 loop/cases.py spec.fll cases.json [--json]      one line per case; ends with 1 when a case comes out otherwise

The tests of a story (checker/story.py) come from the spec, so they cannot tell that the spec says too little. A case comes from
outside the spec: from the tests or the behaviour of the product itself. It is written in the commands of the spec, in the same plain
data as the tests of a story (checker/README.md), with more steps:

  {"name": "a recipe put away twice", "source": "tests/recipes.test.js: 'put away'",
   "given": {"Recipe": {"soup": {"people": 4, "away": false}}}, "now": 28800000, "actor": "ann", "lists": {"people": ["ann"]},
   "steps": [{"command": "put_away", "inputs": {"recipe": {"ref": "soup"}}},
             {"command": "put_away", "inputs": {"recipe": {"ref": "soup"}}, "then": {"rejected": ["away"]}}]}

- `given`: the things that are there; a field that is left out is empty when it may be, else 0, no, the empty text or the first
  value of a choice. A field that points to a thing must be given, unless it may be empty.
- a step may have its own `actor` (for that step) and its own `now` (from that step on); without `then` it must be let through.
  `note` (in a case or a step) is for the reader; any other word that is not named here is a mistake and is said so.
  `now` is in minutes, a date is a day number: `now` divided by 1440 (loop/CONTRACT.md).
- `then.rejected`: it is refused, with at least these reasons (where the spec has more, the case is the same and the others are
  named beside it: whether the product has those too is for a reader). `then.after`: these fields have these values afterwards;
  `{"Kind": {"*": {…}}}` is a thing that the step made, whatever it is called. `then.made`: {"Kind": ["first", "second"]}: the
  step makes so many of them without a name of their own, no more and no less, and from here on the case calls them this, in the
  order in which they are made. A new person without a name is nobody whom the case knows, also not as a person of another kind
  (the checker's proofs do look at one who is there already). `then.count`: {"Kind": 2}, so many are there afterwards. `then.works_out`: {"in_house": {"milk": 2}}, what the spec works out for a thing afterwards: a glossary word that
  `means` a number, a yes or no or a choice, with one thing between brackets (`in_house(p Product) means …`); `null` when it
  works out nothing (a value that may be empty). The inputs of the step have no say in it.
- `functions`: what a glossary function that only `gives` a value answers: {"name": true} (always that), or by what stands between
  its brackets, as in the tests of a story: {"name": {"answers": [[["Cadeau", "cadeau"], false]], "else": true}}. A thing that
  an answer names and that is nowhere else is a thing that is not there (yet).
- a text that a step sends is read as the input says: one that is `trimmed` loses the white space around it, one that is
  `cut at 80` its characters after the 80th (white space and a character as JavaScript has them: loop/CONTRACT.md). Write it
  as it is sent. A function is asked about the text as it is read: that is the one to write in its `answers`.
A case that cannot be written at all (the spec has no command or field for it) is given as {"name": …, "missing": "why"}: it counts
as otherwise. When the product's outcome can be told in more than one way (it leaves a thing out without a word: a spec may refuse
that, or let it through and make nothing), give {"name": …, "either": [case, case]}: the same when one of them is.
Number settings have the values of the spec; who is on a list comes from `lists` alone (nobody, when it is left out), and a case
without an `actor` is played by somebody who is on no list.
A case that tests nothing or is written loosely is a mistake and is said so: no step, a refusal without a reason, a name that
points nowhere, a value of another kind than the spec asks (1 for yes, "9" for 9, -1 for a count or a date).
A text that the spec writes between quotes (`cat = "Other"`) is that same text in a case.
A step may make things without a name of their own, also one for every thing of a kind (`for every … create`): `"*"` finds one of
them by its fields, `count` says how many there are."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'checker'))
import fllc, reference

NOBODY = '(nobody)'                                            # who plays a case without an actor: on no list
FREE = 3                                                       # places per kind that stay free for new things, besides one per step
ROOMS = 4                                                      # how often a case that ran out of places is played again, with twice as many
KEYS = {'case': {'name', 'source', 'note', 'given', 'now', 'actor', 'lists', 'functions', 'steps'},
        'step': {'command', 'inputs', 'actor', 'now', 'then', 'note'}, 'then': {'rejected', 'after', 'made', 'count', 'works_out'}}


def same(a, b):
    """a value of the spec and one of the case: yes is not 1"""
    return a == b and isinstance(a, bool) == isinstance(b, bool)


def known(what, keys):
    odd = sorted(set(keys) - KEYS[what])
    if odd:
        raise ValueError(f'a {what} has no {", ".join(odd)} (it has: {", ".join(sorted(KEYS[what]))})')


class Case:
    def __init__(self, checker, case, room=0):
        self.ch, self.s, self.c = checker, checker.s, case
        self.names, self.texts = {}, {'': 0}
        steps = case.get('steps', [])
        given = case.get('given', {})
        known('case', case)
        if not steps:
            raise ValueError('a case needs a step')
        for st in steps:
            known('step', st)
            known('then', st.get('then', {}))
            if 'rejected' in st.get('then', {}) and len(st['then']) > 1:
                raise ValueError('a step that is refused changes nothing: give `rejected` alone')
            why = st.get('then', {}).get('rejected')
            if why is not None and not (isinstance(why, list) and why and all(isinstance(r, str) for r in why)):
                raise ValueError('refused for which reason? `rejected` is a list that names at least one')
        for T, things in given.items():                        # every name gets its place
            if T not in self.s.records:
                raise ValueError(f'the spec has no {T}')
            for name in things:
                self.place(T, name)
        for n, st in enumerate(steps, 1):                      # before any other name: the first that is made gets the first free place
            if 'made' in st.get('then', {}):
                self.called(st['then']['made'], given, steps[:n])
        people = [case.get('actor', NOBODY)] + [st.get('actor') for st in steps] + [p for ps in case.get('lists', {}).values() for p in ps]
        for p in people:
            if p is not None:
                self.place('Person', p)
        self.walk(given, steps)
        for f, v in case.get('functions', {}).items():         # first what they answer: a row may ask about such a thing, in any order
            if f in self.s.funcs and (ft := self.s._ftype(self.s.funcs[f]['body'].split()[:1], f))['k'] == 'ref':
                rows = v.get('answers') if isinstance(v, dict) and 'else' in v else None
                for a in [r[1] for r in rows if isinstance(r, list) and len(r) == 2] + [v['else']] if isinstance(rows, list) else [v]:
                    if isinstance(a, dict) and isinstance(a.get('ref'), str):
                        self.place(ft['T'], a['ref'])
        self.opaque = {'empty': {'entries': [[[{'el': 'Text', 'i': 0}], True]], 'else': False}}
        for f, v in case.get('functions', {}).items():
            if f not in self.s.funcs:
                raise ValueError(f'the spec has no function {f}')
            ft, params = self.s._ftype(self.s.funcs[f]['body'].split()[:1], f), [self.s._ftype([p[1]], f) for p in self.s.funcs[f]['params']]
            table = isinstance(v, dict) and 'else' in v        # by what stands between its brackets; {"ref": name} alone is an answer
            if table and (set(v) - {'answers', 'else'} or not isinstance(v.get('answers', []), list)):
                raise ValueError(f'what {f} answers is one value, or {{"answers": [[[what stands between its brackets], answer]], "else": answer}}')
            entries = []
            for row in v.get('answers', []) if table else []:
                if not (isinstance(row, list) and len(row) == 2 and isinstance(row[0], list) and len(row[0]) == len(params)):
                    raise ValueError(f'{f} takes {len(params)} value{"" if len(params) == 1 else "s"}: an answer is [[{"that value" if len(params) == 1 else "those values"}], what it gives]')
                for a, pt in zip(row[0], params):
                    if pt['k'] == 'ref' and isinstance(a, dict) and (self.sort(pt['T']), a.get('ref')) not in self.names:
                        raise ValueError(f'{f} answers for {a.get("ref")}, and there is no {pt["T"]} of that name')
                args = [self.value(a, pt) for a, pt in zip(row[0], params)]
                if any(args == e[0] for e in entries):
                    raise ValueError(f'{f} answers twice for {json.dumps(row[0], ensure_ascii=False)}')
                entries.append([args, self.value(row[1], ft)])
            self.opaque[f] = {'entries': entries, 'else': self.value(v['else'] if table else v, ft)}
        self.size = (max([i for (_, i) in self.names.values()] + [0]) + 1 + FREE + len(steps)) * 2 ** room    # (a function may name a thing too)
        self.state = {T: [self.record(T, self.thing_named(given.get(T, {}), T, i)) for i in range(self.size)] for T in self.s.records}
        self.lists = {n: [False] * self.size for n in self.lists_of()}
        for n, ps in case.get('lists', {}).items():
            if n not in self.lists:
                raise ValueError(f'the spec has no list {n}')
            for p in ps:
                self.lists[n][self.names['Person', p][1]] = True
        self.also = []                                         # refusals with more reasons than the case names

    def lists_of(self):
        import re
        texts = [b for *_, b, _ in self.s.preds] + [r.get('text', '') for r in self.s.rules]
        return sorted(set(re.findall(r'\bin (\w+)', ' '.join(re.sub(r'"[^"]*"', '', t) for t in texts))))

    def sort(self, T):
        return 'Person' if T == 'Person' or T not in self.s.records or self.s.records[T]['person'] else T

    def place(self, T, name):
        key = (self.sort(T), name)
        if key not in self.names:
            self.names[key] = (key[0], sum(1 for k in self.names if k[0] == key[0]))
        return self.names[key]

    def called(self, made, given, steps):
        """the names that a case gives to things that a step makes without a name: none that a thing has already, that a thing points
        to, that was sent in one of these steps (up to and with that step), or of who acts in one"""
        types = lambda st: self.ch.input_types.get(st['command'], {})
        sent = {(self.sort(types(st)[n][0]['T']), v['ref']) for st in steps for n, v in st.get('inputs', {}).items()
                if n in types(st) and types(st)[n][0]['k'] == 'ref' and isinstance(v, dict) and 'ref' in v}
        sent |= {('Person', st.get('actor', self.c.get('actor'))) for st in steps}
        sent |= {('Person', v['ref']) for T in given for rec in given[T].values() for f, v in rec.items()
                 if isinstance(v, dict) and 'ref' in v and self.sort(self.s.records[T]['fields'].get(f, {}).get('T', T)) == 'Person'}
        if not isinstance(made, dict) or not made or not all(isinstance(ns, list) and ns and all(isinstance(n, str) for n in ns) for ns in made.values()):
            raise ValueError('`made` holds a kind and what the new things of it are called: {"Loan": ["first"]}')
        for T, names in made.items():
            if T not in self.s.records:
                raise ValueError(f'the spec has no {T}')
            for n in names:
                if (self.sort(T), n) in self.names or (self.sort(T), n) in sent:
                    raise ValueError(f'{n} is the name of another thing of this case: what a step makes gets a name of its own')
                self.place(T, n)

    def walk(self, given, steps):
        """the names that only stand in a value: a thing a step makes, a person a field points to"""
        named = {(self.sort(self.ch.input_types[st['command']][n][0]['T']), v['ref']) for st in steps if st.get('command') in self.ch.input_types
                 for n, v in st.get('inputs', {}).items() if n in self.ch.input_types[st['command']] and isinstance(v, dict) and 'ref' in v}
        for T, things in given.items():
            for name, rec in things.items():
                for f, v in rec.items():
                    ft = self.s.records[T]['fields'].get(f)
                    if ft is None:
                        raise ValueError(f'a {T} has no field {f}')
                    if isinstance(v, dict) and 'ref' in v:
                        kind = self.sort(ft['T'])
                        if ft['T'] in self.s.records and v['ref'] not in given.get(ft['T'], {}) and (kind, v['ref']) not in named:
                            raise ValueError(f'{name}.{f} points to {v["ref"]}, and there is no {ft["T"]} of that name')
                        self.place(ft['T'], v['ref'])
        for st in steps:
            types = self.ch.input_types.get(st['command'])
            if types is None:
                raise ValueError(f'the spec has no command {st["command"]}')
            for n, v in st.get('inputs', {}).items():
                if n not in types:
                    raise ValueError(f'{st["command"]} has no input {n}')
                if isinstance(v, dict) and 'ref' in v:
                    self.place(types[n][0]['T'], v['ref'])

    def thing_named(self, things, T, i):
        return next((rec for name, rec in things.items() if self.names[self.sort(T), name][1] == i), None)

    def value(self, v, ft):
        """a value as the case writes it, in the kind the spec asks: yes/no is true or false, a number a whole number, a text a text"""
        want = {'bool': 'true or false', 'enum': 'one of ' + ', '.join(ft.get('vals') or []), 'text': 'a text between quotes',
                'ref': 'a thing: {"ref": name}'}.get(ft['k'], 'a whole number')
        ok = {'bool': isinstance(v, bool), 'enum': isinstance(v, str) and v in (ft.get('vals') or []), 'text': isinstance(v, str),
              'ref': isinstance(v, dict) and set(v) == {'ref'} and isinstance(v['ref'], str)}.get(ft['k'], isinstance(v, int) and not isinstance(v, bool))
        if not ok:
            raise ValueError(f'{json.dumps(v, ensure_ascii=False)} is not {want}' if ft['k'] != 'enum' or not isinstance(v, str)
                             else f'{v} is not one of {", ".join(ft["vals"])}')
        if ft['k'] == 'int' and ft.get('nonneg') and v < 0:
            word = ft.get('word') or 'count'
            raise ValueError(f'{v} is not a {word}: a {word} is 0 or more')
        if ft['k'] == 'bool':
            return v
        if ft['k'] == 'enum':
            return {'enum': v}
        if ft['k'] == 'text':
            return {'el': 'Text', 'i': self.texts.setdefault(v, len(self.texts))}
        if ft['k'] == 'ref':
            return {'el': self.sort(ft['T']), 'i': self.place(ft['T'], v['ref'])[1]}
        return v

    def span(self, v, stored=False):
        """a period as the case writes it: from a moment to a moment; one that is stored does not end before it starts"""
        if not (isinstance(v, dict) and set(v) == {'start', 'end'}
                and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in v.values())):
            raise ValueError(f'{json.dumps(v, ensure_ascii=False)} is not a period: {{"start": minutes, "end": minutes}}, both 0 or more')
        if stored and v['end'] < v['start']:
            raise ValueError(f'{json.dumps(v, ensure_ascii=False)} ends before it starts, which a period that is stored never does')
        return v['start'], v['end']

    def blank(self, ft):
        return {'bool': False, 'enum': {'enum': ft['vals'][0]} if ft['k'] == 'enum' else None, 'text': {'el': 'Text', 'i': 0},
                'ref': {'el': self.sort(ft.get('T', 'Person')), 'i': 0}}.get(ft['k'], 0)

    def record(self, T, given):
        rec = {'exists': given is not None or self.s.records[T]['person'] and False}
        for f, ft in self.s.records[T]['fields'].items():
            v = (given or {}).get(f)
            if given is not None and v is None and ft['k'] == 'ref' and not ft.get('opt'):
                raise ValueError(f'a {T} needs its {f}: which {ft["T"]}?')
            if ft['k'] == 'period':
                rec[f + '.start'], rec[f + '.end'] = self.span(v, True) if v is not None else (0, 0)
            else:
                rec[f] = self.blank(ft) if v is None else self.value(v, ft)
            if ft.get('opt'):
                rec[f + '?'] = v is not None
        return rec

    def inputs(self, st):
        out = {}
        for n, (ft, _) in self.ch.input_types[st['command']].items():
            v = st.get('inputs', {}).get(n)
            if v is None and not ft.get('opt'):
                raise ValueError(f'{st["command"]} needs {n}')
            if ft['k'] == 'text' and isinstance(v, str):
                v = fllc.sent(ft, v)                           # as the rules read it: trimmed, cut
            out[n] = self.blank(ft) if v is None else list(self.span(v)) if ft['k'] == 'period' else self.value(v, ft)
            if ft.get('opt'):
                out[n + '?'] = v is not None
        return out

    def seen(self, T, rec, f):
        """a field as the case writes it"""
        ft = self.s.records[T]['fields'][f]
        if ft.get('opt') and not rec.get(f + '?', False):
            return None
        if ft['k'] == 'period':
            return {'start': rec[f + '.start'], 'end': rec[f + '.end']}
        v = rec[f]
        if ft['k'] == 'enum':
            return v['enum']
        if ft['k'] == 'text':
            return next(t for t, i in self.texts.items() if i == v['i']) if v['i'] in self.texts.values() else f'text{v["i"]}'
        if ft['k'] == 'ref':
            return {'ref': next((name for (kind, name), (_, i) in self.names.items() if kind == v['el'] and i == v['i']), f'{v["el"].lower()}{v["i"]}')}
        return v

    def play(self):
        """None when the case comes out as it says, else what went otherwise"""
        now = self.c.get('now', 1440 * 20000 + 600)
        steps = self.c['steps']
        for k, st in enumerate(steps, 1):
            now, actor = st.get('now', now), st.get('actor', self.c.get('actor', NOBODY))
            if not isinstance(now, int) or isinstance(now, bool) or now < 0:
                raise ValueError(f'{json.dumps(now, ensure_ascii=False)} is not a moment: `now` is in minutes, 0 or more')
            cmd, then = st['command'], st.get('then', {})
            named = {T: [self.names[self.sort(T), n][1] for n in ns] for T, ns in then.get('made', {}).items()}
            P = {'cmd': cmd, 'state': self.state, 'inputs': self.inputs(st), 'now': now, 'lists': self.lists, 'opaque': self.opaque,
                 'actor': {'el': 'Person', 'i': self.names['Person', actor][1]}, 'first_free': True, 'strangers': True, 'texts': self.texts,
                 'kept': {T: {i for (kind, _), (_, i) in self.names.items() if kind == self.sort(T) and not self.state[T][i]['exists']} - set(named.get(T, []))
                          for T in self.s.records}, 'lazy': True, 'sizes': {}, 'settings': {}}
            types = self.ch.input_types[cmd]
            why = reference.reasons(self.s, types, P)
            if 'rejected' in then:
                if not why:
                    return f'step {k} ({cmd}) is let through, the product refuses it as {", ".join(then["rejected"])}'
                if not set(then['rejected']) <= set(why):
                    return f'step {k} ({cmd}) is refused as {", ".join(why)}, the product says {", ".join(then["rejected"])}'
                if set(why) - set(then['rejected']):
                    self.also.append(f'step {k} ({cmd}) is refused as {", ".join(r for r in why if r not in then["rejected"])} too')
                continue                                       # refused: nothing changes
            if why:
                return f'step {k} ({cmd}) is refused as {", ".join(why)}, the product lets it through'
            before, self.state = self.state, reference.after(self.s, types, P)
            for T, places in named.items():                    # not one that is sent, or who acts: that has its name
                sent = {self.names['Person', actor][1]} if self.sort(T) == 'Person' else set()
                sent |= {self.names[self.sort(T), v['ref']][1] for n, v in st.get('inputs', {}).items() if v and types[n][0]['k'] == 'ref' and self.sort(types[n][0]['T']) == self.sort(T)}
                made = [i for i, (old, rec) in enumerate(zip(before[T], self.state[T])) if rec['exists'] and not old['exists'] and i not in sent]
                if made != sorted(places):
                    return f'step {k} ({cmd}) makes {len(made) or "no"} {T} without a name of its own, the case calls {len(places)} by name'
            for T, things in then.get('after', {}).items():
                for name, fields in things.items():
                    if name == '*':                            # a thing this step made, whatever it is called
                        made = [rec for old, rec in zip(before[T], self.state[T]) if rec['exists'] and not old['exists']]
                        if not any(all(same(self.seen(T, rec, f), v) for f, v in fields.items()) for rec in made):
                            return f'step {k} ({cmd}) makes no {T} with {json.dumps(fields, ensure_ascii=False)}'
                        continue
                    key = (self.sort(T), name)
                    if key not in self.names or not self.state[T][self.names[key][1]]['exists']:
                        return f'after step {k} ({cmd}) there is no {T} {name}'
                    rec = self.state[T][self.names[key][1]]
                    for f, v in fields.items():
                        if not same(self.seen(T, rec, f), v):
                            return f'after step {k} ({cmd}) {name}.{f} is {json.dumps(self.seen(T, rec, f), ensure_ascii=False)}, the product has {json.dumps(v, ensure_ascii=False)}'
            for T, n in then.get('count', {}).items():
                if T not in self.s.records:
                    raise ValueError(f'the spec has no {T}')
                have = sum(rec['exists'] for rec in self.state[T])
                if not same(have, n):
                    return f'after step {k} ({cmd}) there are {have} {T}, the product has {json.dumps(n)}'
            works = then.get('works_out', {})
            if not isinstance(works, dict) or 'works_out' in then and not works or any(not isinstance(things, dict) or not things for things in works.values()):
                raise ValueError('`works_out` holds a glossary word and, for each thing, what the spec works out for it: {"in_house": {"milk": 2}}')
            for f, things in works.items():
                d = self.s.funcs.get(f)
                if not d or d['how'] != 'means' or len(d['params']) != 1 or d['params'][0][1] not in self.s.records:
                    raise ValueError(f'the spec works out no {f} for one thing (a glossary word that `means` something, with one thing between brackets)')
                v, T = d['params'][0]
                for name, want in things.items():
                    key = (self.sort(T), name)
                    if key not in self.names or not self.state[T][self.names[key][1]]['exists']:
                        return f'after step {k} ({cmd}) there is no {T} {name}'
                    ft, got = reference.Reading(self.s, dict(P, state=self.state, inputs={}), {}).run(     # (no input of the step has a say in it)
                        f'{f}({v})', {v: (reference.ty('ref', T), self.names[key][1])}, 'term')
                    if ft['k'] not in ('int', 'bool', 'enum') or want is not None and (
                            isinstance(want, bool) != (ft['k'] == 'bool') or isinstance(want, str) != (ft['k'] == 'enum') or not isinstance(want, (bool, int, str))):
                        raise ValueError(f'{json.dumps(want, ensure_ascii=False)} is not what {f} works out: ' + (
                            {'int': 'a number', 'bool': 'yes or no (true or false)', 'enum': 'one of its words'}.get(ft['k'], 'nothing a case can hold')))
                    if ft['k'] == 'enum' and want is not None and want not in ft['vals']:
                        raise ValueError(f'{json.dumps(want, ensure_ascii=False)} is not what {f} works out: one of {", ".join(ft["vals"])}')
                    if not same(got, want):
                        return f'after step {k} ({cmd}) {f}({name}) is {json.dumps(got, ensure_ascii=False)}, the product has {json.dumps(want, ensure_ascii=False)}'
        return None


def play_all(text, cases, also=None):
    """[(name, None or what went otherwise)]. also: a {} that gets, for a case that is the same, the refusals in it for which the spec
    has more reasons than the case names: {name: ['step 2 (book) is refused as closed too']}"""
    spec, checker = fllc.check_text(text, keep=True, light=True)
    def one(case):
        """(None or what went otherwise, the refusals with more reasons)"""
        if 'missing' in case:
            return f'no command or field for it: {case["missing"]}', []
        if 'either' in case:
            odd = sorted(set(case) - {'name', 'source', 'note', 'either'})
            if odd or not isinstance(case['either'], list) or not case['either']:
                return 'cannot be played: `either` is a list of cases to choose from, with nothing beside it but name, source and note', []
            got = [one(c) for c in case['either']]
            same = [g for g in got if g[0] is None]
            return same[0] if same else (' / or: '.join(w for w, _ in got), [])
        for room in range(ROOMS):                              # a step may make more new things than there are places: play it again with more
            try:
                played = Case(checker, case, room)
                return played.play(), played.also
            except reference.Full as e:
                full = e
            except (ValueError, KeyError, TypeError, AttributeError, reference.Skip, reference.Wrong) as e:
                return f'cannot be played: {type(e).__name__} {e}', []
        return f'cannot be played: {full}', []
    out = []
    for case in cases:
        wrong, more = one(case)
        out.append((case['name'], wrong))
        if also is not None and wrong is None and more:
            also[case['name']] = more
    return out


def main():
    sys.stdout.reconfigure(errors='backslashreplace')          # (a text that is cut in the middle of a sign must not stop the report)
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 2:
        sys.exit(__doc__)
    with open(args[1], encoding='utf-8') as g:
        also = {}
        got = play_all(fllc.read_spec(args[0]), json.load(g), also)
    if '--json' in sys.argv:
        print(json.dumps([{'name': n, 'same': w is None, **({'otherwise': w} if w else {}), **({'also': also[n]} if w is None and n in also else {})}
                          for n, w in got], indent=1, ensure_ascii=False))
    else:
        for name, wrong in got:
            print(f'{"same     " if wrong is None else "otherwise"}  {name}' + ''.join(f'\n           {w}' for w in ([wrong] if wrong else also.get(name, []))))
        more = sum(w is None and n in also for n, w in got)
        print(f'{sum(w is None for _, w in got)} of {len(got)} cases the same' + (
            f' ({more} of them with a refusal for which the spec has more reasons than the case names)' if more else ''))
    sys.exit(0 if all(w is None for _, w in got) else 1)


if __name__ == '__main__':
    main()
