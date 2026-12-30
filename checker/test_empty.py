#!/usr/bin/env python3
"""Tests for empty values (language section 4): an empty value equals nothing. Run: python3 checker/test_empty.py"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import z3
import reader
from fllc import check_text

SPEC = """context Empty.Test

settings
  keepers [keepers]

glossary
  Person: a person.
  Boss is a Person: someone who signs.
    since date
  Doc: a paper; it may have an owner, a folder and a day.
    owner optional Person, checked optional Person, folder optional Folder, day optional date, until optional date,
    state optional open | shut, note optional text, urgent optional yes/no, pages optional count, stay optional period
    good(a text) gives yes/no
    worth(n number) gives count
    odd(a yes/no, b text) gives yes/no
  Folder: a place for papers; it may lie in another folder.
    up optional Folder tree, keeper Person, label optional text, held optional yes/no

commands
  touch(doc, other Doc, folder)

  touch
    apply Exists(Doc)
  touch
    then doc.day becomes today  [T1]
"""


class Empty(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ck = check_text(SPEC, keep=True)[1]

    def truth(self, cond, *given):
        """what `cond` is, in every state in which the conditions `given` hold: True, False or 'either'"""
        s = z3.Solver()
        s.add(self.ck.base())
        for g in given:
            s.add(self.expr(g))
        self.assertEqual(s.check(), z3.sat, 'no such state')
        c = self.expr(cond)
        can = [s.check(c) == z3.sat, s.check(z3.Not(c)) == z3.sat]
        return {(True, False): True, (False, True): False, (True, True): 'either'}[tuple(can)]

    def expr(self, text):
        return self.ck.E('touch').cond(reader.cond(text))

    def test_equals_nothing(self):
        for c in ('doc.owner = actor', 'doc.owner = folder.keeper', 'doc.owner is actor', 'doc.day = today',
                  'doc.state is open', 'doc.state is open or shut', 'doc.note = other.note', 'doc.pages = 0',
                  'doc.folder = folder', 'doc.stay = other.stay', 'doc.owner is a Boss', 'doc.folder is known'):
            self.assertIs(self.truth(c, f'{c.split()[0]} is none'), False, c)
        self.assertEqual(self.truth('doc.owner = actor', 'doc.owner is not none'), 'either')

    def test_a_function_of_nothing(self):
        """an empty value is an input of its own: the same answer each time, and nobody knows which"""
        none = ('doc.note is none', 'other.note is none')
        self.assertEqual(self.truth('good(doc.note)', *none), 'either')
        self.assertIs(self.truth('good(doc.note)', *none, 'good(other.note)'), True)
        self.assertEqual(self.truth('good(doc.note)', 'doc.note is none', 'good(other.note)', 'other.note is given'), 'either')
        self.assertIs(self.truth('good(doc.note)', 'doc.note = other.note', 'good(other.note)'), True)
        three = [f'odd({x}, doc.note)' for x in ('doc.urgent', 'other.urgent', 'folder.held')]        # with yes, with no and with nothing
        self.assertEqual(self.truth(three[2], *three[:2], 'doc.urgent is yes', 'other.urgent is no', 'folder.held is none', 'doc.note is none'), 'either')
        self.assertIs(self.truth('worth(doc.pages) ≥ 0', 'doc.pages is none'), True)
        self.assertIs(self.truth('worth(doc.pages) = worth(other.pages)', 'doc.pages is none', 'other.pages is none'), True)

    def test_a_value_that_is_emptied_is_not_the_old_one(self):
        """good(doc.note) held, and then the note is emptied: that says nothing of good(nothing)"""
        rule = SPEC + '  touch\n    then doc.note becomes {}  [T2]\ninvariants\n  I1 functional every Doc d: {}good(d.note)\n'
        said = lambda note, given: [f[0] for f in check_text(rule.format(note, given)).findings if f[1] == 'P3' and 'I1' in f[2]]
        self.assertEqual((said('none', ''), said('doc.note', ''), said('none', 'd.note is none or ')), (['warn'], ['ok'], ['ok']))

    def test_not_equal_is_the_opposite(self):
        for f, v in (('doc.owner', 'actor'), ('doc.day', 'today'), ('doc.folder', 'folder'), ('doc.stay', 'other.stay')):
            self.assertIs(self.truth(f'{f} ≠ {v}', f'{f} is none'), True, f)
            self.assertIs(self.truth(f'not ({f} = {v}) and {f} ≠ {v} or {f} = {v} and not {f} ≠ {v}'), True, f)
        self.assertIs(self.truth('doc.state is not open', 'doc.state is none'), True)
        self.assertIs(self.truth('doc.folder is not known', 'doc.folder is none'), True)

    def test_two_empty_values_are_not_equal(self):
        self.assertIs(self.truth('doc.owner = doc.checked', 'doc.owner is none', 'doc.checked is none'), False)
        self.assertIs(self.truth('doc.owner = doc.owner', 'doc.owner is none'), False)
        self.assertIs(self.truth('doc.owner = doc.owner', 'doc.owner is not none'), True)

    def test_neither_before_nor_after(self):
        for op in '<≤>≥':
            self.assertIs(self.truth(f'doc.day {op} today', 'doc.day is none'), False, op)
            self.assertIs(self.truth(f'today {op} doc.day', 'doc.day is none'), False, op)

    def test_yes_no_lists_periods_ranges_and_trees(self):
        self.assertIs(self.truth('doc.urgent', 'doc.urgent is none'), False)
        self.assertIs(self.truth('not doc.urgent', 'doc.urgent is none'), True)
        self.assertIs(self.truth('doc.owner in keepers', 'doc.owner is none'), False)
        self.assertIs(self.truth('doc.stay overlaps other.stay', 'doc.stay is none'), False)
        self.assertIs(self.truth('1..doc.pages overlaps 0..9', 'doc.pages is none'), False)
        self.assertIs(self.truth('doc.folder is inside folder', 'doc.folder is none'), False)

    def test_an_absent_text_is_empty(self):
        self.assertIs(self.truth('doc.note is empty', 'doc.note is none'), True)
        self.assertEqual(self.truth('doc.note is empty', 'doc.note is not none'), 'either')

    def test_a_field_of_nothing_is_empty(self):
        for c in ('doc.folder.keeper = actor', 'doc.folder.up = folder', 'doc.stay.start = now'):
            f = '.'.join(c.split()[0].split('.')[:2])
            self.assertIs(self.truth(c, f'{f} is none'), False, c)
        self.assertIs(self.truth('doc.folder.label is none', 'doc.folder is none'), True)
        self.assertIs(self.truth('doc.folder.up.keeper ≠ actor', 'doc.folder.up is none'), True)

    def test_computing_with_nothing_gives_nothing(self):
        for t in ('doc.pages + 1', '1 - doc.pages', 'doc.pages × 2', '-doc.pages', 'min(doc.pages, 4)', 'max(1, 2, doc.pages)'):
            self.assertIs(self.truth(f'{t} ≥ 0 or {t} < 0', 'doc.pages is none'), False, t)
            self.assertIs(self.truth(f'{t} ≥ 0 or {t} < 0', 'doc.pages is not none'), True, t)
        self.assertIs(self.truth('weekday(doc.stay.start) ≤ 6', 'doc.stay is none'), False)


RULES = """context Empty.Rules

glossary
  Person: a person.
  Doc: a paper; it may have an owner.
    owner optional Person, done yes/no

commands
  add(id)
  take(doc)
  finish(doc)

  add
    apply Unique(Doc)
  take
    apply Exists(Doc)
  finish
    apply Exists(Doc)
  add
    then create Doc id with owner = none, done = no  [R1]
  take
    refuses doc.owner is not none as taken  [R2]
  take
    then doc.owner becomes actor  [R3]
  finish
    refuses doc.owner ≠ actor as not_yours  [R4]
  finish
    then doc.done becomes yes  [R5]

invariants
  I1 functional every Doc d: not d.done or d.owner is not none
"""


class Rules(unittest.TestCase):
    def errors(self, text):
        return [(c, m) for lv, c, m in check_text(text).findings if lv == 'error']

    def test_not_yours_also_stops_a_paper_without_owner(self):
        self.assertEqual(self.errors(RULES), [])                 # R4 alone keeps I1: nobody's paper is not yours

    def test_without_that_rule_the_proof_fails(self):
        self.assertTrue(self.errors(RULES.replace('doc.owner ≠ actor', 'doc.owner = actor')))


if __name__ == '__main__':
    unittest.main()
