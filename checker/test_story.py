#!/usr/bin/env python3
"""story.py: it names every command a story touches, no more than it must, and the tests it makes tell the old code from the
new. Run: python3 test_story.py (about three minutes). `python3 test_story.py spec.fll …` bends every rule of these specs instead
and looks for a command that was called `keep` and yet answers otherwise than before."""
import contextlib, copy, itertools, json, multiprocessing, os, re, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import examples, fllc, increments, mistakes, same, scorecard, story
from fllc import z3
from stories import compare, making, situation, texts
from stories.turns import AT_ODDS
from test_same import SPEC, change

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
A2 = 'requires weight ≤ heavy else too_heavy'

# a story on the shop of test_same.py: (name, [(old text, new text), …], what is not `keep`, commands that get a test nonetheless)
STORIES = [
    ('only written differently', [(A2, 'refuses weight > heavy as too_heavy')], {}, ''),
    ('only a rank', [(A2 + '                                 [A2]', A2 + '  [A2 mandatory]')], {}, ''),
    ('another number', [('heavy 20', 'heavy 30')], {}, 'place'),
    ('a stricter rule', [(A2, 'requires weight < heavy else too_heavy')], {'place': 'rebuild'}, ''),
    ('another reason', [('else not_yours', 'else keep_off')], {'empty': 'rebuild'}, ''),
    ('a new optional field', [('since date', 'since date, colour optional count')], {'place': 'rebuild', 'room': 'keep'}, ''),
    ('a new field nobody makes', [('pay count', 'pay count, desk count')], {}, ''),
    ('one more value', [('waiting | placed | gone', 'waiting | placed | gone | lost')], {'place': 'rebuild', 'empty': 'rebuild'}, ''),
    ('one more thing in the event', [('emits box.placed(id, shelf, ', 'emits box.placed(id, shelf, since = today, ')],
     {'place': 'rebuild'}, ''),
    ('a word means something else', [('means s.size ≥ 10', 'means s.size ≥ 12')], {'room': 'rebuild'}, ''),
    ('a query', [('gives every Shelf s with s is roomy', 'gives every open Shelf s')], {'room': 'rebuild'}, ''),
    ('another input', [('keep(known shelf, clerk optional Clerk)', 'keep(known shelf, clerk optional Clerk, quick yes/no)')],
     {'keep': 'rebuild'}, ''),
    ('everybody may', [('empty(known shelf) by Clerk', 'empty(known shelf)')], {'empty': 'rebuild'}, ''),
    ('a command more', [('invariants\n', '  shut(known shelf) by Clerk\n    then shelf.open becomes no  [Q1]\n\ninvariants\n')],
     {'shut': 'new'}, ''),
    ('a guarantee that a rule leans on is gone', [('  I2 integrity  every placed Box b: b.weight ≥ 0\n', ''),
                                                  ('requires shelf.open else closed', 'requires shelf.open else shut')],
     {'place': 'rebuild'}, ''),
    # what an independent review found
    ('a date is a moment now', [('since date', 'since moment')], {'place': 'rebuild'}, ''),
    ('what is made with `new`', [('kind come, at = today', 'kind go, at = today')], {'place': 'rebuild'}, ''),
    ('boxes', [('waiting | placed | gone', 'waiting | placed | gone | lost'), ('gives every Shelf s with s is roomy', 'gives all boxes')],
     {'place': 'rebuild', 'empty': 'rebuild', 'room': 'rebuild'}, ''),
]


def one(job):
    name, swaps, _, _ = job
    return name, story.story(SPEC, change(SPEC, swaps))


class Which(unittest.TestCase):
    """what a story touches"""
    def test_stories(self):
        with multiprocessing.Pool(4) as pool:
            got = dict(pool.map(one, STORIES, chunksize=1))
        for name, _, want, tuned in STORIES:
            with self.subTest(name):
                s = got[name]
                self.assertNotIn('errors', s)
                did = {n: d['do'] for t in ('commands', 'queries') for n, d in s[t].items() if d['do'] != 'keep'}
                self.assertEqual(did, {n: d for n, d in want.items() if d != 'keep'})
                self.assertEqual({t['when']['command'] for t in s['tests']},
                                 {n for n in did if n in s['commands']} | set(tuned.split()))
                for n in [n for n, d in did.items() if d == 'rebuild' and n in s['commands']] + tuned.split():
                    if name not in ('a new optional field', 'one more value', 'another input', 'a date is a moment now', 'boxes'):   # these answer as before
                        self.assertTrue(any('was' in t for t in s['tests'] if t['when']['command'] == n), 'the old code would pass')

    def test_a_guarantee_that_is_gone(self):
        with open(f'{ROOT}/examples/docking.fll') as f:
            old = f.read()
        new, _ = increments.apply(old, increments.load(f'{ROOT}/examples/docking.DOCK-7.fli'))
        s = story.story(old, new, tests=False)
        # depart and add_dock say nothing about how long a ship is next to its dock; land and move do
        self.assertEqual([c for c, d in s['commands'].items() if d['do'] == 'rebuild'], ['land', 'move'])
        self.assertEqual(s['queries']['board']['do'], 'rebuild')


    def do(self, old, new, tests=False):
        s = story.story(old, new, tests=tests)
        self.assertNotIn('errors', s)
        return {n: d['do'] for t in ('commands', 'queries') for n, d in s[t].items()}, s

    def test_guarantees_that_work_together(self):
        """x ≤ y and y ≤ top: without the second x may be anything, and `go` reads only x"""
        old = '''context C
glossary
  Shelf: a.
    x count, y count
settings
  top 5
commands
  shelve(new Shelf id, x, y)
    requires x ≤ y else low  [A1 integrity]
    requires y ≤ top else high  [A2 integrity]
    then create Shelf id with x, y  [A3]
  go(known shelf)
    requires shelf.x ≠ 3 else odd  [B1]
    then emits gone(shelf)  [B2]
  see(known shelf)
    then emits seen(shelf)  [B3]
invariants
  I1 integrity  every Shelf s: s.x ≤ s.y
  I2 integrity  every Shelf s: s.y ≤ top
'''
        new = change(old, [('    requires y ≤ top else high  [A2 integrity]\n', ''), ('  I2 integrity  every Shelf s: s.y ≤ top\n', '')])
        self.assertEqual(self.do(old, new)[0], {'shelve': 'rebuild', 'go': 'rebuild', 'see': 'keep'})

    def test_a_guarantee_that_was_not_proved(self):
        """code may lean on what the spec says, also when the checker could only warn"""
        old = '''context C
glossary
  Shelf: a.
    n count
  Box: b.
    shelf Shelf, w count, status in_use | gone
commands
  shelve(new Shelf id)
    then create Shelf id with n = 0  [A1]
  put(new Box id, known shelf, w)
    then create Box id with shelf, w, status in_use; shelf.n becomes shelf.n + 1  [A2]
  clear(known shelf)
    then for every Box b with b.shelf = shelf and b.w > 3 and b.status is in_use: b.status becomes gone  [A3]
    then shelf.n becomes count of (in_use Box b: b.shelf = shelf and b.w ≤ 3)  [A4]
  shut(known shelf)
    refuses count of (in_use Box b: b.shelf = shelf) > 0 as used  [A5]
    then emits shut(shelf)  [A6]
invariants
  I1 integrity  every Shelf s: s.n = count of (in_use Box b: b.shelf = s)
'''
        new = change(old, [('; shelf.n becomes shelf.n + 1', ''), (old[old.index('invariants'):], '')])
        self.assertEqual(self.do(old, new)[0]['shut'], 'rebuild')

    def test_functions_described_in_words(self):
        old = change(SPEC, [('  Note: a line', '  Price: 2 times the weight.\n    price(w count) gives count\n  Note: a line'),
                            ('requires weight ≤ heavy', 'requires price(weight) ≤ heavy')])
        got, _ = self.do(old, change(old, [('2 times', '3 times')]))
        self.assertEqual((got['place'], got['empty']), ('rebuild', 'keep'))
        old = change(old, [('requires price(weight) ≤ heavy', 'requires weight ≤ heavy'), ('b.weight ≥ 0', 'price(b.weight) ≥ 0')])
        new = change(old, [('price(w count)', 'price(w count, q count)'), ('price(b.weight)', 'price(b.weight, 1)')])
        self.assertEqual(self.do(old, new)[0]['room'], 'keep')                      # and no crash

    def test_words_behind_words(self):
        """a query or a function may reach what changed through other words of the glossary"""
        old = change(SPEC, [('weight count, status waiting | placed | gone, since date',
                             'weight count, status waiting | placed | gone, since date\n    b is dear means price(b.weight) > 7\n    b is far means b.shelf.size > 7'),
                            ('  Note: a line', '  Working day: Monday to Friday.\n  Price: a cent for every Working day.\n    price(w count) gives count\n  Note: a line'),
                            ('gives every Shelf s with s is roomy', 'gives every Box b with b is dear\n  far() gives every Box b with b is far')])
        got, _ = self.do(old, change(old, [('Monday to Friday', 'Monday to Saturday')]))
        self.assertEqual((got['room'], got['far'], got['place']), ('rebuild', 'keep', 'keep'))
        got, _ = self.do(old, change(old, [('size count', 'size date')]))
        self.assertEqual((got['room'], got['far']), ('keep', 'rebuild'))

    def test_a_function_of_someone(self):
        old = change(SPEC, [('  Note: a line', '  Boss is a Person: someone who rules.\n    rank count\n    power(b Boss) gives count\n  Note: a line'),
                            ('keep(known shelf, clerk optional Clerk)', 'keep(known shelf, clerk optional Clerk, boss Boss)'),
                            ('    then shelf.keeper becomes clerk', '    requires power(boss) > 2 else weak  [C3]\n    then shelf.keeper becomes clerk')])
        got, _ = self.do(old, change(old, [('someone who rules', 'the one who rules')]), tests=True)
        self.assertEqual((got['keep'], got['room']), ('rebuild', 'keep'))       # and no crash

    def test_a_setting_inside_a_word(self):
        with open(f'{ROOT}/examples/room-booking.fll') as f:
            old = f.read()
        self.assertTrue(self.do(old, change(old, [('open_from 08:00', 'open_from 12:00')]))[1]['commands']['book'].get('tests'))

    def test_a_time_becomes_a_number(self):
        old = change(SPEC, [('heavy 20', 'heavy 10:00'), (A2, 'requires weight ≤ heavy and weight ≤ 2000 else too_heavy')])
        self.assertEqual(self.do(old, change(old, [('heavy 10:00', 'heavy 1800'), ('2000', '1500')]))[0]['place'], 'rebuild')

    def test_an_input_that_names_its_values(self):
        """`how sold | kept | other` is the same input before and after a story, as long as it names the same values in the same order.
        (What `keep` and `rebuild` say of it; what the search for a test does with it is in Pieces.)"""
        shop = """context Shop
glossary
  Item: a thing for sale.
    price money, note text, done yes/no
commands
  mark(known item, how sold | kept | other)
    requires how is sold or how is kept else no_word  [M1]
    then when how is sold, item.done becomes yes; item.note becomes "sold"  [M2]
    then when how is kept, item.done becomes no  [M3]
"""
        M1 = 'requires how is sold or how is kept else no_word'
        for name, old, new, do, why in (
                ('only written differently', M1, 'refuses not (how is sold or how is kept) as no_word', 'keep', None),
                ('another answer', M1, 'requires how is sold else no_word', 'rebuild', 'no_word is new for this case'),
                ('another effect', 'how is kept, item.done becomes no', 'how is kept, item.done becomes yes', 'rebuild', 'afterwards Item.done is not the same'),
                ('a value more', 'how sold | kept | other', 'how sold | kept | given | other', 'rebuild', 'its inputs are not what they were'),
                ('another order', 'how sold | kept | other', 'how kept | sold | other', 'rebuild', 'its inputs are not what they were')):
            got = story.story(shop, shop.replace(old, new), tests=False)['commands']['mark']
            self.assertEqual(got['do'], do, name)
            self.assertTrue(why is None and not got['why'] or got['why'][0].startswith(why), (name, got['why']))

    def test_a_spec_that_is_not_proved(self):
        """leave.fll promises what the checker cannot prove: a story still touches one command, not all"""
        with open(f'{ROOT}/examples/leave.fll') as f:
            old = f.read()
        i = old.index('\n  cancel(')
        m = re.compile(r' else (\w+)').search(old, i)
        got, _ = self.do(old, old[:m.start(1)] + 'too_late_now' + old[m.end(1):])
        self.assertEqual([c for c, d in got.items() if d != 'keep'], ['cancel'])

    def test_nothing_is_asked_twice(self):
        """what stands there in the same words before and after the story, is no question for the solver. On a spec of 118 actions those questions took eight minutes"""
        new, asked = change(SPEC, [('since date', 'since date, colour optional count')]), []

        class Counted(compare.Story):
            def after(self, cmd, facts):
                self.at = cmd
                super().after(cmd, facts)
                self.at = None

            def prove(self, facts, goal, hints=()):
                if getattr(self, 'at', None):
                    asked.append(self.at)
                return super().prove(facts, goal, hints)
        got = Counted(SPEC, new).run().commands
        self.assertEqual((got['keep'][0], got['empty'][0], got['place'][0]), ('keep', 'keep', 'rebuild'))
        self.assertLessEqual(len(asked), 2 * len(got), 'at most what happens to the new field and whether it is there, for each action')


# ---------------------------------------------------------------- a small product, and what plays the tests on it
class Docks:
    """`land`, `move` and `depart` of examples/docking.fll, as a programmer could write them"""
    extra = 0                                                  # how far a ship may stick out

    def __init__(self, given, settings):
        self.stays, self.docks, self.ships = given['Stay'], given['Dock'], given['Ship']
        self.settings, self.events = settings, []

    def refuse_length(self, ship, dock):
        return ship['length'] > dock['length'] + self.extra

    def taken(self, dock, slot, but=None):
        return any(s['status'] == 'docked' and s['dock']['ref'] == dock and n != but
                   and s['slot']['start'] < slot['end'] and slot['start'] < s['slot']['end'] for n, s in self.stays.items())

    def land(self, id, dock, ship, slot):
        why = set()
        if id['ref'] in self.stays:
            why.add('duplicate_stay')
        d, s = self.docks.get(dock['ref']), self.ships.get(ship['ref'])
        if d is None:
            why.add('unknown_dock')
        if s is None:
            why.add('unknown_ship')
        if d and s and self.refuse_length(s, d):
            why.add('too_long')
        if s and s['cargo'] == 'explosives':
            why.add('explosives')
        if self.taken(dock['ref'], slot):
            why.add('dock_taken')
        if slot['start'] % 1440 < self.settings['open_from'] and not (s and s['cargo'] == 'medicine'):
            why.add('closed')
        if slot['end'] <= slot['start']:
            why.add('no_time')
        if not why:
            self.stays[id['ref']] = {'dock': dock, 'ship': ship, 'slot': slot, 'status': 'docked'}
            if s['cargo'] == 'medicine':
                self.events.append({'event': 'medics.called', 'with': {'id': id}})
        return why

    def move(self, stay, dock):
        s, d = self.stays.get(stay['ref']), self.docks.get(dock['ref'])
        why = {r for r, x in (('unknown_stay', s), ('unknown_dock', d)) if x is None}
        if s and s['status'] != 'docked':
            why.add('not_docked')
        if s and d and self.refuse_length(self.ships[s['ship']['ref']], d):
            why.add('too_long')
        if s and self.taken(dock['ref'], s['slot'], but=stay['ref']):
            why.add('dock_taken')
        if not why:
            s['dock'] = dock
        return why


class DocksAfter(Docks):
    extra = 10


