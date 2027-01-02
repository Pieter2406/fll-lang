#!/usr/bin/env python3
"""Tests for increments.py. Run: python3 test_increments.py (about 30 s; needs z3-solver)."""
import glob, json, os, re, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fllc, increments as I
from core import contexts

SPEC = os.path.join(HERE, '..', 'examples', 'room-booking.fll')
INC = os.path.join(HERE, '..', 'examples', 'increments')
TEXT = open(SPEC).read()

def inc(name):
    return I.load(os.path.join(INC, name + '.fli'))

def make(body, name='T'):
    i = I.Increment(f'increment {name}\n' + body)
    return i

def history(undo, name):
    """what `apply` keeps of the items an increment retired"""
    return [{'increment': name, 'retired': I.retired(undo)}]


OLD = """context Old
glossary
  Box: a box.
    size count
commands
  add(id, size)
  grow(box, size)
rules
  apply Unique(Box) on add
  R1 functional add rejects small when size < 1
  R2 functional add does: Box id exists with size
  apply Exists(Box) on grow
  R3 business grow does: box.size = size
invariants
  I1 functional every Box b: b.size ≥ 0
"""


class Reading(unittest.TestCase):
    def test_every_spec_round_trips(self):
        for f in glob.glob(os.path.join(HERE, '..', '*', '*.fll')):
            t = open(f).read()
            if fllc.is_old(t):                             # in the older notation
                continue
            self.assertEqual(I.Doc(t).text().rstrip(), t.rstrip(), f)

    def test_header_and_ops(self):
        i = inc('ROOM-12')
        self.assertEqual((i.name, i.story, i.depends), ('ROOM-12', 'Long meetings need a manager', ['ROOM-11']))
        self.assertEqual([o.kind for o in i.changes], ['add'])
        self.assertEqual(i.changes[0].target, 'R20')

    def test_bad_op(self):
        with self.assertRaises(I.IncError):
            make('  change R7 to x')

class Applying(unittest.TestCase):
    def test_fixtures_are_based_on_the_spec(self):
        for f in glob.glob(os.path.join(INC, '*.fli')):
            self.assertEqual(I.load(f).base, I.spec_hash(TEXT), f)

    def test_set_field(self):
        t, _ = I.apply(TEXT, inc('ROOM-14'))
        self.assertIn('as too_long                              [R7 integrity]', t)

    def test_set_needs_the_old_value(self):
        with self.assertRaises(I.IncError):
            I.apply(TEXT, make('  set R7.rank to integrity, was functional'))
        with self.assertRaises(I.IncError) as e:             # the old word for the rank
            I.apply(TEXT, make('  set R7.rank to invariant, was business'))
        self.assertIn('is written "integrity"', str(e.exception))

    def test_partial_function(self):
        with self.assertRaises(I.IncError):
            I.apply(TEXT, make('  retire R99'))
        with self.assertRaises(I.IncError):
            I.apply(TEXT, make('  add rule to book: refuses attendees < 0 as x  [R1]'))

    def test_condition_parts(self):
        t, _ = I.apply(TEXT, inc('ROOM-17'))
        self.assertIn('> max_minutes and actor is a Member', t)
        t2, _ = I.apply(t, make('  remove from R7.when: actor is a Member'))
        self.assertEqual(I.canonical_hash(I.Doc(t2)), I.canonical_hash(I.Doc(TEXT)))

    def test_setting(self):
        t, _ = I.apply(TEXT, inc('ROOM-13'))
        self.assertIn('max_minutes 300', t)

    def test_revert_round_trip(self):
        for n in ('ROOM-11', 'ROOM-12', 'ROOM-13', 'ROOM-14', 'ROOM-15', 'ROOM-16', 'ROOM-17', 'ROOM-19'):
            base = TEXT if n != 'ROOM-12' else I.apply(TEXT, inc('ROOM-11'))[0]
            t, _ = I.apply(base, inc(n))
            self.assertNotEqual(t, base, n)
            back, _ = I.revert(t, inc(n))
            self.assertEqual(back, base, n)

    def test_revert_retire_needs_history(self):
        t, undo = I.apply(TEXT, inc('ROOM-18'))
        with self.assertRaises(I.IncError):
            I.revert(t, inc('ROOM-18'))
        back, _ = I.revert(t, inc('ROOM-18'), history(undo, 'ROOM-18'))
        self.assertEqual(back, TEXT)

    def test_owner_only(self):
        self.assertFalse(I.may_apply(TEXT, inc('ROOM-14'), 'anna', ['olga'])[0])
        self.assertTrue(I.may_apply(TEXT, inc('ROOM-14'), 'olga', ['olga'])[0])
        self.assertTrue(I.may_apply(TEXT, inc('ROOM-13'), 'anna', ['olga'])[0])
        self.assertIn('nobody is one', I.may_apply(TEXT, inc('ROOM-14'), 'anna', [])[1])

    def test_who_is_an_owner(self):
        """named, or in the first fll-owners.txt from the spec upwards, and never one outside the repository"""
        with tempfile.TemporaryDirectory() as d:
            deep = os.path.join(d, 'repo', 'specs')
            os.makedirs(os.path.join(d, 'repo', '.git'))
            os.makedirs(deep)
            spec, put = os.path.join(deep, 'a.fll'), lambda folder, text: open(os.path.join(folder, 'fll-owners.txt'), 'w').write(text)
            put(d, 'stranger')
            self.assertEqual(I.owners_of(spec), [])
            put(os.path.join(d, 'repo'), '# the team\nanna\n\nbo   # since May\n')
            self.assertEqual(I.owners_of(spec), ['anna', 'bo'])
            put(deep, 'cas')
            self.assertEqual(I.owners_of(spec), ['cas'])
            self.assertEqual(I.owners_of(spec, 'dan, eve'), ['dan', 'eve'])


LEAN = """context Lean
glossary
  Clerk is a Person: someone who may close a Box.
    p is a Clerk means p in clerks
  Box: a box.
    left count, done yes/no, state open | shut
    b is tidy means b.left = 0
    b is ready means b is tidy and b.done
    b is loud means b.left > 9
    room(b Box) means 5 - b.left
    fits(b Box) gives yes/no
  Care: a Box is closed with both hands.
settings
  clerks [ann]
commands
  add(new Box id)
    then create Box id with left = 0, done = yes, state open   [A1]
  close(known box)
    requires actor is a Clerk else no_clerk                    [C1 mandatory]
    refuses box is loud as loud                                [C2]
    requires fits(box) else no_fit                             [C3 integrity]
    then box.state becomes shut                                [C4]
invariants
  I1 mandatory every shut Box b: b is ready
  I2 integrity every Box b: room(b) > 0
promises
  P1 mandatory eventually every tidy Box is shut
axioms
  X1 mandatory Nobody closes a box in haste about Care
"""


class WordsOfStrongRules(unittest.TestCase):
    """a mandatory rule says as much as its words do: who changes what one means changes the rule"""
    def leaning(self, body):
        return dict(I.weakened(LEAN, make(body)))

    def reword(self, old, new, term='Box'):
        return self.leaning(f'  remove meaning from {term}: {old}\n  add meaning to {term}: {new}')

    def test_a_word_of_an_invariant(self):
        self.assertEqual(self.reword('b is ready means b is tidy and b.done', 'b is ready means b.done'),
                         {'"is ready"': ['I1'], '"is tidy"': ['I1']})      # it no longer leans on tidy either

    def test_a_word_behind_a_word(self):
        self.assertEqual(self.reword('b is tidy means b.left = 0', 'b is tidy means b.left < 3'), {'"is tidy"': ['I1', 'P1']})

    def test_a_function_and_a_role(self):
        self.assertEqual(self.reword('room(b Box) means 5 - b.left', 'room(b Box) means 9 - b.left'), {'room(…)': ['I2']})
        self.assertEqual(self.reword('p is a Clerk means p in clerks', 'p is a Clerk means p is known', 'Clerk'),
                         {'"is a Clerk"': ['C1'], 'setting clerks': ['C1']})      # nor does it look at the list now

    def test_what_only_its_definition_says(self):
        self.assertEqual(self.leaning('  set Box.definition to "a box or a bag.", was "a box."'), {'fits(…)': ['C3']})
        self.assertEqual(self.leaning('  set Care.definition to "a Box is closed.", was "a Box is closed with both hands."'), {'Care': ['X1']})

    def test_a_word_of_a_lower_rule_is_free(self):
        inc_ = make('  remove meaning from Box: b is loud means b.left > 9\n  add meaning to Box: b is loud means b.left > 7')
        self.assertEqual(I.weakened(LEAN, inc_), [])
        self.assertTrue(I.may_apply(LEAN, inc_, 'anna', ['olga'])[0])

    def test_a_new_word_or_field_is_free(self):
        self.assertTrue(I.may_apply(LEAN, make('  add meaning to Box: b is full means b.left > 4\n  add field to Box: note optional text'),
                                    'anna', ['olga'])[0])

    def test_only_an_owner(self):
        inc_ = make('  remove meaning from Box: b is tidy means b.left = 0\n  add meaning to Box: b is tidy means b.left < 3')
        ok, why = I.may_apply(LEAN, inc_, 'anna', ['olga'])
        self.assertFalse(ok)
        self.assertIn('"is tidy", which I1, P1 lean on', why)
        self.assertTrue(I.may_apply(LEAN, inc_, 'olga', ['olga'])[0])

    def test_the_command_refuses_it_also_when_it_is_taken_back(self):
        with tempfile.TemporaryDirectory() as d:
            spec, fli, out = (os.path.join(d, n) for n in ('lean.fll', 'T.fli', 'after.fll'))
            open(spec, 'w').write(LEAN)
            open(fli, 'w').write('increment T-1 for story "Less tidy"\n  remove meaning from Box: b is tidy means b.left = 0\n'
                                 '  add meaning to Box: b is tidy means b.left < 3\n')
            run = lambda *a: subprocess.run([sys.executable, os.path.join(HERE, 'increments.py'), *a, '--owners', 'olga'], capture_output=True, text=True)
            got = run('apply', spec, fli, '-o', out)
            self.assertEqual((got.returncode, os.path.exists(out)), (1, False), got.stdout)
            self.assertEqual(run('apply', spec, fli, '-o', out, '--by', 'olga').returncode, 0)
            self.assertEqual(run('revert', out, fli).returncode, 1)
            self.assertEqual(run('revert', out, fli, '--by', 'olga').returncode, 0)
            self.assertEqual(sorted(open(out).read().split()), sorted(LEAN.split()))   # (a meaning comes back as the last one)

    def test_a_setting(self):
        """another default, for each way in which a rule of these ranks reads a setting"""
        t = """context Set
glossary
  Clerk is a Person: someone who may fill a Box.
    p is a Clerk means p in clerks
  Box: a box.
    left count, size count, gone yes/no, at moment
    b is full means b.left ≥ most
    b is fine means b is not full
settings
  clerks [ann], most 9, floor 1, start 2, wait 30, low 5, names 6, eager 7, care 8
commands
  add(new Box id, names)
    refuses names < 1 or names > 20 as odd                                       [A1 mandatory]
    then create Box id with left = 0, size = start, gone = no, at = now          [A2 integrity]
    undone by drop(box = new Box) within wait minutes, leaving Box b with b.gone  [A3 mandatory]
  drop(known box)
    then box.gone becomes yes                                                    [D1]
  fill(known box, n count)
    requires actor is a Clerk else no_clerk                                      [F1 mandatory]
    refuses n > low as much                                                      [F2]
    then box.left becomes n                                                      [F3]
invariants
  I1 mandatory every Box b: b is fine
  I2 integrity every Box b: b.size ≥ floor
  I3 mandatory no Box floor: floor.left > 99
promises
  P1 mandatory eventually every Box has less than eager
axioms
  X1 mandatory Nobody fills in haste about care
"""
        new = {'clerks': '[ann, bob]', 'wait': '45'}
        old = dict(re.findall(r'(\w+) (\[\w+\]|\d+)', re.search(r'settings\n(.*)', t).group(1)))
        want = {'clerks': ['F1'], 'most': ['I1'], 'floor': ['I2'], 'start': ['A2'], 'wait': ['A3'], 'eager': ['P1'], 'care': ['X1'],
                'low': [], 'names': []}                         # a rule of a lower rank; an input that is called so
        self.assertEqual(set(old), set(want))
        for n, ids in want.items():
            inc_ = make(f'  set setting.{n} to {new.get(n, "3")}, was {old[n]}')
            self.assertEqual(dict(I.weakened(t, inc_)), {f'setting {n}': ids} if ids else {}, n)
        self.assertIn('T changes setting most, which I1 leans on', I.may_apply(t, make('  set setting.most to 99, was 9'), 'anna', ['olga'])[1])

    def test_a_shared_rule_and_an_undo(self):
        """a word in a rule that commands share, and one behind `leaving`"""
        t = """context Two
glossary
  Item: a thing on a list.
    gone yes/no, count count
    i is finished means i.gone
    i is many means i.count > 3
commands
  add(new Item id)
    then create Item id with gone = no, count = 0                        [A1]
    undone by drop(item = new Item), leaving Item i with i is finished       [A2 mandatory]
  drop(known item)
    then item.gone becomes yes                                           [D1]
  grow(known item)
    then item.count becomes item.count + 1                               [G1]
  drop, grow
    refuses item is many as many                                         [S1 integrity]
"""
        for old, new, want in (('i is finished means i.gone', 'i is finished means i.count < 9', {'"is finished"': ['A2']}),
                               ('i is many means i.count > 3', 'i is many means i.count > 4', {'"is many"': ['S1']})):
            inc_ = make(f'  remove meaning from Item: {old}\n  add meaning to Item: {new}')
            self.assertEqual(dict(I.weakened(t, inc_)), want)


