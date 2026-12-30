#!/usr/bin/env python3
"""same.py: a tidied-up spec is proved the same, and a spec that behaves differently never is. Run: python3 test_same.py
(about a minute). `python3 test_same.py spec.fll …` bends every rule of these specs instead and lists what was not noticed."""
import multiprocessing, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, same, scorecard

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')

SPEC = '''context Shop

glossary
  Person: a person.
  Clerk is a Person: someone who works in the shop.
    pay count
  Shelf: a place for boxes.
    size count, open yes/no, keeper optional Clerk
    s is roomy means s.size ≥ 10
  Box: what stands on a shelf.
    shelf Shelf, weight count, status waiting | placed | gone, since date
  Note: a line in the diary.
    box Box, kind come | go, at date

settings
  max 3, heavy 20

commands
  place(new Box id, known shelf, weight, flag yes/no) by Clerk
    requires shelf.open else closed                                        [A1]
    requires weight ≤ heavy else too_heavy                                 [A2]
    refuses count of (Box b: b.shelf = shelf and b.status is placed) ≥ max as full  [A3 integrity]
    then create Box id with shelf, weight, status placed, since = today    [A4]
    then create Note new with box = id, kind come, at = today              [A5]
    then emits box.placed(id, shelf, weight = weight)                      [A6]

  empty(known shelf) by Clerk
    requires shelf.keeper is none or shelf.keeper = actor else not_yours   [B1]
    then for every Box b with b.shelf = shelf and b.status is placed: b.status becomes gone; emits box.gone(b)  [B2]
    then shelf.open becomes no; shelf.keeper becomes none                  [B3]

  keep(known shelf, clerk optional Clerk)
    requires clerk is none or clerk is known else unknown_clerk            [C1 mandatory]
    then shelf.keeper becomes clerk                                        [C2]

invariants
  I1 integrity  every Shelf s: count of (Box b: b.shelf = s and b.status is placed) ≤ max
  I2 integrity  every placed Box b: b.weight ≥ 0

axioms
  X1 business  A clerk sees which shelf is roomy.

queries
  room() gives every Shelf s with s is roomy
'''

# what may change without anyone noticing: (name, [(old text, new text), …])
SAME = {
    'ids, order and layout': [('[A1]', '[Z9]'), ('    requires weight ≤ heavy else too_heavy                                 [A2]\n', ''),
                              ('    then create Note new', '    refuses weight > heavy as too_heavy  [A2]\n    then create Note new')],
    'a rule turned around': [('requires shelf.keeper is none or shelf.keeper = actor', 'requires shelf.keeper = actor if shelf.keeper is not none')],
    'one rule split in two': [('requires clerk is none or clerk is known else unknown_clerk            [C1 mandatory]',
                               'refuses clerk is given and clerk is not known as unknown_clerk  [C1 mandatory]\n'
                               '    refuses clerk is not none and not clerk is known as unknown_clerk  [C3 mandatory]')],
    'two effects in one rule': [('  [A4]\n    then create Note', ';\n      create Note')],
    'one new thing in two rules that never both apply': [
        ('then create Note new with box = id, kind come, at = today              [A5]',
         'then when flag, create Note new with box = id, kind come, at = today  [A5]\n'
         '    then when not flag, create Note new with box = id, kind come, at = today  [A7]')],
    'one change in two rules': [('then shelf.keeper becomes clerk                                        [C2]',
                                 'then when clerk is none, shelf.keeper becomes none  [C2]\n'
                                 '    then when clerk is not none, shelf.keeper becomes clerk  [C3]')],
    'a count in other words': [('refuses count of (Box b: b.shelf = shelf and b.status is placed) ≥ max',
                                'refuses count of (placed Box x: x has same shelf) ≥ max')],
    'a word of the glossary for a condition': [
        ('    s is roomy', '    s is shut means not s.open\n    s is roomy'), ('requires shelf.open else', 'refuses shelf is shut as'),
    ],
    'a guarantee that follows is dropped': [('  I2 integrity  every placed Box b: b.weight ≥ 0\n', '')],
    'a definition in other words': [('means s.size ≥ 10', 'means not s.size < 10')],
    'the name of a thing in `for every`': [
        ('for every Box b with b.shelf = shelf and b.status is placed: b.status becomes gone; emits box.gone(b)',
         'for every Box x with x.status is placed and x has same shelf: x.status becomes gone; emits box.gone(x)')],
}

