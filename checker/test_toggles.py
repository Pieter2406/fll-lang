#!/usr/bin/env python3
"""Tests for spec toggles: every mix of on and off (diffs/toggles.py, diffs/mixes.py). Run: python3 test_toggles.py"""
import contextlib, io, os, pathlib, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import increments as I

SPEC = os.path.join(HERE, '..', 'examples', 'room-booking.fll')
TEXT = open(SPEC).read()
BASED = I.spec_hash(TEXT)
SHRINK = '  toggle a\n  add command shrink(known booking) by Admin\n    then booking.attendees becomes 1  [R60]'


def story(name, body):
    return I.Increment(f'increment {name} for story "{name} does something", based on {BASED}\n{body}\n', name)


def wrong(*stories, text=TEXT):
    return I.toggles_at_once(text, list(stories), SPEC)[2]


def run(*bodies, flags=()):
    """(exit code, what `increments.py toggles` prints) for stories A, B, …"""
    with tempfile.TemporaryDirectory() as d:
        files = []
        for n, b in zip('ABCDEFGHIJKLMNOP', bodies):
            files.append(os.path.join(d, f'{n}.fli'))
            with open(files[-1], 'w') as f:
                f.write(f'increment {n} for story "{n} does something", based on {BASED}\n{b}\n')
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = I.main(['increments.py', 'toggles', SPEC, *files, *flags])
        return code, out.getvalue()


class Mistakes(unittest.TestCase):
    """what is wrong with the toggles themselves is said, and nothing is called proved"""
    def one(self, says, *stories):
        bad = wrong(*stories)
        self.assertEqual(len(bad), 1, bad)
        self.assertIn(says, bad[0])

    def test_a_story_that_depends_on_one_behind_a_toggle(self):
        self.one('B depends on A (toggle a) but is not in that toggle', story('A', '  toggle a\n  add rule to book: refuses attendees > 40 as big  [R60]'),
                 story('B', '  depends on A\n  add rule to book: refuses attendees > 50 as bigger  [R61]'))

    def test_two_toggles_with_one_switch(self):
        self.one('the toggles a-b and a_b would share one switch', story('A', '  toggle a-b\n  add rule to book: refuses attendees > 40 as big  [R60]'),
                 story('B', '  toggle a_b\n  add rule to book: refuses attendees > 50 as bigger  [R61]'))

    def test_a_switch_that_is_a_setting_already(self):
        a = '  toggle a\n  add rule to book: refuses attendees > 40 as big  [R60]'
        self.one('there is one with that name already', story('A', a + '\n  add setting toggle_a 0'))
        bad = wrong(story('A', a), text=TEXT.replace('max_minutes 240', 'max_minutes 240, toggle_a 3'))
        self.assertIn('there is one with that name already', bad[0])

    def test_two_toggles_in_one_story(self):
        self.one('A stands behind 2 toggles (a, b)', story('A', '  toggle a\n  toggle b\n  add rule to book: refuses attendees > 40 as big  [R60]'))

    def test_a_toggle_with_nothing_behind_it(self):
        self.one('A stands behind the toggle a but changes nothing', story('A', '  toggle a'))

    def test_two_stories_with_one_name(self):
        self.one('two stories are called A', story('A', '  toggle a\n  add rule to book: refuses attendees > 40 as big  [R60]'),
                 story('A', '  toggle b\n  add rule to book: refuses attendees > 50 as bigger  [R61]'))

    def test_a_story_that_is_not_given(self):
        code, out = run('  toggle a\n  depends on ZZ-1\n  add rule to book: refuses attendees > 40 as big  [R60]')
        self.assertEqual(code, 0)
        self.assertIn('A depends on ZZ-1, which is not among these stories', out)


