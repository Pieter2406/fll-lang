"""Can a guarantee that is not proved really be broken? Lives of an app are made up at random, each from the first day on: nothing is there yet but people and what no action makes.
When one breaks the guarantee, its steps are the answer; steps that do not matter are left out.

  Lives(text, path).steps('I3', 'bring_back') -> [(1, 'Add tool, by person 1: a new tool 1, name “A”, value 3'), …] or None

None says nothing: such a life can be there all the same. It is all plain calculation (reference.py), so what is found is no matter of how the
solver was asked. The number of lives is fixed, not the time: the same spec gives the same answer on any machine.
"""
import re
import fllc, reference
from core.texts import low, says, sentence
from overlooked.worlds import KEEP, QUIET, SLOTS, World

LIVES, LONG, ALL = 1500, 9, 4500                               # so many lives for one guarantee, so many steps in each, so many lives for a whole spec
TRIES = 30                                                     # and so much is tried in one life: what is refused is no step
DAY = 1440


class Lives:
    def __init__(self, text, path=None):
        self.spec, ck = fllc.check_text(text, keep=True, light=True, path=path)
        self.world, self.assigned = World(self.spec, ck.input_types), ck.assigned
        self.world.spans = 30, 30, 60, 60, 90, 0, -30          # an app can be sent a period of no time, and one that ends before it starts
        self.left = ALL
        self.text = {i['id']: i['text'] for i in self.spec.invariants}

    def nothing_yet(self):
        """the first day: people, and what no command of this spec makes"""
        w = self.world
        state = {T: [dict(w.thing(T), exists=T not in w.born and (r['person'] or i < KEEP)) for i in range(SLOTS)] for T, r in self.spec.records.items()}
        w.mend(state)
        return state

    def holds(self, id, state, now):
        w = self.world
        return reference.Reading(self.spec, dict(w.situation(state, None, {}, 0), now=now), {}).run(self.text[id], {}, 'cond')

    def one(self, id, cmd):
        """(the first day, its steps) of one life that ends when `cmd` breaks the guarantee, or None"""
        w, r = self.world, self.world.r
        w.deal()
        start = state = self.nothing_yet()
        now, steps = w.now, []
        if not all(self.holds(i, state, now) for i in self.text):
            return None
        commands = list(self.spec.commands)
        for _ in range(TRIES):
            now += r.choice([0, 0, 0, 30, DAY, 3 * DAY])
            does = cmd if r.random() < .35 else r.choice(commands)
            step = {'cmd': does, 'inputs': w.inputs(does, state), 'actor': r.randrange(2), 'now': now}
            if not (after := self.done(state, step)):
                continue
            state = after
            steps.append(step)
            if not all(self.holds(i, state, now) for i in self.text if i != id):
                return None                                    # another one breaks first
            if not self.holds(id, state, now):
                return (start, steps) if does == cmd else None
            if len(steps) == LONG:
                break
        return None

    def done(self, state, step):
        """the state after this step, or None when it is refused or cannot be worked out"""
        w = self.world
        got = w.play(dict(w.situation(state, step['cmd'], step['inputs'], step['actor']), now=step['now']))
        return got[1] if got and not got[0] else None

    def breaks(self, id, start, steps):
        """does it still end in the same mistake, and only at the end?"""
        state = start
        for n, step in enumerate(steps, 1):
            if not (state := self.done(state, step)) or self.holds(id, state, step['now']) == (n == len(steps)):
                return False
        return bool(steps)

    def plainer(self, id, start, steps):
        """the same life with small numbers and no days between, wherever it then ends in the same mistake"""
        first = steps[0]['now']                                 # first all at once: two periods that overlap can only move together
        soon = [{**s, 'now': first, 'inputs': {n: [first + 30, first + 120] if n in t and t[n][0]['k'] == 'period' else v for n, v in s['inputs'].items()}}
                for s in steps for t in [self.world.types[s['cmd']]]]
        if self.breaks(id, start, soon):
            steps = soon
        for k in [*range(len(steps))] * 2:                     # twice: what one step needs can only shrink after another one did
            kinds = {n: ft for n, (ft, _) in self.world.types[steps[k]['cmd']].items()}
            if k and self.breaks(id, start, less := [*steps[:k], {**steps[k], 'now': steps[k - 1]['now']}, *steps[k + 1:]]):
                steps = less
            now, given = steps[k]['now'], steps[k]['inputs']
            ways = [(n, [now + 30, now + 120]) for n, ft in kinds.items() if ft['k'] == 'period' and abs(given[n][0] - now) > DAY // 2]     # days away only asks why
            ways += [(n, v) for n, ft in kinds.items() if ft['k'] == 'int' and ft['word'] not in ('date', 'moment') for v in range(5, 0, -1)]
            for n, v in ways:
                inputs = steps[k]['inputs']
                if (isinstance(v, list) or v < inputs[n]) and self.breaks(id, start, less := [*steps[:k], {**steps[k], 'inputs': {**inputs, n: v}}, *steps[k + 1:]]):
                    steps = less
        return steps

    def steps(self, id, cmd):
        for _ in range(min(LIVES, self.left)):
            self.left -= 1
            try:
                if not (found := self.one(id, cmd)):
                    continue
                start, steps = found
                for k in range(len(steps) - 2, -1, -1):        # without this one it goes wrong too: then it does not matter
                    if self.breaks(id, start, less := steps[:k] + steps[k + 1:]):
                        steps = less
                return Told(self, id, start, self.plainer(id, start, steps)).lines()
            except QUIET:                                      # this guarantee or this life cannot be worked out by plain calculation
                continue
        return None


class Told:
    """a life in words. Things get a number in the order in which they come up"""
    def __init__(self, lives, id, start, steps):
        self.lives, self.spec, self.steps, self.numbers, self.named = lives, lives.spec, steps, {}, []
        self.letters = {i: t for t, i in lives.world.texts.items()}
        self.states = [start]
        for step in steps:
            self.states.append(lives.done(self.states[-1], step))
        self.reads = self.read(id)

    def read(self, id):
        """the text of all that decides this life: the guarantee, the rules of its actions, and what the words in them mean"""
        text = ' '.join([self.lives.text[id]] + [r['text'] for r in self.spec.rules if r['cmd'] in {s['cmd'] for s in self.steps}]
                        + [T for s in self.steps for T in self.spec.commands[s['cmd']]['roles']])
        words = [(' '.join(phrase).split()[-1], T, body) for _, phrase, body, T in self.spec.preds] + [(f, f, d['body']) for f, d in self.spec.funcs.items()]
        for _ in range(len(words)):
            text += ''.join(' ' + body for word, T, body in words if body not in text and (re.search(rf'\b{re.escape(word)}\b', text, re.I) or isinstance(T, str) and re.search(rf'\b{T}\b', text)))
        return text

    def matters(self, T, f):
        ft = self.spec.records[T]['fields'][f]
        return bool(re.search(rf'\.{f}\b|\bsame {f}\b', self.reads)) or ft['k'] == 'enum' and any(re.search(rf'\b{v}\b', self.reads) for v in ft['vals'])

    def thing(self, T, v):
        """the name of a thing, a person or a text"""
        el, i = v['el'], v['i']
        if el == 'Text':
            return '“' + self.letters.get(i, f'text {i}').removeprefix('text ') + '”'
        if T in self.spec.records and (T, i) not in self.named:
            self.named.append((T, i))
        person = el == 'Person' or self.spec.records[el]['person']
        return f'{"person" if person else low(T)} {self.number("Person" if person else el, i)}'

    def number(self, kind, i):
        there = self.numbers.setdefault(kind, [])
        if i not in there:
            there.append(i)
        return there.index(i) + 1

    def value(self, ft, v, now):
        if ft['k'] in ('text', 'ref'):
            return self.thing(ft.get('T'), v)
        if ft['k'] in ('enum', 'bool'):
            return low(v['enum']) if ft['k'] == 'enum' else 'yes' if v else 'no'
        if ft['k'] == 'period':
            alike = v[0] // DAY == v[1] // DAY
            return f'{self.when(v[0], now)} to {self.when(v[1], now).split(" at ")[-1] if alike and v[1] != now else self.when(v[1], now)}'
        return self.day(v - now // DAY) if ft.get('word') == 'date' else self.when(v, now) if ft.get('word') == 'moment' else str(v)

    @staticmethod
    def day(n):
        return {0: 'today', 1: 'tomorrow', -1: 'yesterday'}.get(n) or f'{abs(n)} days {"from now" if n > 0 else "ago"}'

    def when(self, m, now):
        return 'now' if m == now else f'{self.day(m // DAY - now // DAY)} at {m % DAY // 60:02}:{m % 60:02}'

    def field(self, T, f, rec, now):
        ft = self.spec.records[T]['fields'][f]
        return 'nothing' if ft.get('opt') and not rec.get(f + '?', True) else self.value(ft, [rec[f + '.start'], rec[f + '.end']] if ft['k'] == 'period' else rec[f], now)

    def lines(self):
        """[(number, what somebody does)], with (None, line) for what was there already and for what nobody said"""
        out, was = [], self.steps[0]['now']
        for n, step in enumerate(self.steps):
            days, was = (step['now'] - was) // DAY, step['now']
            out.append((n + 1, (f'{days} day{"s" * (days > 1)} later: ' if days else '') + self.step(step)))
            out += [(None, line) for line in self.left_open(n, step)]
        return [(None, x) for x in self.there()] + out + [(None, x) for x in [*self.lists(), self.asked()] if x]

    def step(self, step):
        cmd, given = step['cmd'], []
        acts = self.spec.commands[cmd]['roles'] or 'actor' in ' '.join(r['text'] for r in self.spec.rules if r['cmd'] == cmd)
        who = f', by person {self.number("Person", step["actor"])}' if acts else ''
        for n, (ft, _) in self.lives.world.types[cmd].items():
            if ft.get('opt') and not step['inputs'].get(n + '?', True):
                continue
            said = self.value(ft, step['inputs'][n], step['now'])
            given.append(f'a new {said}' if n == 'id' else said if ft['k'] == 'ref' and low(n) == low(ft['T']) else f'{low(n)} {said}')
        return sentence(low(cmd)) + who + (f': {", ".join(given)}' if given else '')

    def left_open(self, n, step):
        """the fields of a new thing that no rule fills in: the builder may choose, and here that matters"""
        for T, its in self.states[n + 1].items():
            for i, rec in enumerate(its):
                if rec['exists'] and not self.states[n][T][i]['exists']:
                    for f in self.spec.records[T]['fields']:
                        if not {(T, f), (T, f + '.start')} & set(self.lives.assigned[step['cmd']]) and self.matters(T, f):
                            yield f'(No rule says what “{low(f)}” of the new {low(T)} is. Here: {self.field(T, f, rec, step["now"])}.)'

    def there(self):
        """what no action makes and this life needs, as it was on the first day"""
        done, now = 0, self.steps[0]['now']
        while done < len(self.named):                          # a field can name one more
            T, i = self.named[done]
            done += 1
            person, name = self.spec.records[T]['person'], {'el': T, 'i': i}
            if T in self.lives.world.born:
                continue
            said = [f'{low(f)} {self.field(T, f, self.states[0][T][i], now)}' for f in self.spec.records[T]['fields'] if self.matters(T, f)]
            if said or not person:
                yield f'There already: {self.thing(T, name)}' + (f' as {low(T)}' if person else '') + (f' ({", ".join(said)})' if said else '')

    def lists(self):
        """who is on a list that decides something here"""
        w = self.lives.world
        for n in w.lists:
            if re.search(rf'\bin {n}\b', self.reads):
                on = [f'person {k + 1}' for k, i in enumerate(self.numbers.get('Person', ())) if i < SLOTS and w.in_lists[n][i]]
                yield f'(On the list “{low(n)}”: {says(on) if on else "none of them"}.)'

    def asked(self):
        """what the functions that the spec leaves open said in this life"""
        spec, w = self.spec, self.lives.world
        open_ = [f for f, d in spec.funcs.items() if d['how'] != 'means' and f'{f}(' in self.reads]
        value = lambda f: self.value(spec._ftype(spec.funcs[f]['body'].split()[:1], f), w.says[f]['else'], w.now)
        return f'(Here {says([f"“{low(f)}” is always {value(f)}" for f in open_])}.)' if open_ else ''