# what someone would notice: (name, words in the answer, [(old text, new text), …])
OTHER = {
    'a border one further': ('place: too_heavy is new for this case', [('weight ≤ heavy', 'weight < heavy')]),
    'a reason gone': ('place: no longer refused as closed', [('    requires shelf.open else closed                                        [A1]\n', '')]),
    'another reason': ('place: closed_now is new', [('else closed ', 'else closed_now ')]),
    'who may do it': ('empty: no longer refused as forbidden', [('empty(known shelf) by Clerk', 'empty(known shelf)')]),
    'an effect gone': ('empty: afterwards Shelf.open is not the same', [('shelf.open becomes no; ', '')]),
    'another value': ('place: afterwards Box.since is not the same', [('since = today', 'since = today + 1')]),
    'a field emptied or not': ('empty: afterwards', [('; shelf.keeper becomes none', '')]),
    'one more new thing': ('place: not proved the same', [('at = today              [A5]', 'at = today              [A5]\n    then create Note new with box = id, kind come, at = today  [A7]')]),
    'two equal new things, now one': ('place: not proved the same', 'swap'),
    'two new things when both apply': ('place: not proved the same', [
        ('then create Note new with box = id, kind come, at = today              [A5]',
         'then when flag, create Note new with box = id, kind come, at = today  [A5]\n'
         '    then when not flag or weight > 3, create Note new with box = id, kind come, at = today  [A7]')]),
    'an event gone': ('the event box.placed', [('    then emits box.placed(id, shelf, weight = weight)                      [A6]\n', '')]),
    'an event says something else': ('the event box.placed', [('weight = weight', 'weight = weight + 1')]),
    'an event sent less often': ('the event box.placed', [('then emits box.placed', 'then when flag, emits box.placed')]),
    'an event once instead of for each': ('the event box.gone', [('emits box.gone(b)', 'emits box.gone(shelf)')]),
    'fewer things changed': ('empty: ', [('b.shelf = shelf and b.status is placed: b.status', 'b.shelf = shelf and b.status is placed and b.weight > 1: b.status')]),
    'a count of other things': ('full', [('b.shelf = shelf and b.status is placed) ≥ max', 'b.shelf = shelf and b.status is not gone) ≥ max')]),
    'a default': ('setting max is 4, was 3', [('max 3', 'max 4')]),
    'a field': ('field Box.colour', [('weight count, status', 'weight count, colour optional text, status')]),
    'an input': ('its inputs are not the same', [('flag yes/no', 'flag count')]),
    'a guarantee gone': ('the guarantee I1 is gone', [('  I1 integrity  every Shelf s: count of (Box b: b.shelf = s and b.status is placed) ≤ max\n', '')]),
    'a rank': ('place: full has rank mandatory, was integrity', [('[A3 integrity]', '[A3 mandatory]')]),
    'a spec with an error': ('the new version has 1 error', [('weight ≤ heavy', 'weight ≤ heavvy')]),
    'an open choice made': ('afterwards Note.at', 'open'),
}

# only a person can tell: (words in the answer, changes)
PERSON = {
    'a definition of a term': ('the definition of Shelf changed', [('a place for boxes', 'a place for parcels')]),
    'an axiom': ('axiom new or changed', [('A clerk sees', 'A person sees')]),
    'a word used in an axiom means something else': ('"roomy" is used in the text', [('s.size ≥ 10', 's.size ≥ 11')]),
}


# found by a reviewer who tried to make same.py say "the same" about two specs that are not
def shop(cmds, fields='n count', init='n = 0', extra='', invs='', settings='max 3', queries=''):
    return f"""context Shop

glossary
  Shelf: a place for boxes.
    size count, open yes/no
  Box: what stands on a shelf.
    shelf Shelf, {fields}
{extra}
settings
  {settings}

commands
  add(new Box id, known shelf)
    then create Box id with shelf, {init}  [Z1]
{cmds}
{"invariants" if invs else ""}
{invs}
{"queries" if queries else ""}
{queries}
"""


