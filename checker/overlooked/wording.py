"""How a case is written: short, as data and for who knows FLL (`close(Room A): Room A.closed no → yes`), or in plain words for who approves the story."""
from core.texts import low, many, says


def long(minutes):
    """10080 -> `7 days`, 1530 -> `1 day, 1 hour and 30 minutes`; up to two hours it stays in minutes"""
    if 0 < minutes < 120 and minutes != 60:
        return f'{minutes} minute{"s" * (minutes != 1)}'
    parts = (minutes // 1440, 'day'), (minutes % 1440 // 60, 'hour'), (minutes % 60, 'minute')
    return says([f'{n} {what}{"s" * (n != 1)}' for n, what in parts if n] or ['0 minutes'])


class Short:
    """`book(Room A, seats 3) by Person A: Booking A is made (seats 3)`, in one line"""
    nothing, empty = 'none', '""'
    word = plural = quoted = staticmethod(lambda name: name)
    refusal = staticmethod(lambda name: f'refused as {name}')

    def given(self, n, types):
        return n

    def field_of(self, T, f):
        return f'{T}.{f}'

    def when(self, m, unit, zero):
        return zero if m == 0 else f'{zero} {"+" if m > 0 else "-"} {abs(m)} {unit}'

    def period(self, a, b):
        return f'{a} to {b}'

    def new(self, name):
        return name

    def whatever(self, names, thing):
        return f'with any {says(names)} of the {thing}'

    def field(self, f, v):
        return f'{f} {v}'

    def looks(self, fields):
        return f' ({", ".join(fields)})' if fields else ''

    def is_there(self, name, fields):
        return f'{name} ({", ".join(fields)})'.replace(' ()', '')

    def became(self, name, f, a, b):
        return f'{name}.{f} {a} → {b}'

    def stays(self, name, f, v):
        return f'{name}.{f} stays {v}'

    def worked(self, f, name, a, b, how):
        return f'{f}({name}) ' + {'new': f'is {b}', 'changed': f'{a} → {b}', 'same': f'stays {b}'}[how]

    def always(self, f, v):
        return f'{f}(…) is {v}'

    def events(self, names):
        return [f'sends {e}' for e in names]

    def call(self, cmd, ins, who, ranks):
        return f'{cmd}({", ".join(ins)})' + (f' by {who}' + (f' (in {says(ranks)})' if ranks else '') if who else '')

    def refused(self, reasons):
        return f'refused as {says(reasons)}'

    def more(self, case, said):
        """a case, and what else is true at its end"""
        return ', and '.join([case[:-1], *said]) + '.'

    def case(self, start, steps, old):
        """start: what is there; steps: [(the call, what comes of it)]; old: what came of it before the story, or None"""
        return '. '.join(['Before: ' + ('; '.join(start) or 'nothing'), *[f'{c}: {o}' for c, o in steps], *(['Before this story: ' + old] if old else [])]) + '.'


class Plain(Short):
    """the same case on lines of its own: before, asked, then"""
    nothing, empty = 'nothing', 'an empty text'

    def word(self, name):
        *through, last = name.split('.')
        return low(last) + ''.join(f' of its {low(t)}' for t in reversed(through))

    def given(self, n, types):
        """an input: one that is called by a letter (`b Booking`) is called by what it is"""
        ft = types[n][0]
        if len(n) > 1 or ft['k'] != 'ref':
            return self.word(n)
        alone = sum(1 for m, (t, _) in types.items() if t['k'] == 'ref' and t['T'] == ft['T'] and m != 'id') == 1
        return low(ft['T']) if alone else f'{low(ft["T"])} {n}'

    def field_of(self, T, f):
        return f'the {low(f)} of a {low(T)}'

    def plural(self, name):
        return many(low(name))

    def quoted(self, name):
        return f'“{low(name)}”'

    @staticmethod
    def refusal(name):
        return f'refused: “{low(name)}”,'

    def when(self, m, unit, zero):
        n = long(abs(m) * (1 if unit == 'min' else 1440))
        return zero if m == 0 else f'{n} from {zero}' if m > 0 else f'{n} ago'

    def period(self, a, b):
        return f'from {a} to {b}'

    def new(self, name):
        return f'the new {name}'

    def whatever(self, names, thing):
        return f'it does not look at this of the {thing}: {says(names)}'

    def field(self, f, v):
        return f'{low(f)}: {v}'

    def is_there(self, name, fields):
        return name + self.looks(fields)

    def became(self, name, f, a, b):
        return f'{name} gets {low(f)}: {b} (was: {a})'

    def stays(self, name, f, v):
        return f'{name} keeps {low(f)}: {v}'

    def worked(self, f, name, a, b, how):
        return f'the {low(f)} of {name} ' + {'new': f'is {b}', 'changed': f'becomes {b} (was: {a})', 'same': f'stays {b}'}[how]

    def always(self, f, v):
        return f'the {low(f)} is {v}'

    def events(self, names):
        return [f'others are told “{low(e.replace(".", " "))}”' for e in names]

    def call(self, cmd, ins, who, ranks):
        return f'{low(cmd)}' + (f', with {", ".join(ins)}' if ins else '') + (f'; asked by {who}' + (f' (in the list {says(map(low, ranks))})' if ranks else '') if who else '')

    def refused(self, reasons):
        return f'refused: {says(map(self.quoted, reasons))}'

    def more(self, case, said):
        return '\n'.join([case, *[f'{"":11}{s}' for s in said]])

    def case(self, start, steps, old):
        rows = [('before', '; '.join(start) or 'nothing')] + [r for call, came in steps for r in (('asked', call), ('then', came))]
        return '\n'.join(f'{w + ":":11}{t}' for w, t in rows + ([('until now', old)] if old else []))


SHORT, PLAIN = Short(), Plain()
