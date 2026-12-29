"""Which words of the glossary, and which settings, a rule or statement leans on: those it says itself, and those that stand in what
these mean."""
import reader


class Words:
    """the lines of the glossary that say what a word means or gives, each by its place in `spec.says`"""
    def __init__(self, spec):
        self.spec = spec
        self.funcs = {m['function']: n for n, m in enumerate(spec.says) if 'function' in m}
        self.phrases = {tuple(m['word'].lower().split()): n for n, m in enumerate(spec.says) if 'word' in m}
        self.own = [self.asked(reader.value(m['body'])) if m.get('how', 'means') == 'means' else set() for m in spec.says]

    def word(self, ws):
        return {self.phrases[w] for w in [tuple(x.lower() for x in ws)] if w in self.phrases}

    def role(self, role):
        """`actor is a Clerk`, or `actor is clerk` when there is no such word: as Checker.roles_rule reads it"""
        person = self.spec.records.get(role, {}).get('person')
        return self.word((('an' if role[0] in 'AEIOU' else 'a'), role)) or (set() if person else self.word((role,)))

    def of_rule(self, r):
        if r['kind'] == 'undone':                               # `leaving gone Item i`: the status may be a word too
            stays = [self.word((x[1],)) for x in r['leaving'] if x[0] == 'thing' and x[1]]
            return self.asked((r['when'], r['sent'], [x[4] for x in r['leaving'] if x[0] == 'thing'])).union(*stays)
        return self.asked(reader.cond(r['cond'])) if r['kind'] == 'reject' else self.asked(reader.effects(r['then']))

    def asked(self, x):
        """the words that a condition, a value or an effect asks, in the tuples of reader.py"""
        if not isinstance(x, (tuple, list)) or not x or x[0] in ('path', 'num', 'text'):
            return set()
        head, inner, out = x[0], x, set()
        if head == 'words':
            return self.word(x[1])                              # one after `or` is a value, or an input
        if head == 'inside':
            inner, out = x[1:2], self.word(x[2] or ())
        elif head == 'call':
            inner, out = x[2], {self.funcs[x[1]]} if x[1] in self.funcs else set()
        elif head in ('q', 'count', 'sum'):                     # `some late Loan l: …`: a word, when it is no value of a Loan
            status, T = x[1:3] if head == 'count' else x[2:4]
            fields = self.spec.records[T]['fields'] if T in self.spec.records else {}
            is_value = any(status in ft.get('vals', ()) for ft in fields.values())
            inner, out = (x[1], x[-1]), self.word((status,)) if status and not is_value else set()
        elif head == 'becomes':
            inner = x[2:]
        elif head == 'emits':
            inner = [v for _, v in x[2]]
        elif head == 'create':
            inner = [v for *_, v in x[3]]
        elif head == 'forevery':
            inner = x[3:]
        return out.union(*[self.asked(y) for y in inner])

    def through(self, ns):
        """these words, and all that they lean on in turn"""
        todo, got = list(ns), set()
        while todo:
            n = todo.pop()
            if n not in got:
                got.add(n)
                todo += self.own[n]
        return got

    def settings(self, x, bound=()):
        """the settings that a condition, a value or an effect reads. bound: the names that are something else here (an input, the thing a
        word is about); a name behind `some`, `every`, `count of` or `for every` is something else in what follows it"""
        if not isinstance(x, (tuple, list)) or not x or x[0] in ('num', 'text'):
            return set()
        there = lambda ns: {n for n in ns if n in self.spec.values and n not in bound}
        head = x[0]
        if head == 'path':
            return there(x[1][:1])
        if head == 'words':                                     # `m.n is wip`; not in `is a word of the glossary`
            return set() if self.word(x[1]) else there([*x[1][:1], *x[2]])
        if head == 'in':
            return self.settings(x[1], bound) | {x[2]} & set(self.spec.values)      # `p in owners`: always a setting
        if head in ('q', 'count', 'sum', 'forevery'):
            bound = {*bound, *((x[2],) if head == 'forevery' else x[-2])}
        if head == 'create':                                    # `with limit`: the field and what it gets are called the same
            return set().union(*[there([f if how == 'same' else v]) if how != 'value' else self.settings(v, bound) for f, how, v in x[3]])
        parts = {'becomes': x[2:], 'call': x[2:], 'forevery': x[3:], 'q': x[-1:], 'count': x[-1:], 'sum': x[1:2] + x[-1:],
                 'inside': x[1:2]}.get(head) if head != 'emits' else [v for _, v in x[2]]       # names may be called `q` or `sum` too
        parts = x if parts is None else parts
        return set().union(*[self.settings(y, bound) for y in parts])

    def settings_of_rule(self, r):
        """the same for a rule of a command, or its line `undone by`: there its inputs are names of their own"""
        bound = [n for n, _ in self.spec.commands[r['cmd']]['args']]
        if r['kind'] == 'undone':
            some = {r['within'][0]} & set(self.spec.values) if r['within'] else set()
            some |= self.settings((r['when'], [v for _, v in r['sent']]), bound)
            return some.union(*[self.settings(x[4], [*bound, x[3]]) for x in r['leaving'] if x[0] == 'thing'])
        return self.settings(reader.cond(r['cond']) if r['kind'] == 'reject' else reader.effects(r['then']), bound)

    def settings_through(self, ns):
        """the settings that stand in what these words mean, or the words behind them"""
        out = set()
        for m in (self.spec.says[n] for n in self.through(ns)):
            if m.get('how', 'means') == 'means':
                bound = [p[0] for p in m['params']] if 'params' in m else [m['param']]
                out |= self.settings(reader.value(m['body']), bound)
        return out