NOTE = '  Note: a line.\n    at date\n'
SET = '  set(known box, max count)\n    refuses {} as wrong  [S1]\n    then box.n becomes 0  [S2]\n'
HEAVY = '    b is heavy means b.n > max\n'
MOVE = '  move(known box, known to optional Shelf{})\n    refuses {} as wrong  [M0]\n    then box.goal becomes to{}  [M1]\n'
PLAN = '  plan(known box, slot period, slot_start count)\n    then box.n becomes {}  [M1]\n'
LEAN = """  grow(known box)
    then box.n becomes box.n + 1  [G1]
  look(known box)
    then box.big becomes (box.n > cap(box))  [L1]
  use(known box)
    then when box.big, box.used becomes {}  [U1]
"""
LOG = '  log(known box, flag yes/no)\n    then box.n becomes 1  [R1]\n{}\n'
DROP = '  drop(known shelf, slot period)\n    then shelf.open becomes no; {}  [D1]\n'
INC = """  inc(known box)
    refuses box.n > 5 as full  [R1 {}]
    refuses box.shelf.size > 5 as full  [R3 {}]
    refuses count of (Box b: b.shelf = box.shelf and b.n > 0) ≥ max as many  [R4 integrity]
    then box.n becomes 1  [R2]
"""
LIMIT = '  I1 {}  every Shelf s: count of (Box b: b.shelf = s and b.n > 0) ≤ max\n'
ONE = '  one(known box, m count)\n    then box.n becomes {}  [R1]\n'
lean = lambda x: shop(LEAN.format(x), 'n number, big yes/no, used yes/no', 'n = 0, big = no, used = no', '    cap(b Box) gives number\n',
                      '  I1 business  every Box b: b.n ≤ cap(b)\n  I2 business  every Box b: b.big = no\n')
contra = lambda last: shop(LEAN.format('yes') + f'    then when box.big, {last}  [U2]\n  move(known box, to Shelf)\n'
                           '    refuses not ok(to) as bad  [M1 mandatory]\n    then box.shelf becomes to  [M2]\n',
                           'n number, big yes/no, used yes/no', 'n = 0, big = no, used = no',
                           '    cap(b Box) gives number\n    ok(s Shelf) gives yes/no\n',
                           '  I1 business  every Box b: b.n ≤ cap(b)\n  I2 business  every Box b: b.big = no\n')
goal = lambda a, b, c, f='goal optional Shelf': shop(MOVE.format(a, b, c), f, ', '.join(
    x.split()[0] + (' = no' if 'yes/no' in x else ' = none') for x in f.split(', ')))
FOUND = {                                                       # name: (old, new, exit code)
    'an input called as a setting': (shop(SET.format('box is heavy'), extra=HEAVY), shop(SET.format('box.n > max'), extra=HEAVY), 1),
    'a field called x_set': (goal('', 'box.goal = to', '', 'goal optional Shelf, goal_set yes/no'),
                             goal('', 'box.goal = to', '; box.goal_set becomes (to is given)', 'goal optional Shelf, goal_set yes/no'), 1),
    'an input called x_given': (goal(', to_given yes/no', 'to_given', ''), goal(', to_given yes/no', 'to is given', ''), 1),
    'an input called x_start': (shop(PLAN.format('slot_start')), shop(PLAN.format('slot.start')), 1),
    'a proof that leans on an unproved invariant': (lean('yes'), lean('no'), 1),
    'effects that contradict, hidden by unproved invariants': (contra('box.used becomes no'), contra('box.n becomes 7'), 1),
    'two new things in one rule': (
        shop(LOG.format('    then create Note new with at = today; create Note new with at = today  [A5]'), extra=NOTE),
        shop(LOG.format('    then when flag, create Note new with at = today  [A5]\n'
                        '    then when not flag, create Note new with at = today  [A6]'), extra=NOTE), 1),
    'two loops in one rule': (
        shop(LOG.format('    then for every Box b with b.n > 3: create Note new with at = today; '
                        'for every Box b with b.n > 5: create Note new with at = today  [A5]'), extra=NOTE),
        shop(LOG.format('    then for every Box b with b.n > 3 and b.n ≤ 5: create Note new with at = today  [A5]\n'
                        '    then for every Box b with b.n > 5: create Note new with at = today  [A6]'), extra=NOTE), 1),
    'dividing by a number below 0': (shop(ONE.format('m ÷ (0 - 2)'), 'n number'), shop(ONE.format('0 - (m ÷ 2)'), 'n number'), 1),
    'the name before = in an event': (shop('  drop(known shelf)\n    then for every Box b with b.shelf = shelf: b.n becomes 0; emits gone(b = b.n)  [D1]\n'),
                                      shop('  drop(known shelf)\n    then for every Box x with x.shelf = shelf: x.n becomes 0; emits gone(x = x.n)  [D1]\n'), 1),
    'a period and a range in an event': (shop(DROP.format('emits gone(at = slot)')), shop(DROP.format('emits gone(at = slot.start..slot.end)')), 1),
    'the rank of a guarantee with a count': (shop(INC.format('business', 'business'), invs=LIMIT.format('integrity')),
                                             shop(INC.format('business', 'business'), invs=LIMIT.format('business')), 1),
    'two rules swap ranks': (shop(INC.format('business', 'technical')), shop(INC.format('technical', 'business')), 1),
    'a function used in a query': (shop('', extra='    f(b Box) means b.n .. b.n + 1\n', queries='  q1() gives the f of a box'),
                                   shop('', extra='    f(b Box) means no\n', queries='  q1() gives the f of a box'), 2),
    'a word used in a definition': (shop('', extra=HEAVY + '  Rack: a place for every heavy box.\n'),
                                    shop('', extra=HEAVY.replace('>', '≥') + '  Rack: a place for every heavy box.\n'), 2),
    'spaces in a text': (shop('', 'name text', 'name = "x"', queries='  q1() gives every Box b with b.name = "a b"'),
                         shop('', 'name text', 'name = "x"', queries='  q1() gives every Box b with b.name = "a  b"'), 2),
    'rounding down, written out': (shop(ONE.format('m mod 7')), shop(ONE.format('m - (m ÷ 7) × 7')), 0),
}


