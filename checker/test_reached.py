#!/usr/bin/env python3
"""P9, a command that can never happen: what is told is certain. Two ways:
- each kind of cause, with what it must say, and what must stay silent because it is possible or taken as given;
- a second reading: made-up apps of two kinds of thing, played here step by step from nothing (no solver, no code of the checker) until no
  new situation comes. A command that P9 names is never used in that play. It also counts what P9 leaves unsaid.
Run: python3 test_reached.py (some seconds)      A longer run: python3 test_reached.py 500"""
import itertools, os, random, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc

SHOP = """context Shop
uses Kernel.Templates
glossary
  Order: what a Person asks for.
    status draft | sent | approved, urgent yes/no, note optional text
  Parcel: a box with one Order in it.
    order Order fixed, weight count
settings
  heavy 10
commands
  make(new Order id)
    then create Order id with status draft, urgent = no, note = none  [A1]
  send(known order)
    requires order.status is draft else not_draft  [B1]
    then order.status becomes sent  [B2]
  approve(known order)
    requires order.status is sent else not_sent  [C1]
    then order.status becomes approved  [C2]
  pack(new Parcel id, known order, weight)
    requires order.status is approved else not_approved  [D1]
    then create Parcel id with order, weight  [D2]
  weigh(known parcel, weight)
    then parcel.weight becomes weight  [E1]
"""
SEND = "    then order.status becomes sent  [B2]\n"


def said(text):
    found = fllc.check_text(text).findings
    assert not [f for f in found if f[0] == 'error'], [f for f in found if f[0] == 'error']
    return {m.split(':')[0]: m for level, code, m in found if code == 'P9' and level == 'warn'}


class Says(unittest.TestCase):
    def test_all_can_happen(self):
        self.assertEqual(said(SHOP), {})

    def test_a_chain_that_never_starts(self):
        """approve needs a sent order, and only an approved one is ever sent again"""
        got = said(SHOP.replace('order.status is draft else not_draft', 'order.status is approved else not_approved'))
        self.assertEqual(sorted(got), ['approve', 'pack', 'send', 'weigh'])
        self.assertEqual(got['approve'], 'approve: can never happen: starting from nothing, Order.status is only ever draft')
        self.assertEqual(got['weigh'], 'weigh: can never happen: starting from nothing, there is never a Parcel')

    def test_yes_no_and_empty(self):
        got = said(SHOP.replace('order.status is draft else not_draft', 'order.urgent else not_urgent'))
        self.assertEqual(got['send'], 'send: can never happen: starting from nothing, Order.urgent is only ever no')
        got = said(SHOP.replace('order.status is draft else not_draft', 'order.note is not none else no_note'))
        self.assertEqual(got['send'], 'send: can never happen: starting from nothing, Order.note is never filled in')

    def test_an_effect_whose_condition_never_holds(self):
        got = said(SHOP.replace(SEND, SEND.replace('then', 'then when order.urgent,')))
        self.assertIn('approve', got)
        self.assertNotIn('send', got)

    def test_for_every(self):
        loop = "    then for every Order o with o.status is draft: o.status becomes sent  [B2]\n"
        self.assertEqual(said(SHOP.replace(SEND, loop)), {})
        self.assertIn('approve', said(SHOP.replace(SEND, loop.replace('is draft', 'is approved'))))

    def test_what_is_sent_can_be_anything(self):
        self.assertEqual(said(SHOP.replace('make(new Order id)', 'make(new Order id, status)').replace('with status draft', 'with status')
                              .replace('order.status is draft else not_draft', 'order.status is approved else not_approved')), {})

    def test_what_is_taken_as_given(self):
        """a kind that no command makes, and a field that the spec does not say of a new thing"""
        given = SHOP[:SHOP.index('  make(')] + SHOP[SHOP.index('  send('):]
        self.assertEqual(said(given.replace('order.status is draft else not_draft', 'order.urgent else not_urgent')), {})
        self.assertEqual(said(SHOP.replace(', urgent = no', '').replace('order.status is draft else not_draft', 'order.urgent else not_urgent')), {})