class EveryMix(unittest.TestCase):
    """a mix that cannot be, or in which something can never happen, is named with the toggles that are on in it"""
    def test_a_story_that_cannot_be_applied(self):
        self.assertEqual(wrong(story('A', '  toggle a\n  add to R13.when: actor is a Member')),
                         ['with a on: does not apply: add to R13.when: "actor is a Member" is already part of it'])

    def test_a_story_that_needs_another_toggle(self):
        bad = wrong(story('A', SHRINK), story('B', '  toggle b\n  add rule to shrink: refuses booking.attendees < 3 as few  [R61]'))
        self.assertEqual(bad, ['with b on: does not apply: add R61: "shrink" is not a command of this spec'])

    def test_two_toggles_with_one_id(self):
        bad = wrong(story('A', '  toggle a\n  add rule to book: refuses attendees > 40 as big  [R60]'), story('B', '  toggle b\n  add rule to book: refuses attendees > 50 as bigger  [R60]'))
        self.assertEqual(bad, ['with a, b on: does not apply: add R60: it already exists'])

    def test_an_exception_to_a_rule_that_another_toggle_takes_away(self):
        bad = wrong(story('A', '  toggle a\n  retire R7'), story('B', '  toggle b\n  add rule to book: refuses attendees > 40 unless R7 as big  [R60 business]'))
        self.assertEqual(bad, ['with a, b on: [U1] R60: unless R7, but there is no rule R7'])

    def test_a_rule_that_can_never_apply_once_it_is_on(self):
        self.assertEqual(wrong(story('A', '  toggle a\n  add to R7.when: slot.end ≤ slot.start')),
                         ['with a on: [P2] R7: can never apply (dead rule): its condition is impossible'])

    def test_a_rule_that_only_two_toggles_together_make_dead(self):
        a, b = story('A', '  toggle a\n  add to R11.when: attendees > 9'), story('B', '  toggle b\n  add to R11.when: attendees < 9')
        self.assertEqual((wrong(a), wrong(b)), ([], []))
        self.assertEqual(wrong(a, b), ['with a, b on: [P2] R11: can never apply (dead rule): its condition is impossible'])

    def test_a_command_that_never_succeeds_once_it_is_on(self):
        bad = wrong(story('A', '  toggle a\n  add rule to book: refuses attendees ≥ 1 as closed  [R60]'))
        self.assertEqual(bad, ['with a on: [P1] book: can never be accepted (the reject rules cover every case)'])

    def test_what_stays_fine(self):
        self.assertEqual(wrong(story('A', SHRINK), story('B', '  toggle a\n  add rule to shrink: refuses booking.attendees < 3 as few  [R61]')), [])
        self.assertEqual(wrong(story('A', '  toggle a\n  retire R9'), story('B', '  toggle b\n  add rule to book: refuses attendees > 40 as big  [R60]')), [])

    def test_too_many_that_hang_together(self):
        many = [story(f'S{n}', f'  toggle t{n}\n  add to R11.when: attendees > {n}') for n in range(11)]
        with self.assertRaises(I.IncError) as e:
            wrong(*many)
        self.assertIn('11 toggles hang together', str(e.exception))

    def test_many_that_have_nothing_to_do_with_each_other(self):
        """4,096 mixes, and each of them is decided"""
        found = I.prove_all(TEXT, [story(f'S{n}', f'  toggle t{n}\n  add rule to book: refuses attendees > {100 + n} as big{n}  [R{100 + n}]') for n in range(12)], SPEC)
        self.assertEqual((found.bad, found.unsure), ([], []))


