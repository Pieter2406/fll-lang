#!/usr/bin/env python3
"""limits.py: which settings limit how many there may be, and that the tests of a story reach such a limit, by giving it a lower number.
Run: python3 checker/test_limits.py"""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import examples, fllc, limits, story, test_reference
from fllc import z3
from test_story import change, play

DESK = """context Desk
glossary
  Board: a board where notes hang.
    wide count
  Note: a note, for one board.
    board Board, nr count, size count, hangs yes/no, kept yes/no, at count
    n is first kept means n.kept and (no Note o: o.board = n.board and o.kept and o.nr < n.nr)
    hung(b Board) means count of (Note n: n.board = b and n.hangs)
    taken(b Board) means sum of n.size over (Note n: n.board = b and n.hangs)
settings
  max_notes 5, max_size 40, keep_most 9, few 2, longest 30, opens 09:00
commands
  hang(known note)
    refuses note.hangs as hangs  [H1]
    refuses hung(note.board) ≥ max_notes as full  [H2]
    refuses taken(note.board) + note.size > max_size as heavy  [H3]
    then note.hangs becomes yes  [H4]
  keep(known note)
    refuses note.kept as kept  [K1]
    then when count of (Note n: n.board = note.board and n.kept) ≥ keep_most,
      for every Note n with n.board = note.board and n is first kept: n.kept becomes no  [K2]
    then note.kept becomes yes  [K3]
  write(known note, size count)
    refuses size > longest as long  [W1]
    refuses note.at < opens as closed  [W2]
    refuses count of (Note n: n.board = note.board and n.hangs) > few and note.hangs as busy  [W3]
    then note.size becomes size  [W4]
"""


class Desk:
    """DESK as a programmer writes it; a class below forgets one thing"""
    full = staticmethod(lambda n, most: n >= most)
    most_notes = most_kept = None                              # the number from the spec, where a product should read its settings
    goes = staticmethod(lambda kept: [n for n in kept if n['nr'] == min(o['nr'] for o in kept)])

    def __init__(self, given, settings):
        self.notes, self.settings, self.events = given['Note'], settings, []

    def others(self, note, field):
        return [n for n in self.notes.values() if n['board'] == note['board'] and n[field]]

    def hang(self, note):
        n = self.notes.get(note['ref'])
        if not n:
            return {'unknown_note'}
        up = self.others(n, 'hangs')
        why = {'hangs'} if n['hangs'] else set()
        if self.full(len(up), self.most_notes or self.settings['max_notes']):
            why.add('full')
        if sum(o['size'] for o in up) + n['size'] > self.settings['max_size']:
            why.add('heavy')
        n['hangs'] = n['hangs'] or not why
        return why

    def keep(self, note):
        n = self.notes.get(note['ref'])
        if not n:
            return {'unknown_note'}
        if n['kept']:
            return {'kept'}
        kept = self.others(n, 'kept')
        if self.full(len(kept), self.most_kept or self.settings['keep_most']):
            for o in self.goes(kept):
                o['kept'] = False
        n['kept'] = True
        return set()


