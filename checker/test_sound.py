#!/usr/bin/env python3
"""Tests for what keeps a proof honest: the start, types that hold afterwards, effects with one meaning, and nothing in a
spec that is skipped without a word. Run: python3 test_sound.py"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc

HEAD = """context T
glossary
  Person: a person.
  Box: a box.
    left count, name text, in optional Box, kind a | b
settings
  wip 3
commands
"""
ADD = """  add
    apply Unique(Box)
  add
    then create Box id with left = 0, name, in = none, kind a  [R1]
"""


def found(text, level='error'):
    try:
        spec = fllc.check_text(text)
    except fllc.SpecError as e:
        return [('ERROR', str(e))]
    return [(c, m) for lv, c, m in spec.findings if lv == level]


def codes(text, level='error'):
    return sorted({c for c, _ in found(text, level)})


class Sound(unittest.TestCase):
    def test_a_clean_spec_has_no_errors(self):
        self.assertEqual(found(HEAD + '  add(id, name)\n' + ADD + 'invariants\n  I1 functional every Box b: b.left ≥ 0\n'), [])

    def test_a_count_that_can_drop_below_zero_is_an_error_not_a_case_left_out(self):
        text = HEAD + '  add(id, name)\n  take(box)\n' + ADD + """  take
    apply Exists(Box)
  take
    refuses box.left > 5 as many  [R2]
  take
    then box.left becomes box.left - 1; box.kind becomes b  [R3]
invariants
  I1 functional every Box b: b.kind is a or b.left > 0
"""
        msgs = [m for c, m in found(text) if c == 'P3']
        self.assertTrue(any(m.startswith('N0.Box.left can be broken by take') for m in msgs), msgs)
        self.assertTrue(any(m.startswith('I1 can be broken by take') for m in msgs), msgs)   # at left = 0: was "proved" before
        self.assertEqual(found(text.replace('box.left > 5', 'box.left > 5 or box.left = 0').replace(' or b.left > 0', ' or b.left ≥ 0')), [])

    def test_an_input_and_a_setting_of_one_name_are_two_things(self):
        """was "proved": the input `wip` of a command called set and the setting wip were one number to the solver"""
        text = HEAD + '  add(id, name)\n  set(known box, wip count)\n    then box.left becomes wip  [S1]\n' + ADD + \
            'invariants\n  I1 functional every Box b: b.left ≤ wip or b.left > 1000000\n'
        self.assertTrue(any(m.startswith('I1 can be broken by set') for c, m in found(text) if c == 'P3'), found(text))

    def test_every_new_is_a_thing_of_its_own(self):
        two = '    then create Box new with left = 0, name, in = none, kind a; create Box new with left = 1, name, in = none, kind b  [R1]\n'
        self.assertEqual(found(HEAD + '  add(name text)\n' + two), [])      # was P1: "two values at once"
        self.assertEqual(found(HEAD + '  add(new Box id, name)\n' + two.replace('new with left = 0', 'id with left = 0')), [])

    def test_a_new_thing_was_not_there_for_a_loop(self):
        text = HEAD + '  add(name text)\n    then create Box new with left = 1, name, in = none, kind a  [R1]\n' \
            '    then for every Box b with b.left = 0: b.left becomes 9; b.kind becomes b  [R2]\n'
        self.assertEqual([m for c, m in found(text.replace('; b.kind becomes b', '')) if c == 'P1'], [])      # was "two values at once"

    def test_a_function_is_not_called_as_a_word_of_the_language(self):
        self.assertIn('SY', codes(HEAD.replace('kind a | b', 'kind a | b\n    empty(t text) gives yes/no') + '  add(id, name)\n' + ADD))

    def test_division_rounds_down_below_zero_too(self):
        text = HEAD.replace('left count', 'left number') + '  add(id, name)\n  cut(known box)\n    then box.left becomes {}  [S1]\n' + ADD + \
            'invariants\n  I1 functional every Box b: b.left = {} or b.left = 0\n'
        self.assertEqual(found(text.format('7 ÷ (0 - 2)', '0 - 4')), [])
        self.assertEqual(found(text.format('7 mod (0 - 2)', '0 - 1')), [])

    def test_a_setting_is_never_below_zero(self):
        self.assertIn('SY', codes(HEAD.replace('wip 3', 'wip -3') + '  add(id, name)\n' + ADD))

    def test_by_a_role_without_fields_says_what_to_do(self):
        msgs = [m for c, m in found(HEAD + '  add(id, name) by Person\n' + ADD) if c == 'W1']
        self.assertTrue(any('does not say who is one' in m for m in msgs), msgs)

    def test_a_period_that_is_kept_never_ends_before_it_starts(self):
        text = (HEAD.replace('kind a | b', 'kind a | b, stay period') + '  add(id, name, stay)\n'
                + ADD.replace('kind a', 'kind a, stay'))
        self.assertTrue(any(m.startswith('N0.Box.stay can be broken by add') for c, m in found(text)))
        self.assertEqual(found(text.replace('commands\n', 'commands\n  add\n    refuses stay.end < stay.start as backwards  [R0]\n')), [])

    def test_an_invariant_must_hold_at_the_start(self):
        text = HEAD + '  add(id, name)\n' + ADD + 'invariants\n  I1 functional some Box b: b.kind is a\n  I2 functional wip > 5\n'
        self.assertEqual([m.split()[0] for c, m in found(text) if c == 'P0'], ['I1', 'I2'])

    def test_the_same_text_is_one_value_and_two_texts_differ(self):
        text = HEAD + '  add(id, name)\n  ren(box, name)\n' + ADD.replace('name,', 'name = "x",') + """  ren
    apply Exists(Box)
  ren
    refuses name = "a" and name = "b" as both  [R3]
  ren
    then box.name becomes "x"  [R4]