class Switching(unittest.TestCase):
    """the things that are there when a switch is thrown were made for its other side"""
    def first(self, *bodies):
        r = I.prove_all(TEXT, [story(n, b) for n, b in zip('ABC', bodies)], SPEC)
        self.assertEqual(r.bad, [])
        return r.first

    def test_a_guarantee_that_comes(self):
        (t, to, what), = self.first('  toggle a\n  add rule to book: refuses attendees < 2 as few  [R60]\n  add invariant I60 functional every active Booking b: b.attendees ≥ 2')
        self.assertEqual((t, to), ('a', 'on'))
        self.assertIn('may not keep to I60 (every active Booking b: b.attendees ≥ 2)', what)

    def test_a_guarantee_that_comes_back(self):
        (t, to, what), = self.first('  toggle a\n  retire I1\n  retire R12')
        self.assertEqual((t, to), ('a', 'off'))
        self.assertIn('may not keep to I1 (no two active Booking a, c: a.room = c.room and a.slot overlaps c.slot)', what)

    def test_a_guarantee_that_held_all_along(self):
        """R12 stays, so nobody can make two bookings that overlap while I1 is away; and R10 asks for one person already"""
        self.assertEqual(self.first('  toggle a\n  retire I1', '  toggle b\n  add invariant I60 functional every active Booking b: b.attendees ≥ 1'), [])

    def test_a_field_that_must_be_there(self):
        self.assertEqual(self.first('  toggle a\n  add field to Booking: weight count'), [('a', 'on', 'every Booking made before has no weight: give it one')])
        self.assertEqual(self.first('  toggle a\n  add field to Booking: weight optional count'), [])

    def test_each_of_two_toggles_is_told_apart(self):
        few = '  toggle {0}\n  add rule to book: refuses attendees < {1} as few{1}  [R6{1}]\n  add invariant I6{1} functional every active Booking b: b.attendees ≥ {1}'
        self.assertEqual([x[:2] for x in self.first(few.format('a', 2), few.format('b', 3))], [('a', 'on'), ('b', 'on')])

    def test_it_is_told(self):
        code, out = run('  toggle a\n  retire I1\n  retire R12')
        self.assertEqual(code, 0)
        self.assertIn('before a is switched off: what is there may not keep to I1', out)


CREATE = 'create Booking id with room, user = actor, slot, attendees, status active{0}; emits booking.created(id, room, user = actor, slot, attendees)'


