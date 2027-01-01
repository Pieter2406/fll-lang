#!/usr/bin/env python3
"""Lives of an app with toggles, made up at random: people do things, and now and then somebody throws a switch.

Each life has one to three stories behind toggles on examples/room-booking.fll, with changes of every kind. The spec with its switches
(diffs/guarding.py) is played next to the spec to which the stories that are on have really been applied. After every action both must
refuse for the same reasons or leave the same data behind, and every guarantee must hold. A switch may only be thrown over data that breaks
a guarantee when the tool said beforehand that this can happen. Nothing is proved here: the rules are worked out with plain numbers, so
that a fault in the way the solver is asked shows as well.

Run: python3 test_toggle_life.py              the lives of every day, always the same ones
     python3 test_toggle_life.py 100 200      more of them, by number; prints one line for each"""
import collections, os, random, re, sys, unittest
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'apptest')]
import fllc
import fuller, shown
import increments as I
from diffs.apply import _apply_op, apply_all
from diffs.doc import Doc
from diffs.mixes import names_of, order

SPEC = os.path.join(HERE, '..', 'examples', 'room-booking.fll')
TEXT = re.sub(r'refuses attendees > room.capacity as', 'refuses attendees > room.capacity or attendees > 4 and actor is a Member as', open(SPEC).read())     # with an `or`
assert ' or attendees > 4' in TEXT
BASED = I.spec_hash(TEXT)
DAY = 1440 * 20004                                                    # a Monday
I2 = 'every active Booking b: b.attendees ≥ 1 and b.slot.start < b.slot.end'
R14 = 'create Booking id with room, user = actor, slot, attendees{0}, status active; emits booking.created(id, room, user = actor, slot, attendees)'
# every kind of change; N: a number that no other change has
CHANGES = [
    'add rule to book: refuses attendees < 3 as few  [RN]\n  add invariant IN functional every active Booking b: b.attendees ≥ 3',
    'add rule to book: refuses attendees > 8 as bigN  [RN business]',
    'add rule to book: refuses attendees > 8 unless R7 as bigN  [RN business]',
    'add rule to cancel: requires booking.attendees < 5 if actor is a Member else bigN  [RN]',
    'add rule to cancel: then booking.attendees becomes 4; emits less(booking)  [RN]',
    'add command shrinkN(known booking) by Admin\n    then booking.attendees becomes 2  [RN]',
    'add setting limN 6\n  add rule to book: refuses attendees > limN as bigN  [RN business]',
    'add field to Booking: noteN optional text',
    'add value to Booking.status: heldN',
    'add to R11.when: attendees < 30', 'remove from R11.when: actor is a Member', 'remove from R11.when: attendees > room.capacity or attendees > 4',
    'add to R7.when: actor is a Member',
    'add to R8.when: attendees < 30',
    'remove from R13.when: actor is a Member',
    'retire R7', 'retire R9', 'retire R13', 'retire R17', 'retire R15', 'retire cancel',
    'retire I1\n  retire R12',
    f'set I2.text to "every active Booking b: b.slot.start < b.slot.end", was "{I2}"\n  retire R10',
    'set I1.text to "no two active Booking a, c: a.room = c.room and a.slot overlaps c.slot and a.user = c.user", '
    'was "no two active Booking a, c: a.room = c.room and a.slot overlaps c.slot"\n  add to R12.when: b.user = actor',
    f'set R14.then to "{R14.format(" = 1")}", was "{R14.format("")}"',
    'set R3.requires to "slot.start mod 30 = 0", was "slot is on the Grid"',
    'set R7.when to "slot.end - slot.start > 60", was "slot.end - slot.start > max_minutes"',
    'set R7.reason to way_too_long, was too_long',
    'set R7.rank to integrity, was business',
    'set setting.max_minutes to 90, was 240', 'set setting.max_active to 1, was 2', 'set setting.late_minutes to 5, was 60']