class Commuting(unittest.TestCase):
    def check(self, a, b):
        return I.commute(TEXT, a, b)

    def test_disjoint(self):
        self.assertTrue(self.check(inc('ROOM-13'), inc('ROOM-18'))[0])

    def test_same_field(self):
        ok, clashes, _ = self.check(inc('ROOM-14'), inc('ROOM-15'))
        self.assertFalse(ok)
        self.assertIn('both change R7.rank', clashes)

    def test_different_fields_commute(self):
        self.assertTrue(self.check(inc('ROOM-14'), inc('ROOM-17'))[0])

    def test_different_condition_parts_commute(self):
        a = make('  add to R11.when: attendees > 2', 'A')
        b = make('  add to R11.when: room.capacity ≥ 10', 'B')
        self.assertTrue(self.check(a, b)[0])

    def test_one_way_need(self):
        ok, clashes, needs = self.check(inc('ROOM-11'), inc('ROOM-12'))
        self.assertFalse(ok)
        self.assertFalse(clashes)
        self.assertTrue(any('Manager' in n for n in needs))

    def test_retire_what_the_other_uses(self):
        a = make('  retire R12', 'A')
        b = make('  add rule to book: refuses attendees > 99 unless R12 as x  [R21 business]', 'B')
        ok, clashes, _ = self.check(a, b)
        self.assertFalse(ok)
        self.assertTrue(any('retires R12' in c for c in clashes))

    def test_both_add_same_id(self):
        a = make('  add rule to book: refuses attendees > 50 as x  [R30]', 'A')
        b = make('  add rule to book: refuses attendees > 60 as y  [R30]', 'B')
        self.assertIn('both add R30', self.check(a, b)[1])

class NonInterference(unittest.TestCase):
    def test_independent_and_proved(self):
        r = I.independent(TEXT, inc('ROOM-18'), inc('ROOM-19'), SPEC)
        self.assertTrue(r['independent'])
        self.assertEqual(r['grade'], 'proved')

    def test_commute_but_interfere(self):
        r = I.independent(TEXT, inc('ROOM-16'), inc('ROOM-17'), SPEC)
        self.assertTrue(r['commute'])
        self.assertFalse(r['independent'])
        self.assertTrue(any('I3 can be broken' in x for x in r['interference']))

    def test_rank_interference(self):
        r = I.independent(TEXT, inc('ROOM-15'), inc('ROOM-16'), SPEC)
        self.assertFalse(r['independent'])
        self.assertTrue(any('lower-ranked R7' in x for x in r['interference']))

    def test_judged_grade_and_stored_judgment(self):
        r = I.independent(TEXT, inc('ROOM-16'), inc('ROOM-18'), SPEC)
        self.assertEqual(r['grade'], 'judged')
        self.assertEqual(r['to_judge'], [])            # A1's pinned statements are unchanged
        r = I.independent(TEXT, inc('ROOM-13'), inc('ROOM-18'), SPEC)
        self.assertEqual(r['to_judge'], ['A1'])        # max_minutes changed: judge A1 again

class Groups(unittest.TestCase):
    def test_backlog_groups(self):
        names = ['ROOM-11', 'ROOM-12', 'ROOM-13', 'ROOM-14', 'ROOM-15']
        _, groups = I.backlog(TEXT, [inc(n) for n in names], SPEC)
        gs = {tuple(g): bad for g, bad in groups}
        self.assertIn(('ROOM-11', 'ROOM-12'), gs)
        self.assertEqual(gs[('ROOM-14', 'ROOM-15')], ['ROOM-14', 'ROOM-15'])

    def test_toggles_all_combinations(self):
        long = make('  toggle admin-long\n  add to R7.when: actor is a Member', 'L')
        names, errs, results = I.toggles(TEXT, [inc('ROOM-16'), long, inc('ROOM-19')], SPEC)
        self.assertEqual(names, ['admin-long', 'big-rooms'])
        bad = {tuple(sorted(on)) for on, _, b in results if b}
        self.assertEqual(bad, {('admin-long',), ('admin-long', 'big-rooms')})

    def test_toggles_in_one_run(self):
        long = make('  toggle admin-long\n  add to R7.when: actor is a Member', 'L')
        _, _, bad = I.toggles_at_once(TEXT, [inc('ROOM-16'), long, inc('ROOM-19')], SPEC)
        self.assertTrue(any('I3 can be broken' in b for b in bad))
        _, n, bad = I.toggles_at_once(TEXT, [inc('ROOM-16'), inc('ROOM-19')], SPEC)
        self.assertEqual(bad, [])

    def test_toggle_guards(self):
        a = make('  toggle t\n  add rule to book: refuses attendees > 40 as big  [R50 business]\n  retire R9', 'A')
        t = I.toggled_spec(TEXT, [a])
        self.assertIn('refuses toggle_t = 1 and (attendees > 40) as big [R50 business]', t)
        self.assertIn('refuses toggle_t ≠ 1 and (date(slot.start) - today > max_days_ahead) as too_far', t)
        with self.assertRaises(I.Unguardable):
            I.toggled_spec(TEXT, [make('  toggle t\n  set Booking.attendees to "optional count", was count', 'B')])
        t = I.toggled_spec(TEXT, [make('  toggle t\n  set R7.rank to integrity, was business', 'B')])            # a rank: the rule stands there twice
        self.assertIn('refuses toggle_t ≠ 1 and (slot.end - slot.start > max_minutes) as too_long [R7 business]', t)
        self.assertIn('refuses toggle_t = 1 and (slot.end - slot.start > max_minutes) as too_long [R7_t integrity]', t)
        # a rule that says what must hold, and effects, behind a switch: both readings are proved in one run
        b = make('  toggle u\n  add rule to cancel: requires booking.attendees < 9 if actor is a Member else big  [R51]\n'
                 '  add rule to cancel: then booking.attendees becomes 1  [R52]\n  retire R3', 'B')
        t = I.toggled_spec(TEXT, [b])
        self.assertIn('refuses toggle_u = 1 and ((actor is a Member) and not (booking.attendees < 9)) as big [R51]', t)
        self.assertIn('then when toggle_u = 1, booking.attendees becomes 1 [R52]', t)
        self.assertIn('refuses toggle_u ≠ 1 and (not (slot is on the Grid)) as off_grid', t)
        self.assertEqual([m for lv, c, m in I.findings(t)[1] if lv == 'error' and c not in ('P3',)], [])

    def test_toggle_closure(self):
        a = make('  toggle beta\n  add term Gold: a Member who pays.', 'A')
        b = make('  depends on A\n  add rule to book: refuses attendees > 99 as gold  [R40 business]', 'B')
        self.assertTrue(I.check_closure([a, b]))

    def test_gate(self):
        a = inc('ROOM-18')
        t, undo = I.apply(TEXT, a)
        ok, _ = I.gate(t, inc('ROOM-13'), [a], None, history=[])
        self.assertFalse(ok)                           # no history: ROOM-18's retired rule can't be brought back
        self.assertTrue(I.gate(t, inc('ROOM-13'), [a], SPEC, history=history(undo, 'ROOM-18'))[0])
        t2, _ = I.apply(TEXT, inc('ROOM-17'))
        ok, problems = I.gate(t2, inc('ROOM-16'), [inc('ROOM-17')], SPEC, history=[])
        self.assertFalse(ok)
        self.assertTrue(any('I3 can be broken' in p for p in problems))

class WhatIsWrittenBelow(unittest.TestCase):
    """a comment below an item is about what follows: it stays when the item goes (two teams lost their Answers block this way)"""
    SPEC = """context Shop
glossary
  Box: a box.
    size count
  # a lid is not a box
  Lid: a lid.
    size count

commands
  # boxes
  add(new Box id, size)
    requires size ≥ 1 else small  [R1]
    # the box itself
    then create Box id with size  [R2]

  grow(known box, size)
    then box.size becomes size  [R3]  # as it was asked
    # never smaller: open

queries
  one(id) gives the box
  all() gives every box
    # in the order of id

# Answers
#   Q1 How small may a box be? | 1 | R1
"""

    def gone(self, name):
        new, undo = I.apply(self.SPEC, make(f'  retire {name}'))
        back, _ = I.revert(new, make(f'  retire {name}'), history(undo, 'T'))
        self.assertEqual(back, self.SPEC, name)
        return new

    def test_the_answers_stay_when_the_last_item_goes(self):
        new = self.gone('all')
        self.assertTrue(new.endswith('  one(id) gives the box\n\n# Answers\n#   Q1 How small may a box be? | 1 | R1\n'), new)
        self.assertNotIn('in the order of id', new)          # that was about the query itself

    def test_a_comment_about_the_next_item_stays(self):
        self.assertIn('  # a lid is not a box\n  Lid', self.gone('Box'))
        self.assertIn('    # the box itself\n    then create', self.gone('R1'))
        self.assertIn('# never smaller: open', self.gone('R3'))
        self.assertNotIn('# never smaller: open', self.gone('grow'))   # that is further in: it is about the command that goes

    def test_when_everything_goes(self):
        self.assertIn('# Answers\n#   Q1', I.apply(self.SPEC, make('  retire all\n  retire one'))[0])

    def test_what_is_added_comes_before_the_answers(self):
        story = make('  retire all\n  add query small(id) gives every box of size 1')
        new, undo = I.apply(self.SPEC, story)
        self.assertLess(new.index('small(id)'), new.index('# Answers'))
        self.assertIn('\n\n# Answers', new)
        self.assertEqual(I.revert(new, story, history(undo, 'T'))[0], self.SPEC)


class AQuery(unittest.TestCase):
    SPEC = WhatIsWrittenBelow.SPEC.replace('one(id) gives the box\n', 'one(id) gives the box,\n    with its size\n')

    def test_what_it_gives_and_is_asked_with(self):
        story = make('  set one.gives to "the box, its size and its lid", was "the box, with its size"\n  set all.inputs to "size count", was ""\n')
        new, undo = I.apply(self.SPEC, story)
        self.assertIn('  one(id) gives the box, its size and its lid\n', new)
        self.assertIn('  all(size count) gives every box\n    # in the order of id\n\n# Answers', new)
        self.assertEqual(I.Doc(I.revert(new, story)[0]).canonical(), I.Doc(self.SPEC).canonical())
        self.assertEqual([m for l, _, m in fllc.check_text(new, keep=True, light=True)[0].findings if l == 'error'], [])

    def test_the_answers_stay_when_a_text_over_two_lines_changes(self):
        spec = self.SPEC.replace('  all() gives every box\n', '  all() gives every box,  # also an empty one\n    biggest first\n')
        new = I.apply(spec, make('  set all.gives to "every box, smallest first", was "every box, biggest first"'))[0]
        self.assertTrue(new.endswith('  all() gives every box, smallest first\n    # also an empty one\n    # in the order of id\n\n# Answers\n#   Q1 How small may a box be? | 1 | R1\n'), new)

    def test_as_if_it_were_a_sentence(self):
        with self.assertRaisesRegex(I.IncError, r'all is a query. Change it with `set all.gives to "…", was "every box"`'):
            I.apply(self.SPEC, make('  set all.text to "no box", was "every box"'))

    def test_the_gate_says_no_when_applying_would(self):
        story = make('  set all.text to "no box", was "every box"')
        self.assertEqual((I.gate(self.SPEC, story, [])[0], 'is a query' in I.gate(self.SPEC, story, [])[1][0]), (False, True))
        self.assertTrue(I.gate(self.SPEC, make('  set all.gives to "no box", was "every box"'), [])[0])