class AnyChange(unittest.TestCase):
    """every change of a story can stand behind a toggle"""
    def both(self, change, *lines, bad=()):
        r = I.prove_all(TEXT, [story('A', '  toggle a\n  ' + change)], SPEC)
        self.assertEqual((r.bad, r.apart), (list(bad), {}))
        for l in lines:
            self.assertIn(l, r.text)
        return r

    def test_what_happens(self):
        old, new = CREATE.format(''), CREATE.format(', weight = 1')
        self.both(f'add field to Booking: weight count\n  set R14.then to "{new}", was "{old}"',
                  f'then when toggle_a ≠ 1, {old} [R14]', f'then when toggle_a = 1, {new} [R14_a]')

    def test_what_must_hold(self):
        self.both('set R3.requires to "slot.start mod 30 = 0", was "slot is on the Grid"',
                  'refuses toggle_a ≠ 1 and (not (slot is on the Grid)) as off_grid [R3]', 'refuses toggle_a = 1 and (not (slot.start mod 30 = 0)) as off_grid [R3_a]')

    def test_a_reason_and_a_rank(self):
        self.both('set R7.reason to way_too_long, was too_long', 'as too_long [R7 business]', 'as way_too_long [R7_a business]')
        self.both('set R7.rank to integrity, was business', 'as too_long [R7 business]', 'as too_long [R7_a integrity]')

    def test_a_line_that_one_story_changes_twice(self):
        """this crashed"""
        r = self.both('set R7.reason to way_too_long, was too_long\n  set R7.rank to integrity, was business\n  add to R7.when: attendees < 9', 'as way_too_long [R7_a integrity]')
        self.assertEqual(r.text.count('[R7'), 2)

    def test_a_guarantee(self):
        r = self.both('set I2.text to "every active Booking b: b.slot.start < b.slot.end", was "every active Booking b: b.attendees ≥ 1 and b.slot.start < b.slot.end"\n  retire R10')
        self.assertEqual([x[:2] for x in r.first], [('a', 'off')])
        self.assertIn('I2 (every active Booking b: b.attendees ≥ 1 and b.slot.start < b.slot.end)', r.first[0][2])

    def test_a_guarantee_that_breaks_is_told_by_its_own_id(self):
        bad = wrong(story('A', '  toggle a\n  set I2.text to "every active Booking b: b.attendees ≥ 2", was "every active Booking b: b.attendees ≥ 1 and b.slot.start < b.slot.end"'))
        self.assertEqual((len(bad), 'I2 can be broken by book' in bad[0], 'I2_a' in bad[0]), (1, True, False))

    def test_a_number(self):
        """`max_minutes` keeps its value while a is off; before, the new one counted in both"""
        self.both('set setting.max_minutes to 120, was 240', 'max_minutes 240,', 'max_minutes_a 120', '(slot.end - slot.start > max_minutes) as too_long [R7 business]',
                  'refuses toggle_a = 1 and (slot.end - slot.start > max_minutes_a) as too_long [R7_a business]')

    def test_a_number_that_a_new_line_of_the_story_reads(self):
        r = self.both('set setting.max_active to 1, was 2\n  add rule to book: refuses attendees > max_active * 9 as big  [R60 business]', 'attendees > max_active_a * 9')
        self.assertNotIn('R60_a', r.text)

    def test_a_number_and_a_rule_that_reads_it(self):
        r = self.both('set setting.max_minutes to 120, was 240\n  set R7.reason to way_too_long, was too_long', '> max_minutes_a) as way_too_long [R7_a business]')
        self.assertEqual(r.text.count('[R7'), 2)

    def test_a_number_that_two_toggles_change(self):
        a, b = (story(n, f'  toggle {n.lower()}\n  set setting.max_minutes to {v}, was 240') for n, v in (('A', 120), ('B', 60)))
        self.assertIn('does not apply', ' '.join(wrong(a, b)))

    def test_a_number_that_a_guarantee_reads(self):
        """what is there may last longer than the new number lets it: to be put right before a goes on"""
        t = TEXT.replace('\ninvariants\n', '\ninvariants\n  I60 functional every active Booking b: b.slot.end - b.slot.start ≤ max_minutes\n')
        self.assertNotEqual(t, TEXT)
        r = I.prove_all(t, [story('A', '  toggle a\n  set setting.max_minutes to 120, was 240')], SPEC)
        self.assertEqual((r.bad, [x[:2] for x in r.first]), ([], [('a', 'on')]))
        self.assertIn('I60', r.first[0][2])

    def test_a_number_that_a_word_reads(self):
        r = I.prove_all(TEXT, [story('A', '  toggle a\n  set setting.open_from to 09:00, was 08:00')], SPEC)
        self.assertEqual((r.bad, list(r.apart)), ([], ['a']))

    def test_a_command_that_goes(self):
        self.both('retire cancel', 'refuses toggle_a = 1 as toggled_off  [TG_cancel mandatory]')

    def test_a_sentence(self):
        self.both('add axiom A2 business Rooms are kept clean. about Booking', 'A2 business While a is on: Rooms are kept clean. about Booking')

    def test_two_toggles_change_one_rule(self):
        """the reason by one, the rank by the other: four rules, one for each mix"""
        r = I.prove_all(TEXT, [story('A', '  toggle a\n  set R7.reason to way_too_long, was too_long'), story('B', '  toggle b\n  set R7.rank to integrity, was business')], SPEC)
        self.assertEqual((r.bad, r.apart), ([], {}))
        for id in ('R7 business', 'R7_a business', 'R7_b integrity', 'R7_a_b integrity'):
            self.assertEqual(r.text.count(f'[{id}]'), 1, id)

    def test_a_command_that_is_off_protects_any_guarantee(self):
        """`zero` breaks what I2 says while a is off, but then nobody can do it: no lower-ranked rule is to blame"""
        t = TEXT.replace('I2 functional', 'I2 integrity').replace('[R4]', '[R4 integrity]').replace('[R10]', '[R10 integrity]')
        self.assertNotEqual(t, TEXT)
        a = story('A', '  toggle a\n  set I2.text to "every active Booking b: b.slot.start < b.slot.end", was "every active Booking b: b.attendees ≥ 1 and b.slot.start < b.slot.end"\n'
                       '  add command zero(known booking) by Admin\n    then booking.attendees becomes 0  [R60]')
        self.assertEqual(wrong(a, text=t), [])

    def test_a_change_without_an_on_and_off_form(self):
        """another kind of field, a rule with an exception to it: really applied in one run, left out in the other; the other toggles stay in one proof"""
        a = '  toggle a\n  set Booking.attendees to "optional count", was count'
        code, out = run(a, '  toggle b\n  retire R9')
        self.assertEqual(code, 1)
        self.assertIn('all 4 combinations of 2 toggles in 2 runs', out)
        self.assertIn('! a: set Booking.attendees has no on/off form', out)
        self.assertIn('with a on: [P3] I2 can be broken by book', out)
        r = I.prove_all(TEXT, [story('B', '  toggle b\n  add rule to book: refuses attendees > 40 unless R7 as big  [R60 business]\n  set R7.reason to way_too_long, was too_long')], SPEC)
        self.assertEqual((r.bad, list(r.apart)), ([], ['b']))
        self.assertIn('what is there when b is switched', r.unsure[-1])

    def test_a_story_that_is_really_applied_takes_the_form_from_another(self):
        """a is applied for its field, and then its exception to R7 stands in the way of what b changes in R7. This crashed"""
        a = '  toggle a\n  set Booking.attendees to "optional count", was count\n  add rule to book: refuses attendees > 40 unless R7 as big  [R60 business]'
        r = I.prove_all(TEXT, [story('A', a), story('B', '  toggle b\n  set R7.reason to way_too_long, was too_long')], SPEC)
        self.assertEqual(sorted(r.apart), ['a', 'b'])

    BIG = 'refuses attendees > room.capacity as over_capacity                                   [R11 business]'

    def test_a_part_that_goes_from_a_condition_with_or(self):
        """`a or b and c` is not `c and (a or b)`: the rule stands there twice, each as it is really written"""
        t = TEXT.replace(self.BIG, 'refuses attendees > 90 or attendees > 50 and actor is a Member as over_capacity  [R11 business]')
        self.assertNotEqual(t, TEXT)
        r = I.prove_all(t, [story('A', '  toggle a\n  remove from R11.when: attendees > 90 or attendees > 50')], SPEC)
        self.assertEqual(r.bad, [])
        for l in ('refuses toggle_a ≠ 1 and (attendees > 90 or attendees > 50 and actor is a Member) as over_capacity [R11 business]',
                  'refuses toggle_a = 1 and (actor is a Member) as over_capacity [R11_a business]'):
            self.assertIn(l, r.text)

    def test_a_part_that_goes_before_one_about_all_things(self):
        """behind `no Booking b: …` it would be a part of what is said of b"""
        t = TEXT.replace(self.BIG, 'refuses attendees > 50 and no active Booking b: b.room = room as over_capacity  [R11 business]')
        r = I.prove_all(t, [story('A', '  toggle a\n  remove from R11.when: attendees > 50')], SPEC)
        self.assertEqual(r.bad, [])
        self.assertIn('refuses toggle_a ≠ 1 and (attendees > 50 and no active Booking b: b.room = room) as', r.text)

    def test_one_sets_a_condition_and_another_adds_to_it(self):
        """what b adds counts with a on and with a off"""
        a = story('A', '  toggle a\n  set R7.when to "slot.end - slot.start > 60", was "slot.end - slot.start > max_minutes"')
        r = I.prove_all(TEXT, [a, story('B', '  toggle b\n  add to R7.when: actor is a Member')], SPEC)
        self.assertEqual((r.bad, r.apart), ([], {}))
        self.assertIn('refuses toggle_a = 1 and (slot.end - slot.start > 60 and (toggle_b ≠ 1 or actor is a Member)) as too_long [R7_a business]', r.text)

    def test_a_story_with_an_undo(self):
        """`undone by` is a promise, and cannot hold half: applied in one run, left out in the other. The tool never ended"""
        back = ('  toggle a\n  add command back(known booking) by Admin\n    refuses booking.status is active as is_active  [R60]\n    then booking.status becomes active  [R61]\n'
                '  add rule to cancel: undone by back(booking)  [R62]')
        apart, specs = I.behind_switches(TEXT, [story('A', back)])
        self.assertEqual((list(apart), len(specs)), (['a'], 2))
        self.assertIn('I1 can be broken by back', ' '.join(wrong(story('A', back))))

    def test_too_many_without_that_form(self):
        many = [story(f'S{n}', f'  toggle t{n}\n  add setting low{n} 1\n  add setting where low{n} ≤ max_minutes') for n in range(6)]
        with self.assertRaises(I.IncError) as e:
            I.prove_all(TEXT, many, SPEC)
        self.assertIn('6 toggles have a change that cannot stand behind a switch', str(e.exception))