def stories(*bodies):
    """each behind a toggle of its own: t0, t1, …"""
    return [I.Increment(f'increment S{i} for story "s", based on {BASED}\n  toggle t{i}\n  {b}\n', f'S{i}') for i, b in enumerate(bodies)]


def at_random(r):
    """stories that go together, and what the tool says of them"""
    while True:
        picked = iter(r.sample(CHANGES, 6))
        made = stories(*['\n  '.join(next(picked).replace('N', str(60 + 10 * i + j)) for j in range(r.randint(1, 2))) for i in range(r.randint(1, 3))])
        told = I.prove_all(TEXT, made, SPEC)
        if not told.bad and not told.apart:
            return made, told


class Life:
    """one app, from its first room on. `spoil` changes the spec with switches, to see that a fault in it shows"""
    def __init__(self, made, told, r, spoil=lambda t: t):
        self.made, self.names, self.r = made, names_of(made), r
        self.app, self.real = self.read(spoil(told.text)), {}
        self.first, self.did = {x[:2] for x in told.first}, collections.Counter()
        self.on, self.data, self.now, self.n = frozenset(), {kind: {} for kind in fuller.kinds(self.app)}, DAY + 600, 0

    def read(self, text):
        return fllc.check_text(text, keep=True, light=True, path=SPEC)[1]

    def applied(self):
        """the spec to which the stories that are on are really applied. New fields and values of the others are there too: with their switch
        off nothing uses them"""
        if self.on not in self.real:
            doc = Doc(apply_all(TEXT, order([i for i in self.made if i.toggle in self.on])))
            for op in [o for i in self.made if i.toggle not in self.on for o in i.changes]:
                if op.kind == 'add_in':
                    _apply_op(doc, op)
            self.real[self.on] = self.read(doc.text())
        return self.real[self.on]

    def moment(self, spec, does, inputs, actor='person1', on=None):
        """what apptest/shown.py takes: the data, who does what and when, and every setting as this spec has it"""
        on = self.on if on is None else on
        value = lambda n, d: int(n[7:] in on) if n.startswith('toggle_') else d['default']
        return {'id': 'life', 'given': self.data, 'now': self.now, 'actor': actor, 'lists': {'admins': ['person1']}, 'then': {},
                'settings': {n: value(n, d) for n, d in spec.s.settings.items()}, 'when': {'command': does, 'inputs': inputs}}

    def holds(self, on=None):
        """does the data keep to every guarantee, with these toggles on?"""
        t = self.moment(self.app, 'add_room', {'id': {'ref': 'none'}, 'name': 'text1', 'capacity': 3}, on=on)
        return fuller.held(self.app, shown.situation(self.app, t)[1], self.app.input_types['add_room'])

    def throw(self):
        """a switch. Gives what is wrong, or None"""
        name = self.r.choice(self.names)
        on, to = self.on ^ {name}, 'off' if name in self.on else 'on'
        if self.holds(on):
            self.on = on
            self.did['switched'] += 1
        elif (name, to) in self.first:
            self.did['to put right first'] += 1                       # and so it is not thrown
        else:
            return f'{name} is switched {to}: a guarantee is broken, and nobody said so. {self.data}'

    def something(self):
        """an action with its inputs: often right, often just wrong"""
        r, self.n = self.r, self.n + 1
        ref = lambda kind: {'ref': r.choice(list(self.data[kind]) or ['none'])}
        does = r.choice(['add_room', 'book', 'book', 'book', 'cancel', 'cancel'] + [c for c in self.app.s.commands if c.startswith('shrink')])
        if does == 'add_room':
            return does, {'id': {'ref': f'room{self.n}'}, 'name': 'text1', 'capacity': r.choice([0, 10, 40, 40])}
        if does != 'book':
            return does, {'booking': ref('Booking')}
        start = (self.now // 1440 + r.choice([0, 1, 1, 2])) * 1440 + 480 + 15 * r.randint(0, 30)
        if self.data['Booking'] and r.random() < .3:                  # on top of another
            start = r.choice(list(self.data['Booking'].values()))['slot']['start']
        return does, {'id': {'ref': f'booking{self.n}'}, 'room': ref('Room'), 'attendees': r.choice([0, 1, 1, 2, 3, 5, 9, 30]),
                      'slot': {'start': start, 'end': start + r.choice([0, 30, 60, 60, 120, 300])}}

    def act(self):
        does, inputs = self.something()
        actor = self.r.choice(['person1', 'person1', 'person2', 'person3'])
        got, real = shown.as_app(self.app, self.moment(self.app, does, inputs, actor)), self.applied()
        if does not in real.s.commands:
            self.did['not there'] += 1
            return None if 'toggled_off' in got.get('refused', []) else f'{does} can be done with {set(self.on)} on, and should not be there'
        want = shown.as_app(real, self.moment(real, does, inputs, actor))
        if sorted(got.get('refused', [])) != sorted(want.get('refused', [])) or got.get('state') != want.get('state'):
            return f'{does} with {set(self.on)} on: {got}, and really applied: {want}'
        self.did['refused' if 'refused' in got else 'done'] += 1
        if 'state' in got:
            self.data = got['state']
            if not self.holds():
                return f'{does} with {set(self.on)} on breaks a guarantee. {self.data}'

    def live(self, steps=90):
        """what goes wrong first, or None"""
        for _ in range(steps):
            self.now += self.r.choice([0, 1, 15, 15, 60, 400])
            if wrong := (self.r.random() < .15 and self.throw()) or self.act():
                return wrong + ''.join(f'\n   {i.toggle}: {i.changes}' for i in self.made)


def one(seed):
    r = random.Random(seed)
    life = Life(*at_random(r), r)
    return seed, life.live(), life.did


class Lives(unittest.TestCase):
    def test_nothing_goes_wrong(self):
        did = collections.Counter()
        with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
            for seed, wrong, d in pool.map(one, range(32)):
                self.assertIsNone(wrong, f'life {seed}')
                did += d
        for what in ('switched', 'done', 'refused', 'not there', 'to put right first'):
            self.assertGreater(did[what], 3, f'these lives do not try enough: {did}')


class Faults(unittest.TestCase):
    """a fault in the spec with switches, or in what is said before a switch, shows in a life"""
    def shows(self, says, body, old='', new='', quiet=False):
        made = stories(body)
        told = I.prove_all(TEXT, made, SPEC)
        self.assertEqual((told.bad, told.apart), ([], {}))
        self.assertIn(old, told.text)
        found = []
        for seed in range(12):
            life = Life(made, told, random.Random(seed), lambda t: t.replace(old, new))
            if quiet:
                life.first = set()
            found.append(life.live())
        self.assertTrue(any(says in (f or '') for f in found), found)

    def test_a_rule_without_its_switch(self):
        self.shows('really applied', CHANGES[1].replace('N', '60'), 'refuses toggle_t0 = 1 and (attendees > 8)', 'refuses attendees > 8')

    def test_a_rule_that_does_not_go(self):
        self.shows('really applied', 'retire R17', 'toggle_t0 ≠ 1 and (booking.slot.start ≤ now)', 'booking.slot.start ≤ now')

    def test_a_number_that_does_not_change(self):
        self.shows('really applied', 'set setting.max_active to 1, was 2', 'max_active_t0 1', 'max_active_t0 2')

    def test_an_action_that_stays(self):
        self.shows('should not be there', 'retire cancel', 'refuses toggle_t0 = 1 as toggled_off', 'refuses toggle_t0 = 2 as toggled_off')

    def test_nobody_says_what_to_put_right(self):
        self.shows('nobody said so', CHANGES[0].replace('N', '60'), quiet=True)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1].isdigit():
        wrong = 0
        with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
            for seed, says, did in pool.map(one, range(int(sys.argv[1]), int(sys.argv[2]))):
                wrong += bool(says)
                print(seed, says or 'nothing wrong', dict(did), flush=True)
        sys.exit(wrong > 0)
    unittest.main()