def play(product, test):
    """None when the product does what the test says, else what is wrong (this is all that a test needs in any language)"""
    mine = test['then'].get('new', [])                         # the product picks these names: try which is which
    if mine:
        def named(x, names):
            return names.get(x, x) if isinstance(x, str) else [named(y, names) for y in x] if isinstance(x, list) else \
                {names.get(k, k): named(v, names) for k, v in x.items()} if isinstance(x, dict) else x
        told = {k: v for k, v in test['then'].items() if k != 'new'}
        tries = [play(product, dict(test, then=named(told, dict(zip(order, (f'new{n + 1}' for n in range(len(mine))))))))
                 for order in itertools.permutations(mine)]
        return None if None in tries else tries[0]
    given = copy.deepcopy(test['given'])
    before = copy.deepcopy(given)
    p = product(given, test['settings'])
    p.test = test                                              # who does it, who is on a list, what a function answers
    why = getattr(p, test['when']['command'])(**test['when']['inputs'])
    then = test['then']
    if 'rejected' in then:
        if not set(then['rejected']) <= why <= set(then['rejected']) | set(then.get('or_also', [])):
            return f'refused as {sorted(why)}'
        return None if given == before else 'refused, and yet something changed'
    if why:
        return f'refused as {sorted(why)}'
    for kind, things in given.items():
        for name, thing in things.items():
            said = then['after'].get(kind, {}).get(name)
            old = before[kind].get(name)
            if said is None and thing != old:
                return f'{name} changed'
            for f, v in (said or {}).items():
                if thing[f] != v:
                    return f'{name}.{f} is {thing[f]}'
    for kind, things in then['after'].items():
        if set(things) - set(given[kind]):
            return 'something is not made'
    return None if sorted(map(str, p.events)) == sorted(map(str, then['events'])) else f'sent {p.events}'


@contextlib.contextmanager
def no_answer():
    """the solver finds no new example for a mistake, and does not know whether there is one"""
    keep = examples.situations

    def none(text, only=None, first=None, rest=True, pick=None, unsure=None):
        if rest:
            yield from keep(text, only, first, rest, pick, unsure)
        else:
            unsure.append('timeout')
    examples.situations = none
    try:
        yield
    finally:
        examples.situations = keep


def searched(own, wrong, cmd, every=False):
    """what the search for a situation that shows a mistake asks, and what it finds: ({name of a question}, [example]). Without the
    questions for situations in which the spec with the mistake says two things at once: those are only asked for when no other is found"""
    goals, names = story.turns(own, wrong, every=every, slip=True), []

    def first(ch, cmd):
        got = goals(ch, cmd)
        names[:] = [name for name, *_ in got if not name.endswith(AT_ODDS)] if cmd else names
        return got
    first.brings = goals.brings
    return names, examples.propose(own, only={cmd}, first=first, rest=False)


def all_mistakes(text, cmd):
    """[(what, spec)]: all mistakes in one command"""
    return [x for its in mistakes.of(text, cmd).values() for x in its]


def slips(job):
    """the mistakes that the tests of a command do not show, seen from outside: with the tests that are written out"""
    path, cmd = job
    text = fllc.read_spec(path)
    _, tests, slip = story.tests_of((text, None, cmd))
    return cmd, len(all_mistakes(text, cmd)), slip, [t['id'] for t in tests]


class Mistakes(unittest.TestCase):
    """a product with one mistake in it fails a test"""
    SHOP = """context Shop
glossary
  Item: a thing for sale.
    price money, day date, note text, done yes/no
settings
  most 5
commands
  set_price(known item, price, day)
    refuses day < item.day as older  [R1]
    refuses price > most and item.done as dear  [R2]
    then item.price becomes price; item.day becomes day  [R3]
    then for every Item i with i.price > most: i.done becomes yes; emits told(i, late = i.day < day)  [R4]
"""

    def test_every_mistake_is_shown(self):
        what = [w for w, _ in all_mistakes(self.SHOP, 'set_price')]
        for w in ('R1 forgotten', 'R1 with ≤ for <', 'R2 without "item.done"', 'R3 without "item.day becomes day"', 'R4 with ≥ for >',
                  'R4 with ≤ for <', 'R4 with "i.done becomes no"'):
            self.assertIn(w, what)
        for w, bent in all_mistakes(self.SHOP, 'set_price'):
            self.assertEqual([f for f in fllc.Spec(bent).findings if f[0] == 'error'], [], w)
        _, tests, slip = story.tests_of((self.SHOP, None, 'set_price'))
        self.assertEqual(slip, [])
        self.assertEqual(len({t['id'] for t in tests}), len(tests))

    def test_every_kind_of_mistake(self):
        shop = """context Shop
glossary
  Tag: a label.
    on yes/no
  Item: a thing for sale.
    price money, tag Tag, note text, done yes/no
settings
  most 5
commands
  sell(known item, price)
    refuses price <= 3 as low  [R1]
    refuses price > most unless R3 as dear  [R2]
    requires price < 9 else far  [R3]
    refuses item.note = "a < b and c" and some Tag t: t = item.tag and t.on as tagged  [R4]
    then when price > 4 and item.done, item.done becomes no; emits told(item)  [R5]
    then for every Item i with i has same tag and i.done: i.price becomes 0; emits off(i)  [R6]

commands
  other(known item)
    then item.done becomes yes  [O1]
"""
        shop = shop.replace('i has same tag', 'i.tag = item.tag')
        got = dict(all_mistakes(story.alone(shop, 'sell'), 'sell'))
        line = lambda what, rule: next((l.strip() for l in got[what].split('\n') if f'[{rule}]' in l), None)
        self.assertEqual(line('R1 with < for <=', 'R1'), 'refuses price < 3 as low [R1]')
        self.assertEqual(line('R2 without "unless R3"', 'R2'), 'refuses price > most as dear [R2]')
        self.assertIsNone(line('R3 forgotten', 'R3'))
        self.assertNotIn('unless', line('R3 forgotten', 'R2'))
        self.assertEqual(line('R4 without "some Tag t: t = item.tag and t.on"', 'R4'), 'refuses item.note = "a < b and c" as tagged [R4]')
        self.assertEqual(line('R4 without "t = item.tag"', 'R4'), 'refuses item.note = "a < b and c" and some Tag t: t.on as tagged [R4]')
        self.assertEqual(line('R5 without "item.done"', 'R5'), 'then when price > 4, item.done becomes no; emits told(item) [R5]')
        self.assertEqual(line('R5 without "item.done becomes no"', 'R5'), 'then when price > 4 and item.done, emits told(item) [R5]')
        self.assertEqual(line('R6 without "i.tag = item.tag"', 'R6'), 'then for every Item i with i.done: i.price becomes 0; emits off(i) [R6]')
        self.assertIn('i.price becomes 0 + 1; emits off(i)', line('R6 with "i.price becomes 0 + 1"', 'R6'))
        self.assertFalse([w for w in got if w.startswith('R4 with ')])                       # what stands between quotes is no rule
        for w, bent in got.items():
            self.assertEqual([f for f in fllc.check_text(bent, light=True).findings if f[0] == 'error'], [], w)
        self.assertEqual(story.tests_of((shop, None, 'sell'))[2], [])

    def test_what_makes_no_difference_is_named(self):
        """a rule that never matters cannot be shown, and that is said"""
        shop = self.SHOP.replace('    then item.price', '    refuses day < item.day and price > most as older  [R5]\n    then item.price', 1)
        self.assertEqual({w.split()[0] for w in story.tests_of((shop, None, 'set_price'))[2]}, {'R5'})

    def test_real_specs(self):
        """of the commands that make, change and send, every mistake is shown, but two that change nothing: everybody is an Admin or a Member, and a count is never below 0"""
        files = {'examples/docking.fll': None, 'examples/pantry.fll': ('receipt_price', 'untick_product', 'add_dish', 'put_away'), 'loop/rooms/specs/5.fll': ('close_room', 'cancel')}
        jobs = []
        for f, cmds in files.items():
            with open(f'{ROOT}/{f}') as g:
                jobs += [(f'{ROOT}/{f}', c) for c in cmds or fllc.Spec(g.read()).commands]
        with multiprocessing.Pool(4) as pool:
            got = pool.map(slips, jobs, chunksize=1)
        self.assertEqual({c: s for c, _, s, _ in got if s}, {'cancel': ['by forgotten'], 'untick_product': ['P2 with ≤ for =']})
        self.assertGreater(sum(n for _, n, _, _ in got), 60)


def found_by_hand(piece):
    """stands in for making._search: what it found is written out here, so that what is done with it can be read"""
    _, _, rule, _, have = piece
    fine = next(e for e in have if e[1] and 'accepted' in e[1])
    return {'R1': [('late', 'R1 first', 'the spec', False, r'\b(R1|older)\b', [have[0][3]])],
            'R2': [('slip', 'R2 cannot be written'), None],
            'R3': [('new', {'id': '?', 'about': 'shows R3 new', 'situation': fine[0]}, (fine[0], fine[1], 'shows R3 new', ('R3', 0))),
                   ('late', 'R3 last', 'the spec', True, r'\b(R3)\b', [])],
            'R4': [None]}[rule]


def found_for_any(piece):
    """stands in for making._search, for any command: of each rule one mistake is left over, and one gets a new example"""
    _, cmd, rule, _, have = piece
    fine, about = next(e for e in have if e[1] and 'accepted' in e[1]), f'shows {cmd} {rule}'
    return [('late', f'{cmd} {rule} first', 'the spec', False, rf'\b({rule})\b', []),
            ('new', {'id': '?', 'about': about, 'situation': fine[0]}, (fine[0], fine[1], about, (rule, 1)))]


def tried_by_hand(piece):
    """stands in for making._late: no example shows it, and it says which ones it was given"""
    what, _, of = piece
    return f'{what}: ' + ' / '.join(about for _, _, about, _ in of)