class NotKnown(unittest.TestCase):
    """what the solver cannot say is said, and never called right"""
    OPAQUE = (TEXT.replace('  Grid: slots', '  Cost: what people cost.\n    price(n count) gives count\n  Grid: slots')
              .replace('attendees count, status', 'attendees count, cost count, status').replace('slot, attendees, status active;', 'slot, attendees, cost = price(attendees), status active;'))
    CHEAP = '  toggle a\n  add invariant I60 functional every active Booking b: b.cost ≤ 100'

    def test_a_guarantee_that_is_not_proved(self):
        self.assertEqual(self.OPAQUE.count('cost'), 3)
        r = I.prove_all(self.OPAQUE, [story('A', self.CHEAP)], SPEC)
        self.assertEqual((r.bad, r.open), ([], 1))
        self.assertIn('I60 not proved for book', r.unsure[0])

    def test_what_was_not_proved_before_the_stories_either(self):
        """it is no news, so it stays one line"""
        t = self.OPAQUE.replace('\ninvariants\n', '\ninvariants\n  I60 functional every active Booking b: b.cost ≤ 100\n')
        one = lambda body: I.prove_all(t, [I.Increment(f'increment A for story "s", based on {I.spec_hash(t)}\n  toggle a\n  {body}\n', 'A')], SPEC)
        for far in ('retire R17', 'add rule to cancel: refuses booking.attendees > 50 as big  [R70]'):
            r = one(far)
            self.assertEqual((r.bad, r.open, r.unsure), ([], 0, ['1 thing is not proved without these stories either: `fll check` names it']))
        for near in ('retire R9', 'add rule to book: refuses attendees > 50 as big  [R70]', 'set I2.text to "every active Booking b: b.attendees ≥ 1", '
                     'was "every active Booking b: b.attendees ≥ 1 and b.slot.start < b.slot.end"'):
            self.assertEqual(one(near).open, 1, near)

    def test_the_first_line_does_not_promise_it(self):
        import toggles
        with tempfile.TemporaryDirectory() as d:
            spec, a = os.path.join(d, 'cost.fll'), os.path.join(d, 'A.fli')
            pathlib.Path(spec).write_text(self.OPAQUE)
            pathlib.Path(a).write_text(f'increment A for story "s", based on {I.spec_hash(self.OPAQUE)}\n{self.CHEAP}\n')
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(toggles.main([spec, a]), 0)
        self.assertEqual(out.getvalue().split('\n')[0], '? 1 toggle, 2 mixes of on and off: no mistake found, but one thing could not be proved, see "Not known here"')
        self.assertNotIn('each of them holds', out.getvalue())
        self.assertIn('- I60 not proved for book: it leans on something whose working is not in the spec, so let a test of the app watch it (P3)', ' '.join(out.getvalue().split()))

    def test_a_story_written_on_another_version(self):
        a = I.Increment('increment A for story "s", based on 000000000000\n  toggle a\n  retire R9\n', 'A')
        r = I.prove_all(TEXT, [a], SPEC)
        self.assertEqual((r.bad, r.open), ([], 0))
        self.assertIn('A was written on another version of this spec', r.unsure[0])