class UnderTheCommand(unittest.TestCase):
    """v0.4: the rules stand under their command"""
    def test_a_rule_is_added_under_its_command_and_leaves_without_a_trace(self):
        a = make('  add rule to cancel: refuses booking.attendees > 40 as big  [R50 business]')
        t, _ = I.apply(TEXT, a)
        lines = t.split('\n')
        at = next(i for i, l in enumerate(lines) if '[R50 business]' in l)
        self.assertIn('[R18]', lines[at - 1])                  # after the last rule of cancel, before the blank line
        self.assertEqual(lines[at + 1], '')
        self.assertEqual(lines[at][:4] + lines[at][4:5].strip(), '    r')
        self.assertEqual(I.revert(t, a)[0], TEXT)
        self.assertIn(('book', 'R50'), [(r['cmd'], r['id']) for r in fllc.Spec(I.apply(TEXT, make(
            '  add rule to book: refuses attendees > 40 as big  [R50 business]'))[0]).rules])

    def test_a_rule_on_the_line_below(self):
        """`add rule to cancel:` with the rule under it is the same story as on one line"""
        one = I.apply(TEXT, make('  add rule to cancel: refuses booking.attendees > 40\n      as big  [R50 business]'))[0]
        two = make('  add rule to cancel:\n      refuses booking.attendees > 40\n        as big  [R50 business]')
        self.assertEqual(I.apply(TEXT, two)[0].split(), one.split())
        self.assertIn('\n    refuses booking.attendees > 40\n      as big  [R50 business]\n', I.apply(TEXT, two)[0])
        self.assertEqual(I.revert(I.apply(TEXT, two)[0], two)[0], TEXT)

    def test_what_an_undo_puts_back(self):
        """a line `undone by …` comes and goes like any rule, and its rank can be set; what it says is written anew"""
        a = make('  add rule to cancel: undone by cancel(booking), leaving Booking.status  [R50]')
        t = I.apply(TEXT, a)[0]
        self.assertEqual([(u['cmd'], u['id'], u['by'], u['rank']) for u in fllc.Spec(t).undone], [('cancel', 'R50', 'cancel', 'functional')])
        self.assertEqual(I.revert(t, a)[0], TEXT)
        b = make('  set R50.rank to business, was functional')
        self.assertEqual(fllc.Spec(I.apply(t, b)[0]).undone[0]['rank'], 'business')
        self.assertEqual(I.revert(I.apply(t, b)[0], b)[0], t)
        c = make('  retire R50')
        self.assertEqual(I.apply(t, c)[0], TEXT)
        with self.assertRaisesRegex(I.IncError, r'no field `requires` \(it has: rank\)'):
            I.apply(t, make('  set R50.requires to "booking.attendees > 1", was "booking.attendees > 2"'))

    def test_a_rule_for_two_commands(self):
        a = make('  add rule to book, cancel: refuses now < 0 as early  [R60]')
        t, _ = I.apply(TEXT, a)
        self.assertIn('\n  book, cancel\n    refuses now < 0 as early  [R60]\n', t)
        self.assertEqual(sorted(r['cmd'] for r in fllc.Spec(t).rules if r['id'] == 'R60'), ['book', 'cancel'])
        self.assertEqual(I.revert(t, a)[0], TEXT)
        with self.assertRaises(I.IncError):
            I.apply(TEXT, make('  add rule to book, close: refuses now < 0 as early  [R60]'))

    def test_a_rule_without_id_or_for_no_command(self):
        with self.assertRaises(I.IncError):
            make('  add rule to book: refuses attendees > 40 as big')
        with self.assertRaises(I.IncError):
            I.apply(TEXT, make('  add rule to close: refuses now < 0 as early  [R60]'))

    def test_the_fields_of_a_rule(self):
        t, _ = I.apply(TEXT, make('  set R3.requires to "slot is on the Grid and attendees > 0", was "slot is on the Grid"'))
        self.assertIn('requires slot is on the Grid and attendees > 0 else off_grid', t)
        t, _ = I.apply(TEXT, make('  set R15.if to "actor is a Member and now > 0", was "actor is a Member"'))
        self.assertIn('requires actor = booking.user if actor is a Member and now > 0 else forbidden', t)
        t, _ = I.apply(TEXT, make('  set R16.reason to gone, was not_active'))
        self.assertIn('refuses booking.status is cancelled as gone ', t)
        t, _ = I.apply(TEXT, make('  set R2.then to "create Room id with capacity, name", was '
                                  '"create Room id with name, capacity; emits room.added(id, name, capacity)"'))
        self.assertIn('then create Room id with capacity, name  [R2]', t)
        t, _ = I.apply(TEXT, make('  set R8.rank to mandatory, was functional'))
        self.assertIn('as in_past                                                  [R8 mandatory]', t)
        back, _ = I.apply(t, make('  set R8.rank to functional, was mandatory'))
        self.assertEqual(back, TEXT)

    def test_a_part_of_what_must_hold_is_not_a_part_of_what_is_refused(self):
        with self.assertRaises(I.IncError) as e:
            I.apply(TEXT, make('  add to R3.when: attendees > 2'))
        self.assertIn('set R3.requires to "…", was "slot is on the Grid"', str(e.exception))
        with self.assertRaises(I.IncError) as e:
            I.apply(TEXT, make('  set R2.does to "x", was "y"'))
        self.assertIn('field `then`', str(e.exception))

    def test_the_other_notation_is_named(self):
        with self.assertRaises(I.IncError) as e:
            I.apply(TEXT, make('  add rule R50 business book rejects big when attendees > 40'))
        self.assertIn('add rule to <command>: requires', str(e.exception))
        with self.assertRaises(I.IncError) as e:
            I.apply(OLD, make('  add rule to add: refuses size > 40 as big  [R50]'))
        self.assertIn('language-v0.4.md', str(e.exception))

    def test_a_command_comes_and_goes_with_its_rules(self):
        a = make('  add command close(known room) by Admin\n      refuses room.capacity > 5 as big  [R70]\n'
                 '      then room.capacity becomes 0  [R71]')
        t, undo = I.apply(TEXT, a)
        self.assertEqual([r['id'] for r in fllc.Spec(t).rules if r['cmd'] == 'close'], ['Exists(Room)@close', 'R70', 'R71'])
        self.assertEqual(I.revert(t, a)[0], TEXT)
        b = make('  retire cancel')
        t, undo = I.apply(TEXT, b)
        self.assertNotIn('[R16]', t)
        self.assertEqual(I.revert(t, b, history(undo, 'T'))[0], TEXT)

    def test_a_retired_rule_comes_back_where_it_stood(self):
        for rule in ('R3', 'R12', 'R14', 'R18', 'R15'):
            a = make(f'  retire {rule}')
            t, undo = I.apply(TEXT, a)
            self.assertNotIn(f'[{rule}', t)
            self.assertEqual(I.revert(t, a, history(undo, 'T'))[0], TEXT, rule)

    def test_a_spec_in_the_old_notation_is_refused(self):
        for line in ('  add rule to grow: refuses size > 9 as big  [R9 business]', '  set R3.rank to functional, was business',
                     '  retire R1'):
            with self.assertRaises(I.IncError) as e:
                I.apply(OLD, make(line))
            self.assertIn('v0.3 notation', str(e.exception))
            self.assertIn('language-v0.4.md', str(e.exception))
            with self.assertRaises(I.IncError):
                I.revert(OLD, make(line))
            with self.assertRaises(I.IncError):
                I.gate(OLD, make(line), [])
        with self.assertRaises(I.IncError):                              # the first rule on the line of the header
            I.apply(OLD.replace('rules\n  apply', 'rules apply'), make('  retire R1'))
        head = OLD.split('rules\n')[0]                                # the same spec before its rules: nothing old in it
        self.assertIn('Lid: a lid.', I.apply(head, make('  add term Lid: a lid.'))[0])


class Repin(unittest.TestCase):
    def test_a_current_judgment_moves_and_an_outdated_one_stays(self):
        with tempfile.TemporaryDirectory() as d:
            old, new, kept = (os.path.join(d, n) for n in ('old.fll', 'new.fll', 'new.verdicts.json'))
            word, rid = TEXT.replace('refuses attendees < 1', 'refuses 1 > attendees'), 'R10'
            self.assertNotEqual(word, TEXT)
            open(old, 'w').write(TEXT); open(new, 'w').write(word)
            pins = I.pins_for(I.Doc(TEXT), [rid])
            json.dump([{'axiom': 'F1', 'pins': pins}, {'axiom': 'F2', 'pins': {rid: 'outdated'}}, {'axiom': 'F3'}], open(kept, 'w'))
            self.assertEqual(I.main(['increments.py', 'repin', new, old]), 0)
            got = json.load(open(kept))
            self.assertEqual(got[0]['pins'], I.pins_for(I.Doc(word), [rid]))
            self.assertNotEqual(got[0]['pins'], pins)
            self.assertEqual(got[1:], [{'axiom': 'F2', 'pins': {rid: 'outdated'}}, {'axiom': 'F3'}])