class Pieces(unittest.TestCase):
    """the work on the tests is cut into pieces (a command, a rule, a mistake): what a piece gives, and how they are put together"""
    SHOP = Mistakes.SHOP
    NEVER = SHOP.replace('    then item.price', '    refuses day < item.day and price > most as older  [R5]\n    then item.price', 1) \
        .replace('late = i.day < day)  [R4]', 'late = i.day < day)  [R4]\n    refuses price > most and item.done and day < 0 as dear  [R6]')

    SAID = SHOP.replace('note text, done', 'note text, tag text, done').replace('    then item.price', """\
    then when price > most, item.note becomes "dear"  [R5]
    then when price ≤ most, item.note becomes "fine"  [R6]
    then when day < item.day and day + 1 < item.day, item.done becomes no  [R7]
    then for every Item i with i.done: i.tag becomes "x"; emits gone(i)  [R8]
    then item.price""", 1)

    LEANS = """context Shop
glossary
  Item: a thing for sale.
    price money, note text, tag text, done yes/no
commands
  mark(known item, n count)
    refuses n > 5 unless R2 as too_many  [R1]
    then when n > 7, item.note becomes "big"; item.tag becomes "seen"  [R2]
    then item.done becomes yes  [R3]
    refuses n = 7 and item.done as odd  [R4]
"""

    def test_a_refusal_that_gives_way_to_another_rule(self):
        """`refuses … unless R2`, and R2 changes something `when n > 7`: a mistake in that `when` changes what is refused, though
        every rule that refuses reads as before. So it is tried on what the spec refuses too; a mistake in what R2 changes is not"""
        self.assertEqual([f for f in fllc.check_text(self.LEANS, light=True).findings if f[0] == 'error'], [])
        _, own, have, by = making._made(((self.LEANS, None, 'mark'), False))
        wrong = {what: fllc.Spec(bent) for its in by.values() for what, bent in its}
        spec = fllc.Spec(own)
        self.assertEqual({what: making._refusals(w) == making._refusals(spec) for what, w in wrong.items() if what[:2] in ('R2', 'R3')},
                         {'R2 forgotten': False, 'R2 with ≥ for >': False, 'R2 without "when n > 7,"': False, 'R2 without "item.note becomes "big""': True,
                          'R2 without "item.tag becomes "seen""': True, 'R3 forgotten': True})
        self.assertEqual([r['id'] for r, _ in making._refusals(spec)[0]], ['Exists(Item)@mark', 'R1', 'R4'])
        self.assertEqual([way is None for _, way in making._refusals(spec)[0]], [True, False, True])
        at_7 = [e for e in have if e[1] and 'rejected' in e[1] and e[0]['inputs']['n'] == 7]
        self.assertTrue(at_7)                                  # refused as too_many; with the mistake 7 counts as "over 7"
        bent = dict(by['R2'])['R2 with ≥ for >']
        self.assertTrue(making._shows(bent, at_7))
        self.assertFalse(making._shows(bent, [e for e in have if e not in at_7]))
        with no_answer():                                 # also when no new example is found for it
            got, = making._search((own, 'mark', 'R2', [('R2 with ≥ for >', bent)], have))
            slip = story.tests_of((self.LEANS, None, 'mark'))[2]
        self.assertTrue(got is None or got[:2] + got[3:4] == ('late', 'R2 with ≥ for >', False), got)
        self.assertNotIn('R2 with ≥ for >', slip)

    def test_what_is_said_of_a_mistake_that_is_not_shown(self):
        """a mistake after which the spec says two things at once (R5 and R6 both, at the edge), one that never matters (R7 is about
        what R1 refuses), and one that cannot be written as a spec (the line of R8 needs an effect)"""
        self.assertEqual([f for f in fllc.check_text(self.SAID, light=True).findings if f[0] == 'error'], [])
        (_, tests, slip), = story.tests_for([(self.SAID, None, 'set_price')])
        self.assertEqual(slip, ['R5 with ≥ for > (it then says two things at once)', 'R5 without "when price > most," (it then says two things at once)',
                                'R6 without "when price ≤ most," (it then says two things at once)', 'R7 forgotten', 'R7 with ≤ for <', 'R7 with ≤ for < (2)',
                                'R7 without "day < item.day"', 'R7 without "day + 1 < item.day"', 'R8 without "i.tag becomes "x""' + making.UNTRIED])
        _, own, have, by = making._made(((self.SAID, None, 'set_price'), False))
        self.assertEqual(making._search((own, 'set_price', 'R8', [x for x in by['R8'] if x[1] is None], have)), [('slip', 'R8 without "i.tag becomes "x""' + making.UNTRIED)])
        self.assertEqual(making._search((own, 'set_price', 'R7', by['R7'][:1], have)), [('slip', 'R7 forgotten')])      # the solver is sure: done
        with no_answer():
            late = making._search((own, 'set_price', 'R7', by['R7'][:1], have))[0]
        self.assertEqual(late[:2] + late[3:5], ('late', 'R7 forgotten', True, r'\b(R7)\b'))
        fine = [key for _, answer, _, key in have if answer and 'accepted' in answer]
        self.assertLessEqual(set(late[5]), set(fine))                                      # it refuses as before: tried on what is accepted
        self.assertEqual(len(late[5]), min(4, len(fine)))
        self.assertLess(len(fine), len(have))

    def test_a_mistake_that_says_two_things_at_once_in_some_situations(self):
        """without `when price > most` R5 clashes with R6, but not for an item that is not done, on day 7. The search asks for a situation
        in which the spec with the mistake has one answer too, so it finds that one"""
        shop = self.SHOP.replace('note text, done', 'note text, tag text, done').replace('    then item.price', """\
    then when price > most, item.tag becomes "dear"  [R5]
    then when price ≤ most and (item.done or day ≠ 7), item.tag becomes "fine"  [R6]
    then item.price""", 1)
        _, own, have, by = making._made(((shop, None, 'set_price'), False))
        what, bent = by['R5'][-1]
        self.assertEqual(what, 'R5 without "when price > most,"')
        (new, _, (P, _, _, _)), = making._search((own, 'set_price', 'R5', [(what, bent)], []))
        self.assertEqual(new, 'new')
        self.assertEqual((P['state']['Item'][P['inputs']['item']['i']]['done'], P['inputs']['day']), (False, 7))
        self.assertIsNotNone(making._answer(bent, P))

    def test_only_the_tests_that_turn(self):
        """`turned`: no mistakes are looked for, and no test is played again with another id, also where one could be: a box
        that is accepted since the story has an id that is not there yet"""
        strict = change(SPEC, [(A2, 'requires weight < heavy else too_heavy')])
        for new, old, now in ((strict, SPEC, 'rejected'), (SPEC, strict, 'accepted')):
            job = (new, old, 'place')
            self.assertEqual(making._made((job, True))[1:], (None, [], {}))
            cmd, tests, slip = story.tests_of(job, turned=True)
            self.assertEqual((cmd, slip), ('place', []))
            self.assertTrue(tests)
            self.assertTrue(all('was' in t for t in tests))
            self.assertTrue(any(now in t['then'] for t in tests), now)
            self.assertFalse([t['about'] for t in tests if t['about'].startswith('shows ') or 'the id of' in t['about']])
            self.assertTrue([t['about'] for t in story.tests_of(job)[1] if 'the id of' in t['about']])
        again = making.trapped(tests, fllc.Spec(SPEC), 'place')
        self.assertEqual([t['about'] for t in again], ['accepted, was refused, and the id of `id` is "constructor"'])

    def test_an_input_that_names_its_values(self):
        """`how sold | kept | other` is the same input in the spec and in the spec with a mistake: the search asks only what the
        mistake can change, and finds the situation that shows it"""
        shop = self.SHOP + """
  mark(known item, how sold | kept | other)
    requires how is sold or how is kept else no_word  [M1]
    then when how is sold, item.done becomes yes; item.note becomes "sold"  [M2]
    then when how is kept, item.done becomes no  [M3]
"""
        own = story.alone(shop, 'mark')
        asked = {}
        for what, wrong in all_mistakes(own, 'mark'):
            names, found = searched(own, wrong, 'mark')
            asked[what] = sorted(names)
            self.assertTrue(found, what)
            if what.startswith(('M2', 'M3')):
                self.assertEqual(asked[what], ['accepted, with another outcome'], what)
                P = found[0]['situation']
                if 'without "when' in what:                    # `done` then becomes yes and no at once, where M2 and M3 both hold
                    continue
                self.assertFalse(story.as_before(making._answer(wrong, P), making._answer(own, P), P), what)
        self.assertEqual(asked['M1 forgotten'], ['accepted, was refused', 'no_word was not a reason, or no longer is', 'refused, was accepted'])
        self.assertEqual(story.tests_of((shop, None, 'mark'))[2], [f'{w} (it then says two things at once)' for w in (
            'M2 without "when how is sold,"', 'M3 without "when how is kept,"')])                    # and nothing else is let through

    def test_an_input_is_its_own_kind(self):
        """read side by side, an input that names its values is one input only when both specs name the same values in the same
        order; two inputs of one command are never one, whatever they name"""
        shop = self.SHOP + """
  mark(known item, how sold | kept | other, why sold | kept | other)
    requires how is sold or how is kept else no_word  [M1]
    then when why is kept, item.done becomes no  [M2]
"""
        self.assertEqual([f for f in fllc.check_text(shop, light=True).findings if f[0] == 'error'], [])
        ch = fllc.check_text(shop, keep=True, light=True)[1]
        kind = lambda c, n: c.inputs['mark'][n].z.sort()
        self.assertNotEqual(kind(ch, 'how'), kind(ch, 'why'))
        for name, other, one in (('as it is', shop, True), ('a value more', shop.replace('how sold | kept | other', 'how sold | kept | given | other'), False),
                                 ('another order', shop.replace('how sold | kept | other', 'how kept | sold | other'), False)):
            old = story.Beside(fllc.Spec(other), ch, finite=ch.w.finite)
            old.run()
            self.assertEqual(kind(old, 'how') == kind(ch, 'how'), one, name)
            self.assertEqual(kind(old, 'why'), kind(ch, 'why'), name)
            self.assertNotEqual(kind(old, 'how'), kind(old, 'why'), name)

    def test_put_together(self):
        """the mistakes that are not shown come in the order of the rules; a mistake that was left over is tried on ALL examples that
        can show it, the ones made for later rules too, but not again on the ones it was tried on"""
        made, own, have, by = making._made(((self.SHOP, None, 'set_price'), False))
        self.assertEqual(list(by), ['R1', 'R2', 'R3', 'R4'])
        self.assertEqual([key for _, _, _, key in have], list(range(len(made))))
        search, late = making._search, making._late
        making._search, making._late = found_by_hand, tried_by_hand
        try:
            (cmd, tests, slip), = story.tests_for([(self.SHOP, None, 'set_price')])
        finally:
            making._search, making._late = search, late
        self.assertEqual(cmd, 'set_price')
        self.assertEqual([s.split(':')[0] for s in slip], ['R1 first', 'R2 cannot be written', 'R3 last'])
        given = [s.split(': ', 1)[1].split(' / ') for s in slip if ': ' in s]
        every = [about for _, answer, about, _ in have if answer]
        self.assertEqual(sorted(given[0]), sorted(every[1:] + ['shows R3 new']))          # all but the one it was tried on, and the later one
        about_it = [bool(re.search(r'\b(R1|older)\b', a)) for a in given[0]]
        self.assertEqual(about_it, sorted(about_it, reverse=True))                         # the examples about this rule first
        self.assertTrue(any(about_it) and not all(about_it))
        fine = [about for _, answer, about, _ in have if answer and 'accepted' in answer]
        self.assertEqual(sorted(given[1]), sorted(fine + ['shows R3 new']))                 # a mistake that refuses as before: only what is accepted
        self.assertLess(len(fine), len(every))
        new = [t for t in tests if t['about'] == 'shows R3 new']
        self.assertEqual([t['id'] for t in new], [f'set_price-{len(made) + 1}'])
        self.assertEqual(len({t['id'] for t in tests}), len(tests))

    def test_a_mistake_that_is_left_over(self):
        """it is tried on the examples it is given; what no example shows comes back in words"""
        _, own, have, by = making._made(((self.SHOP, None, 'set_price'), False))
        what, bent = by['R1'][0]
        self.assertEqual(what, 'R1 forgotten')
        self.assertIsNone(making._late((what, bent, have)))
        self.assertEqual(making._late((what, bent, [])), 'R1 forgotten' + making.UNSURE)
        self.assertTrue(making._shows(bent, have))
        self.assertFalse(making._shows(bent, [(P, None, about, key) for P, _, about, key in have]))      # no answer: nothing to compare with
        refused_otherwise = [e for e in have if e[1] and e[1].get('rejected') and 'older' not in e[1]['rejected']]
        self.assertTrue(refused_otherwise)
        self.assertEqual(making._late((what, bent, refused_otherwise)), 'R1 forgotten' + making.UNSURE)

    def test_one_rule(self):
        """for each mistake in a rule: an example at hand shows it (None), a new one does, or there is none. Where the solver does not
        know, it is left for later with what was tried"""
        _, own, have, by = making._made(((self.NEVER, None, 'set_price'), False))
        got = making._search((own, 'set_price', 'R1', by['R1'], have))
        self.assertEqual([what for what, _ in by['R1']], ['R1 forgotten', 'R1 with ≤ for <'])
        self.assertEqual(len(got), len(by['R1']))
        self.assertIsNone(got[0])                              # an example that R1 refuses is at hand: it shows that R1 was forgotten
        self.assertFalse([r for r in got if r and r[0] in ('slip', 'late')])
        got = making._search((own, 'set_price', 'R1', by['R1'], []))                        # with nothing at hand: a new one for each,
        self.assertEqual([r[0] for r in got], ['new', 'new'])                              # for the second shows only at the edge
        self.assertEqual([r[2][2:] for r in got], [('shows R1 forgotten', ('R1', 0)), ('shows R1 with ≤ for <', ('R1', 1))])
        self.assertEqual([r[1]['about'] for r in got], ['shows R1 forgotten', 'shows R1 with ≤ for <'])
        _, alone, _, its = making._made(((SPEC, None, 'empty'), False))                     # B3 sets two fields. The example that shows
        got = making._search((alone, 'empty', 'B3', its['B3'], []))                         # it was forgotten had one of them set: it is
        self.assertEqual([what for what, _ in its['B3']],                                  # at hand for the mistake that forgets that one
                         ['B3 forgotten', 'B3 without "shelf.open becomes no"', 'B3 without "shelf.keeper becomes none"'])
        self.assertEqual(got[0][0], 'new')
        self.assertIn(None, got[1:])
        never = ['R5 forgotten', 'R5 with ≥ for >', 'R5 without "price > most"']
        self.assertEqual([r for r in making._search((own, 'set_price', 'R5', by['R5'], have)) if r and r[0] != 'new'], [('slip', what) for what in never])
        with no_answer():
            got = making._search((own, 'set_price', 'R5', by['R5'], have))
        late = {r[1]: r for r in got if r and r[0] == 'late'}
        self.assertLessEqual(set(never), set(late))
        _, what, bent, same_refusals, about, tried = late['R5 forgotten']
        self.assertEqual((same_refusals, about), (False, r'\b(R5|older)\b'))
        self.assertIn('[R5]', self.NEVER)
        self.assertNotIn('[R5]', bent)
        self.assertEqual(len(tried), 4)
        self.assertLessEqual(set(tried), {key for _, _, _, key in have})
        about_it = {key for _, answer, text, key in have if answer and re.search(about, text)}
        self.assertTrue(about_it)
        self.assertTrue(about_it <= set(tried) if len(about_it) <= 4 else set(tried) <= about_it)       # the examples about this rule first
        got = making._search((own, 'set_price', 'R3', by['R3'], have))
        self.assertTrue(all(r is None or r[0] == 'new' for r in got))
        for r in got:
            if r:
                self.assertEqual(r[1]['about'], r[2][2])
                self.assertEqual(r[2][3][0], 'R3')
        keys = [r[2][3] for r in got if r] + [key for _, _, _, key in have]
        self.assertEqual(len(set(keys)), len(keys))

    def test_what_is_never_shown_in_order(self):
        """two rules that never matter, with other rules between them: all that is said of them, in the order of the spec"""
        (_, tests, slip), = story.tests_for([(self.NEVER, None, 'set_price')])
        self.assertEqual(slip, ['R5 forgotten', 'R5 with ≥ for >', 'R5 without "price > most"',
                                'R6 forgotten', 'R6 with ≥ for >', 'R6 with ≤ for <', 'R6 without "price > most"', 'R6 without "item.done"',
                                'R6 without "day < 0"'])

    def test_only_what_is_accepted_can_show_it(self):
        """the reason a mistake that leaves the refusals as they are is not tried on what the spec refuses: the answer there is the same"""
        seen = 0
        for text, cmd in ((self.SHOP, 'set_price'), (fllc.read_spec(f'{ROOT}/examples/docking.fll'), 'land')):
            _, own, have, by = making._made(((text, None, cmd), False))
            refuses = lambda t: making._refusals(fllc.Spec(t))
            refused = [e for e in have if e[1] and 'rejected' in e[1]]
            self.assertTrue(refused)
            self.assertFalse(any(making._can_show(e, True) for e in refused))
            self.assertTrue(all(making._can_show(e, False) for e in refused))
            for rule, its in by.items():
                for what, bent in its:
                    if bent and refuses(bent) == refuses(own):
                        seen += 1
                        for P, answer, _, _ in refused[:6]:
                            self.assertEqual(making._answer(bent, P), answer, what)
        self.assertGreater(seen, 5)
        self.assertFalse(making._can_show(({}, None, 'no answer', 0), False))

    def test_many_commands_and_one(self):
        """every command keeps what is its own: its examples, the new ones made for its rules, and what is said of its mistakes;
        in the order asked, and inside a process that may have no workers too"""
        jobs = [(self.SHOP, None, 'set_price'), (SPEC, None, 'empty')]
        mine = [making._made((job, False)) for job in jobs]
        search, late = making._search, making._late
        making._search, making._late = found_for_any, tried_by_hand
        try:
            got = story.tests_for(jobs)
        finally:
            making._search, making._late = search, late
        self.assertEqual([c for c, _, _ in got], ['set_price', 'empty'])
        for (cmd, tests, slip), (made, _, have, by) in zip(got, mine):
            new = [f'shows {cmd} {rule}' for rule in by]
            self.assertEqual([s.split(': ')[0] for s in slip], [f'{cmd} {rule} first' for rule in by])
            for said in slip:                                  # tried on all examples of its own command, the new ones too
                self.assertEqual(sorted(said.split(': ', 1)[1].split(' / ')), sorted([about for _, answer, about, _ in have if answer] + new), said)
            self.assertEqual([t['about'] for t in tests if t['about'].startswith('shows ')], new)
            self.assertEqual([t['id'] for t in tests if t['about'].startswith('shows ')], [f'{cmd}-{len(made) + n + 1}' for n in range(len(new))])
            self.assertEqual(len({t['id'] for t in tests}), len(tests))
        self.assertEqual(sorted(mine[0][3]), ['R1', 'R2', 'R3', 'R4'])
        self.assertEqual(sorted(mine[1][3]), ['B1', 'B2', 'B3', 'by'])
        self.assertEqual(story.tests_for([]), [])
        got = story.tests_for(jobs)
        self.assertEqual([(c, slip) for c, _, slip in got], [('set_price', []), ('empty', [])])
        with multiprocessing.Pool(2) as pool:
            inside = pool.map(story.tests_of, jobs, chunksize=1)
        self.assertEqual([(c, slip) for c, _, slip in inside], [(c, slip) for c, _, slip in got])
        plain = lambda tests: sorted(t['about'] for t in tests if not t['about'].startswith('shows '))
        self.assertEqual([plain(ts) for _, ts, _ in inside], [plain(ts) for _, ts, _ in got])

    def test_questions_without_an_answer_are_not_asked(self):
        """where two specs say a thing in the same way, the search for a situation with another answer does not ask about it"""
        own = story.alone(self.SHOP, 'set_price')
        for what, wrong in all_mistakes(own, 'set_price')[:6]:
            (all_names, all_found), (names, found) = (searched(own, wrong, 'set_price', every=every) for every in (True, False))
            self.assertEqual([e['about'] for e in found], [e['about'] for e in all_found], what)      # the same examples come out
            self.assertTrue(found, what)
            self.assertLess(len(names), len(all_names), what)                                  # with fewer questions
        names = {what: sorted(searched(own, wrong, 'set_price')[0]) for what, wrong in all_mistakes(own, 'set_price')
                 if what in ('R2 without "item.done"', 'R3 forgotten', 'R4 with ≤ for <')}
        self.assertEqual(names, {                                                          # R2 speaks of a setting: that is seen through
            'R2 without "item.done"': ['accepted, was refused', 'dear was not a reason, or no longer is', 'refused, was accepted'],
            'R3 forgotten': ['accepted, with another outcome'], 'R4 with ≤ for <': ['accepted, and told is sent otherwise (R4)'] * 2})

    def test_a_setting_with_another_number(self):
        """a story that only gives a setting another number: the rule reads as before and answers otherwise, so it is asked about"""
        _, tests, _ = story.tests_of((change(SPEC, [('heavy 20', 'heavy 30')]), SPEC, 'place'), turned=True)
        turned = [t for t in tests if t['then'].get('accepted') and t.get('was') == {'rejected': ['too_heavy']}]
        self.assertTrue(turned)
        self.assertTrue(all(20 < t['when']['inputs']['weight'] <= 30 for t in turned))

    def test_what_is_asked_about_an_event(self):
        """a mistake in when an event is sent: the one question is whether it is sent, and its answer shows the mistake"""
        shop = self.SHOP.replace('    then item.price', '    then when price > most, emits dear(item, at = price)  [R5]\n    then item.price', 1)
        self.assertEqual([f for f in fllc.check_text(shop, light=True).findings if f[0] == 'error'], [])
        own = story.alone(shop, 'set_price')
        seen = []
        for what, wrong in all_mistakes(own, 'set_price'):
            if what.startswith('R5') and wrong:
                asked, found = searched(own, wrong, 'set_price')
                self.assertEqual(asked, ['accepted, and dear is sent otherwise (R5)'] * (1 if what == 'R5 forgotten' else 2), what)
                self.assertTrue(found, what)
                P = found[0]['situation']
                self.assertFalse(story.as_before(making._answer(wrong, P), making._answer(own, P), P), what)
                seen.append(what)
        self.assertEqual(seen, ['R5 forgotten', 'R5 with ≥ for >', 'R5 without "when price > most,"'])

    TELL = """context Club
glossary
  Person: a person.
  Note: a note.
    nr count, hangs yes/no, kept yes/no, big yes/no, due optional count
commands
  tell(known note, a count, b count)
    refuses note.hangs as hangs  [T1]
    then note.hangs becomes yes; emits told(note)  [T2]
    then when note.kept, emits told(note, nr = note.nr)  [T3]
    then emits rang(note, late = (a > 5))  [T4]
    then emits rang(note, late = (b > 7))  [T5]
    then for every Note n with n.big: n.hangs becomes yes; emits big(n)  [T6]
    then when note.due > 3, emits due(at = note.due)  [T7]
"""

    def test_events_that_look_alike(self):
        """two events of one name, with the same arguments or with others: the search asks about each, and finds a situation for every
        mistake. A mistake that no question can show is told of only when there is none"""
        self.assertEqual([f for f in fllc.check_text(self.TELL, light=True).findings if f[0] == 'error'], [])
        _, own, have, by = making._made(((self.TELL, None, 'tell'), False))
        for rule, its in by.items():
            got = making._search((own, 'tell', rule, its, []))
            self.assertEqual([(what, r and r[0]) for (what, _), r in zip(its, got) if r and r[0] != 'new'], [])
            self.assertEqual(making._search((own, 'tell', rule, [its[-1]], []))[0][0], 'new')
        self.assertEqual(sorted(by), ['T1', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'])

        def names(old, new):
            return searched(own, own.replace(old, new, 1), 'tell')[0]
        self.assertEqual(names('late = (b > 7)', 'late = (b ≥ 7)'), ['accepted, and rang is sent otherwise (T5)'] * 2)
        self.assertEqual(names('when note.kept, emits', 'emits'), ['accepted, and told is sent otherwise (T3)'] * 2)
        self.assertEqual(names('    then emits rang(note, late = (a > 5))  [T4]\n', ''), ['accepted, and rang is sent otherwise (T4)'])     # T5 is the same in both
        self.assertEqual(names('at = note.due', 'at = note.nr'), ['accepted, and due is sent otherwise (T7)'] * 2)
        self.assertEqual(names('emits due(at = note.due)', 'emits late(at = note.due)'), ['accepted, and due is sent otherwise (T7)', 'accepted, and late is sent otherwise (T7)'])
        found = searched(own, own.replace('emits due(at = note.due)', 'emits late(at = note.due)'), 'tell')[1]
        self.assertEqual(len([e for e in found if not e['about'].endswith(AT_ODDS)]), 2)         # each of the two names is sent by one of the two
        self.assertEqual(names('emits due(at = note.due)', 'emits due(nr = note.due)'), ['accepted, and due is sent otherwise (T7)'] * 2)

    TOY = """context Toy
glossary
  Person: a person.
  Item: a thing.
    n count, m count, note optional count, other optional count, done yes/no
    i is big means i.n > 50
  Log: a line.
    item Item, k count
commands
  act(known item, a count)
"""

    def unshown(self, rules):
        """what is said of the mistakes in `act` with these rules that no test shows, whatever the solver picks: it picks other
        situations with another seed"""
        toy, got = self.TOY + rules, []
        self.assertEqual([f for f in fllc.check_text(toy, light=True).findings if f[0] == 'error'], [])
        for seed in (0, 1, 2):
            z3.set_param('smt.random_seed', seed)
            examples._small.cache_clear()
            try:
                got.append(story.tests_of((toy, None, 'act'))[2])
            finally:
                z3.set_param('smt.random_seed', 0)
        self.assertEqual(got[1:], got[:-1])
        return got[0]

    def test_an_event_that_two_rules_send_in_turn(self):
        """one rule or the other sends it, so what is wrong is which of the two values it has. The search asks for a situation in which the
        two values differ. When they never can, the mistake makes no difference"""
        self.assertEqual(self.unshown("""\
    then when item is big, emits told(item, k = a)  [R1]
    then when not item is big, emits told(item, k = item.m)  [R2]
    then item.done becomes yes  [R3]
"""), [])
        self.assertEqual(self.unshown("""\
    then for every Item i with i is big and i.m > 70: i.done becomes yes; emits told(k = i.m)  [R1]
    then for every Item i with not i is big and i.m > 60: i.done becomes yes; emits told(k = i.m)  [R2]
"""), [])
        self.assertEqual(self.unshown("""\
    then for every Item i with i is big: i.done becomes yes; emits told(k = i.m)  [R1]
    then for every Item i with not i is big: i.done becomes yes; emits told(k = i.m)  [R2]
"""), ['"is big" with ≥ for >'])

    def test_a_difference_that_nobody_sees(self):
        """is no other outcome: what is stored under an empty field, or how the checker calls a new thing. The search asks for one that is seen;
        and when there is none, it does not say that the mistake "says two things at once" """
        self.assertEqual(self.unshown("""\
    refuses item.done as done  [R1]
    then item.other becomes none; create Log new with item, k = a  [R2]
"""), [])
        self.assertEqual(self.unshown("""\
    then when item.n > 5 and a > 5, item.done becomes yes  [R1]
    then when item.n > 5 and a > 5 and item.done, item.note becomes item.other  [R2]
"""), [])
        self.assertEqual(self.unshown("""\
    refuses item.note is given or item.other is given as full  [R0]
    refuses not item.done as open  [R1]
    then item.note becomes item.other  [R2]
    then item.done becomes yes; create Log new with item, k = a  [R3]
    then emits noted(k = item.note)  [R4]
"""), ['R2 forgotten', 'R3 without "item.done becomes yes"'])
        own = story.alone(self.TOY + """\
    refuses item.note is given or item.other is given as full  [R0]
    then emits noted(k = item.note)  [R4]
    then item.note becomes item.other  [R5]
    then when item.n > 5, create Log new with item, k = a  [R6]
""", 'act')
        for old, new, found in (('k = item.note', 'k = item.other', False), ('k = item.note', 'k = item.n', True), ('item.note is given or ', '', True),
                                ('becomes item.other', 'becomes none', False), ('becomes item.other', 'becomes item.n', True),
                                ('when item.n > 5, ', '', True), ('    then when item.n > 5, create Log new with item, k = a  [R6]\n', '', True)):
            shown = [e['about'] for e in searched(own, own.replace(old, new), 'act')[1] if not e['about'].endswith(AT_ODDS)]
            self.assertEqual(bool(shown), found, new)

    def test_a_situation_that_does_not_show_it_after_all(self):
        """a mistake for which a situation was found that does not show it is not given up: it is tried on all examples of the command.
        And "it then says two things at once" is only said when nothing else was found, and when it does"""
        _, own, have, by = making._made(((self.SHOP, None, 'set_price'), False))
        what, bent = by['R4'][0]
        P = next(e[0] for e in have if not making._shows(bent, [e]) and e[1])
        keep = examples.situations, making._at_odds
        try:
            for goals, at_odds, said in ((['made up'], True, ('late', what)), (['made up', 'made up' + AT_ODDS], True, ('late', what)),
                                         (['made up' + AT_ODDS], True, ('slip', what + AT_ODDS)), (['made up' + AT_ODDS], False, ('slip', what)), ([], True, ('slip', what))):
                examples.situations = lambda *_, goals=goals, **__: iter([('set_price', goal, P) for goal in goals])
                making._at_odds = lambda *_, at_odds=at_odds: at_odds
                self.assertEqual(making._search((own, 'set_price', 'R4', [(what, bent)], []))[0][:2], said)
        finally:
            examples.situations, making._at_odds = keep

    def test_what_the_old_spec_says_between_quotes(self):
        """the story takes out five refusals about a text: each needs a world with those five texts in it, though the new spec names none"""
        new = """context Wall
glossary
  Person: a person.
  Note: a note.
    text text, up yes/no
commands
  put(known note)
    refuses note.up as up  [A1]
    then note.up becomes yes  [A2]
"""
        old = new.replace('    then note', ''.join(f'    refuses note.text = "{c}" as no_{c}  [B{n}]\n' for n, c in enumerate('abcde')) + '    then note')
        for order in ((new, old), (old, new), (new, old)):         # (the small world of a spec is kept: not for another spec beside it)
            _, tests, _ = story.tests_of((*order, 'put'), turned=True)
            self.assertEqual({t['given']['Note'][t['when']['inputs']['note']['ref']]['text'] for t in tests if t['about'].startswith('no_')}, set('abcde'))

    def test_a_solver_that_does_not_know(self):
        """is no solver that is sure: the caller hears of it"""
        class Slow:
            said = []

            def __init__(self, limit, facts=()):
                self.facts = facts

            def check(self):
                return self.said.pop(0)

            def reason_unknown(self):
                return 'timeout'

            def model(self):
                return tuple(self.facts)
        keep, examples.Solver = examples.Solver, Slow
        try:
            for said, found, times in (([z3.unknown], None, 1), ([z3.unsat], None, 0), ([z3.sat], ('b', 'f'), 0)):
                Slow.said, unsure = said, []
                self.assertEqual((examples.case(['b'], ['f'], [], unsure), len(unsure)), (found, times))
            Slow.said, unsure = [z3.unknown, z3.sat, z3.unknown, z3.sat], []          # all at once, only the facts, the first wish, the second
            self.assertEqual(examples.case(['b'], ['f'], [['v'], [], ['w']], unsure), ('b', 'f', 'w'))
            Slow.said = [z3.unsat, z3.sat, z3.sat, z3.unsat, z3.sat]                    # the first and the last hold together
            self.assertEqual(examples.case(['b'], ['f'], [['v'], ['w'], ['x']], []), ('b', 'f', 'v', 'x'))
        finally:
            examples.Solver = keep


class Answers(unittest.TestCase):
    """what a spec answers in one situation (examples.py): the tests of a story are written from it, thousands of times"""

    def test_what_an_event_sends(self):
        """all that the spec fixes, and nothing that it leaves open: the box is new, so what it had `since` nobody can say. With
        one thing open the rest is still sent (then each is asked about by itself; else all are proved at once)"""
        sends = 'emits box.placed(id, shelf, weight = weight, size = shelf.size'
        for text in (change(SPEC, [('emits box.placed(id, shelf, weight = weight', sends)]),
                     change(SPEC, [('emits box.placed(id, shelf, weight = weight', sends + ', since = id.since')])):
            self.assertEqual([f for f in fllc.check_text(text, light=True).findings if f[0] == 'error'], [])
            seen = 0
            for e in examples.propose(text, only={'place'}):
                P = e['situation']
                got = examples.outcome(examples.concrete(text, P), P, plain=True, ghosts=False)
                if 'events' in got:
                    seen += 1
                    shelf = P['state']['Shelf'][P['inputs']['shelf']['i']]
                    self.assertEqual(got['events'], [('box.placed', {'id': P['inputs']['id'], 'shelf': P['inputs']['shelf'],
                                                                     'weight': P['inputs']['weight'], 'size': shelf['size']})])
            self.assertTrue(seen)

    def test_an_event_that_may_be_sent(self):
        """whether it is sent hangs on a clerk who is not there: nobody can say (None), whatever one possible case shows"""
        C2 = '    then shelf.keeper becomes clerk                                        [C2]'
        for sends in ('emits rich(shelf)', 'emits rich(shelf, pay = clerk.pay)'):
            text = change(SPEC, [('    requires clerk is none or clerk is known else unknown_clerk            [C1 mandatory]\n', ''),
                                 (C2, f'{C2}\n    then when clerk.pay > 3, {sends}  [C3]')])
            got = {}
            for e in examples.propose(text, only={'keep'}):
                P = e['situation']
                clerk = P['state']['Clerk'][P['inputs']['clerk']['i']]
                got[e['about']] = [examples.outcome(examples.concrete(text, P), P, plain=True, ghosts=g).get('events') for g in (False, True)] \
                    + [P['inputs']['clerk?'] and not clerk['exists'], P['inputs']['shelf'], clerk['pay']]
            self.assertEqual(got['accepted'][:2], [[], []])
            unsure, sure, gone, shelf, pay = got['accepted with C3']
            self.assertTrue(gone)                                                          # a clerk who is not there, with a pay
            self.assertIsNone(unsure)
            self.assertEqual(sure, [('rich', {'shelf': shelf, **({'pay': pay} if 'pay' in sends else {})})])

    def test_proved(self):
        """`proved` is `entails … is True` where the base has a case. Without a case everything is proved, and `entails` says no:
        so `proved` is only asked where a case of the base was found first"""
        x = z3.Int('x')
        for base, c, want in (([x > 0], x >= 0, True), ([x > 0], x > 1, False), ([x > 0], x < 0, False), ([], x == x, True)):
            self.assertIs(examples.proved(base, c), want)
            self.assertIs(examples.entails(base, c) is True, want)
        self.assertIs(examples.proved([x > 0, x < 0], x == 5), True)
        self.assertIs(examples.entails([x > 0, x < 0], x == 5), False)

    def test_a_reason_nobody_can_say(self):
        """whether a shelf that is not there is open, nobody can say: A1 is undecided in every such example, whatever the one
        possible case shows that the answers are read from"""
        there = {True: 0, False: 0}
        for e in examples.propose(SPEC, only={'place'}):
            P = e['situation']
            known = P['state']['Shelf'][P['inputs']['shelf']['i']]['exists']
            got = examples.outcome(examples.concrete(SPEC, P), P, plain=True, ghosts=False)
            there[known] += 1
            self.assertEqual(got['undecided'], [] if known else ['A1'], e['about'])
            if not known:
                self.assertNotIn('A1', got['holds'])
                self.assertNotIn('closed', got['reasons'])
                self.assertIn('unknown_shelf', got['reasons'])
        self.assertGreater(there[False], 1)
        self.assertGreater(there[True], 1)

    def test_an_argument_that_is_empty(self):
        """an event sent with a clerk who was not given: the argument is there, and it is empty"""
        C2 = '    then shelf.keeper becomes clerk                                        [C2]'
        text = change(SPEC, [(C2, f'{C2}\n    then emits kept(shelf, by = clerk)  [C3]')])
        self.assertEqual([f for f in fllc.check_text(text, light=True).findings if f[0] == 'error'], [])
        seen = set()
        for e in examples.propose(text, only={'keep'}):
            P = e['situation']
            got = examples.outcome(examples.concrete(text, P), P, plain=True, ghosts=False)
            if 'events' in got:
                given = P['inputs']['clerk?']
                seen.add(given)
                self.assertEqual(got['events'], [('kept', {'shelf': P['inputs']['shelf'], 'by': P['inputs']['clerk'] if given else None})])
        self.assertIn(False, seen)

    def test_written_out_once(self):
        """a checker keeps what it wrote out for one example: the next example in the same world starts from there"""
        made = examples.propose(SPEC, only={'empty'})
        ch = examples.concrete(SPEC, made[0]['situation'])
        ch.__dict__.pop('grounders', None)
        first = [examples.outcome(ch, e['situation'], plain=True, ghosts=False) for e in made]
        self.assertEqual(len(ch.grounders), 1)
        ground, = ch.grounders.values()
        again = [examples.outcome(examples.concrete(SPEC, e['situation']), e['situation'], plain=True, ghosts=False) for e in made]
        self.assertIs(examples.concrete(SPEC, made[0]['situation']), ch)
        self.assertEqual(list(ch.grounders.values()), [ground])
        strip = lambda got: {k: v for k, v in got.items() if k != 'new'}
        self.assertEqual([strip(g) for g in first], [strip(g) for g in again])
        self.assertTrue(any('after' in g for g in first) and any(g['reasons'] for g in first))
        ch.__dict__.pop('grounders')                           # and without what was kept, the answers are the same
        self.assertEqual([strip(examples.outcome(ch, e['situation'], plain=True, ghosts=False)) for e in made], [strip(g) for g in first])


SHED = """context Shed

glossary
  Box: Something on a shelf.
    size count, open yes/no, slot period, colour optional text
  Tag: What hangs on a box.
    box Box, seen yes/no

commands
  place(new Box id, size)
    then create Box id with size; create Tag new with box = id  [B1]

  grow(known box)
    then box.size becomes box.size + 1  [B2]

  fill(new Box id, slot)
    then create Box id with slot, open = yes, colour = none  [B3]
"""


class Play(unittest.TestCase):
    """the tests of a story, played on a product: the old code fails, code that does what the new spec says passes"""
    def test_docking(self):
        with open(f'{ROOT}/examples/docking.fll') as f:
            old = f.read()
        new, _ = increments.apply(old, increments.load(f'{ROOT}/examples/docking.DOCK-7.fli'))
        tests = story.story(old, new)['tests']
        self.assertGreater(len(tests), 15)
        self.assertEqual([(t['id'], r) for t in tests for r in [play(DocksAfter, t)] if r], [])
        failed = {t['id'] for t in tests if play(Docks, t)}
        self.assertEqual(failed, {t['id'] for t in tests if 'was' in t})
        self.assertEqual({i.split('-')[0] for i in failed}, {'land', 'move'})

    def test_new_things(self):
        """a thing made with `new` is in the test too: a product that forgets it fails, whatever name the right one gives it"""
        class Shop:
            forget = False

            def __init__(self, given, settings):
                self.given, self.events, self.heavy, self.max = given, [], settings['heavy'], settings['max']

            def place(self, id, shelf, weight, flag):
                g, why = self.given, set()
                s = g['Shelf'].get(shelf['ref'])
                why |= {'unknown_shelf'} if s is None else set() if s['open'] else {'closed'}
                why |= {'duplicate_box'} if id['ref'] in g['Box'] else set()
                why |= {'too_heavy'} if weight > self.heavy else set()
                why |= {'full'} if sum(b['shelf'] == shelf and b['status'] == 'placed' for b in g['Box'].values()) >= self.max else set()
                why |= {'forbidden'} if self.actor not in g['Clerk'] else set()
                if not why:
                    g['Box'][id['ref']] = {'shelf': shelf, 'weight': weight, 'status': 'placed', 'since': self.now // 1440}
                    if not self.forget:
                        g['Note']['new1'] = {'box': id, 'kind': self.kind, 'at': self.now // 1440}
                    self.events.append({'event': 'box.placed', 'with': {'id': id, 'shelf': shelf, 'weight': weight}})
                return why
        tests = story.story(SPEC, change(SPEC, [('kind come, at', 'kind go, at')]))['tests']
        make = lambda t, **more: type('S', (Shop,), {'actor': t['actor'], 'now': t['now'], 'kind': 'go', **more})
        self.assertEqual([(t['id'], r) for t in tests for r in [play(make(t), t)] if r], [])
        self.assertTrue(any(play(make(t, forget=True), t) for t in tests))
        self.assertEqual({t['id'] for t in tests if play(make(t, kind='come'), t)}, {t['id'] for t in tests if 'was' in t})

    def test_function_without_inputs(self):
        """what a function without inputs answers is in each test that hangs on it: the product has it from the test, like any other"""
        spec = """context Door

glossary
  Ring: What was heard at the door.
    heard yes/no, said text
    bell_works() gives yes/no
    house_name() gives text

commands
  ring(new Ring id)
    refuses not bell_works() as broken  [D1]
    then create Ring id with said = house_name(), heard = yes  [D2]
"""
        def ring(t, silent=False):
            """a product that asks both functions; silent: it lets a broken bell ring"""
            ask, id = (lambda name: t['functions'][name]['else']), t['when']['inputs']['id']['ref']
            why = {'duplicate_ring'} if id in t['given']['Ring'] else set()
            why |= {'broken'} if not ask('bell_works') and not silent else set()
            if why or 'rejected' in t['then']:
                return why == set(t['then'].get('rejected', []))
            return t['then']['after']['Ring'][id] == {'said': ask('house_name'), 'heard': True}
        tests = story.tests_of((spec, None, 'ring'))[1]
        self.assertTrue(any('rejected' not in t['then'] for t in tests))
        self.assertEqual([t for t in tests if not ring(t)], [])
        self.assertTrue(any(not ring(t, silent=True) for t in tests))

    def test_field_no_rule_sets(self):
        """a field of a new thing that no rule sets is the builder's to choose (G4): the tests say so, under the name of that thing"""
        tests = [t for t in story.tests_of((SHED, None, 'place'))[1] if t['then'].get('accepted')]
        self.assertIn('constructor', {t['when']['inputs']['id']['ref'] for t in tests})
        for t in tests:
            box, (tag,) = t['when']['inputs']['id']['ref'], t['then']['new']
            self.assertEqual(sorted(t['then']['open']), sorted([f'Box {box}.open', f'Box {box}.slot', f'Box {box}.colour', f'Tag {tag}.seen']))
            self.assertEqual({f for things in t['then']['after'].values() for x in things.values() for f in x}, {'size', 'box'})
        self.assertFalse(any(t['then'].get('open') for t in story.tests_of((SHED, None, 'grow'))[1]))      # it makes nothing
        filled = [t['then'] for t in story.tests_of((SHED, None, 'fill'))[1] if t['then'].get('accepted')]
        self.assertEqual({tuple(x.split('.')[1] for x in then['open']) for then in filled}, {('size',)})        # a period and an emptied field are set

    def test_field_no_rule_sets_of_one_person_in_two_kinds(self):
        """one person may be of two kinds: only the field of the kind that no rule sets is free"""
        spec = """context Loans

glossary
  Clerk is a Person: someone who works here.
    name text, active yes/no
  Member is a Person: someone who may lend.
    since count, name text, active yes/no

commands
  hire(new Clerk id, since count, name text)
    refuses id is a Member as member  [H0]
    then create Clerk id with name, active = yes; create Member id with since  [H1]

  join(new Member id, since) by Clerk
    requires id = actor else not_you  [J0]
    then create Member id with since  [J1]
"""
        for cmd in ('hire', 'join'):
            tests = [t for t in story.tests_of((spec, None, cmd))[1] if t['then'].get('accepted')]
            self.assertIn('constructor', {t['when']['inputs']['id']['ref'] for t in tests})
            for t in tests:
                who = t['when']['inputs']['id']['ref']
                self.assertEqual(t['then']['open'], [f'Member {who}.active', f'Member {who}.name'])
                if cmd == 'join':                              # the name changes wherever it stands
                    self.assertTrue(t['actor'] == who and who in t['given']['Clerk'])

    def test_the_answer_of_a_function_gets_the_new_name_too(self):
        spec = """context Bells

glossary
  Bell: What rings.
    loud yes/no
    best() gives Bell

commands
  add(new Bell id)
    requires id = best() else not_best  [A1]
    then create Bell id with loud = yes  [A2]
"""
        tests = [t for t in story.tests_of((spec, None, 'add'))[1] if t['then'].get('accepted')]
        self.assertIn('constructor', {t['when']['inputs']['id']['ref'] for t in tests})
        self.assertEqual([t['id'] for t in tests if t['functions']['best']['else'] != t['when']['inputs']['id']], [])

    def test_an_open_field_is_no_other_answer(self):
        """`was` stands only where the old code fails: not for a period that both leave open, nor for a field that went and was never set"""
        rule, slot = 'then create Box id with size; create Tag new with box = id  [B1]', 'place(new Box id, size'
        shed = change(SHED, [(slot, slot + ', slot'), (rule, rule + '\n    then when size = 1, emits small(id)  [B4]')])       # so size 1 is tried
        later = change(shed, [('emits small(id)  [B4]', 'emits small(id)  [B4]\n    then when size > 3, id.slot becomes slot  [B5]')])
        tests = [t for t in story.tests_of((later, shed, 'place'))[1] if t['then'].get('accepted')]
        self.assertEqual({t['when']['inputs']['size'] > 3 for t in tests}, {True, False})
        self.assertEqual({t['id'] for t in tests if 'was' in t}, {t['id'] for t in tests if t['when']['inputs']['size'] > 3})
        without = change(SHED, [(', colour optional text', ''), (', colour = none', '')])
        self.assertFalse([t for t in story.tests_of((without, SHED, 'place'))[1] if 'was' in t])
        P = {'state': {'Box': [{'exists': False, 'size': 0, 'slot.start': 0, 'slot.end': 0}]}}                 # and one that is open in one half only
        said = lambda after, *free: {'after': after, 'new': [], 'events': [], 'open': list(free)}
        half, none = said({'Box#0.size': 1, 'Box#0.slot.start': 5}, 'Box#0.slot.end'), said({'Box#0.size': 1}, 'Box#0.slot')
        self.assertTrue(situation.as_before(half, none, P) and situation.as_before(none, half, P))
        self.assertFalse(situation.as_before(none, said({'Box#0.size': 1, 'Box#0.slot.start': 5, 'Box#0.slot.end': 6}), P))

    def test_the_new_name_stands_in_the_lists_too(self):
        t = {'id': 'ask-1', 'about': '', 'given': {'Person': {}}, 'actor': 'person2', 'lists': {'admins': ['person1', 'person2']},
             'when': {'command': 'place', 'inputs': {'id': {'ref': 'person1'}}}, 'then': {'accepted': True, 'after': {}, 'events': []}}
        (twin,) = making.trapped([t], fllc.Spec(SHED), 'place')
        self.assertEqual((twin['lists'], twin['actor'], twin['when']['inputs']['id']), ({'admins': ['constructor', 'person2']}, 'person2', {'ref': 'constructor'}))

    def test_empty_text(self):
        """there is one empty text, and it is written as such"""
        old = change(SPEC, [('weight, flag yes/no)', 'weight, flag yes/no, label text, other text)')])
        new = change(old, [('    requires shelf.open else closed', '    refuses label is empty as nolabel  [Z1]\n    requires shelf.open else closed')])
        tests = story.story(old, new)['tests']
        for t in tests:
            self.assertEqual('nolabel' in t['then'].get('rejected', []), t['when']['inputs']['label'] == '', t)
        self.assertTrue(any('was' in t for t in tests))
        tests = story.story(new, old)['tests']                      # only the old one says `is empty`
        for t in tests:
            self.assertEqual('nolabel' in t.get('was', {}).get('rejected', []), t['when']['inputs']['label'] == '', t)

    def test_the_text_without_a_letter_is_empty(self):
        """`x is empty` is true for the text "", also where that text stands in another rule than the one that asks it"""
        old = """context Shelf
uses Kernel.Templates

glossary
  Box: a box on a shelf.
    label text, colour text

commands
  add_box(new Box id, label, colour)
    refuses label is empty as no_label  [B1]
    then create Box id with label, colour  [B2]
  clear(known box)
    refuses box.colour = "" as clear_already  [C1]
    then box.colour becomes ""  [C2]
"""
        new = old + '  name(known box, label)\n    refuses label is empty as no_label  [N1]\n    then box.label becomes label; box.colour becomes ""  [N2]\n'
        sent = [(t['when']['inputs']['label'], 'no_label' in t['then'].get('rejected', [])) for t in story.story(old, new)['tests']]
        self.assertIn(('', True), sent)
        self.assertEqual([s for s in sent if (s[0] == '') != s[1]], [])

    def test_a_text_with_letters_is_not_empty(self):
        """`becomes "fixed"` makes nothing that `is empty` refuses"""
        old = """context Shelf
uses Kernel.Templates

glossary
  Box: a box.
    label text

commands
  add_box(new Box id, label)
    refuses label is empty as no_label  [B1]
    then create Box id with label  [B2]
"""
        self.assertEqual(story.story(old, old + '  fix(known box)\n    then box.label becomes "fixed"  [F1]\n', tests=False)['ask'], [])
        self.assertEqual(len(story.story(old, old + '  fix(known box)\n    then box.label becomes ""  [F1]\n', tests=False)['ask']), 1)

    def test_what_is_not_proved_is_told(self):
        """an invariant that is not proved is not leaned on, and the story says so: a `rebuild` can then be too much"""
        old = """context Yard
uses Kernel.Templates

glossary
  Box: a box.
    a count, b count
    far(n number) gives count

commands
  add_box(new Box id)
    then create Box id with a = 0, b = 0  [A1]
  turn(known box)
    then box.b becomes far(box.a)  [T1]

invariants
  I1 integrity  every Box b: b.b ≤ 10
"""
        more = '\n  up(known box)\n    then box.a becomes box.a + 1  [U1]\n\ninvariants\n'
        told = story.story(old, old.replace('\ninvariants\n', more), tests=False)['doubts']
        self.assertEqual([t.split('. ')[0] for t in told], ['not proved before and after the story: I1 (every Box b: b.b ≤ 10)'])
        proved = old.replace('becomes far(box.a)', 'becomes 3')
        self.assertEqual(story.story(proved, proved.replace('\ninvariants\n', more), tests=False)['doubts'], [])
        told = story.story(proved, old, tests=False)['doubts']
        self.assertEqual([t.split('. ')[0] for t in told], ['not proved after the story: I1 (every Box b: b.b ≤ 10)'])
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('a', old), ('b', old.replace('\ninvariants\n', more))):
                with open(os.path.join(d, name + '.fll'), 'w', encoding='utf-8') as f:
                    f.write(text)
            said = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(story.__file__)), 'story.py'), '--from', os.path.join(d, 'a.fll'), os.path.join(d, 'b.fll')],
                                  capture_output=True, text=True).stdout
            self.assertIn('  - not proved before and after the story: “For every box: that box’s b is at most 10” (I1). `fll check` says why. Nothing here leans on it', ' '.join(said.split('Good to know\n')[1].split()).join(['  ', '']))

    def test_another_text(self):
        old = change(SPEC, [('size count, open', 'name text, size count, open'), ('requires shelf.open else closed', 'requires shelf.name ≠ "attic" else closed')])
        tests = story.story(old, change(old, [('"attic"', '"cellar"')]))['tests']
        seen = set()
        for t in tests:
            shelf = t['given']['Shelf'].get(t['when']['inputs']['shelf']['ref'])
            if shelf:
                seen.add(shelf['name'])
                self.assertEqual('closed' in t['then'].get('rejected', []), shelf['name'] == 'cellar', t)
                if 'was' in t:
                    self.assertEqual('closed' in t['was'].get('rejected', []), shelf['name'] == 'attic', t)
        self.assertLessEqual({'attic', 'cellar'}, seen)

    def test_a_known_thing_that_is_not_sent(self):
        """`known shelf` takes `optional` from the field of the box that is made, so a test can send no shelf at all. What a rule
        says of the fields of nothing is open then, as for a shelf that nobody knows: code leaves such a rule out (loop/CONTRACT.md)"""
        new = change(SPEC, [('shelf Shelf, weight count', 'shelf optional Shelf, weight count')])
        none = [t for t in story.story(SPEC, new)['tests'] if t['when']['command'] == 'place' and t['when']['inputs']['shelf'] is None]
        self.assertTrue(none)
        for t in none:
            self.assertIn('unknown_shelf', t['then']['rejected'], t)
            self.assertNotIn('closed', t['then']['rejected'], t)
            self.assertIn('closed', t['then'].get('or_also', []), t)
        self.assertTrue(any('too_heavy' in t['then']['rejected'] for t in none))     # what does not hang on the shelf stays sure
        new = change(SPEC, [('with box = id, kind come', 'with box = id, clerk = none, kind come'),          # and a person
                            ('box Box, kind come | go, at date', 'box Box, clerk optional Clerk, kind come | go, at date'),
                            ('invariants\n', '  thank(known clerk, known box)\n    refuses not clerk.pay > 0 as unpaid  [T0]\n'
                             '    then create Note new with box = box, clerk = clerk, kind come, at = today  [T1]\n\ninvariants\n')])
        none = [t for t in story.story(SPEC, new)['tests'] if t['when']['command'] == 'thank' and t['when']['inputs']['clerk'] is None]
        self.assertTrue(none)
        for t in none:
            self.assertIn('unknown_clerk', t['then']['rejected'], t)
            self.assertNotIn('unpaid', t['then']['rejected'], t)
            self.assertEqual(t['then'].get('or_also'), ['unpaid'], t)

    def test_was_only_when_the_old_code_fails(self):
        old = change(SPEC, [('then shelf.keeper becomes clerk', 'then when clerk is none, shelf.keeper becomes none  [C3]\n    then when clerk is not none, shelf.keeper becomes clerk')])
        border = [('requires clerk is none or clerk is known else unknown_clerk            [C1 mandatory]',
                   'requires clerk is none or clerk is known else unknown_clerk            [C1 mandatory]\n    requires shelf.size > 0 else tiny  [C4]')]
        for a, b in ((SPEC, old), (old, SPEC)):
            for t in story.story(a, change(b, border))['tests']:
                self.assertEqual('was' in t, 'tiny' in t['then'].get('rejected', []), t)

    def test_order_of_events(self):
        """events have no order: swapping two is no other answer"""
        old = change(SPEC, [('    then emits box.placed', '    then emits box.seen(id)  [Z1]\n    then emits box.placed')])
        lines = [l for l in old.split('\n') if 'emits box.' in l][:2]
        new = change(old, [('\n'.join(lines), '\n'.join(lines[::-1])), (A2, 'requires weight < heavy else too_heavy')])
        tests = story.story(old, new)['tests']
        self.assertEqual({t['when']['inputs']['weight'] for t in tests if 'was' in t}, {20})

    def test_no_reason_from_a_thing_that_is_not_there(self):
        """nobody keeps the shelf of an unknown shelf: the rule does not apply, and a test may not ask for its reason"""
        new = change(SPEC, [('requires shelf.open else closed', 'requires kept(shelf) else closed'),
                            ('size count, open', 'size count, open')])
        new = re.sub(r'(\n  Shelf: [^\n]*\n(?:    [^\n]*\n)+)', r'\1    kept(s Shelf) means s.open and some Clerk c: c = s.keeper\n', new, count=1)
        seen = 0
        for t in story.story(SPEC, new)['tests']:
            why = t['then'].get('rejected', [])
            if 'unknown_shelf' in why:
                seen += 'closed' in t['then'].get('or_also', [])
                self.assertNotIn('closed', why, t)
        self.assertTrue(seen)

    def test_texts(self):
        """a text between quotes is that text in a test, not some text"""
        spec = change(SPEC, [('size count, open', 'name text, size count, open'),
                             ('requires shelf.open else closed', 'requires shelf.name ≠ "attic" else closed')])
        tests = story.story(SPEC, spec)['tests']
        self.assertTrue(any(t['then'].get('rejected') == ['closed'] and t['given']['Shelf'][t['when']['inputs']['shelf']['ref']]['name']
                            == 'attic' for t in tests))


