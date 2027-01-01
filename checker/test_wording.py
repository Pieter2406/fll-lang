#!/usr/bin/env python3
"""The reports on a story read as plain English for who approves it (F7 in self/fll.fll). Run: python3 test_wording.py"""
import json, os, re, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_changes import START, STORY
import increments

SPEC = START.replace('seats count', 'seats count, note optional text').replace('with name, seats', 'with name, seats, note = none')
SPEC = SPEC.replace('\ninvariants', '\n  put_note(known room, note optional text)\n    then room.note becomes note; emits room.noted(room)   [N1]\n\ninvariants')
MORE = STORY.replace('with name, seats"', 'with name, seats, note = none"').replace('with name, seats, closed = no"', 'with name, seats, note = none, closed = no"')
CODE = r'→|\w_\w|\w\(|\b[A-Z]\w* [A-G]\.\w|\bnone\b(?! of)|\bnow [+-]|\.\w+ (is|stays)\b|\bmany [A-Z]|\bcommands?\b'      # what only somebody who writes code reads


class Reports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        for name, text in (('app.fll', SPEC), ('CAN-1.fli', MORE.replace('based on {}', f'based on {increments.spec_hash(SPEC)}'))):
            with open(os.path.join(cls.dir.name, name), 'w', encoding='utf-8') as f:
                f.write(text)

    def run_(self, tool, *more):
        r = subprocess.run([sys.executable, os.path.join(HERE, tool), 'app.fll', 'CAN-1.fli', *more], capture_output=True, text=True, cwd=self.dir.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_the_cases(self):
        out = self.run_('gaps.py', '--all')
        code = [l for l in out.split('\n') if re.search(CODE, l) and 'fll ' not in l]
        self.assertEqual(code, [])
        for words in ('\nBook (changed)\n', '\nCancel (new)\n', 'before:    Room ', 'asked:     book, with the new Booking ', 'then:      refused: “room closed”', 'until now: Booking ',
                      'then:      Booking B gets status: cancelled (was: active)', 'It also lets through, in at least one case:\n', '- by anybody (it does not say who)\n',
                      '- however many rooms there are already', 'Book is refused: “room closed”, after close.', 'minutes from now'):
            self.assertIn(words, out)
        self.assertIn('Something is not right? Change the story', out)            # what to do next
        self.assertIn('fll unsaid app.fll CAN-1.fli', out)
        self.assertNotIn('Refuses: not_yours', out)

    def test_times_and_letters(self):
        """10080 minutes is 7 days, and an input `b Booking` is the booking"""
        spec = START.replace('slot period fixed', 'slot period')
        story = """increment MOVE-1 for story "Move", based on {}
  add command move(b Booking, slot period)
    requires b is known else no_such [C0]
    requires slot.end > slot.start else ends_too_soon [C1]
    requires b.slot.start > now else started [C2]
    refuses some Booking o: o ≠ b and o.room = b.room and o.slot overlaps slot as taken [C3 integrity]
    then b.slot becomes slot [C4]
"""
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('app.fll', spec), ('M.fli', story.format(increments.spec_hash(spec)))):
                with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                    f.write(text)
            r = subprocess.run([sys.executable, os.path.join(HERE, 'gaps.py'), 'app.fll', 'M.fli', '--all'], capture_output=True, text=True, cwd=d)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for words in ('asked:     move, with Booking A, slot: from ', 'with a slot of 7 days'):
            self.assertIn(words, r.stdout)
        self.assertNotRegex(r.stdout, r'\bb: |\bthe b\b|\d{3,} minutes')
        from overlooked.wording import long
        self.assertEqual([long(n) for n in (1, 60, 90, 120, 1440, 1530, 10080)], ['1 minute', '1 hour', '90 minutes', '2 hours', '1 day', '1 day, 1 hour and 30 minutes', '7 days'])

    def test_what_is_built(self):
        out = self.run_('story.py')
        self.assertEqual([l for l in out.split('\n') if re.search(CODE + r'|\w\.\w', l) and 'fll ' not in l], [])
        for words in ('CAN-1: ', '\nTo build\n', '- new: cancel\n', '- again: add room\n', '“closed” of a room is new', '\nCan stay as it is, proved to do the same\n', '- put note\n',
                      '\nTo decide before it is built\n', 'what do the rooms that are there already get?', '\nChanges in what is stored and set\n', '- max people is 20 (new)',
                      ' get another answer than before'):
            self.assertIn(words, out)
        self.assertIn('fll story app.fll CAN-1.fli -o out', out.split('\n')[-2])           # what to do next

    def test_a_rule_that_is_gone(self):
        '''the reason to build again is the rule itself in words, not only its id'''
        r = subprocess.run([sys.executable, os.path.join(HERE, 'story.py'), *(os.path.join(HERE, '..', 'examples', f) for f in ('docking.fll', 'docking.DOCK-7.fli'))], capture_output=True, text=True)
        said = ' '.join(r.stdout.split())
        self.assertIn('this no longer always holds, and its code may lean on that: “', said)
        self.assertIn('- again: the list board', said)
        self.assertNotIn('I2 no longer holds', said)
        self.assertNotIn('plus 10', said)                                   # the rule as it was: that is what the code may lean on

    def test_the_questions(self):
        out = self.run_('unsaid.py')
        self.assertEqual([l for l in out.split('\n') if re.search(CODE + r'|\w\.\w|\w \w, \w: |\bmeans\b', l) and 'fll ' not in l], [])
        said = ' '.join(out.split())
        for words in ('add room, book, cancel and close', ' Cancel ', 'refuses as “too small” and “room closed” on what it reads of room', 'setting', 'max people',
                      '“status” of a booking is new (active or cancelled)', 'book (refuses as “taken”); “There are no two bookings', '” (I1)', 'close, that it is there'):
            self.assertIn(words.replace('close, that', 'room (only that'), said)
        self.assertIn('fll gaps app.fll CAN-1.fli', said)                                  # where the answers go, and what comes next
        self.assertIn('# Answers', said)

    def small(self, tool, *changes, spec=None):
        """what a tool says of a small change of a spec"""
        old = spec or SPEC.replace('    requires people ≤ room.seats', '    refuses people > most as too_many [B7]\n    requires people ≤ room.seats', 1).replace('\ncommands', '\nsettings\n  most 3\n\ncommands', 1)
        new = old
        for a, b in changes:
            self.assertIn(a, new)
            new = new.replace(a, b, 1)
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('old.fll', old), ('new.fll', new)):
                with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                    f.write(text)
            r = subprocess.run([sys.executable, os.path.join(HERE, tool), '--from', 'old.fll', 'new.fll'], capture_output=True, text=True, cwd=d)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return ' '.join(r.stdout.split())

    def test_only_a_setting_changes(self):
        """the code stays, and yet it answers otherwise: that is a case to look at"""
        for number, now, before in (('5', 'Booking', 'refused: “too many”'), ('2', 'refused: “too many”', 'Booking')):
            said = self.small('gaps.py', ('most 3', f'most {number}'))
            self.assertNotIn('No action does anything else', said)
            self.assertRegex(said, f'Book \\(changed\\).* then: {now}.* until now: {before}')

    def test_built_again_and_the_same(self):
        spec = SPEC.replace('note optional text', 'note optional text, kind small | large').replace('note = none', 'note = none, kind = small')
        said = self.small('gaps.py', ('small | large', 'small | large | huge'), spec=spec)
        self.assertIn('Add room (built again, but no case came up in which it does something else than before)', said)
        self.assertNotIn('(changed)', said)

    def test_what_is_new_comes_first(self):
        out = self.run_('gaps.py')
        self.assertLess(out.index('\nCancel (new)'), out.index('\nBook (changed)'))
        spec = SPEC.replace('note optional text', 'note optional text, kind small | large').replace('note = none', 'note = none, kind = small')
        said = self.small('gaps.py', ('small | large', 'small | large | huge'), ('  put_note(', '  zap(known room)\n    then room.kind becomes huge   [Z1]\n\n  put_note('), spec=spec)
        self.assertLess(said.index('Zap (new)'), said.index('Add room (built again'))

    def test_a_new_refusal_that_no_case_shows(self):
        """then the action is not one that does the same as before"""
        said = self.small('gaps.py', ('    requires people ≤ room.seats', '    refuses count of (Booking b: b.room = room) ≥ 40 as full_up [X2]\n    requires people ≤ room.seats'),
                          ('  put_note(', '  zap(known room)\n    then emits room.zapped(room)   [Z1]\n\n  put_note('))
        self.assertIn('Also new, but no case came up: refused, “full up”', said)

    def test_a_rule_as_it_is_now(self):
        """what an action does is told as the story leaves it, not as it was"""
        spec = SPEC.replace('\ninvariants', '\n  empty_all(known room)\n    then for every Booking b with b.room = room: b.people becomes 0   [E1]\n\ninvariants')
        spec = spec.replace('people count fixed', 'people count')
        said = self.small('unsaid.py', ('b.room = room:', 'b.room = room and b.people > 7:'), ('people count', 'people count, state open | off'), ('who = actor', 'who = actor, state = open'), spec=spec)
        self.assertRegex(said, r'it does this: “[^”]*more than 7')

    def test_what_a_person_cannot_follow(self):
        spec = SPEC.replace('note optional text', 'note optional text, kind small | large').replace('note = none', 'note = none, kind = small')
        spec = spec.replace('    requires people ≤', '    refuses room.kind is large as closed_off [B8]\n    requires people ≤', 1)
        self.assertNotIn('in the list', self.small('gaps.py', ('is large as', 'is small as'), spec=spec))
        said = self.small('story.py', ('put_note(', 'other_note('), ('kind = small', 'kind = large'), ('\ninvariants', '\naxioms\n  A9 business The list is one page.\n\ninvariants'), spec=spec)
        self.assertIn('because afterwards “kind” of a room is not the same and', said.replace(' - ', ' and '))
        self.assertIn('axiom new or changed: The list is one page. ', said)
        self.assertNotRegex(said, r'actor=|\( ?business')

    def test_a_story_that_breaks_the_spec(self):
        with open(os.path.join(self.dir.name, 'BAD-1.fli'), 'w', encoding='utf-8') as f:
            f.write(f'increment BAD-1 for story "Two at once", based on {increments.spec_hash(SPEC)}\n  retire B3\n')
        for tool in ('gaps.py', 'story.py', 'storypage.py'):
            r = subprocess.run([sys.executable, os.path.join(HERE, tool), 'app.fll', 'BAD-1.fli'], capture_output=True, text=True, cwd=self.dir.name)
            said = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, said)
            self.assertIn('With this story the spec has 1 error: I1 can be broken by book', said)
            self.assertIn('fll increments apply app.fll BAD-1.fli -o next.fll && fll check next.fll', said)
            self.assertNotIn('actor=', said)

    def test_the_data_stays_short(self):
        got = json.loads(self.run_('gaps.py', '--json'))
        self.assertIn('Booking B.status active → cancelled', json.dumps(got, ensure_ascii=False))


if __name__ == '__main__':
    unittest.main()