invariants
  I1 functional every Box b: b.name = "x"
"""
        self.assertEqual([m.split(':')[0] for c, m in found(text)], ['R3'])        # dead rule; I1 is proved

    def test_a_thing_is_not_made_twice(self):
        text = HEAD + '  add(id, name)\n' + ADD.split('\n', 2)[2]
        self.assertEqual(codes(text), ['P7'])
        self.assertEqual(found(text.replace('commands\n', 'commands\n  add\n    refuses id is known as there  [R0]\n')), [])

    def test_a_field_is_set_on_a_thing_that_is_there(self):
        text = HEAD + '  add(id, name)\n  bump(box)\n' + ADD + """  bump
    apply Exists(Box)
  bump
    then box.in.left becomes 7  [R2]
"""
        self.assertEqual(codes(text), ['P7'])
        self.assertEqual(found(text.replace('then box.in', 'then when box.in is not none, box.in')), [])

    def test_nothing_is_skipped_without_a_word(self):
        ok = HEAD + '  add(id, name)\n' + ADD
        self.assertEqual(codes(ok.replace('wip 3', 'wip = 3')), ['SY'])
        self.assertEqual(codes(ok.replace('left count,', 'left count, left text,'))[:1], ['G7'])
        self.assertEqual(codes(ok.replace('add(id, name)', 'add(id, name, name)')), ['S1'])
        for more, said in (('    b is dear means b.left > 3\n    c is  Dear means c.left > 9\n', '"is dear" is, under Box and under Box'),
                           ('    left_of(b Box) gives count\n    left_of(p Person) means 3\n', 'left_of() is, under Box and under Box'),
                           ('    b is dear means b.left > 3\n  Tin: a tin.\n    size count\n    t is dear means t.size > 9\n', '"is dear" is, under Box and under Tin'),
                           ('    size_of(b Box) gives count\n    size_of(b Box) gives count\n', 'size_of() is, under Box and under Box')):
            text = ok.replace('settings\n', more + 'settings\n')
            self.assertEqual([(v, m) for v, c, m in fllc.check_text(text).findings if c == 'G7'], [('error', f'the glossary says twice what {said}: one of the two needs another name')])
        self.assertNotIn('G7', codes(ok.replace('settings\n', '    b is dear means b.left > 3\n    dear(b Box) means b.left > 3\n    Dear(b Box) means b.left > 4\n    b is very dear means b.left > 9\nsettings\n')))
        self.assertEqual(codes(ok.replace('add(id, name)', 'add(id, name)\n  add(id)'))[:1], ['S1'])
        self.assertEqual(codes(ok + 'invariant\n  I1 functional every Box b: b.left ≥ 0\n'), ['SY'])

    def test_a_query_condition_is_read(self):
        ok = HEAD + '  add(id, name)\n' + ADD + 'queries\n  small(person) gives every Box b with b.left < wip, by name\n'
        self.assertEqual(found(ok), [])
        self.assertEqual(codes(ok.replace('b.left < wip', 'b.size < wip')), ['Q2'])
        self.assertEqual(codes(ok.replace('small(person) gives', 'small(person) shows')), ['SY'])

    def test_a_list_holds_people(self):
        text = (HEAD + '  add(id, name)\n  add\n    refuses name in owners as x  [R0]\n' + ADD).replace('wip 3', 'owners [owners]')
        self.assertEqual(codes(text), ['T3'])

    def test_a_command_that_cannot_touch_an_invariant_keeps_it(self):
        text = HEAD + '  add(id, name)\n  ren(box, name)\n' + ADD + """  ren
    apply Exists(Box)
  ren
    then box.name becomes name  [R4]
invariants
  I1 functional every Box b: count of (Box c: c.in = b) ≤ wip
"""
        ok = [m for c, m in found(text, 'ok') if c == 'P3' and 'I1' in m]
        self.assertTrue(any('kept by ren' in m for m in ok), ok)          # a count is not known, but ren changes no part of it


if __name__ == '__main__':
    unittest.main()
