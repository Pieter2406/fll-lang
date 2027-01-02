"""What a spec says to who uses it from another program: its names with their types, and no behaviour. dotnet.py writes it in C# and java.py in Java.

  Contract(path)   .things .taken .commands .events .reasons .published
A type is {'k': 'ref' | 'enum' | 'int' | 'bool' | 'text' | 'period', …} as the checker has it; an enum has `of`, the name of the field that it belongs to: (Thing, field)."""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'checker')]
import fllc, gate

TEXT, TRUE, NUMBER, MONEY, PERSON = {'k': 'text'}, {'k': 'bool'}, {'k': 'int', 'word': 'number'}, {'k': 'int', 'word': 'money'}, {'k': 'ref', 'T': 'Person'}


def emitted(text):
    """[(event, [(name or None, how it is worked out)])] of the text of a rule"""
    out = []
    for m in re.finditer(r'\bemits (\w+(?:\.\w+)*)', text):
        rest, depth, end, quoted = text[m.end():], 0, 0, False
        if rest.startswith('('):
            for end, x in enumerate(rest):
                quoted ^= x == '"'
                depth += 0 if quoted else (x == '(') - (x == ')')
                if not depth:
                    break
        args = []
        for a in fllc.split_top(rest[1:end]) if end > 1 else []:
            n, eq, how = re.sub(r'"[^"]*"', lambda q: '"' + 'x' * (len(q[0]) - 2) + '"', a).partition(' = ')
            args.append((n.strip(), how.strip()) if eq and re.fullmatch(r'\s*\w+\s*', n) else (a.strip() if re.fullmatch(r'\s*[A-Za-z_]\w*\s*', a) else None, a.strip()))
        out.append((m[1], args))
    return out