NOTES = """context Test.Notes

glossary
  Note: a line somebody wrote.
    text text, by Person, short yes/no
  Person: somebody who writes.
    name text, motto optional text
    loud(t text) gives text

commands
  write(new Note id, text trimmed cut at 80, by)
    refuses text is empty as no_text [N1]
    refuses some Note n: n.text = text as twice [N2]
    refuses text = "Stop" as stopped [N3]
    then create Note id with text, by, short = (text = "Hi") [N4]

  rename(known person, name text trimmed, motto optional text cut at 3)
    refuses name is empty as no_name [N5]
    then person.name becomes loud(name); person.motto becomes motto [N6]

  point(known note, known by)
    then note.by becomes by [N7]
"""
MADE_UP = NOTES.replace('short = (text = "Hi")', 'short = no')     # a text that is let through is no text of the spec, whichever case the solver finds


class Notes:
    """the commands of NOTES as a programmer could write them; `reads` is what this one does to a text that is sent"""
    trims, cuts, stop = True, True, 'Stop'

    def __init__(self, given, settings):
        self.notes, self.people, self.events = given['Note'], given['Person'], []
        self.loud = lambda t: t                                # (set by the test: a function of the glossary)

    def reads(self, text, trimmed, cut):
        text = text.strip() if trimmed and self.trims else text
        return text[:cut] if cut and self.cuts else text

    def write(self, id, text, by):
        text = self.reads(text, True, 80)
        why = {r for r, no in (('duplicate_note', id['ref'] in self.notes), ('no_text', text == ''), ('stopped', text == self.stop),
                               ('twice', any(n['text'] == text for n in self.notes.values()))) if no}
        if not why:
            self.notes[id['ref']] = {'text': text, 'by': by, 'short': text == 'Hi'}
        return why

    def rename(self, person, name, motto):
        name, motto = self.reads(name, True, None), motto if motto is None else self.reads(motto, False, 3)
        why = {r for r, no in (('unknown_person', person['ref'] not in self.people), ('no_name', name == '')) if no}
        if not why:
            self.people[person['ref']].update(name=self.loud(name), motto=motto)
        return why

    def point(self, note, by):
        why = {r for r, no in (('unknown_note', note['ref'] not in self.notes), ('unknown_by', by['ref'] not in self.people)) if no}
        if not why:
            self.notes[note['ref']]['by'] = by
        return why