class InsideATerm(unittest.TestCase):
    """a field, a value, a meaning or a setting comes and goes, without writing the term again"""
    BOX = """context Boxes
glossary
  Box: a box, with everything that a person
    wrote on it.
    size count, kind small | big, note text   # what is on it
    by Person, colour red | green
      | blue fixed
    b is heavy means b.size > 9
      and b.kind is big      # as weighed
  Lid: a lid.

settings
  most 3, people [ann, bob],   # who
  opens 09:00

commands
  add_box(new Box id, size, kind, note, colour)
    then create Box id with size, kind, note, by = actor, colour  [R1]
"""

    def there_and_back(self, line, old=None):
        old = old or self.BOX
        a = make('  ' + line)
        t, _ = I.apply(old, a)
        self.assertNotEqual(I.canonical_hash(I.Doc(t)), I.canonical_hash(I.Doc(old)), line)
        back = I.revert(t, a)[0]
        self.assertEqual(I.canonical_hash(I.Doc(back)), I.canonical_hash(I.Doc(old)), line)
        if line.startswith('add'):
            self.assertEqual(back, old, line)
        return t

    def box(self, t, term='Box'):
        return {k: v.get('vals', v['k']) for k, v in fllc.Spec(t).terms[term]['fields'].items()}

    def test_a_field(self):
        t = self.there_and_back('add field to Box: weight optional count')
        self.assertEqual(self.box(t), dict(self.box(self.BOX), weight='int'))
        t = self.there_and_back('add field to Lid: box Box')
        self.assertIn('  Lid: a lid.\n    box Box\n\nsettings', t)
        t = self.there_and_back('remove field from Box: size count')
        self.assertIn('    kind small | big, note text   # what is on it', t)
        t = self.there_and_back('remove field from Box: note text')
        self.assertIn('    size count, kind small | big   # what is on it', t)
        t = self.there_and_back('remove field from Box: colour red | green | blue fixed')
        self.assertEqual(list(self.box(t)), ['size', 'kind', 'note', 'by'])
        self.assertIn('    by Person\n    b is heavy', t)
        t = self.there_and_back('add field to Box: ' + 'x' * 60 + ' text')         # no room on that line
        self.assertEqual(len(self.box(t)), 6)

    def test_a_value(self):
        t = self.there_and_back('add value to Box.kind: huge')
        self.assertIn('kind small | big | huge, note text', t)
        t = self.there_and_back('add value to Box.colour: pink')
        self.assertIn('      | blue | pink fixed', t)
        self.assertTrue(fllc.Spec(t).terms['Box']['fields']['colour']['fixed'])
        for v in ('red', 'green', 'blue'):
            t = self.there_and_back('remove value from Box.colour: ' + v)
            self.assertEqual(self.box(t)['colour'], [x for x in ('red', 'green', 'blue') if x != v])

    def test_a_type(self):
        t, _ = I.apply(self.BOX, make('  set Box.size to "optional count", was count'))
        self.assertIn('size optional count, kind', t)
        a = make('  set Box.colour to "text", was "red | green | blue fixed"')
        t, _ = I.apply(self.BOX, a)
        self.assertIn('    by Person, colour text\n    b is heavy', t)
        self.assertEqual(I.canonical_hash(I.Doc(I.revert(t, a)[0])), I.canonical_hash(I.Doc(self.BOX)))

    def test_a_field_called_definition(self):
        old = self.BOX.replace('size count,', 'size count, definition text,')
        a = make('  set Box.definition to "optional text", was text')
        t, _ = I.apply(old, a)
        self.assertIn('definition optional text,', t)
        self.assertEqual(I.revert(t, a)[0], old)
        t, _ = I.apply(old, make('  set Lid.definition to "a cover.", was "a lid."'))
        self.assertIn('Lid: a cover.', t)

    def test_a_meaning(self):
        t = self.there_and_back('add meaning to Box: b is light means b.size < 3')
        self.assertIn('# as weighed\n    b is light means b.size < 3\n  Lid', t)
        self.there_and_back('add meaning to Lid: twice(n count) means n × 2')
        t = self.there_and_back('remove meaning from Box: b is heavy means b.size > 9 and b.kind is big')
        self.assertIn('      | blue fixed\n      # as weighed\n  Lid: a lid.', t)       # a comment is never thrown away

    def test_a_setting(self):
        self.assertIn('opens 09:00, closes 18:00', self.there_and_back('add setting closes 18:00'))
        self.assertIn('  most 3,   # who', self.there_and_back('remove setting people [ann, bob]'))
        t, _ = I.apply(self.BOX, make('  set setting.opens to 10:00, was 09:00'))             # not on the first line
        self.assertIn('  opens 10:00\n', t)
        last = 'context B\nglossary\n  Box: a box.\nsettings   # one\n  # two\n  most 3   # three\n\ncommands\n  go(x count)\n'
        self.assertIn('  Box: a box.\n   # one\n  # two\n  # three\n\ncommands', self.there_and_back('remove setting most 3', last))
        none = self.BOX.replace(self.BOX[self.BOX.index('settings'):self.BOX.index('commands')], '')
        self.assertIn('settings\n  most 3\n', self.there_and_back('add setting most 3', none))

    def test_a_layout_in_which_one_part_cannot_be_changed_alone(self):
        """what is left is what fllc reads, also when a next line stood deeper because of the part that went"""
        head, tail = 'context Boxes\nglossary\n', '\ncommands\n  go(x count)\n    refuses x > 3 as big  [R1]\n'
        for term, line, fields, meanings in (
                ('  Box: a box that\n    is square.\n    size count,\n      kind small | big\n', 'remove field from Box: size count', ['kind'], 0),
                ('  Box: a box.\n    colour red | green\n    size count,\n      note text   # by hand\n', 'remove field from Box: size count', ['colour', 'note'], 0),
                ('  Box: a box, with\n      more words.\n    size count\n', 'add meaning to Box: b is big means b.size > 9', ['size'], 1),
                ('  Box: a box, with\n      more words.\n    b is big means b = b\n', 'add field to Box: size count', ['size'], 1),
                ('  Box: a box.\n    size count, colour red | green\n      | blue, note text\n', 'set Box.colour to text, was "red | green | blue"',
                 ['size', 'colour', 'note'], 0)):
            old = head + term + tail
            a = make('  ' + line)
            t, _ = I.apply(old, a)
            s = fllc.Spec(t)
            self.assertEqual((sorted(s.terms['Box']['fields']), len(s.preds)), (sorted(fields), meanings), t)
            self.assertEqual([f for f in s.findings if f[0] == 'error'], [])
            self.assertEqual(s.terms['Box']['def'], fllc.Spec(old).terms['Box']['def'])
            self.assertEqual('by hand' in t, 'by hand' in old)
            self.assertEqual(I.canonical_hash(I.Doc(I.revert(t, a)[0])), I.canonical_hash(I.Doc(old)))

    def test_what_does_not_apply(self):
        for line, says in (('add field to Box: size text', 'already exists'), ('add field to Tin: size count', 'not a term'),
                           ('remove field from Box: size text', 'it is "size count"'), ('add value to Box.size: big', 'no list of values'),
                           ('remove value from Box.kind: big', 'one value only'), ('add value to Box.kind: big', 'already has'),
                           ('add meaning to Box: x is heavy means x.size > 1', 'already has one'), ('add setting most 4', 'already exists'),
                           ('remove setting most 4', 'it is "most 3"'), ('set Box.size to "count, extra text", was count', 'cannot stand here'),
                           ('set Box.size to "count # hi", was count', ''), ('set Box.size to text, was text', 'it is "count"')):
            with self.assertRaises(I.IncError, msg=line) as e:
                I.apply(self.BOX, make('  ' + line))
            self.assertIn(says, str(e.exception), line)
        for line in ('add field to Box: a text, b text', 'add field to Box: a', 'add field Box: a text', 'add value to Box: x',
                     'add value to Box.kind: x | y', 'toggle', 'depends x', 'add meaning to Box: heavy', 'add setting x', 'remove field Box.size'):
            with self.assertRaises(I.IncError, msg=line):
                make('  ' + line)

    def test_two_stories_on_one_term(self):
        def both(a, b, text=self.BOX):
            ok, clashes, needs = I.commute(text, make('  ' + a, 'A'), make('  ' + b, 'B'))
            return 'ok' if ok else 'clash' if clashes else 'needs'
        rule = 'add rule to add_box: refuses '
        self.assertEqual(both('add field to Box: weight count', 'add field to Box: owner text'), 'ok')
        self.assertEqual(both('add value to Box.kind: huge', 'add value to Box.kind: tiny'), 'ok')
        self.assertEqual(both('add setting closes 18:00', 'add setting later 2'), 'ok')
        self.assertEqual(both('add field to Box: weight count', 'add field to Box: weight text'), 'clash')
        self.assertEqual(both('add value to Box.kind: huge', 'set Box.kind to text, was "small | big"'), 'clash')
        self.assertEqual(both('add value to Box.kind: huge', 'remove field from Box: kind small | big'), 'clash')
        self.assertEqual(both('add field to Box: weight count', 'retire Box'), 'clash')
        self.assertEqual(both('remove field from Box: note text', rule + 'some Box b: b.note is empty as x  [R9]'), 'clash')
        self.assertEqual(both('add field to Box: weight count', rule + 'some Box b: b.weight > 3 as x  [R9]'), 'needs')
        self.assertEqual(both('add setting limit 3', rule + 'size > limit as x  [R9]'), 'needs')
        self.assertEqual(both('add value to Box.kind: huge', rule + 'kind is huge as x  [R9]'), 'needs')
        self.assertEqual(both('add meaning to Box: b is light means b.size < 3', rule + 'some light Box b: b.size > 1 as x  [R9]'), 'needs')
        # the word is there already, on another term
        self.assertEqual(both('add field to Lid: size count', rule + 'some Lid l: l.size > 3 as x  [R9]'), 'needs')
        self.assertEqual(both('add value to Box.kind: red', rule + 'kind is red as x  [R9]'), 'needs')
        self.assertEqual(both('add meaning to Lid: l is heavy means l = l', rule + 'some heavy Lid l: l = l as x  [R9]'), 'needs')
        self.assertEqual(both('add field to Box: when date', 'set Box.size to text, was count'), 'ok')
        # the same new word in two stories is no reason to wait for each other
        for a, b in (('add field to Box: memo text', 'add field to Lid: memo text'), ('add value to Box.kind: lost', 'add value to Box.colour: lost'),
                     ('add field to Box: memo text', 'add term Tin: a tin with a memo.'), ('add field to Box: memo text', rule + 'size > 4 as memo  [R9]'),
                     ('add meaning to Box: b is light means b.size < 3', 'add meaning to Lid: l is light means l = l'),
                     ('remove value from Box.colour: red', rule + 'size > 4 as red  [R9]')):
            self.assertEqual(both(a, b), 'ok', (a, b))
        self.assertEqual(both('add term Tin: a tin.', 'add field to Tin: size count'), 'needs')

    def test_a_story_says_what_is_done_to_a_text_that_is_sent(self):
        """`set book.inputs` with `trimmed` or `cut at 80` behind a text, and a new command that has them"""
        import fllc
        from test_notation import SENT
        a = make('  set add.inputs to "new Box id, label trimmed cut at 20, note, size", was "new Box id, label trimmed, note cut at 12, size"\n'
                 '  add command relabel(known box, label text trimmed)\n    then box.label becomes label [S10]', 'A')
        after = fllc.Spec(I.apply(SENT, a)[0])
        self.assertEqual([f for f in fllc.check_text(after.text, light=True).findings if f[0] == 'error'], [])
        self.assertEqual((after.commands['add']['shapes'], after.commands['relabel']['shapes']), ({'label': {'trimmed': True, 'cut': 20}}, {'label': {'trimmed': True}}))
        with self.assertRaises(I.IncError) as e:                   # written against a spec that takes the label as it is typed
            I.apply(SENT, make('  set add.inputs to "new Box id, label trimmed cut at 20, note, size", was "new Box id, label, note cut at 12, size"', 'B'))
        self.assertIn('it is "new Box id, label trimmed, note cut at 12, size"', str(e.exception))
        odd = I.apply(SENT, make('  set add.inputs to "new Box id, label trimmed, note cut at 12, size trimmed", was "new Box id, label trimmed, note cut at 12, size"', 'C'))[0]
        self.assertEqual([f[2] for f in fllc.check_text(odd, light=True).findings if f[0] == 'error'], ['add: size is no text: only a text that is sent can be trimmed'])

    def test_what_goes_into_a_command_and_who_gives_it(self):
        line = next(l for l in TEXT.split('\n') if l.strip().startswith('book('))
        inputs, by = re.match(r'\s*book\((.*)\)(?: by (.+?))?\s*$', line).groups()
        a = make(f'  set book.inputs to "{inputs}, urgent yes/no", was "{inputs}"', 'A')
        t, undo = I.apply(TEXT, a)
        self.assertIn(line.replace(inputs, inputs + ', urgent yes/no'), t)
        doc = I.Doc(t); I._apply_op(doc, undo[0])
        self.assertEqual(doc.text(), I.Doc(TEXT).text())
        uses = make('  add rule to book: refuses urgent as not_now  [R50]', 'B')
        self.assertEqual(I.commute(TEXT, a, uses)[1:], ([], ['B needs the input urgent of book, which A adds']))
        plain = make('  add rule to book: refuses attendees > 9 as big  [R51]', 'C')
        self.assertTrue(I.commute(TEXT, a, plain)[0])
        self.assertFalse(I.commute(TEXT, a, make(f'  set book.inputs to "{inputs}, late yes/no", was "{inputs}"', 'D'))[0])
        with self.assertRaises(I.IncError):
            I.apply(TEXT, make('  set book.inputs to "a count", was "b count"', 'E'))
        self.assertIn(f'book({inputs}) by Boss', I.apply(TEXT, make(f'  set book.by to Boss, was "{I.norm(by.split("#")[0])}"', 'F'))[0])

    def test_the_line_of_a_command_keeps_its_comments(self):
        spec = ('context A\nglossary\n  Box: a box.\n    n count\ncommands\n  tidy()  # every night\n    then for every Box b with b.n > 1: b.n becomes 0  [R1]\n'
                '  fill(known box,   # which one\n       n count,     # how many\n       late yes/no) by Member  # done\n    then box.n becomes n  [R2]\n')
        for cmd, field, old, new in (('tidy', 'inputs', '', 'late yes/no'), ('tidy', 'by', '', 'Member'), ('fill', 'by', 'Member', ''),
                                     ('fill', 'by', 'Member', 'Member, Boss'), ('fill', 'inputs', 'known box, n count, late yes/no', 'known box, n count, late yes/no, k count'),
                                     ('fill', 'inputs', 'known box, n count, late yes/no', 'known box, k count, late yes/no'),
                                     ('fill', 'inputs', 'known box, n count, late yes/no', 'known box, n count')):
            t, undo = I.apply(spec, make(f'  set {cmd}.{field} to "{new}", was "{old}"', 'A'))
            self.assertEqual(I.fields_of('commands', I.Doc(t).find(cmd)[2])[field][0], new)
            self.assertEqual(t.count('#'), spec.count('#'), t)
            doc = I.Doc(t); I._apply_op(doc, undo[0])
            self.assertEqual(I.canonical_hash(doc), I.canonical_hash(I.Doc(spec)))
            if new != 'known box, n count':                  # (what goes with its line comes back on the line before it)
                self.assertEqual(doc.text(), spec)
        for field, new in (('inputs', 'a count) by X'), ('by', 'Member # b'), ('by', 'A) x')):
            with self.assertRaises(I.IncError):
                I.apply(spec, make(f'  set tidy.{field} to "{new}", was ""', 'A'))

    def test_behind_a_toggle(self):
        a = make('  toggle t\n  add setting limit 3\n  add rule to book: refuses attendees > limit as big  [R50 business]', 'A')
        t = I.toggled_spec(TEXT, [a])
        self.assertIn('limit 3', t)
        self.assertIn('refuses toggle_t = 1 and (attendees > limit) as big', t)
        b = make('  add rule to cancel: refuses booking.attendees > limit as big  [R51]', 'B')
        self.assertIn('B needs the setting limit, which A adds behind the toggle t', I.toggles_at_once(TEXT, [a, b])[2])
        self.assertEqual(I.leaks(TEXT, [a]), [])
        with self.assertRaises(I.Unguardable):
            I.toggled_spec(TEXT, [make('  toggle t\n  remove setting max_minutes 240', 'A')])

    def test_every_term_of_every_spec(self):
        """a part comes and leaves without a trace, and what the checker reads is changed by that part only"""
        for f in glob.glob(os.path.join(HERE, '..', 'examples', '**', '*.fll'), recursive=True):
            t = open(f).read()
            doc, spec = I.Doc(t), fllc.Spec(t)
            for it in [x for x in (doc.section('glossary') or (0, 0, []))[2] if x['key']][::6]:       # (all of them: 90 s, and they pass)
                word = ''.join(w[0].upper() + w[1:] for w in it['key'].split())
                more = fllc.Spec(self.there_and_back(f'add field to {it["key"]}: zz_new count', t))
                self.assertEqual(more.terms[word]['fields'].pop('zz_new')['k'], 'int', (f, word))
                self.assertEqual(more.terms, spec.terms, (f, word))
                for p in I.term_fields(it)[:2] + I.term_fields(it)[-1:]:
                    name = p.text.split()[0]
                    less = fllc.Spec(self.there_and_back(f'remove field from {it["key"]}: {I.norm(p.text)}', t)).terms
                    self.assertEqual({k: v for k, v in spec.terms[word]['fields'].items() if k != name}, less[word]['fields'], (f, word, name))
                    self.assertEqual({k: v for k, v in spec.terms.items() if k != word}, {k: v for k, v in less.items() if k != word})