class Contract:
    def __init__(self, path):
        self.path, self.mark = path, gate.mark(path)
        self.s, ch = fllc.check_text(fllc.read_spec(path), keep=True, light=True, path=path)
        if wrong := [m for level, _, m in self.s.findings if level == 'error']:
            raise fllc.SpecError(f'{path} is not right yet, so first: fll check {path}\n  {wrong[0]}')
        s, self.name = self.s, self.s.context
        self.people = {T for T, d in s.terms.items() if d['person']} | {'Person'}
        kinds = {T: d for T, d in s.terms.items() if T in s.records}
        self.things = {T: (d['def'], self.fields(T, d)) for T, d in kinds.items() if not d.get('from')}
        self.taken = {T: (d['from'], self.fields(T, d)) for T, d in kinds.items() if d.get('from')}
        self.uses = {d['from'] for d in s.terms.values() if d.get('from')}
        self.numbers = {n: (d['default'], bool(d.get('clock'))) for n, d in s.settings.items()}
        self.commands = {c: {n: self.input(c, n, ft) for n, (ft, _) in ch.input_types.get(c, {}).items()} for c in s.commands}
        self.reasons = {c: self.why(c) for c in s.commands}
        self.published = {T: {f: self.things[T][1][f] for f in fs} for T, fs in s.publishes.items() if T in self.things and T not in self.people} if isinstance(s.publishes, dict) else {}
        self.events = self.all_events()

    def choices(self):
        """{(Thing, field) or (command, input): its words}: every choice that is of this context itself"""
        every = [*(f for _, f in self.things.values()), *self.commands.values()]
        return {ft['of']: ft['vals'] for fs in every for ft in fs.values() if ft['k'] == 'enum' and ft['of'][0] not in self.taken}

    def kinds(self):
        """{kind: its fields}: all that a test lays down"""
        return {T: fields for T, (_, fields) in [*self.things.items(), *self.taken.items()]}

    @staticmethod
    def fields(T, d):
        return {f: {**ft, 'of': (T, f)} if ft['k'] == 'enum' else ft for f, ft in d['fields'].items()}

    def input(self, cmd, n, ft):
        """a choice that is sent is the choice of a field when it has the same words"""
        if ft['k'] != 'enum':
            return ft
        every = [(x['of'], x['vals']) for _, fs in [*self.things.values(), *self.taken.values()] for x in fs.values() if x['k'] == 'enum']
        fits = [of for of, vals in every if vals == ft['vals']]
        return {**ft, 'of': next((of for of in fits if of[1] == n), fits[0] if fits else (cmd, n))}

    def why(self, cmd):
        """{reason: the rules that give it}"""
        out = {'forbidden': ['by ' + ' or '.join(self.s.commands[cmd]['roles'])]} if self.s.commands[cmd]['roles'] else {}
        for r in self.s.rules:
            if r['cmd'] == cmd and r['kind'] == 'reject':
                out.setdefault(r['reason'], []).extend([] if r.get('tmpl') else [r['id']])
        return out

    def all_events(self):
        """{event: {name: type}}. What is not in it each time it is sent may be empty"""
        seen = {}
        for r in self.s.rules:
            for event, args in emitted(r.get('text', '')):
                seen.setdefault(event, []).append({n or f'part{k}': self.type_of(how, r) for k, (n, how) in enumerate(args, 1)})
        out = {}
        for event, ways in seen.items():
            out[event] = {}
            for n in dict.fromkeys(n for w in ways for n in w):
                types = [w[n] for w in ways if n in w]
                if len({(t['k'], self.sort(t), t.get('of'), t.get('word') == 'money') for t in types}) > 1:
                    raise fllc.SpecError(f'{self.path}: {event} carries {n} in two kinds, so no type fits it. Give one of the two another name')
                out[event][n] = {**types[0], 'opt': len(types) < len(ways) or any(t.get('opt') for t in types)}
        return out

    def sort(self, t):
        return 'Person' if t.get('T') in self.people else t.get('T')

    def type_of(self, how, rule):
        """the type of what an event carries: a name, a path, or something that is worked out"""
        plain = re.sub(r'"[^"]*"', '""', how)
        if t := self.path_type(how, rule):
            return t
        if plain == '""':
            return TEXT
        if how in ('yes', 'no') or re.search(r'[=≠<≤>≥]| (?:is|and|or|in) |^(?:not|some|no|every) ', re.sub(r'\([^()]*\)', '()', plain)):
            return TRUE
        if m := re.match(r'(\w+)\(', how):
            if m[1] in self.s.funcs:
                body = self.s.funcs[m[1]]
                return self.s._ftype(body['body'].split()[:1], m[1]) if body['how'] == 'gives' else TRUE
            if m[1] == 'date':
                return {'k': 'int', 'word': 'date'}
        if plain.startswith('count of'):
            return NUMBER
        parts = [self.path_type(p, rule) for p in re.findall(r'[A-Za-z_]\w*(?:\.\w+)*', plain)]
        words = {p.get('word') for p in parts if p}
        if words & {'moment', 'date'} and ' - ' not in plain:
            return {'k': 'int', 'word': 'moment' if 'moment' in words else 'date'}
        return MONEY if 'money' in words else NUMBER

    def path_type(self, how, rule):
        if not re.fullmatch(r'[A-Za-z_]\w*(\.\w+)*', how):
            return None
        first, *rest = how.split('.')
        text = rule.get('text', '')
        if how in ('actor', 'now', 'today'):
            return PERSON if how == 'actor' else {'k': 'int', 'word': 'moment' if how == 'now' else 'date'}
        each = re.search(rf'\b(?:every|some|no|a|of \(|over \() ?([A-Z]\w*) {first}\b', text)
        t = PERSON if first == 'actor' else self.commands[rule['cmd']].get(first) or (each and {'k': 'ref', 'T': each[1]})
        opt = False
        for f in rest:
            fields = {**self.things, **self.taken}.get((t or {}).get('T'), (None, {}))[1]
            opt, t = opt or bool(t and t.get('opt')), fields.get(f) or ({'k': 'int', 'word': 'moment'} if t and t['k'] == 'period' and f in ('start', 'end') else None)
        return t and {**t, 'opt': opt or bool(t.get('opt'))}