class Typed(Notes):
    trims = False


class Whole(Notes):
    cuts = False


class CutFirst(Notes):
    """cut, and only then trimmed"""
    def reads(self, text, trimmed, cut):
        text = text[:cut] if cut else text
        return text.strip() if trimmed else text


class SpacesOnly(Notes):
    """a tab and a line end are white space too"""
    def reads(self, text, trimmed, cut):
        return Notes.reads(self, text.strip(' ') if trimmed else text, False, cut)


class Tidy(Notes):
    """more than the spec says: every run of white space inside the text becomes one space"""
    def reads(self, text, trimmed, cut):
        return Notes.reads(self, ' '.join(text.split()) if trimmed else text, trimmed, cut)


class CutLate(Notes):
    """compared before it is cut"""
    def write(self, id, text, by):
        text = text.strip()
        why = {r for r, no in (('duplicate_note', id['ref'] in self.notes), ('no_text', text == ''), ('stopped', text == 'Stop'),
                               ('twice', any(n['text'] == text for n in self.notes.values()))) if no}
        if not why:
            self.notes[id['ref']] = {'text': text[:80], 'by': by, 'short': text == 'Hi'}
        return why


class Sent(unittest.TestCase):
    """a text that is `trimmed` or `cut at N`: the tests of the command send it as it must not be read"""
    @classmethod
    def setUpClass(cls):
        cls.write = story.tests_of((NOTES, None, 'write'))[1]
        cls.rename = story.tests_of((NOTES, None, 'rename'))[1]
        cls.made_up = story.tests_of((MADE_UP, None, 'write'))[1]

    def twins(self, tests, kind):
        return {t['id']: t for t in tests if t['id'].endswith('-' + kind)}

    def play(self, product, test):
        misread = []

        def made(given, settings):
            p = product(given, settings)
            answers = test.get('functions', {}).get('loud', {'answers': [], 'else': ''})
            p.loud = lambda t: (misread.append(t) if t in test.get('unread', []) else None, next((v for (x,), v in answers['answers'] if x == t), answers['else']))[1]
            return p
        wrong = play(made, test)
        return f'loud(…) was asked about {misread[0]!r}' if misread else wrong

    def test_the_spec_of_this_test_has_no_errors(self):
        self.assertEqual([f for f in fllc.check_text(NOTES).findings if f[0] == 'error'], [])

    def test_one_for_every_answer_that_the_tests_have(self):
        base = {t['id']: t for t in self.write if t['id'].count('-') == 1}
        answer = lambda t: tuple(t['then'].get('rejected', ())) or ('accepted',)
        for kind, fits, never in (('text-spaces', lambda v: v != '', set()), ('text-blank', lambda v: v == '', set()),
                                  ('text-long', lambda v: v != '', {('stopped',)})):                             # no longer text is "Stop"
            twins = self.twins(self.write, kind)
            self.assertTrue(twins, kind)
            of = [base[i[:-len(kind) - 1]] for i in twins]
            self.assertTrue(all(fits(t['when']['inputs']['text']) for t in of), kind)
            self.assertEqual(len({answer(t) for t in of}), len(of), kind)                                          # one each
            self.assertEqual({answer(t) for t in of}, {answer(t) for t in base.values() if fits(t['when']['inputs']['text'])} - never, kind)
            self.assertEqual([answer(t) for t in twins.values()], [answer(t) for t in of], kind)                   # and the answer stays
            first = {}
            for t in base.values():                                                                                # and the first that has it
                if fits(t['when']['inputs']['text']) and answer(t) not in never:
                    first.setdefault(answer(t), t['id'])
            self.assertEqual(sorted(i[:-len(kind) - 1] for i in twins), sorted(first.values()), kind)
        self.assertEqual(len(self.write), len(base) + sum(len(self.twins(self.write, k)) for k in ('id', 'text-spaces', 'text-blank', 'text-long')))
        self.assertEqual(len({t['id'] for t in self.write}), len(self.write))

    def test_what_is_sent_and_what_must_come_of_it(self):
        base = {t['id']: t for t in self.write}
        rest = lambda t: {k: v for k, v in t.items() if k not in ('id', 'about', 'when', 'unread')}
        swap = lambda v, a, b: b if isinstance(v, str) and v == a else [swap(x, a, b) for x in v] if isinstance(v, list) else \
            {k: swap(x, a, b) for k, x in v.items()} if isinstance(v, dict) else v
        made_up = lambda v: bool(re.fullmatch(r'text\d+', v))
        spaces = self.twins(self.write, 'text-spaces')
        for i, t in spaces.items():
            b = base[i[:-len('-text-spaces')]]
            was = b['when']['inputs']['text']
            read = was[:2] + '  ' + was[2:] if made_up(was) else was                                               # two spaces inside a made-up text: they stay
            self.assertEqual(t['when'], {**b['when'], 'inputs': {**b['when']['inputs'], 'text': f' \t{read}\n '}})
            self.assertEqual((rest(t), t['about']), (swap(rest(b), was, read), b['about'] + ', and `text` is sent with white space around it'))
        self.assertIn(' \tStop\n ', [t['when']['inputs']['text'] for t in spaces.values()])
        wide = [t for t in self.twins(self.made_up, 'text-spaces').values() if re.fullmatch(r' \tte  xt\d+\n ', t['when']['inputs']['text'])]
        self.assertTrue(wide)
        for t in wide:
            if t['then'].get('accepted'):
                self.assertEqual([n['text'] for n in t['then']['after']['Note'].values()], [t['when']['inputs']['text'][2:-2]])
        for i, t in self.twins(self.write, 'text-blank').items():
            b = base[i[:-len('-text-blank')]]
            self.assertEqual((b['when']['inputs']['text'], t['when']), ('', {**b['when'], 'inputs': {**b['when']['inputs'], 'text': ' \t\n'}}))
            self.assertEqual((rest(t), t['about']), (rest(b), b['about'] + ', and `text` is sent as white space only'))
        for i, t in self.twins(self.write, 'text-long').items():
            b = base[i[:-len('-text-long')]]
            was, sent = b['when']['inputs']['text'], t['when']['inputs']['text']
            self.assertEqual((sent[:2], sent[-2:], len(sent)), (' \t', '\n ', 86))                               # trimmed first: white space around it too
            read = sent[2:82]
            self.assertTrue(re.fullmatch(r'text\d+x+', read) and sent[82:84] == 'xx', sent)
            self.assertEqual(t['about'], b['about'] + ', and `text` is sent with more than 80 characters')
            self.assertEqual((t['given'], t['when']['inputs']['id']), (swap(b['given'], was, read), b['when']['inputs']['id']))
            if made_up(was):                                                                                       # the same test, of a text of 80
                self.assertEqual((read[:len(was)], t['then']), (was, swap(b['then'], was, read)))
            else:                                                                                                  # the spec's own text: told again with a made-up one
                self.assertEqual((was, t['then'].get('rejected')), ('Hi', b['then'].get('rejected')))
        accepted = next(t for t in self.twins(self.write, 'text-long').values() if t['then'].get('accepted'))
        self.assertEqual([len(n['text']) for n in accepted['then']['after']['Note'].values()], [80])

    def test_a_text_that_the_spec_writes_itself(self):
        """"Stop" with white space around it is "Stop"; no other text can stand for it, so it is not sent longer. Where the answer
        does not hang on that very text ("Hi" a second time), the longer one is a made-up text in its place"""
        stopped = [t for t in self.write if t['then'].get('rejected') == ['stopped']]
        self.assertEqual([t['when']['inputs']['text'] for t in stopped if t['id'].count('-') == 1][:1], ['Stop'])
        self.assertEqual([t['when']['inputs']['text'] for t in stopped if t['id'].endswith('-spaces')], [' \tStop\n '])
        self.assertEqual([t['id'] for t in stopped if t['id'].endswith('-long')], [])
        self.assertTrue(all(t['when']['inputs']['text'].startswith(' \ttext') for t in self.twins(self.write, 'text-long').values()))
        made = making._made(((NOTES, None, 'write'), False))[0]
        P = json.loads(json.dumps(next(e['situation'] for e in made if e['about'].startswith('only twice'))))
        hi = {'el': 'Text', 'i': P['texts']['"Hi"']}                                                               # "Hi" is there, and is sent again
        there = [n for n in P['state']['Note'] if n['exists'] and n['text'] == P['inputs']['text']]
        self.assertTrue(there)
        for n in there:
            n['text'] = hi
        P['inputs']['text'] = hi
        t, _, want = situation._told(NOTES, None, 'write', 'write-9', 'only twice', P)
        self.assertEqual((t['when']['inputs']['text'], t['then'], want), ('Hi', {'rejected': ['twice']}, {'rejected': ['twice']}))
        twins, notes = texts.shaped([(t, P, want)], NOTES, None, 'write')
        self.assertEqual(([x['id'] for x in twins], notes), (['write-9-text-spaces', 'write-9-text-long'], []))
        spaces, long = twins
        self.assertEqual((spaces['when']['inputs']['text'], spaces['given'], spaces['then']), (' \tHi\n ', t['given'], t['then']))
        sent = long['when']['inputs']['text']
        self.assertTrue(re.fullmatch(r' \ttext\d+x+\n ', sent) and len(sent) == 86, sent)
        told = lambda v: sent[2:82] if v == 'Hi' else {k: told(x) for k, x in v.items()} if isinstance(v, dict) else v
        self.assertEqual((long['given'], long['then'], long['about']), (told(t['given']), t['then'], 'only twice, and `text` is sent with more than 80 characters'))
        there[0]['text'] = {'el': 'Text', 'i': P['texts']['"Stop"']}                                             # what hangs on the very text: not told with another
        P['inputs']['text'] = {'el': 'Text', 'i': P['texts']['"Stop"']}
        t, _, want = situation._told(NOTES, None, 'write', 'write-9', 'twice and stopped', P)
        self.assertEqual(sorted(t['then']['rejected']), ['stopped', 'twice'])
        self.assertEqual([x['id'] for x in texts.shaped([(t, P, want)], NOTES, None, 'write')[0]], ['write-9-text-spaces'])

    def test_a_product_that_reads_the_text_as_it_was_typed(self):
        for tests in (self.write, self.rename):
            self.assertEqual([(t['id'], r) for t in tests for r in [self.play(Notes, t)] if r], [])
        failed = lambda product, tests: {t['id'].split('-', 2)[-1] for t in tests if self.play(product, t)}
        self.assertEqual(failed(Typed, self.write), {'text-spaces', 'text-blank', 'text-long'})
        self.assertEqual(failed(Whole, self.write), {'text-long'})
        self.assertEqual(failed(Typed, self.rename), {'name-spaces', 'name-blank'})
        self.assertEqual(failed(Whole, self.rename), {'motto-long'})
        shown = {t['id'] for t in self.write if self.play(Typed, t)}                                              # where it shows: stored, compared, empty
        self.assertTrue({'accepted', 'twice', 'stopped', 'no_text'} <= {(t['then'].get('rejected') or ['accepted'])[0] for t in self.write if t['id'] in shown})
        self.assertEqual(failed(CutFirst, self.write), {'text-long'})                                              # the order of the two
        self.assertEqual(failed(SpacesOnly, self.write), {'text-spaces', 'text-blank', 'text-long'})
        tidied = {t['id'] for t in self.made_up if self.play(Tidy, t)}                                                   # more than the spec says
        inner = {i: t['then'] for i, t in self.twins(self.made_up, 'text-spaces').items() if '  ' in t['when']['inputs']['text'].strip()}
        stored = {i for i, then in inner.items() if then.get('accepted')}                                         # stored with its two spaces
        self.assertTrue(stored and stored <= tidied <= set(inner), (stored, tidied))
        self.assertEqual({tuple(inner[i].get('rejected', ())) for i in tidied - stored} - {('twice',)}, set())     # or compared with them
        late = {t['id'] for t in self.write if self.play(CutLate, t)}                                              # where it is compared, not where it is stored
        self.assertEqual({tuple(t['then'].get('rejected', ())) for t in self.write if t['id'] in late}, {('twice',)})
        self.assertTrue(late and all(i.endswith('-text-long') for i in late))

    def test_each_input_by_its_own_words(self):
        kinds = {t['id'].split('-', 2)[2] for t in self.rename if t['id'].count('-') > 1}
        self.assertEqual(kinds - {'person'}, {'name-spaces', 'name-blank', 'motto-long'})                          # name is not cut, motto is not trimmed
        long = self.twins(self.rename, 'motto-long')
        self.assertTrue(long)
        for t in long.values():                                                                                    # a name of three letters, with more behind it
            sent = t['when']['inputs']['motto']
            self.assertEqual((len(sent), sent[3:]), (5, 'xx'))
            was = {x['id']: x for x in self.rename}[t['id'].removesuffix('-motto-long')]['when']['inputs']            # another text than the name, unless that is the case
            self.assertEqual(sent[:3] == t['when']['inputs']['name'], was['motto'] == was['name'])
            if t['then'].get('accepted'):
                self.assertEqual(self.renamed(t)['motto'], sent[:3])
        point = story.tests_of((NOTES, None, 'point'))[1]                                                          # a command that takes no text
        self.assertEqual([t['id'] for t in point if t['id'].count('-') > 1 and not t['id'].endswith(('-note', '-by'))], [])
        self.assertEqual([(t['id'], r) for t in point for r in [self.play(Notes, t)] if r], [])

    def test_a_text_that_may_be_left_out(self):
        """one that is not sent is not sent with spaces, and not longer"""
        both = NOTES.replace('motto optional text cut at 3', 'motto optional text trimmed cut at 3')
        tests = story.tests_of((both, None, 'rename'))[1]
        base = {t['id']: t for t in tests}
        twins = [t for t in tests if '-motto-' in t['id']]
        self.assertEqual({t['id'].split('-', 2)[2] for t in twins} - {'motto-blank'}, {'motto-spaces', 'motto-long'})
        self.assertTrue(all(isinstance(base[t['id'].rsplit('-', 2)[0]]['when']['inputs']['motto'], str) for t in twins))
        self.assertTrue(any(t['when']['inputs']['motto'] is None for t in tests))
        self.assertEqual([(t['id'], r) for t in tests for r in [self.play(type('Both', (Notes,), {'rename': lambda p, person, name, motto: Notes.rename(
            p, person, name, motto if motto is None else motto.strip())}), t)] if r], [])

    def renamed(self, t):
        """the person of a test of `rename` as it is afterwards: a test tells only what changes, and a case may give it the name it has"""
        who = t['when']['inputs']['person']['ref']
        return {**t['given']['Person'][who], **t['then'].get('after', {}).get('Person', {}).get(who, {})}

    def test_what_a_function_answers_goes_along(self):
        """the function of the glossary is asked of the text as the rules read it; a test of a longer text is the same test of
        another text, so what the function answers for that text is renamed with it"""
        named = [t for t in self.twins(self.rename, 'name-spaces').values() if t['then'].get('accepted')]
        self.assertTrue(named)
        for t in named:
            answers = t['functions']['loud']
            said = next((v for (x,), v in answers['answers'] if x == t['when']['inputs']['name'].strip()), answers['else'])
            self.assertEqual(self.renamed(t)['name'], said)
        cut = NOTES.replace('name text trimmed', 'name text cut at 9')
        tests = story.tests_of((cut, None, 'rename'))[1]
        base = {t['id']: t for t in tests}
        long = [t for t in tests if t['id'].endswith('-name-long') and t['then'].get('accepted')]
        self.assertTrue(long)
        for t in long:
            name, b = t['when']['inputs']['name'], base[t['id'][:-len('-name-long')]]
            self.assertEqual((len(name), name[9:]), (11, 'xx'))
            if not re.fullmatch(r'text\d+', b['when']['inputs']['name']):                                       # the spec's own text: another test
                continue
            swap = lambda v: name[:9] if v == b['when']['inputs']['name'] else [swap(x) for x in v] if isinstance(v, list) else v
            self.assertEqual(t['functions']['loud'], {'answers': swap(b['functions']['loud']['answers']), 'else': swap(b['functions']['loud']['else'])})
            self.assertFalse(any(x == name for (x,), _ in t['functions']['loud']['answers']))                      # nothing is said of the text as it was sent
        sent = lambda i, t: [t['when']['inputs'][i.split('-')[2]]] if i.endswith(('-spaces', '-blank', '-long')) else None
        for tests in (tests, self.write, self.rename):                                                             # and the product may not ask about it
            self.assertEqual({t['id']: t.get('unread') for t in tests}, {t['id']: sent(t['id'], t) for t in tests})
        bare = story.tests_of((NOTES.replace('    loud(t text) gives text\n', '').replace('loud(name)', 'name'), None, 'rename'))[1]
        self.assertTrue(bare and all('unread' not in t for t in bare))                                             # a spec without such a function

    def test_the_code_from_before_the_story(self):
        """`was` on a test that sends such a text: what code that read the text as the spec said before must answer, where that differs"""
        class Forty(Notes):
            def reads(self, text, trimmed, cut):
                return text[:40] if cut == 80 else Notes.reads(self, text, trimmed, cut)

        class AsTyped(Notes):
            def reads(self, text, trimmed, cut):
                return text if cut == 80 else Notes.reads(self, text, trimmed, cut)

        class NotCut(Notes):
            def reads(self, text, trimmed, cut):
                return text.strip() if cut == 80 else Notes.reads(self, text, trimmed, cut)
        for before, product, differ in (('text', AsTyped, {'text-spaces', 'text-blank', 'text-long'}), ('text trimmed', NotCut, {'text-long'}),
                                        ('text cut at 40', Forty, {'text-spaces', 'text-blank', 'text-long'})):
            s = story.story(NOTES.replace('text trimmed cut at 80', before), NOTES)
            self.assertEqual(({c: d['do'] for c, d in s['commands'].items()}, s['commands']['write']['why'], s['unshown']),
                             ({'write': 'rebuild', 'rename': 'keep', 'point': 'keep'}, ['its inputs are not what they were'], []), before)
            was = {t['id'] for t in s['tests'] if 'was' in t}
            self.assertEqual({t['id'] for t in s['tests'] if self.play(product, t)}, was, before)                  # the old code fails just those
            self.assertEqual({i.split('-', 2)[2] for i in was}, differ, before)
            self.assertEqual([(t['id'], r) for t in s['tests'] for r in [self.play(Notes, t)] if r], [], before)
        same = story.story(NOTES.replace('refuses text = "Stop" as stopped', 'refuses text = "Stop" as halt'), NOTES)   # read as before: as its test without
        by = {t['id']: t for t in same['tests']}
        for i, t in by.items():
            if i.count('-') > 1 and not i.endswith('-id'):
                self.assertEqual(t.get('was'), by[i.rsplit('-', 2)[0]].get('was'), i)
        self.assertTrue(any('was' in t for i, t in by.items() if i.endswith('-spaces')))

    def test_the_code_from_before_read_another_text(self):
        """a test sends a text as the spec reads it now. Code that cut it shorter read another one: `was` says what that did"""
        notes = MADE_UP.replace('"Stop"', '"No"')

        class Three(Notes):
            stop = 'No'

            def reads(self, text, trimmed, cut):
                return text[:3] if cut == 80 else Notes.reads(self, text, trimmed, cut)
        s = story.story(notes.replace('text trimmed cut at 80', 'text cut at 3'), notes)
        was = {t['id'] for t in s['tests'] if 'was' in t}
        self.assertEqual({t['id'] for t in s['tests'] if self.play(Three, t)}, was)
        self.assertTrue({'write-1', 'write-1-id'} <= was, was)                                                     # the plain test of a text of five letters
        self.assertFalse([t['id'] for t in s['tests'] if 'new_situation' in t])
        self.assertEqual([(t['id'], r) for t in s['tests'] for r in [self.play(type('Now', (Notes,), {'stop': 'No'}), t)] if r], [])
        test = lambda text, **given: {'given': given, 'when': {'command': 'write', 'inputs': {'text': text, 'by': {'ref': 'te'}}}, 'then': {'accepted': True}, 'was': {'accepted': True}}
        told = lambda t, new, old, before='a spec': texts.before_it(t, None, None, before, 'write', {'text': ({'k': 'text', **new}, None)},
                                                                    {'text': ({'k': 'text', **old}, None)}, {'Hi', 'Hit'})
        bare = lambda t: {k: v for k, v in t.items() if k != 'was'}
        for t, new, old in ((test('Hit'), {'cut': 80}, {'cut': 2}),                                                 # it read a text of the spec,
                            (test('text2', Note={'n': {'text': 'te'}}), {'cut': 80}, {'cut': 2}),                   # another text of the test,
                            (test(' \t'), {}, {'trimmed': True})):                                                # the empty text: not told here
            self.assertEqual(told(t, new, old), {**bare(t), 'new_situation': True}, t)
        self.assertEqual(told(test('Hit'), {'cut': 80}, {'cut': 2}, before=None), bare(test('Hit')))               # no spec from before
        alone = {'given': {}, 'when': {'command': 'write', 'inputs': {'text': 'text2'}}, 'then': {'accepted': True}}
        for t in (dict(alone, given={'Note': {'n': {'text': 'te'}}}), dict(alone, then={'accepted': True, 'after': {'Note': {'n': {'text': 'te'}}}}),    # wherever it stands
                  dict(alone, functions={'loud': {'answers': [[['te'], 'x']], 'else': 'y'}}), dict(alone, functions={'loud': {'answers': [], 'else': 'te'}}),
                  dict(alone, when={'command': 'write', 'inputs': {'text': 'text2', 'name': 'te'}})):
            self.assertEqual(told(t, {'cut': 80}, {'cut': 2}), {**t, 'new_situation': True}, t)
        with self.assertRaises(TypeError):                                                                         # nowhere: it is played (on no situation, here)
            told(alone, {'cut': 80}, {'cut': 2})

    def test_another_text(self):
        P = {'sizes': {'Text': 2, 'Note': 1}, 'inputs': {'text': {'el': 'Text', 'i': 1}, 'by': {'el': 'Person', 'i': 0}},
             'opaque': {'empty': {'entries': [[[{'el': 'Text', 'i': 0}], True]], 'else': True}, 'loud': {'entries': [], 'else': {'el': 'Text', 'i': 0}}}}
        Q = texts.other_text(P, 'text')
        self.assertEqual((Q['sizes'], Q['inputs']), ({'Text': 3, 'Note': 1}, {'text': {'el': 'Text', 'i': 2}, 'by': {'el': 'Person', 'i': 0}}))
        self.assertEqual(Q['opaque']['empty']['entries'][-1], [[{'el': 'Text', 'i': 2}], False])                   # not empty, whatever the others are
        self.assertEqual((P['sizes']['Text'], P['inputs']['text']['i'], len(P['opaque']['empty']['entries'])), (2, 1, 1))     # the situation itself is left
        del P['opaque']['empty']
        self.assertEqual(texts.other_text(P, 'text')['opaque'], {'loud': {'entries': [], 'else': {'el': 'Text', 'i': 0}}})
        P['inputs'].update({'motto': {'el': 'Text', 'i': 0}, 'motto?': False})                                     # one that was left out is given
        self.assertEqual(texts.other_text(P, 'motto')['inputs'], {**P['inputs'], 'motto': {'el': 'Text', 'i': 2}, 'motto?': True})
        self.assertEqual(texts.other_text(P, 'text')['inputs'], {**P['inputs'], 'text': {'el': 'Text', 'i': 2}})

    def test_a_new_text_in_the_place_of_one(self):
        P = {'sizes': {'Text': 2, 'Note': 2}, 'inputs': {'text': {'el': 'Text', 'i': 0}, 'other': {'el': 'Text', 'i': 1}, 'by': {'el': 'Person', 'i': 0}},
             'state': {'Note': [{'exists': True, 'text': {'el': 'Text', 'i': 0}}, {'exists': True, 'text': {'el': 'Text', 'i': 1}}]},
             'opaque': {'empty': {'entries': [[[{'el': 'Text', 'i': 0}], False]], 'else': True},
                        'alike': {'entries': [[[{'el': 'Text', 'i': 0}, {'el': 'Text', 'i': 1}], True]], 'else': False},
                        'loud': {'entries': [[[{'el': 'Text', 'i': 1}], {'el': 'Text', 'i': 0}], [[{'el': 'Text', 'i': 0}], {'el': 'Text', 'i': 0}]],
                                 'else': {'el': 'Text', 'i': 0}}}, 'texts': {'"Hi"': 0}}
        Q = texts.new_text(P, 'text')
        new = {'el': 'Text', 'i': 2}
        self.assertEqual((Q['sizes'], Q['inputs'], Q['texts']), ({'Text': 3, 'Note': 2}, {'text': new, 'other': {'el': 'Text', 'i': 1}, 'by': {'el': 'Person', 'i': 0}}, {'"Hi"': 0}))
        self.assertEqual(Q['state'], {'Note': [{'exists': True, 'text': new}, {'exists': True, 'text': {'el': 'Text', 'i': 1}}]})   # wherever it stood
        self.assertEqual(Q['opaque'], {'empty': {'entries': [[[{'el': 'Text', 'i': 0}], False], [[new], False]], 'else': True},     # asked the same of it
                                       'alike': {'entries': [[[{'el': 'Text', 'i': 0}, {'el': 'Text', 'i': 1}], True], [[new, {'el': 'Text', 'i': 1}], True]], 'else': False},
                                       'loud': {'entries': [[[{'el': 'Text', 'i': 0}], {'el': 'Text', 'i': 0}], [[{'el': 'Text', 'i': 1}], new], [[new], new]],
                                                'else': new}})                                                     # an answer goes along, and no question has two
        self.assertEqual((P['sizes']['Text'], P['inputs']['text'], len(P['opaque']['empty']['entries'])), (2, {'el': 'Text', 'i': 0}, 1))

    def test_a_made_up_text_under_another_name(self):
        t = {'id': 'x-1', 'given': {'Note': {'note1': {'text': 'text1'}, 'note2': {'text': 'text2'}, 'note3': {'text': 'Hi'}}},
             'functions': {'loud': {'answers': [[['text1'], 'text2']], 'else': 'text1'}},
             'when': {'command': 'write', 'inputs': {'text': 'text1', 'by': {'ref': 'text1'}}}, 'then': {'after': {'Note': {'note4': {'text': 'text1'}}}}}
        got = texts.retold(t, 'text1', 'other', {'Hi'})
        self.assertEqual(got, {'id': 'x-1', 'given': {'Note': {'note1': {'text': 'other'}, 'note2': {'text': 'text2'}, 'note3': {'text': 'Hi'}}},
                               'functions': {'loud': {'answers': [[['other'], 'text2']], 'else': 'other'}},
                               'when': {'command': 'write', 'inputs': {'text': 'other', 'by': {'ref': 'other'}}}, 'then': {'after': {'Note': {'note4': {'text': 'other'}}}}})
        self.assertEqual(t['when']['inputs']['text'], 'text1')                                                     # the test itself is left
        self.assertIsNone(texts.retold(t, 'text1', 'text2', {'Hi'}))                                              # two texts stay two
        self.assertIsNone(texts.retold(t, 'text1', 'Hi', {'Hi'}))
        self.assertIsNone(texts.retold(t, 'text1', 'Stop', {'Hi', 'Stop'}))                                       # a text of the spec that is not in the test
        self.assertIsNone(texts.retold(dict(t, when={'command': 'write', 'inputs': {'text': 'Hi'}}), 'Hi', 'other', {'Hi'}))    # the spec's own text
        self.assertIsNone(texts.retold(t, 'text1', 'other', {'Hi', 'text1'}))                                     # also when it looks made up
        self.assertIsNone(texts.retold(dict(t, when={'command': 'write', 'inputs': {'text': 'word'}}), 'word', 'other', set()))
        self.assertEqual(texts.retold(dict(t, when={'command': 'write', 'inputs': {'text': 'some text 3'}}), 'some text 3', 'o', set())['when']['inputs'], {'text': 'o'})
        short = lambda size, **more: texts.of_length(t, 'text', size, {'Hi'}, **more)
        self.assertEqual([short(n)['when']['inputs']['text'] for n in (1, 4, 5, 6, 9)], ['1', 'ext1', 'text1', 'text1x', 'text1xxxx'])   # its end: text1 and text2 stay two
        self.assertEqual([short(n, most=True)['when']['inputs']['text'] for n in (1, 4, 5, 6, 9)], ['1', 'ext1', 'text1', 'text1', 'text1'])
        self.assertIs(short(5), t)
        self.assertIsNone(texts.of_length(dict(t, given={'Note': {'n': {'text': 'ext1'}}}), 'text', 4, set()))

    def test_a_test_that_can_be_sent(self):
        types = {'text': ({'k': 'text', 'trimmed': True, 'cut': 4}, None), 'name': ({'k': 'text', 'trimmed': True}, None),
                 'motto': ({'k': 'text', 'opt': True, 'cut': 3}, None), 'plain': ({'k': 'text'}, None), 'by': ({'k': 'ref', 'T': 'Person'}, None)}
        test = lambda **inputs: {'given': {}, 'when': {'command': 'c', 'inputs': inputs}, 'then': {'accepted': True}}
        sent = lambda **inputs: (lambda t: t and t['when']['inputs'])(texts.sendable(test(**inputs), types, {'Hi', 'Stop it', 'Hi ', ' '}))
        self.assertEqual(sent(text='text2', name='text3', motto=None, plain=' as typed ', by={'ref': 'p'}),
                         {'text': 'ext2', 'name': 'text3', 'motto': None, 'plain': ' as typed ', 'by': {'ref': 'p'}})
        self.assertEqual(sent(text='text', name='', motto='text12', plain=''), {'text': 'text', 'name': '', 'motto': 't12', 'plain': ''})   # 4 fits in 4
        self.assertEqual(sent(text='text1', name='text1', motto='text1'), {'text': 'xt1', 'name': 'xt1', 'motto': 'xt1'})                   # one text, the shortest cut
        self.assertEqual(sent(text='Hi', name='Hi', motto='Hi'), {'text': 'Hi', 'name': 'Hi', 'motto': 'Hi'})
        for inputs in ({'text': 'Stop it'}, {'name': 'Hi '}, {'name': ' '}, {'text': 'Hi '}, {'name': 'text1\t'}, {'motto': 'Stop it'}):   # never read as that
            self.assertIsNone(sent(**inputs), inputs)
        self.assertEqual(sent(motto='Hi ', plain='Hi '), {'motto': 'Hi ', 'plain': 'Hi '})                                                  # not trimmed: as it is

    def test_two_texts_that_are_cut(self):
        """the longer text for one input is not sent as the other one too: that one would be cut shorter"""
        pair = """context Test.Pair

glossary
  Person: somebody who writes.
    name text, motto text

commands
  pair(known person, a text cut at 5, b text cut at 7)
    refuses a = b as same [P1]
    then person.name becomes a; person.motto becomes b [P2]
"""
        class Pairs:
            def __init__(self, given, settings):
                self.people, self.events = given['Person'], []

            def pair(self, person, a, b):
                a, b = a[:5], b[:7]
                why = {r for r, no in (('unknown_person', person['ref'] not in self.people), ('same', a == b)) if no}
                if not why:
                    self.people[person['ref']].update(name=a, motto=b)
                return why
        self.assertEqual([f for f in fllc.check_text(pair).findings if f[0] == 'error'], [])
        _, tests, slip = story.tests_of((pair, None, 'pair'))
        self.assertEqual([(t['id'], r) for t in tests for r in [play(Pairs, t)] if r], [])
        kinds = lambda of: {t['id'].split('-', 2)[2] for t in of if t['id'].count('-') > 1} - {'person'}
        self.assertEqual((kinds(tests), slip), ({'a-long', 'b-long'}, []))
        for t in tests:
            a, b = t['when']['inputs']['a'], t['when']['inputs']['b']
            self.assertTrue(len(a) <= 5 or t['id'].endswith('-a-long'), t['id'])
            self.assertTrue(len(b) <= 7 or t['id'].endswith('-b-long'), t['id'])
        same = [t for t in tests if t['then'].get('rejected') == ['same']]                                         # one text for both: a longer one only where
        self.assertEqual(kinds(same), {'a-long'}, [t['id'] for t in same])                                         # the other still reads it whole
        t, = [t for t in same if t['id'].endswith('-a-long')]
        self.assertEqual((len(t['when']['inputs']['a']), len(t['when']['inputs']['b']), t['when']['inputs']['a'][:5]), (7, 5, t['when']['inputs']['b']))

    def test_two_texts_and_one_of_them_with_two_spaces(self):
        """one text for two inputs: two spaces more inside it would make it too long for the other one, so it is sent without them. And
        no text gets longer than its own cut by them"""
        same = """context Test.Same

glossary
  Room: a room.
    name text, tag text

commands
  rename(known room, name text trimmed, tag text cut at 5)
    refuses name = tag as same [T1]
    then room.name becomes name; room.tag becomes tag [T2]
"""
        class Rooms:
            reads, compares = staticmethod(str.strip), staticmethod(str.strip)

            def __init__(self, given, settings):
                self.rooms, self.events = given['Room'], []

            def rename(self, room, name, tag):
                tag = tag[:5]
                why = {r for r, no in (('unknown_room', room['ref'] not in self.rooms), ('same', self.compares(name) == tag)) if no}
                if not why:
                    self.rooms[room['ref']].update(name=self.reads(name), tag=tag)
                return why
        self.assertEqual([f for f in fllc.check_text(same).findings if f[0] == 'error'], [])
        tests = story.tests_of((same, None, 'rename'))[1]
        self.assertEqual([(t['id'], r) for t in tests for r in [play(Rooms, t)] if r], [])
        answer = lambda t: tuple(t['then'].get('rejected', ())) or ('accepted',)
        spaces = {answer(t): t['when']['inputs'] for t in tests if t['id'].endswith('-name-spaces')}
        self.assertEqual(set(spaces), {answer(t) for t in tests if t['when']['inputs']['name'] != ''})              # one for every answer
        self.assertEqual(spaces[('same',)]['name'], f' \t{spaces[("same",)]["tag"]}\n ')                            # without the two spaces
        self.assertIn('  ', spaces[('accepted',)]['name'].strip())                                                 # with them
        typed = type('Compares', (Rooms,), {'compares': staticmethod(str)})                                        # stores it trimmed, compares it as it was typed
        self.assertEqual({answer(t) for t in tests if play(typed, t)}, {a for a in spaces if 'same' in a})
        for cut, inside in ((6, False), (7, True), (8, True)):                                                     # "text1" and two spaces are 7 characters
            tests = story.tests_of((MADE_UP.replace('cut at 80', f'cut at {cut}'), None, 'write'))[1]
            self.assertEqual([(t['id'], r) for t in tests for r in [self.play(type('Short', (Notes,), {'reads': lambda self, text, trimmed, cuts, n=cut: text.strip()[:n]}), t)] if r], [])
            sent = [t['when']['inputs']['text'].strip() for t in self.twins(tests, 'text-spaces').values()]
            self.assertTrue(sent and all(len(v) <= cut for v in sent), sent)
            self.assertEqual(any('  ' in v for v in sent), inside, sent)

    def test_a_text_that_no_test_gives(self):
        """a text that may be left out, and that no rule reads: one test gives it, so that it can be sent as it must not be read"""
        todo = """context Test.Todo

glossary
  Todo: something to do.
    title text, note optional text, done yes/no

commands
  add(new Todo id, title text trimmed cut at 80, note optional text trimmed cut at 200)
    refuses title is empty as no_title [T1]
    then create Todo id with title, note, done = no [T2]
"""
        class Todos:
            trims = True

            def __init__(self, given, settings):
                self.todos, self.events = given['Todo'], []

            def add(self, id, title, note):
                title, note = title.strip()[:80], note if note is None or not self.trims else note.strip()[:200]
                why = {r for r, no in (('duplicate_todo', id['ref'] in self.todos), ('no_title', title == '')) if no}
                if not why:
                    self.todos[id['ref']] = {'title': title, 'note': note, 'done': False}
                return why
        _, tests, slip = story.tests_of((todo, None, 'add'))
        given = [t for t in tests if t['id'].endswith('-note-given')]
        self.assertEqual((len(given), slip), (1, []))
        t, = given
        base = next(b for b in tests if b['id'] == t['id'][:-len('-note-given')])
        note = t['when']['inputs']['note']
        self.assertEqual((base['when']['inputs']['note'], base['then'].get('accepted'), t['about']), (None, True, base['about'] + ', and `note` is given'))
        self.assertTrue(re.fullmatch(r'text\d+', note) and note != t['when']['inputs']['title'], note)
        self.assertEqual([x['note'] for x in t['then']['after']['Todo'].values()], [note])
        self.assertEqual({x['id'][len(t['id']) + 1:] for x in tests if x['id'].startswith(t['id'] + '-')}, {'note-spaces', 'note-long'})
        self.assertEqual([(x['id'], r) for x in tests for r in [play(Todos, x)] if r], [])
        self.assertEqual({x['id'][len(t['id']) + 1:] for x in tests if play(type('AsTyped', (Todos,), {'trims': False}), x)}, {'note-spaces', 'note-long'})
        self.assertEqual(sum(isinstance(x['when']['inputs']['note'], str) for x in tests), 3)                      # the others leave it out
        cut = todo.replace('note optional text trimmed cut at 200', 'note optional text cut at 200')              # cut only: given too
        self.assertEqual([x['id'].split('-', 2)[2] for x in story.tests_of((cut, None, 'add'))[1] if '-note-' in x['id']], ['note-given', 'note-given-note-long'])
        for was in ('note optional text', 'note optional text trimmed cut at 200'):                                # with a note it was refused before the story
            old = todo.replace('note optional text trimmed cut at 200', was).replace('    then create', '    refuses note is given as no_notes [T3]\n    then create')
            job = (todo, old, 'add')
            made = [e for e in making._made((job, False))[0] if not e['situation']['inputs']['note?']]
            made.sort(key=lambda e: e['about'].startswith('accepted'))                                              # what is let through comes last
            self.assertTrue(len(made) > 1 and not made[0]['about'].startswith('accepted'), [e['about'] for e in made])
            tests = {x['id'].split('-', 2)[2]: x for x in making._tests((job, made, False))[0] if '-note-' in x['id']}
            self.assertEqual(set(tests), {'note-given', 'note-given-note-spaces', 'note-given-note-long'})
            for x in tests.values():
                self.assertEqual((x['then'].get('accepted'), x['was']), (True, {'rejected': ['no_notes']}), (was, x['id']))

    def test_what_the_tests_do_not_show(self):
        """said with the mistakes that no test shows: a cut so long that no test sends more, and a test that had to be left out"""
        huge = NOTES.replace('cut at 80', 'cut at 99999999999999999999')
        self.assertEqual([f for f in fllc.check_text(huge, light=True).findings if f[0] == 'error'], [])
        _, tests, slip = story.tests_of((huge, None, 'write'))
        self.assertEqual(slip, ['`text` not cut at 99999999999999999999 (no test sends a text that long)'])
        self.assertEqual({t['id'].split('-', 2)[2] for t in tests if t['id'].count('-') > 1}, {'id', 'text-spaces', 'text-blank'})
        self.assertEqual(story.tests_of((NOTES.replace('cut at 80', f'cut at {texts.LONGEST}'), None, 'write'))[2], [])
        self.assertEqual(story.tests_of((NOTES.replace('cut at 80', f'cut at {texts.LONGEST + 1}'), None, 'write'))[2],
                         [f'`text` not cut at {texts.LONGEST + 1} (no test sends a text that long)'])
        made, texts.retold = texts.retold, lambda *a: None                                                          # no text can be told as another
        try:
            slip = story.tests_of((NOTES, None, 'write'))[2]
            _, tests, short = story.tests_of((MADE_UP.replace('cut at 80', 'cut at 4'), None, 'write'))
        finally:
            texts.retold = made
        self.assertEqual(slip, ['`text` not cut at 80 (no test sends a longer text)'])
        out = [re.fullmatch(r'(write-\d+) \(.+\) is left out: it sends "text\d+", and `text trimmed cut at 4` is never read as that', line) for line in short]
        self.assertTrue(out and all(out), short)                                                                   # every test with a made-up text of 5
        gone = {m.group(1) for m in out}
        self.assertFalse([t['id'] for t in tests if t['id'].split('-')[1] in {i.split('-')[1] for i in gone}])
        self.assertTrue(all(t['when']['inputs']['text'].strip() in ('', 'Hi', 'Stop', 'Stopxx') for t in tests))  # the others are there
        long, = [t for t in tests if t['id'].endswith('-text-long')]                                               # "Stop" is 4 long: sent with more behind it
        self.assertEqual((long['when']['inputs']['text'], long['then']), (' \tStopxx\n ', {'rejected': ['stopped']}))

    def test_a_text_that_is_never_read(self):
        """a text between quotes that a trimmed or cut text can never be is no example: no test sends it, and none is left out"""
        short = NOTES.replace('cut at 80', 'cut at 1').replace('"Stop"', '"S"')                                   # "Hi" is never what is left of it
        self.assertEqual([f for f in fllc.check_text(short).findings if f[0] == 'error'], [])
        _, tests, slip = story.tests_of((short, None, 'write'))
        self.assertEqual(slip, [])
        answers = {tuple(t['then'].get('rejected', ())) or ('accepted',) for t in tests}
        self.assertTrue({('accepted',), ('duplicate_note',), ('twice',), ('no_text',), ('stopped',)} <= answers, answers)
        self.assertFalse([t['id'] for t in tests if 'Hi' in t['when']['inputs']['text']])
        self.assertTrue(all(len(t['when']['inputs']['text']) <= 1 for t in tests if t['id'].count('-') == 1))
        class One(Notes):
            def write(self, id, text, by):
                text = text.strip()[:1]
                why = {r for r, no in (('duplicate_note', id['ref'] in self.notes), ('no_text', text == ''), ('stopped', text == 'S'),
                                       ('twice', any(n['text'] == text for n in self.notes.values()))) if no}
                if not why:
                    self.notes[id['ref']] = {'text': text, 'by': by, 'short': False}
                return why
        self.assertEqual([(t['id'], r) for t in tests for r in [self.play(One, t)] if r], [])

    def test_only_the_tests_that_look_for_another_answer(self):
        """asked for those alone (a command that is kept, with another number in a setting), no text is sent anew"""
        turned = story.tests_of((NOTES, NOTES.replace('as twice', 'as again'), 'write'), turned=True)[1]
        self.assertEqual([t['id'] for t in turned if t['id'].count('-') > 1], [])