def change(text, swaps):
    for a, b in swaps:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


def case(job):
    group, name = job
    if group == 'found':
        return job, [f for x in FOUND[name][:2] for f in fllc.check_text(x).findings if f[0] == 'error'], same.compare(*FOUND[name][:2])
    if group == 'same':
        new = change(SPEC, SAME[name])
        return job, same.compare(SPEC, new), same.compare(new, SPEC)
    words, swaps = (OTHER if group == 'other' else PERSON)[name]
    if swaps == 'swap':
        return job, same.compare(change(SPEC, OTHER['one more new thing'][1]), SPEC), None
    if swaps == 'open':
        return job, same.compare(change(SPEC, [(', at = today ', ' ')]), SPEC), None
    return job, same.compare(SPEC, change(SPEC, swaps)), None


class Same(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        jobs = [(g, n) for g, d in (('same', SAME), ('other', OTHER), ('person', PERSON), ('found', FOUND)) for n in d]
        with multiprocessing.Pool(4) as pool:
            cls.got = {job: rest for job, *rest in pool.imap_unordered(case, jobs)}

    def test_the_spec_is_sound(self):
        self.assertFalse([f for f in fllc.check_text(SPEC).findings if f[0] in ('error', 'warn') and f[1] != 'G5'])

    def test_tidied_up(self):
        for name in SAME:
            for way in self.got[('same', name)]:                    # in both directions
                with self.subTest(name):
                    self.assertEqual(way[0], 0, way[1])

    def test_differences(self):
        for name, (words, _) in OTHER.items():
            code, lines = self.got[('other', name)][0]
            with self.subTest(name):
                self.assertEqual(code, 1, lines)
                self.assertIn(words, '\n'.join(lines))

    def test_words_for_a_person(self):
        for name, (words, _) in PERSON.items():
            code, lines = self.got[('person', name)][0]
            with self.subTest(name):
                self.assertEqual(code, 2, lines)
                self.assertIn(words, '\n'.join(lines))

    def test_what_a_reviewer_found(self):
        for name, (_, _, want) in FOUND.items():
            errors, (code, lines) = self.got[('found', name)]
            with self.subTest(name):
                self.assertFalse(errors)
                self.assertEqual(code, want, lines)

    def test_bound_names_are_not_mixed_up(self):
        """`some Box a: some Box b: a.weight < b.weight` is not `… b.weight < b.weight`, also not after shortening names"""
        x, y = same.z3.Ints('b_1234567_0 b_7654321_0')
        self.assertNotEqual(same.plain(x < y), same.plain(x < x))

    def test_bent_rules(self):
        self.assertEqual(unnoticed([os.path.join(ROOT, 'examples', 'room-booking.fll')]), [])


def bent(job):
    path, name, old, new = job
    try:
        invs = [i['id'] for i in fllc.Spec(new, path).invariants]
    except fllc.SpecError:
        return None
    same.KEPT[(old, path)] = []                                     # let same.py find it, not fllc: a bent version counts as
    same.KEPT[(new, path)] = [('warn', 'P3', f'{i} not proved') for i in invs]       # checked, with nothing proved about it
    same.KEPT[(new, path, *sorted(invs))] = []
    code, lines = same.compare(old, new, path)
    return None if code == 1 else f'{os.path.basename(path)}: {name}: {code} {lines}'


def unnoticed(paths):
    jobs = []
    for p in paths:
        text = fllc.read_spec(p)
        jobs += [(p, n, text, m) for n, m in scorecard.mutants(text) + scorecard.other_mutants(text)]
    with multiprocessing.Pool(4) as pool:
        return [r for r in pool.imap_unordered(bent, jobs) if r]


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].endswith('.fll'):
        left = unnoticed(sys.argv[1:])
        print('\n'.join(left) or 'every bent rule was noticed')
        sys.exit(1 if left else 0)
    unittest.main()