class Limits(unittest.TestCase):
    def setUp(self):
        self.assertEqual([f for f in fllc.check_text(DESK, light=True).findings if f[0] == 'error'], [])

    def found(self, text, cmd):
        """the settings that are limits on how many, as an example of this command sees them"""
        _, ch, _, _ = examples.small_world(text, None)
        d = ch.cmd_data[cmd]
        return limits.compared([c for _, c, _ in d['rejects']] + [c for _, c in d['eff']])

    def test_which_settings(self):
        """what a count or a sum is held against, also inside a word; not what a size or a time is held against"""
        self.assertEqual(self.found(DESK, 'hang'), {'max_notes', 'max_size'})
        self.assertEqual(self.found(DESK, 'keep'), {'keep_most'})
        self.assertEqual(self.found(DESK, 'write'), {'few'})
        for says, names in {'max_notes ≤ hung(note.board)': {'max_notes'}, 'hung(note.board) = max_notes': {'max_notes'}, 'hung(note.board) ≠ max_notes': {'max_notes'},
                            'hung(note.board) + 1 > max_notes - few': {'max_notes', 'few'}, 'hung(note.board) ≥ note.board.wide and note.size > max_notes': set(),
                            'hung(note.board) ≥ 5': set(), 'some Board b: hung(b) ≥ max_notes and b ≠ note.board': {'max_notes'},
                            'note.nr ≥ max_notes or hung(note.board) = 0': set()}.items():
            self.assertEqual(self.found(DESK.replace('hung(note.board) ≥ max_notes', says), 'hang'), names | {'max_size'}, says)

    def test_what_is_held_against_a_count(self):
        """a count is written out as a sum of `1 if it is counted, else 0`. A choice between two numbers is no count; and a setting that
        decides whether a thing is counted is not held against how many there are"""
        a, b, n, on = z3.Int('set!a'), z3.Int('set!b'), z3.Int('n'), z3.Bool('on')
        count = z3.If(on, z3.IntVal(1), z3.IntVal(0)) + z3.If(z3.Not(on), z3.IntVal(1), z3.IntVal(0))
        for says, names in ((count >= a, {'a'}), (z3.If(on, z3.IntVal(5), z3.IntVal(7)) >= a, set()), (z3.If(on, n, z3.IntVal(0)) + n > a - b, {'a', 'b'}),
                            (z3.If(n > b, z3.IntVal(1), z3.IntVal(0)) + n >= a, {'a'}), (z3.And(n > b, count == n), set()),
                            (z3.ForAll([n], z3.Implies(n > b, count + n < a)), {'a'})):
            self.assertEqual(limits.compared([says]), names, says)
        old = DESK.replace('n.board = b and n.hangs)', 'n.board = b and n.hangs and n.at > now - longest)', 1)
        self.assertEqual(self.found(old, 'hang'), {'max_notes', 'max_size'})

    def test_what_a_lowered_setting_may_be(self):
        """one up to the number of things there are, or its own number; not more than its own number, and nothing else for a setting that
        is no limit, or that is 1 already"""
        for few, one_of in ((2, {1, 2}), (1, {1}), (3, {1, 2, 3}), (4, {1, 2, 3, 4}), (5, {1, 2, 3, 5}), (0, {0})):
            spec, ch, _, _ = examples.small_world(DESK.replace('few 2', f'few {few}'), None)
            read = [c for cmd in ('hang', 'keep', 'write') for _, c, _ in ch.cmd_data[cmd]['rejects']] + [c for _, c in ch.cmd_data['keep']['eff']]
            may, own = limits.lowered(ch.w, spec.settings, read, 3)
            self.assertEqual(len(may), 6)
            self.assertEqual([str(c) for c in own], ['set!max_notes == 5', 'set!max_size == 40', 'set!keep_most == 9'] + [f'set!few == {few}'] * (few > 1))

            def can(**numbers):
                s = z3.Solver()
                s.add(may + [ch.w.settings[n] == v for n, v in numbers.items()])
                return s.check() == z3.sat
            self.assertEqual({n for n in range(8) if can(few=n)}, one_of)
            self.assertTrue(can(max_notes=5, max_size=40, keep_most=9, longest=30, opens=540))
            self.assertTrue(can(max_notes=1, max_size=3, keep_most=2))
            for no in ({'max_notes': 0}, {'max_notes': 4}, {'max_notes': 6}, {'longest': 3}, {'opens': 1}):
                self.assertFalse(can(**no), no)

    def test_no_test_misses_a_limit(self):
        """a build that is right passes, and each that has a limit wrong fails; what no test is made for is said"""
        for cmd in ('hang', 'keep'):
            _, tests, slip = story.tests_of((DESK, None, cmd))
            self.assertEqual(slip, [] if cmd == 'hang' else [      # then `note` itself is kept and not kept. "all go" below fails all the same
                f'{w} (it then says two things at once)' for w in ('K2 without "with n.board = note.board and n is first kept"',
                                                                   'K2 without "n is first kept"', '"is first kept" without "n.kept"')])
            self.assertEqual([play(Desk, t) for t in tests if play(Desk, t)], [])
            for name, wrong in (('forgotten', {'full': lambda n, most: False}), ('one more', {'full': lambda n, most: n > most}),
                                ('one less', {'full': lambda n, most: n + 1 >= most}), ('its number, not the setting', {'most_notes': 5, 'most_kept': 9}),
                                *([('the newest goes', {'goes': lambda kept: [n for n in kept if n['nr'] == max(o['nr'] for o in kept)]}),
                                  ('nothing goes', {'goes': lambda kept: []}), ('all go', {'goes': lambda kept: kept})] if cmd == 'keep' else [])):
                build = type('Wrong', (Desk,), {k: staticmethod(v) if callable(v) else v for k, v in wrong.items()})
                self.assertTrue([1 for t in tests if play(build, t)], (cmd, name))
            settings = [t['settings'] for t in tests]
            limit, number = ('max_notes', 5) if cmd == 'hang' else ('keep_most', 9)
            self.assertTrue(all(s[limit] in (1, 2, 3, number) for s in settings))
            self.assertTrue(any(s[limit] == number for s in settings))
            for s in settings:                                 # every other setting keeps its number; a sum reaches 40 with three notes
                self.assertEqual({n: v for n, v in s.items() if n != limit},
                                 {n: v for n, v in {'max_notes': 5, 'max_size': 40, 'keep_most': 9, 'few': 2, 'longest': 30, 'opens': 540}.items() if n != limit})
            for t in tests:                                    # a person who reads the test is told
                self.assertEqual(f', with {limit} {t["settings"][limit]}' in t['about'], t['settings'][limit] != number, t['about'])

    def test_a_limit_of_three_or_two(self):
        """there are three notes, but the one that the command is about does not count: such a limit is lower in some tests too"""
        for limit, cmd in (('max_notes 5', 'hang'), ('keep_most 9', 'keep')):
            for most in (3, 2):
                _, tests, _ = story.tests_of((DESK.replace(limit, f'{limit.split()[0]} {most}'), None, cmd))
                self.assertEqual([play(Desk, t) for t in tests if play(Desk, t)], [])
                for wrong in (lambda n, most: False, lambda n, most: n > most):
                    self.assertTrue([1 for t in tests if play(type('Wrong', (Desk,), {'full': staticmethod(wrong)}), t)], (limit, most))
                self.assertLessEqual({t['settings'][limit.split()[0]] for t in tests}, set(range(1, most + 1)))

    def test_a_story_about_a_limit(self):
        """a limit that a story brings, or moves by one, is reached; `was` says what the command answered before with that same number"""
        moved = change(DESK, [('hung(note.board) ≥ max_notes', 'hung(note.board) > max_notes')])
        without = change(DESK, [('    refuses hung(note.board) ≥ max_notes as full  [H2]\n', '')])
        at = lambda n, most: n >= most
        for new, old, build, code_before in ((moved, DESK, lambda n, most: n > most, at), (DESK, moved, at, lambda n, most: n > most),
                                             (DESK, without, at, lambda n, most: False), (without, DESK, lambda n, most: False, at)):
            _, tests, slip = story.tests_of((new, old, 'hang'))
            build, code_before = (type('Build', (Desk,), {'full': staticmethod(f)}) for f in (build, code_before))
            self.assertEqual([play(build, t) for t in tests if play(build, t)], [])
            turned = [t for t in tests if t['settings']['max_notes'] < 5 and 'full' in t['then'].get('rejected', []) + t.get('was', {}).get('rejected', [])
                      and ('rejected' in t['then']) != ('rejected' in t.get('was', t['then']))]
            self.assertTrue(turned)                            # one of the two accepts it, the other one says `full`
            for t in tests:
                self.assertEqual('was' in t, play(code_before, t) is not None, t['about'])
                if 'was' in t and 'rejected' in t['was']:
                    self.assertIsNone(play(code_before, dict(t, then=t['was'])), t['about'])

    def test_another_number(self):
        """a story that only gives a limit another number changes no code, and no test says otherwise: with a lower number for both there
        is no before and after"""
        four = change(DESK, [('max_notes 5', 'max_notes 4')])
        _, tests, _ = story.tests_of((four, DESK, 'hang'))
        self.assertEqual([t['about'] for t in tests if 'was' in t or 'was' in t['about'].split()], [])
        self.assertEqual({t['settings']['max_notes'] for t in tests} - {1, 2, 3}, {4})
        for size, was in ((41, 'rejected'), (39, 'accepted')):   # a limit that is reached as it is does turn
            _, tests, _ = story.tests_of((change(DESK, [('max_size 40', f'max_size {size}')]), DESK, 'hang'))
            turned = [t for t in tests if 'was' in t]
            self.assertTrue([t for t in turned if was in t['was'] and was not in t['then']])
            self.assertEqual({t['settings']['max_size'] for t in turned}, {size})

    def test_another_name(self):
        """a story that only gives a limit another name: a lower number counts for both names, so there is no before and after"""
        renamed = DESK.replace('max_notes', 'most_notes')
        for new, old, limit in ((renamed, DESK, 'most_notes'), (DESK, renamed, 'max_notes')):
            _, tests, slip = story.tests_of((new, old, 'hang'))
            self.assertEqual(([t['about'] for t in tests if 'was' in t], slip), ([], []))
            self.assertTrue([t for t in tests if t['settings'][limit] < 5 and t['then'].get('rejected') == ['full']])
            self.assertFalse([t for t in tests if len(t['settings']) != 6])
        five = {'default': 5, 'clock': False}
        self.assertEqual(limits.same_setting({'a': five, 'c': five, 'd': five}, {'a': five, 'b': five, 'e': five, 'f': dict(five, default=4)}),
                         {'a': 'a', 'b': 'c', 'e': 'd'})
        self.assertEqual(limits.same_setting({'a': dict(five, default=4)}, {'a': five}), {})
        self.assertEqual(limits.same_setting({'a': five}, {'b': five, 'e': five}), {'b': 'a'})
        self.assertEqual(limits.same_setting({'a': five, 'b': five}, {'b': five}), {'b': 'b'})

    def test_the_situation_as_it_is_kept(self):
        """an example on file says which numbers are lower, and is read back so; a setting that is not named has its own number"""
        _, ch, _, _ = examples.small_world(DESK, None)
        found = {P['settings']['max_notes']: P for _, _, P in examples.situations(DESK, only={'hang'}) if 'settings' in P}
        self.assertTrue(found)
        for most, P in found.items():
            self.assertEqual(P['settings'], {'max_notes': most})
            spec = examples.concrete(DESK, P)
            numbers = {str(c.arg(0)): c.arg(1).as_long() for c in examples.pin_constraints(spec, P)[0] if z3.is_eq(c) and str(c.arg(0)).startswith('set!')}
            self.assertEqual(numbers, {'set!max_notes': most, 'set!max_size': 40, 'set!keep_most': 9, 'set!few': 2, 'set!longest': 30, 'set!opens': 540})
            free = {k: v for k, v in P.items() if k != 'settings'}
            notes = P['state']['Note']
            board = notes[P['inputs']['note']['i']].get('board')
            up = [n for n in notes if n['exists'] and n['hangs'] and n['board'] == board]
            self.assertEqual('full' in examples.outcome(spec, P)['reasons'], len(up) >= most)
            self.assertNotIn('full', examples.outcome(examples.concrete(DESK, free), free)['reasons'])

    def test_worked_out_by_hand(self):
        """reference.py works a situation out without a solver: it reads the lower number too, and says the same"""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'desk.fll')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(DESK)
            _, made = examples.generate(path)
            _, same, skipped, effects, diff = test_reference.compare(path)
        lower = [e for e in made if 'settings' in e['situation']]
        self.assertEqual({n for e in lower for n in e['situation']['settings']}, {'max_notes', 'keep_most'})
        self.assertEqual((same, skipped, diff), (2 * len(made), 0, []))
        self.assertGreater(effects, 0)


if __name__ == '__main__':
    unittest.main()