KINDS = {'Box': {'phase': ['a', 'b', 'c', 'd'], 'open': ['yes', 'no']}, 'Lid': {'tone': ['e', 'f', 'g'], 'loose': ['yes', 'no']}}


def some(rnd, kinds, most):
    """a few fields with a value each"""
    fields = [(T, f) for T in kinds for f in KINDS[T]]
    return [(T, f, rnd.choice(KINDS[T][f])) for T, f in rnd.sample(fields, rnd.randint(min(1, most), min(most, len(fields))))]


def made_up(rnd):
    """[(name, kinds it is given, what it needs, what it sets, the kind it makes)]"""
    out = [('make_box', [], [], [('Box', f, rnd.choice(v)) for f, v in KINDS['Box'].items()], 'Box'),
           ('make_lid', ['Box'], some(rnd, ['Box'], 2), [('Lid', f, rnd.choice(v)) for f, v in KINDS['Lid'].items()], 'Lid')]
    for n in range(rnd.randint(3, 7)):
        kinds = rnd.choice([['Box'], ['Lid'], ['Box', 'Lid']])
        out.append((f'step_{n}', kinds, some(rnd, kinds, 2), some(rnd, kinds, 2), None))
    return out


def written(app):
    is_ = lambda T, f, v: (f'{T.lower()}.{f}' if v == 'yes' else f'not {T.lower()}.{f}') if v in ('yes', 'no') else f'{T.lower()}.{f} is {v}'
    lines = ['context App', 'uses Kernel.Templates', 'glossary']
    for T, fields in KINDS.items():
        lines += [f'  {T}: a thing.', '    ' + ', '.join(f'{f} yes/no' if 'yes' in v else f'{f} {" | ".join(v)}' for f, v in fields.items())]
    lines.append('commands')
    for n, (name, kinds, needs, sets, made) in enumerate(app):
        lines.append(f'  {name}({", ".join(([f"new {made} id"] if made else []) + ["known " + T.lower() for T in kinds])})')
        lines += [f'    requires {is_(*x)} else no_{m}  [R{n}{"xyz"[m]}]' for m, x in enumerate(needs)]
        if made:
            lines.append(f'    then create {made} id with ' + ', '.join(f'{f} = {v}' if v in ('yes', 'no') else f'{f} {v}' for _, f, v in sets) + f'  [T{n}]')
        else:
            lines.append('    then ' + '; '.join(f'{T.lower()}.{f} becomes {v}' for T, f, v in sets) + f'  [T{n}]')
    return '\n'.join(lines) + '\n'


def played(app):
    """the commands that are used, when all that can be done is done. Things do not get in each other's way and there may be as many as you
    like, so which things there can be is all there is to know"""
    things, used = {T: set() for T in KINDS}, set()
    while True:
        before = len(used), sum(map(len, things.values()))
        for name, kinds, needs, sets, made in app:
            for chosen in itertools.product(*[sorted(things[T]) for T in kinds]):
                now = {T: dict(zip(KINDS[T], values)) for T, values in zip(kinds, chosen)}
                if all(now[T][f] == v for T, f, v in needs):
                    used.add(name)
                    if made:
                        now[made] = {}
                    for T, f, v in sets:
                        now[T][f] = v
                    for T in now:
                        things[T].add(tuple(now[T].values()))
        if before == (len(used), sum(map(len, things.values()))):
            return used


def second_reading(rounds):
    rnd, told, unsaid = random.Random(9), 0, 0
    for n in range(rounds):
        app = made_up(rnd)
        got, used = set(said(written(app))), played(app)
        assert not got & used, f'P9 says never, but it can happen: {got & used}\n{written(app)}'
        never = {name for name, *_ in app} - used
        told, unsaid = told + len(got), unsaid + len(never - got)
    return told, unsaid


class SecondReading(unittest.TestCase):
    def test_what_is_told_is_certain(self):
        told, unsaid = second_reading(60)
        print(f'60 made-up apps: {told} commands can never happen and are named, {unsaid} are not named')
        self.assertGreater(told, 20)


if __name__ == '__main__':
    if len(sys.argv) > 1:
        print('named, not named:', *second_reading(int(sys.argv[1])))
    else:
        unittest.main()