# ---------------------------------------------------------------- every bent rule: is `keep` true?
def bent(job):
    path, name, old, new = job
    try:
        found = [m for lv, _, m in fllc.check_text(new).findings if lv == 'error' and 'reject' not in m]
    except (fllc.SpecError, fllc.z3.Z3Exception):
        return None
    if any('cannot' in m or 'unknown' in m for m in found):
        return None
    invs = {m.split(' ')[0] for m in found} & {i['id'] for i in fllc.Spec(new).invariants}
    same.KEPT[(old, path)] = []                                # as in test_same.py: nothing is known about the bent version
    same.KEPT[(new, path)] = [('warn', 'P3', f'{i} not proved') for i in invs]
    same.KEPT[(new, path, *sorted(invs))] = []
    s = story.story(old, new, path, tests=False)
    if 'errors' in s:
        return None
    out = []
    for c, d in s['commands'].items():
        if d['do'] == 'keep' and not d.get('tests'):
            out += [f'{os.path.basename(path)}: {name}: {c} is kept: {t["when"]} was {t["was"]}, is {t["then"]}'
                    for t in story.tests_of((new, old, c), turned=True)[1] if 'was' in t]
    return out


def wrongly_kept(paths):
    jobs = []
    for p in paths:
        text = fllc.read_spec(p)
        jobs += [(p, n, text, m) for n, m in scorecard.mutants(text) + scorecard.other_mutants(text)]
    with multiprocessing.Pool(4) as pool:
        got = pool.map(bent, jobs, chunksize=1)
    print(f'{sum(g is not None for g in got)} of {len(jobs)} bent specs could be compared')
    return [t for g in got if g for t in g]


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].endswith('.fll'):
        left = wrongly_kept(sys.argv[1:])
        print('\n'.join(left) or 'no command that answers otherwise was kept')
        sys.exit(1 if left else 0)
    unittest.main()