LETTERS = """context Letters
uses Kernel.Person
  House: Owner   # who lives here

glossary
  Letter: a letter to somebody.
    code text fixed, status draft | sent

commands
  write(new Letter id, code) by Owner
    then create Letter id with code, status draft  [B1]
"""

HOUSE = """context House
publishes Owner

glossary
  Owner is a Person: someone listed in setting owners.
    p is an Owner means p in owners
  Contact: somebody we know.
    name text, code text fixed, archived yes/no
  Big Box: a box for the letters.
    size count

settings
  owners [olga]
"""

TWO = os.path.join(HERE, '..', 'examples', 'two-files')


class WordsBetweenFiles(unittest.TestCase):
    """`add use of House: Contact`, `add published Contact(name)`, `add published field to Contact: code`, and a story of
    one increment per spec file (examples/two-files)"""

    def there_and_back(self, text, body):
        """the spec after these statements; taking them back gives the text as it was, to the letter"""
        i = make(body)
        t, undo = I.apply(text, i)
        self.assertEqual(I.revert(t, i)[0], text, body)
        doc = I.Doc(t)
        for u in reversed(undo):                            # and so does what `apply` hands back to undo it
            I._apply_op(doc, u)
        self.assertEqual(doc.text(), text, body)
        self.assertNotEqual(I.canonical_hash(I.Doc(t)), I.canonical_hash(I.Doc(text)), body)
        return t

    def refused(self, text, body, *words):
        with self.assertRaises(I.IncError) as e:
            I.apply(text, make(body))
        for w in words:
            self.assertIn(w, str(e.exception))

    def test_a_word_comes_on_the_line_of_its_context(self):
        t = self.there_and_back(LETTERS.replace('   # who lives here', ''), '  add use of House: Contact\n')
        self.assertIn('uses Kernel.Person\n  House: Owner, Contact\n\nglossary', t)

    def test_not_behind_a_comment_that_is_about_other_words(self):
        t = self.there_and_back(LETTERS, '  add use of House: Contact\n  add use of House: Big Box\n')
        self.assertIn('uses Kernel.Person\n  House: Owner   # who lives here\n  House: Contact, Big Box\n\nglossary', t)
        self.assertEqual(I.Doc(t).canonical()['uses'], ['House: Big Box', 'House: Contact', 'House: Owner', 'Kernel.Person'])

    def test_a_context_that_gave_nothing_yet_gets_a_line(self):
        t = self.there_and_back(LETTERS.replace('   # who lives here', ''), '  add use of Shop: Item\n  add use of Shop: Price\n')
        self.assertIn('  House: Owner\n  Shop: Item, Price\n\nglossary', t)

    def test_the_new_line_stands_before_the_comment_that_closes_the_list(self):
        closed = LETTERS.replace('  # who lives here\n', '  # who lives here\n# Letters go by post.\n')
        t = self.there_and_back(closed, '  add use of Shop: Item\n')
        self.assertIn('  House: Owner   # who lives here\n  Shop: Item\n# Letters go by post.\n\nglossary', t)

    def test_a_line_that_stands_deeper(self):
        deep = LETTERS.replace('  # who lives here\n', '  # who lives here\n    Shop: Item, Price\n')
        t = self.there_and_back(deep, '  remove use of Shop: Price\n')
        self.assertIn('  House: Owner   # who lives here\n    Shop: Item\n\nglossary', t)
        self.assertIn('  House: Owner   # who lives here\n\nglossary', self.apply(t, '  remove use of Shop: Item\n'))

    def test_one_word_goes_and_another_comes(self):
        t = self.apply(LETTERS, '  remove use of House: Owner\n  add use of Shop: Item\n')
        self.assertIn('uses Kernel.Person\n  Shop: Item\n  # who lives here\n\nglossary', t)    # the comment of the line that went stays

    def test_the_first_word_makes_the_section(self):
        bare = LETTERS.replace('uses Kernel.Person\n  House: Owner   # who lives here\n', '')
        t = self.there_and_back(bare, '  add use of House: Owner\n')
        self.assertTrue(t.startswith('context Letters\nuses\n  House: Owner\n\nglossary\n'), t[:80])
        self.assertTrue(self.there_and_back(bare, '  add use of Kernel.Time\n').startswith('context Letters\nuses Kernel.Time\n\nglossary\n'))

    def test_a_context_alone_stands_behind_the_word_uses(self):
        t = self.there_and_back(LETTERS, '  add use of Kernel.Time\n')
        self.assertIn('uses Kernel.Person, Kernel.Time\n  House: Owner   # who lives here\n', t)
        noted = LETTERS.replace('uses Kernel.Person\n', 'uses Kernel.Person, Kernel.Time   # people and days\n')
        self.assertIn('uses Kernel.Person   # people and days\n  House', self.there_and_back(noted, '  remove use of Kernel.Time\n'))
        one = LETTERS.replace('uses Kernel.Person\n', 'uses Kernel.Person   # people\n')
        self.assertIn('context Letters\nuses   # people\n  House', self.apply(one, '  remove use of Kernel.Person\n'))
        on = LETTERS.replace('uses Kernel.Person\n', 'uses Kernel.Person,\n  Kernel.Time\n')
        self.assertIn('uses Kernel.Person, Kernel.Belgium,\n  Kernel.Time\n', self.apply(on, '  add use of Kernel.Belgium\n'))
        named = LETTERS.replace('  House: Owner   # who lives here\n', '  House: Shop\n  Shop\n')       # a word called as a context
        self.assertIn('uses Kernel.Person\n  House: Shop\n\nglossary', self.apply(named, '  remove use of Shop\n'))
        on_top = LETTERS.replace('uses Kernel.Person\n  House: Owner   # who lives here\n', 'uses House: Owner\n')
        t = I.apply(on_top, make('  add use of Kernel.Time\n'))[0]
        self.assertIn('uses Kernel.Time\n  House: Owner\n\nglossary', t)

    def test_a_word_goes_and_the_line_with_it(self):
        both = LETTERS.replace('House: Owner ', 'House: Owner, Contact ')
        self.assertIn('  House: Contact   # who lives here\n', self.apply(both, '  remove use of House: Owner\n'))
        self.assertIn('uses Kernel.Person\n\nglossary', self.apply(LETTERS.replace('   # who lives here', ''), '  remove use of House: Owner\n'))
        self.assertIn('uses\n  House: Owner   # who lives here\n', self.apply(LETTERS, '  remove use of Kernel.Person\n'))
        t = self.apply(LETTERS.replace('   # who lives here', ''), '  remove use of House: Owner\n  remove use of Kernel.Person\n')
        self.assertTrue(t.startswith('context Letters\n\nglossary\n'), t[:60])

    def apply(self, text, body):
        return I.apply(text, make(body))[0]

    def test_what_a_use_refuses(self):
        self.refused(LETTERS, '  add use of House: Owner\n', 'takes it already')
        self.refused(LETTERS, '  add use of Kernel.Person\n', 'names it already')
        self.refused(LETTERS, '  remove use of House: Contact\n', 'does not take Contact from House')
        self.refused(LETTERS, '  remove use of Shop: Owner\n', 'does not take Owner from Shop')
        self.refused(LETTERS, '  remove use of House\n', 'does not name House on its own')
        for bad, at, why in (('add use of House: Owner, Contact', 26, '"," cannot stand here: expected the end of the line'),
                             ('add use of House: contact', 21, '"contact" cannot stand here: expected a word of the glossary, with a capital'),
                             ('add use of House:', 20, 'the line stops too early: expected a word of the glossary, with a capital'),
                             ('add use of', 13, 'the line stops too early: expected the name of a context, like Docking or Kernel.Time'),
                             ('remove use of House: A, B', 25, '"," cannot stand here: expected the end of the line')):
            with self.assertRaises(I.IncError, msg=bad) as e:           # the grammar says what a statement may be
                make(f'  {bad}\n')
            self.assertEqual(str(e.exception), f'not well-formed FLL\n  increment:2:{at}: {why}\n      {bad}')

    def test_a_use_that_goes_on_in_the_next_line(self):
        on = LETTERS.replace('  House: Owner   # who lives here\n', '  House: Owner,\n    Contact\n')
        t = self.apply(on, '  add use of House: Thing\n')
        self.assertEqual(I.Doc(t).canonical()['uses'], ['House: Contact', 'House: Owner', 'House: Thing', 'Kernel.Person'])
        self.refused(on, '  remove use of House: Contact\n', 'on one line of its own, with all its words')

    def test_a_word_is_given(self):
        t = self.there_and_back(HOUSE, '  add published Contact(name, code)\n')
        self.assertIn('context House\npublishes Owner, Contact(name, code)\n\nglossary', t)
        t = self.there_and_back(HOUSE, '  add published Big Box\n')
        self.assertIn('publishes Owner, Big Box\n', t)
        bare = HOUSE.replace('publishes Owner\n', '')
        t = self.there_and_back(bare, '  add published Contact(name)\n')
        self.assertTrue(t.startswith('context House\npublishes Contact(name)\n\nglossary\n'), t[:70])
        noted = HOUSE.replace('publishes Owner\n', 'publishes Owner   # the people\n')
        self.assertIn('publishes Owner, Contact(name)   # the people\n', self.there_and_back(noted, '  add published Contact(name)\n'))
        used = bare.replace('context House\n', 'context House\nuses Kernel.Person\n  Shop: Item\n')     # after a list of words
        t = self.there_and_back(used, '  add published Contact(name)\n')
        self.assertTrue(t.startswith('context House\nuses Kernel.Person\n  Shop: Item\npublishes Contact(name)\n\nglossary\n'), t[:90])

    def test_a_list_over_lines(self):
        over = HOUSE.replace('publishes Owner\n', 'publishes Owner,\n  Contact(name),\n    Big Box\n')
        t = self.there_and_back(over, '  add published field to Contact: code\n')
        self.assertIn('publishes Owner,\n  Contact(name, code),\n    Big Box\n\nglossary', t)
        self.assertIn('publishes Owner,\n    Big Box\n\nglossary', self.apply(over, '  remove published Contact(name)\n'))
        self.assertIn('publishes Owner,\n  Contact(name)\n\nglossary', self.apply(over, '  remove published Big Box\n'))
        two = HOUSE.replace('publishes Owner\n', 'publishes Owner,\n  Contact(name)\n')
        self.assertIn('publishes Owner,\n  Contact(name), Big Box\n\nglossary', self.there_and_back(two, '  add published Big Box\n'))

    def test_one_more_field_of_a_word(self):
        given = HOUSE.replace('publishes Owner', 'publishes Owner, Contact(name), Big Box   # for the letters')
        t = self.there_and_back(given, '  add published field to Contact: code\n')
        self.assertIn('publishes Owner, Contact(name, code), Big Box   # for the letters\n', t)
        t = self.there_and_back(given, '  add published field to Big Box: size\n')
        self.assertIn('publishes Owner, Contact(name), Big Box(size)   # for the letters\n', t)
        t = self.there_and_back(given, '  remove published field from Contact: name\n')
        self.assertIn('publishes Owner, Contact, Big Box   # for the letters\n', t)

    def test_a_word_is_taken_back(self):
        given = HOUSE.replace('publishes Owner', 'publishes Owner, Contact(name, code)')
        self.assertEqual(self.apply(given, '  remove published Contact(code, name)\n'), HOUSE)
        self.assertTrue(self.apply(HOUSE, '  remove published Owner\n').startswith('context House\n\nglossary\n'))

    def test_what_giving_refuses(self):
        given = HOUSE.replace('publishes Owner', 'publishes Owner, Contact(name)')
        self.refused(HOUSE, '  add published Letter(code)\n', 'Letter is not a term of the glossary')
        self.refused(HOUSE + 'axioms\n  Polite business a letter is polite.\n', '  add published Polite\n', 'Polite is not a term of the glossary')
        self.refused(HOUSE, '  add published Contact(name, street)\n', 'Contact has no field street')
        self.refused(given, '  add published Contact(code)\n', 'published already (Contact(name))', 'add published field to Contact')
        self.refused(HOUSE, '  add published field to Contact: name\n', 'Contact is not published', 'add published Contact(name)')
        self.refused(given, '  add published field to Contact: name\n', 'published already')
        self.refused(given, '  add published field to Contact: street\n', 'Contact has no field street')
        self.refused(given, '  remove published field from Contact: code\n', 'it is not published (Contact(name))')
        self.refused(HOUSE, '  remove published Contact(name)\n', 'Contact is not published')
        self.refused(given, '  remove published Contact(name, code)\n', 'it is "Contact(name)"', 'another spec')
        self.refused(given, '  remove published Contact\n', 'it is "Contact(name)"')
        self.assertEqual(self._says(HOUSE, '  add published Contact(name, name)\n'), 'add published Contact(name, name): name stands twice')
        self.assertEqual(self._says(HOUSE, '  add published Contact(Name)\n'), 'add published Contact(Name): Contact has no field Name. Did you mean "name"?')
        for bad, at, why in (('add published contact', 17, '"contact" cannot stand here: expected "field" or a word of the glossary, with a capital'),
                             ('add published', 16, 'the line stops too early: expected "field" or a word of the glossary, with a capital'),
                             ('add published field to Contact: name, code', 39, '"," cannot stand here: expected the end of the line'),
                             ('add published field to Contact', 33, 'the line stops too early: expected ":"'),
                             ('remove published field from contact: name', 31,
                              '"contact" cannot stand here: expected a word of the glossary, with a capital')):
            with self.assertRaises(I.IncError, msg=bad) as e:           # the grammar says what a statement may be
                make(f'  {bad}\n')
            self.assertEqual(str(e.exception), f'not well-formed FLL\n  increment:2:{at}: {why}\n      {bad}')

    def test_a_list_over_lines_keeps_its_lines(self):
        over = HOUSE.replace('publishes Owner\n', 'publishes Owner,   # the people\n  Contact(name, code)   # for letters\n')
        t = self.there_and_back(over, '  add published field to Contact: archived\n')
        self.assertIn('publishes Owner,   # the people\n  Contact(name, code, archived)   # for letters\n\nglossary', t)
        t = self.there_and_back(over, '  add published Big Box(size)\n')
        self.assertIn('publishes Owner,   # the people\n  Contact(name, code), Big Box(size)   # for letters\n\nglossary', t)
        self.assertIn('publishes   # the people\n  Contact(name, code)   # for letters\n\nglossary', self.apply(over, '  remove published Owner\n'))
        self.assertIn('publishes Owner   # the people\n  # for letters\n\nglossary', self.apply(over, '  remove published Contact(name, code)\n'))
        three = HOUSE.replace('publishes Owner\n', 'publishes Owner,\n  Contact(name, code),\n  Big Box\n')
        self.assertIn('publishes Owner,\n  Contact(name, code)\n\nglossary', self.apply(three, '  remove published Big Box\n'))
        self.assertIn('publishes Owner,\n  Big Box\n\nglossary', self.apply(three, '  remove published Contact(name, code)\n'))
        under = HOUSE.replace('publishes Owner\n', 'publishes\n  Owner\n')
        self.assertIn('context House\npublishes\n  Owner, Contact(name)\n\nglossary', self.there_and_back(under, '  add published Contact(name)\n'))

    def test_a_list_that_the_grammar_does_not_read_is_left_alone(self):
        """fields over two lines and a comma with nothing behind it are no FLL: the statement is refused with the grammar's words"""
        two = HOUSE.replace('publishes Owner\n', 'publishes Owner,\n  Contact(name,\n    code)\n')
        self.assertEqual(self._says(two, '  add published field to Contact: archived\n'),
                         '`publishes` cannot be read: the line stops too early: expected a word of the glossary, with a capital, at: publishes Owner,')
        hangs = HOUSE.replace('publishes Owner\n', 'publishes Owner,\n')
        self.assertEqual(self._says(hangs, '  add published Contact(name)\n'),
                         '`publishes` cannot be read: the line stops too early: expected a word of the glossary, with a capital, at: publishes Owner,')
        mixed = LETTERS.replace('  House: Owner   # who lives here', '  House: Owner,\n  Shop: Item')
        self.assertEqual(self._says(mixed, '  add use of House: Contact\n'),
                         '`uses` cannot be read: the line stops too early: expected a word of the glossary, with a capital, at: House: Owner,')

    def test_contexts_over_lines(self):
        over = LETTERS.replace('uses Kernel.Person\n', 'uses Kernel.Person,\n  Kernel.Time\n')
        self.assertIn('uses Kernel.Person, Shop,\n  Kernel.Time\n  House: Owner   # who lives here\n\nglossary', self.there_and_back(over, '  add use of Shop\n'))
        self.assertIn('uses Kernel.Person\n  House: Owner   # who lives here\n\nglossary', self.apply(over, '  remove use of Kernel.Time\n'))
        self.assertIn('uses\n  Kernel.Time\n  House: Owner   # who lives here\n\nglossary', self.apply(over, '  remove use of Kernel.Person\n'))

    def test_the_order_of_the_words_says_nothing(self):
        a = LETTERS.replace('House: Owner ', 'House: Owner, Contact ')
        b = LETTERS.replace('House: Owner ', 'House: Contact,\n    Owner ')
        self.assertEqual(I.canonical_hash(I.Doc(a)), I.canonical_hash(I.Doc(b)))
        self.assertNotEqual(I.canonical_hash(I.Doc(a)), I.canonical_hash(I.Doc(LETTERS)))
        a = HOUSE.replace('publishes Owner', 'publishes Owner, Contact(name, code)')
        b = HOUSE.replace('publishes Owner', 'publishes Contact(code, name),\n  Owner')
        self.assertEqual(I.canonical_hash(I.Doc(a)), I.canonical_hash(I.Doc(b)))
        self.assertNotEqual(I.canonical_hash(I.Doc(a)), I.canonical_hash(I.Doc(a.replace('(name, code)', '(name)'))))

    def test_two_stories_on_these_lists(self):
        a, b = make('  add use of House: Contact\n', 'A'), make('  add use of House: Big Box\n', 'B')
        self.assertEqual(I.commute(LETTERS, a, b), (True, [], []))
        ok, clashes, _ = I.commute(LETTERS, a, make('  add use of House: Contact\n', 'B'))
        self.assertFalse(ok)
        self.assertEqual(clashes, ['both change uses.Contact of House'])
        self.assertEqual(I.commute(LETTERS, a, make('  add use of House\n', 'B')), (True, [], []))
        a, b = make('  add published Contact(name)\n', 'A'), make('  add published field to Contact: code\n', 'B')
        ok, clashes, needs = I.commute(HOUSE, a, b)
        self.assertEqual((ok, clashes), (False, []))
        self.assertTrue(any('B then A fails' in n or 'B needs' in n for n in needs), needs)
        a, b = make('  add published Contact(name)\n', 'A'), make('  add published Big Box(size)\n', 'B')
        self.assertEqual(I.commute(HOUSE, a, b), (True, [], []))

    def test_a_story_that_reads_a_word_needs_the_one_that_takes_it(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        with open(os.path.join(tmp, 'house.fll'), 'w') as f:
            f.write(HOUSE.replace('publishes Owner', 'publishes Owner, Contact(name)'))
        path = os.path.join(tmp, 'letters.fll')
        a = make('  add use of House: Contact\n', 'A')
        b = make('  add command greet(known contact) by Owner\n    refuses contact.name is empty as no_name  [B2 business]\n', 'B')
        ok, clashes, needs = I.commute(LETTERS, a, b, path)
        self.assertEqual((ok, clashes, needs), (False, [], ['B needs the use Contact of House, which A adds']))

    def test_behind_a_toggle_the_word_is_there_with_the_switch_off(self):
        i = make('  toggle beta\n  add use of House: Contact\n')
        self.assertIn('  House: Contact\n', I.toggled_spec(LETTERS, [i]))

    # ---- one story, an increment for each of two spec files
    def parts(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        for name in ('members', 'loans'):
            text = open(os.path.join(TWO, name + '.fll')).read()
            i = I.load(os.path.join(TWO, f'CARD-1.{name}.fli'))
            self.assertEqual(i.base, I.spec_hash(text), name)
            new = I.apply(text, i)[0]
            self.assertEqual(I.revert(new, i)[0], text, name)
            with open(os.path.join(tmp, name + '.fll'), 'w') as f:
                f.write(new)
        return tmp

    def test_the_story_over_two_files(self):
        tmp = self.parts()
        got = fllc.check_text(open(os.path.join(tmp, 'loans.fll')).read(), path=os.path.join(tmp, 'loans.fll'))
        self.assertEqual([f for f in got.findings if f[0] in ('error', 'warn')], [])
        self.assertTrue(any(f[1] == 'P3' and 'I1 is kept by lend_to' in f[2] for f in got.findings))

    def test_who_takes_the_word_needs_the_part_that_gives_it(self):
        tmp = self.parts()
        after = open(os.path.join(tmp, 'loans.fll')).read()
        got = fllc.check_text(after, path=os.path.join(TWO, 'loans.fll'))       # next to the members as they were
        self.assertIn(('error', 'L2', 'Members does not publish Member (it publishes Librarian)'), got.findings)

    def test_the_tools_read_the_other_file_as_the_story_leaves_it(self):
        import story
        tmp, args = self.parts(), [os.path.join(TWO, 'loans.fll'), os.path.join(TWO, 'CARD-1.loans.fli')]
        old, new, path, name = story.versions(args + ['--others', tmp])
        self.assertIn('  Member: someone who may borrow.\n    published by Members\n    name text, blocked yes/no\n', new)
        self.assertIn('    published by Members  # who works at the desk lends\n    p is a Librarian means', new)
        self.assertNotIn('Member:', old)
        self.assertEqual((path, name), (args[0], 'CARD-1 (A member borrows with the card, and a blocked member borrows nothing)'))
        with self.assertRaises(fllc.SpecError) as e:
            story.versions(args)
        self.assertEqual(str(e.exception), 'Members does not publish Member (it publishes Librarian). When another file gives it '
                         'in its own part of this story, apply that part first and say where the result stands: --others <folder>')
        with self.assertRaises(OSError) as e:
            story.versions(args + ['--others', os.path.join(tmp, 'nowhere')])
        self.assertIn('nowhere: no such folder', str(e.exception))
        p = os.path.join(tmp, 'members.fll')                  # before the story the words come from the file as it was
        with open(p) as f:
            later = f.read().replace('someone listed in setting librarians.', 'someone at the desk, listed in setting librarians.')
        with open(p, 'w') as f:
            f.write(later)
        old, new, _, _ = story.versions(args + ['--others', tmp])
        self.assertIn('Librarian is a Person: someone listed in setting librarians.', old)
        self.assertIn('Librarian is a Person: someone at the desk, listed in setting librarians.', new)

    def test_who_builds_is_told_that_a_taken_word_is_read_and_not_kept(self):
        import story
        tmp, args = self.parts(), [os.path.join(TWO, 'loans.fll'), os.path.join(TWO, 'CARD-1.loans.fli')]
        old, new, path, _ = story.versions(args + ['--others', tmp])
        s = story.story(old, new, path, tests=False)
        self.assertEqual(s['data'], ['Member of Members is read here now (this spec does not keep it)'])
        self.assertEqual(s['ask'], [])
        back = story.story(new, old, path, tests=False)
        self.assertEqual(back['data'], ['Member of Members is no longer read here (this spec does not keep it)'])
        # one more field of a word that is taken already: the things that are there are the other file's to answer for
        more = new.replace('    name text, blocked yes/no\n', '    name text, blocked yes/no, card text\n')
        self.assertNotEqual(more, new)
        s = story.story(new, more, path, tests=False)
        self.assertEqual(s['data'], ['Member.card is new (Member is a thing of Members: read here, kept there)'])
        self.assertEqual(s['ask'], [])
        own = story.story(new, new.replace('    copy text, borrower text, status out | back\n',
                                           '    copy text, borrower text, status out | back, shelf text\n'), path, tests=False)
        self.assertEqual(own['data'], ['Loan.shelf is new'])
        self.assertEqual(own['ask'], ['Loan.shelf is new and every Loan must have one: what do the Loans that are there already get?'])
        # a thing that this spec kept and now reads from another file, and the other way round
        kept = new.replace('    published by Members\n    name text, blocked yes/no\n', '    name text, blocked yes/no\n')
        self.assertNotEqual(kept, new)
        self.assertEqual(story.story(kept, new, path, tests=False)['data'], ['Member is no longer kept here: it is read from Members now'])
        self.assertEqual(story.story(new, kept, path, tests=False)['data'], ['Member is kept here now (it was read from Members)'])

    NOT = 'Members does not publish Member (it publishes Librarian)'
    HINT = '. When another file gives it in its own part of this story, apply that part first and say where the result stands: --others <folder>'

    def cli(self, *args):
        got = subprocess.run([sys.executable, os.path.join(HERE, 'increments.py'), *args], capture_output=True, text=True)
        self.assertEqual('' if got.returncode == 2 else got.stderr, '')
        return got.returncode, got.stdout + got.stderr

    def other(self, tmp, base=''):
        p = os.path.join(tmp, 'CARD-2.fli')
        with open(p, 'w') as f:
            f.write(f'increment CARD-2 for story "A copy that is back keeps no name"{base}\n  add command forget() by Librarian\n'
                    '    then for every Loan l with l.status is back: l.borrower becomes ""  [L9]\n')
        return p

    def test_the_spec_itself_takes_a_word_that_is_not_given(self):
        """two later stories on the spec that took the word: without the other file there is no verdict (and never `proved`)"""
        tmp, mine = self.parts(), tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, mine)
        shutil.copy(os.path.join(tmp, 'loans.fll'), mine)                   # the loans with CARD-1 in them …
        shutil.copy(os.path.join(TWO, 'members.fll'), mine)                 # … next to the members as they were
        spec, two, three = os.path.join(mine, 'loans.fll'), self.other(mine), os.path.join(mine, 'CARD-3.fli')
        with open(three, 'w') as f:
            f.write('increment CARD-3 for story "A copy can be lost"\n  add command lose(known loan) by Librarian\n'
                    '    then loan.status becomes back  [L10]\n')
        self.assertEqual(self.cli('independent', spec, two, three),
                         (1, f'✗ the spec before the stories: Members does not publish Member (it publishes Librarian){self.HINT}\n'))
        self.assertEqual(self.cli('independent', spec, two, three, '--others', tmp), (0, '✓ CARD-2 × CARD-3: independent, proved\n'))

    def test_the_folder_of_the_other_files_inside_the_tools(self):
        """what the command line cannot show: the kernel is never read from that folder, a folder that is not there holds
        nothing, the folder is forgotten after the command, and an answer that was remembered is not given for another folder"""
        import io, contextlib
        tmp = self.parts()
        with open(os.path.join(tmp, 'person.fll'), 'w') as f:
            f.write('context Kernel.Person\npublishes Nobody\n')
        spec = os.path.join(TWO, 'loans.fll')
        self.addCleanup(setattr, contexts, 'OTHERS', contexts.OTHERS)
        contexts.OTHERS = tmp
        self.assertEqual(os.path.realpath(fllc.find_context('Kernel.Person', spec)),
                         os.path.realpath(os.path.join(HERE, '..', 'kernel', 'person.fll')))
        self.assertEqual(fllc.find_context('Members', spec), os.path.join(tmp, 'members.fll'))
        contexts.OTHERS = None
        self.assertEqual(os.path.realpath(fllc.find_context('Members', spec)), os.path.realpath(os.path.join(TWO, 'members.fll')))
        self.assertIsNone(contexts.context_in('Members', os.path.join(tmp, 'no-such-folder')))
        self.assertIsNone(contexts.context_in('Members', os.path.join(tmp, 'members.fll')))     # a file is no folder
        self.assertIsNone(fllc.find_context('Nobody', spec))
        contexts.OTHERS = 'kept'                                                 # main puts back what stood there
        one, two = os.path.join(TWO, 'CARD-1.loans.fli'), self.other(tmp)
        with contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(I.main(['increments.py', 'independent', spec, one, two, '--others', tmp]), 0)
        self.assertEqual((said.getvalue(), contexts.OTHERS), ('✓ CARD-1 × CARD-2: independent, proved\n', 'kept'))
        text, inc = open(spec).read(), I.load(one)                           # one text, one path, two folders: two answers
        contexts.OTHERS = None
        self.assertEqual([m for _, _, m in I.read_errors(text, [inc], spec)], ['Members does not publish Member'])
        self.assertEqual([m for lv, _, m in I.check_text_raw(I.apply(text, inc)[0], spec)[1] if lv == 'error'], [self.NOT])
        contexts.OTHERS = tmp
        self.assertEqual(I.read_errors(text, [inc], spec), set())
        self.assertEqual([m for lv, _, m in I.check_text_raw(I.apply(text, inc)[0], spec)[1] if lv == 'error'], [])

    def test_an_older_copy_above_the_folder_and_a_second_file_in_it(self):
        tmp, home = self.parts(), tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home)
        after = os.path.join(home, 'after')
        os.mkdir(after)
        for name in ('loans.fll', 'members.fll'):                           # the spec, next to the members as they were …
            shutil.copy(os.path.join(TWO, name), home)
        shutil.copy(os.path.join(tmp, 'members.fll'), after)                # … and below it the members as the story leaves them
        spec, one, two = os.path.join(home, 'loans.fll'), os.path.join(TWO, 'CARD-1.loans.fli'), self.other(home)
        self.assertEqual(self.cli('independent', spec, one, two, '--others', after), (0, '✓ CARD-1 × CARD-2: independent, proved\n'))
        self.assertEqual(self.cli('independent', spec, one, two), (1, f'✗ CARD-1: {self.NOT}{self.HINT}\n'))
        shutil.copy(os.path.join(TWO, 'members.fll'), os.path.join(after, 'members-old.fll'))
        twice = f'✗ --others {after}: members-old.fll and members.fll both say `context Members`; keep one file per context in that folder\n'
        self.assertEqual(self.cli('independent', spec, one, two, '--others', after), (1, twice))
        self.assertEqual(self.cli('backlog', spec, one, two, '--others', after), (1, twice))
        self.assertEqual(contexts.context_in('Members', after), os.path.join(after, 'members-old.fll'))   # where the spec stands: the first by name, as always

    def test_a_second_file_of_a_context_that_only_a_story_takes(self):
        """the spec before the stories reads well; the folder is wrong for what the first story takes: no verdict either"""
        tmp = self.parts()
        for name in ('house.fll', 'house-old.fll'):
            with open(os.path.join(tmp, name), 'w') as f:
                f.write(HOUSE)
        spec, two, takes = os.path.join(TWO, 'loans.fll'), self.other(tmp), os.path.join(tmp, 'CARD-4.fli')
        with open(takes, 'w') as f:
            f.write('increment CARD-4 for story "The owner of the house may lend"\n  add use of House: Owner\n')
        twice = f'✗ --others {tmp}: house-old.fll and house.fll both say `context House`; keep one file per context in that folder\n'
        self.assertEqual(self.cli('independent', spec, takes, two, '--others', tmp), (1, twice))
        self.assertEqual(self.cli('independent', spec, two, takes, '--others', tmp), (1, twice))
        os.remove(os.path.join(tmp, 'house-old.fll'))
        self.assertEqual(self.cli('independent', spec, takes, two, '--others', tmp), (0, '✓ CARD-4 × CARD-2: independent, proved\n'))

    def test_odd_command_lines(self):
        tmp = self.parts()
        spec, one, two = os.path.join(TWO, 'loans.fll'), os.path.join(TWO, 'CARD-1.loans.fli'), self.other(tmp)
        proved = (0, '✓ CARD-1 × CARD-2: independent, proved\n')
        self.assertEqual(self.cli('--others', tmp, 'independent', spec, one, two), proved)             # an option may stand anywhere
        self.assertEqual(self.cli('independent', '--others', tmp, spec, one, two), proved)
        self.assertEqual(self.cli('independent', spec, one, two, '--others', tmp, '--others', tmp), (2, '✗ --others is given twice\n'))
        self.assertEqual(self.cli('independent', spec, one, two, '--others', ''), (2, '✗ --others needs a value behind it\n'))
        self.assertEqual(self.cli('independent', spec, one, '--others', tmp), (2, '✗ independent takes two stories behind the spec\n'))
        self.assertEqual(self.cli('commute', spec, one), (2, '✗ commute takes two stories behind the spec\n'))
        self.assertEqual(self.cli('gate', spec), (2, '✗ gate takes a story behind the spec\n'))
        self.assertEqual(self.cli('apply', spec), (2, '✗ apply takes a story behind the spec\n'))
        bad = os.path.join(tmp, 'bad.fll')
        with open(bad, 'w') as f:
            f.write(open(spec).read().replace('status out | back', 'status out |'))
        three = os.path.join(tmp, 'CARD-3.fli')
        with open(three, 'w') as f:
            f.write('increment CARD-3 for story "A copy can be lost"\n  add command lose(known loan) by Librarian\n'
                    '    then loan.status becomes back  [L10]\n')
        self.assertEqual(self.cli('independent', bad, two, three), (1, '✗ the spec before the stories cannot be read: line 8, column 43: '
                         'the line stops too early: expected a word: copy text, borrower text, status out |\n'))

    def test_two_stories_next_to_the_other_file(self):
        tmp = self.parts()
        spec, one, two = os.path.join(TWO, 'loans.fll'), os.path.join(TWO, 'CARD-1.loans.fli'), self.other(tmp)
        self.assertEqual(self.cli('independent', spec, one, two, '--others', tmp), (0, '✓ CARD-1 × CARD-2: independent, proved\n'))
        self.assertEqual(self.cli('independent', spec, one, two), (1, f'✗ CARD-1: {self.NOT}{self.HINT}\n'))   # next to the members as they were
        self.assertEqual(self.cli('independent', spec, two, one), (1, f'✗ CARD-1: {self.NOT}{self.HINT}\n'))
        self.assertEqual(self.cli('backlog', spec, one, two, '--others', tmp),
                         (0, '✓ CARD-1 × CARD-2: independent, proved\nlinked groups (each is applied as one increment):\n'
                             '  CARD-1\n  CARD-2\n= 1 pairs, 0 dependent, 2 groups\n'))
        self.assertEqual(self.cli('backlog', spec, one, two), (1, f'✗ CARD-1: {self.NOT}{self.HINT}\n'))
        code, out = self.cli('toggles', spec, one, two, '--others', tmp)
        self.assertEqual((code, out.split(':')[0], 'does not publish' in out), (0, '✓ all 1 combinations of 0 toggles in one run', False))
        code, out = self.cli('toggles', spec, one, two)
        self.assertEqual((code, f'[L2] {self.NOT}' in out), (1, True))
        self.assertEqual(self.cli('independent', spec, one, two, '--others', 'nowhere'), (2, '✗ --others nowhere: no such folder\n'))
        self.assertEqual(self.cli('independent', spec, one, two, '--others'), (2, '✗ --others needs a value behind it\n'))
        empty = os.path.join(tmp, 'empty')                    # a folder without the file: the word is not looked for around it
        os.mkdir(empty)
        self.assertEqual(self.cli('independent', spec, one, two, '--others', empty),
                         (1, f'✗ CARD-1: {self.NOT}. --others {empty} holds no spec file that gives it\n'))

    def test_the_gate_reads_the_other_file_and_keeps_the_spec_s_own_history(self):
        tmp = self.parts()                                    # the other file as the story leaves it
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home)
        for name in ('members', 'loans'):
            shutil.copy(os.path.join(TWO, name + '.fll'), home)
        spec = os.path.join(home, 'loans.fll')
        base = f', based on {I.spec_hash(open(spec).read())}'
        two = self.other(home, base)
        self.assertEqual(self.cli('apply', spec, os.path.join(TWO, 'CARD-1.loans.fli'), '--others', tmp)[0], 0)
        self.assertEqual(self.cli('gate', spec, two, os.path.join(TWO, 'CARD-1.loans.fli'), '--others', tmp)[1].split('\n')[0],
                         '✓ may be applied: CARD-2')
        self.assertEqual(self.cli('gate', spec, two, os.path.join(TWO, 'CARD-1.loans.fli')), (1, f'✗ CARD-1: {self.NOT}{self.HINT}\n'))
        # a story that retired a rule: what it was stands in the history next to the spec, not in the folder of the other files
        shutil.copy(os.path.join(TWO, 'loans.fll'), spec)
        os.remove(os.path.join(home, 'loans.history.json'))
        gone = os.path.join(home, 'GONE.fli')
        with open(gone, 'w') as f:
            f.write(f'increment GONE for story "Nobody takes a copy back at the desk"{base}\n  retire L3\n')
        self.assertEqual(self.cli('apply', spec, gone)[0], 0)
        self.assertTrue(os.path.exists(os.path.join(home, 'loans.history.json')))
        for more in ((), ('--others', tmp)):
            self.assertEqual(self.cli('gate', spec, two, gone, *more)[1].split('\n')[0], '✓ may be applied: CARD-2', more)

    def test_the_folder_is_read_and_nothing_around_it(self):
        import story
        tmp, args = self.parts(), [os.path.join(TWO, 'loans.fll'), os.path.join(TWO, 'CARD-1.loans.fli')]
        empty = os.path.join(tmp, 'empty')                    # the files of the story stand right above this folder
        os.mkdir(empty)
        with self.assertRaises(fllc.SpecError) as e:
            story.versions(args + ['--others', empty])
        self.assertEqual(str(e.exception), f'{self.NOT}. --others {empty} holds no spec file that gives it')
        self.assertIsNone(contexts.OTHERS)                      # and the folder is forgotten after the reading
        with self.assertRaises(OSError) as e:
            story.versions(['--from', args[0], os.path.join(tmp, 'loans.fll'), '--others', tmp])
        self.assertEqual(str(e.exception), '--others goes with a story (.fli): with --from, each spec is read next to its own file')
        contexts.OTHERS = tmp
        self.addCleanup(setattr, contexts, 'OTHERS', None)
        there = fllc.find_context('Members', args[0])
        self.assertEqual(there, os.path.join(tmp, 'members.fll'))
        self.assertTrue(fllc.find_context('Kernel.Person', args[0]).endswith(os.path.join('kernel', 'person.fll')))
        contexts.OTHERS = empty
        self.assertEqual(os.path.abspath(fllc.find_context('Members', args[0])), os.path.abspath(os.path.join(TWO, 'members.fll')))

    def test_a_second_story_after_the_one_over_two_files(self):
        import story
        tmp = self.parts()
        args = [os.path.join(TWO, 'loans.fll'), os.path.join(TWO, 'CARD-1.loans.fli'), self.other(tmp)]
        old, new, path, name = story.versions(args + ['--others', tmp])
        self.assertIn('  Member: someone who may borrow.\n    published by Members\n', old)       # the first story took it
        self.assertIn('lend_to(', old)
        self.assertNotIn('forget()', old)
        self.assertIn('forget()', new)
        self.assertEqual(name, 'CARD-2 (A copy that is back keeps no name)')
        with self.assertRaises(fllc.SpecError) as e:
            story.versions(args)
        self.assertEqual(str(e.exception), self.NOT + self.HINT)

    def test_a_comment_stays_when_its_words_go(self):
        t = I.apply(LETTERS, make('  remove use of House: Owner\n'))[0]
        self.assertIn('uses Kernel.Person\n  # who lives here\n\nglossary', t)
        back = I.revert(t, make('  remove use of House: Owner\n'))[0]
        self.assertIn('uses Kernel.Person\n  House: Owner\n  # who lives here\n\nglossary', back)
        alone = LETTERS.replace('uses Kernel.Person\n  House: Owner   # who lives here\n', 'uses House: Owner   # who lives here\n')
        self.assertNotEqual(alone, LETTERS)
        t = I.apply(alone, make('  remove use of House: Owner\n'))[0]      # the whole section goes
        self.assertTrue(t.startswith('context Letters\n# who lives here\n\nglossary\n'), t[:80])
        given = HOUSE.replace('publishes Owner\n', 'publishes Owner,   # the people\n  Contact(name)   # whom we write\n')
        t = I.apply(given, make('  remove published Contact(name)\n'))[0]
        self.assertIn('publishes Owner   # the people\n  # whom we write\n\nglossary', t)
        t = I.apply(HOUSE.replace('publishes Owner\n', 'publishes Owner   # the people\n'), make('  remove published Owner\n'))[0]
        self.assertTrue(t.startswith('context House\n# the people\n\nglossary\n'), t[:80])

    def test_a_word_on_the_last_of_three_lines(self):
        given = HOUSE.replace('publishes Owner\n', 'publishes Owner,\n  Contact(name, code),\n  Big Box\n')
        t = self.there_and_back(given, '  add published field to Big Box: size\n')
        self.assertIn('publishes Owner,\n  Contact(name, code),\n  Big Box(size)\n\nglossary', t)

    def test_a_new_line_stands_as_deep_as_the_others(self):
        t = self.there_and_back(LETTERS.replace('  House: Owner   # who lives here', '    House: Owner'), '  add use of Shop: Item\n')
        self.assertIn('uses Kernel.Person\n    House: Owner\n    Shop: Item\n\nglossary', t)

    def test_a_comma_that_carries_on_stays(self):
        given = LETTERS.replace('  House: Owner   # who lives here', '  House: Owner,\n    Contact')
        t = self.there_and_back(given, '  add use of House: Big Box\n')
        self.assertIn('uses Kernel.Person\n  House: Owner, Big Box,\n    Contact\n\nglossary', t)

    def test_a_word_that_is_published_twice(self):
        twice = HOUSE.replace('publishes Owner\n', 'publishes Owner, Contact(name), Contact(code)\n')
        for body in ('  add published field to Contact: archived\n', '  remove published Owner\n', '  add published Big Box(size)\n'):
            with self.assertRaises(I.IncError) as e:
                I.apply(twice, make(body))
            self.assertTrue(str(e.exception).endswith(': `publishes` names Contact twice; write it once first'), str(e.exception))

    def test_what_a_refusal_says(self):
        says = self._says
        self.assertEqual(says(LETTERS, '  remove use of House: Contact\n'), 'remove use of House: Contact: this spec does not take Contact from House')
        self.assertEqual(says(LETTERS, '  add use of House: Owner\n'), 'add use of House: Owner: this spec takes it already')
        some = HOUSE.replace('publishes Owner\n', 'publishes Owner, Contact(name)\n')
        self.assertEqual(says(some, '  remove published field from Contact: code\n'),
                         'remove published field code from Contact: it is not published (Contact(name))')
        self.assertEqual(says(some, '  add published field to Contact: name\n'), 'add published field name to Contact: it is published already')
        over = LETTERS.replace('  House: Owner   # who lives here', '  House: Owner,\n    Contact')
        self.assertEqual(says(over, '  remove use of House: Contact\n'), 'remove use of House: Contact: cannot be written into this `uses`; '
                         'write each context that gives words on one line of its own, with all its words')
        first = LETTERS.replace('uses Kernel.Person\n  House: Owner   # who lives here', 'uses House: Owner,\n    Contact')
        self.assertEqual(says(first, '  add use of Shop\n'), 'add use of Shop: cannot be written into this `uses`; '   # what the tool wrote
                         'write each context that gives words on one line of its own, with all its words')          # cannot be read: its own words
        self.assertEqual(says(LETTERS, '  add nothing at all\n'), 'not well-formed FLL\n  increment:2:7: "nothing" cannot stand here: expected "axiom" or '
                         '"command" or "field" or "invariant" or "meaning" or "obligation" or "promise" or "published" or …\n      add nothing at all')
        self.assertEqual(says(LETTERS, '  remove nothing at all\n'), 'not well-formed FLL\n  increment:2:10: "nothing" cannot stand here: expected "field" '
                         'or "from" or "meaning" or "published" or "setting" or "use" or "value"\n      remove nothing at all')

    def _says(self, text, body):
        with self.assertRaises(I.IncError) as e:
            I.apply(text, make(body))
        return str(e.exception)

    def test_a_list_that_cannot_be_read_is_compared_as_it_is_written(self):
        odd = HOUSE.replace('publishes Owner\n', 'publishes owner\n')
        self.assertEqual(I.Doc(odd).canonical()['publishes'], ['owner'])
        self.assertNotEqual(I.canonical_hash(I.Doc(odd)), I.canonical_hash(I.Doc(HOUSE)))