class Told(unittest.TestCase):
    """`fll toggles`: the outcome first, in plain words"""
    def told(self, *bodies, flags=(), here=False):
        import toggles
        with tempfile.TemporaryDirectory() as d:
            files = []
            for n, b in zip('ABC', bodies):
                files.append(os.path.join(d, f'{n}.fli'))
                with open(files[-1], 'w') as f:
                    f.write(f'increment {n} for story "{n} does something", based on {BASED}\n{b}\n')
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = toggles.main([SPEC, *files, *[f.replace('HERE', d) for f in flags]])
            made = pathlib.Path(d, 'on.fll')
            return code, out.getvalue(), made.read_text() if made.exists() else None

    GOOD = '  toggle big-rooms\n  add to R11.when: room.capacity ≥ 10', '  toggle long\n  add to R7.when: actor is a Member'

    def test_all_is_well(self):
        code, out, _ = self.told(*self.GOOD)
        self.assertEqual((code, out.split('\n')[0]), (0, '✓ 2 toggles, 4 mixes of on and off: each of them holds'))
        self.assertIn('  - big-rooms (setting toggle_big_rooms): A A does something', out)

    def test_what_goes_wrong(self):
        code, out, _ = self.told('  toggle a\n  add invariant I60 functional every active Booking b: b.attendees ≥ 2', self.GOOD[1])
        self.assertEqual((code, out.split('\n')[0]), (1, '✗ 2 toggles, 4 mixes of on and off: one thing to mend'))
        for line in ('With a on: I60 can be broken by book  (P3)', '     I60 functional every active Booking b: b.attendees ≥ 2', '     behind a: A A does something', '   For example\n     settings: ',
                     'attendees 1', '   What to do: let book refuse this case'):
            self.assertIn(line, out)
        self.assertNotIn('toggle_', out)

    def test_two_that_do_not_go_together(self):
        code, out, _ = self.told('  toggle a\n  retire R7', '  toggle b\n  add to R7.when: actor is a Member')
        self.assertEqual(code, 1)
        self.assertIn('With a and b on: the stories cannot be applied together: ', out)

    def test_before_you_switch(self):
        code, out, _ = self.told('  toggle a\n  retire I1\n  retire R12')
        self.assertEqual(code, 0)
        said = ' '.join(out.split())
        self.assertIn('Before you switch: - a off: look for what does not keep to I1, and change or remove it first. I1 says: There are no two active bookings', said)
        self.assertNotIn('a.slot overlaps', said)

    def test_the_file_is_never_one_of_your_own(self):
        import toggles
        with tempfile.TemporaryDirectory() as d:
            spec, a = os.path.join(d, 'rooms.fll'), os.path.join(d, 'A.fli')
            story_ = f'increment A for story "s", based on {BASED}\n{self.GOOD[0]}\n'
            pathlib.Path(spec).write_text(TEXT)
            pathlib.Path(a).write_text(story_)
            for to, says in ((spec, 'is the spec itself'), (os.path.join(d, '.', 'A.fli'), 'is one of the stories'), (os.path.join(d, 'no', 'x.fll'), 'No such file or directory')):
                out = io.StringIO()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(out), self.assertRaises(SystemExit) as end:
                    toggles.main([spec, a, '-o', to])
                self.assertEqual(end.exception.code, 2)
                self.assertIn(says, out.getvalue())
            self.assertEqual((pathlib.Path(spec).read_text(), pathlib.Path(a).read_text()), (TEXT, story_))

    def test_a_case_has_only_on_and_off(self):
        """the solver may take 2 for a switch that is off"""
        from diffs.toggles import whose
        class G: copies = {}
        self.assertEqual(whose('max_active 2, toggle_a 7, toggle_b 1, toggle_c 0', G), 'max_active 2, toggle_a 0, toggle_b 1, toggle_c 0')

    def test_one_spec_with_the_switches(self):
        code, out, made = self.told(*self.GOOD, flags=['-o', 'HERE/on.fll'])
        self.assertEqual((code, made.split('\n')[3][:7], 'toggle_big_rooms 0, toggle_long 0' in made), (0, 'context', True))
        self.assertEqual([f for f in I.findings(made, SPEC)[1] if f[0] == 'error'], [])

    def test_no_such_spec(self):
        for bodies, says in (([self.GOOD[0], '  toggle b\n  set Booking.attendees to "optional count", was count\n  retire I2'], 'was not written. b: “set Booking.attendees” cannot be there and not be there in one spec'),
                             (['  toggle a\n  add to R13.when: actor is a Member'], 'With a on: the story cannot be applied: ')):
            code, out, made = self.told(*bodies, flags=['-o', 'HERE/on.fll'])
            self.assertEqual((code, made), (1, None), out)
            self.assertIn(says, out)

    def test_no_toggle_at_all(self):
        code, out, _ = self.told('  retire R9')
        self.assertEqual((code, out.startswith('✗ no story here stands behind a toggle')), (1, True))


if __name__ == '__main__':
    unittest.main()