class TheRoomStories(unittest.TestCase):
    def test_each_story_gives_the_next_spec(self):
        """the five stories of loop/rooms as increments: the spec after each is the one that was measured, and each can be undone"""
        room = os.path.join(HERE, '..', 'loop', 'rooms')
        for n in range(1, 6):
            old, new = (open(os.path.join(room, 'specs', f'{k}.fll')).read() for k in (n - 1, n))
            a = I.load(os.path.join(room, 'stories', f'ROOM-{n}.fli'))
            self.assertEqual(a.base, I.spec_hash(old))
            t, undo = I.apply(old, a)
            self.assertEqual(I.canonical_hash(I.Doc(t)), I.canonical_hash(I.Doc(new)), a.name)
            self.assertEqual(I.revert(t, a, history(undo, a.name))[0], old, a.name)


class LongDefinition(unittest.TestCase):
    """a definition that goes on over more lines is one text"""
    SPEC = """context Shop
uses Kernel.Templates

glossary
  Capture: something that was read.
    label text
  Amount: an amount of something,
    kept for a while.
    n count

commands
  add_amount(new Amount id, n)
    then create Amount id with n  [A2]
"""

    def set(self, was, to):
        return I.apply(self.SPEC, make(f'  set Amount.definition to "{to}", was "{was}"\n'))

    def test_it_can_be_changed(self):
        for to in ('an amount of something, kept for a year.', 'an amount.'):
            text, _ = self.set('an amount of something, kept for a while.', to)
            self.assertEqual(fllc.Spec(text).terms['Amount']['def'], to)
            self.assertNotIn('for a while', text)
            self.assertIn('    n count\n', text)
            self.assertEqual(I.findings(text)[1] and [f for f in I.findings(text)[1] if f[0] == 'error'], [])

    def test_half_of_it_is_not_what_it_was(self):
        with self.assertRaises(I.IncError):
            self.set('an amount of something,', 'an amount.')


if __name__ == '__main__':
    unittest.main()
