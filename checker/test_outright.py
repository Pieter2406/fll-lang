#!/usr/bin/env python3
"""What a spec says outright, and is not guessed: who is a person (`Clerk is a Person: …`, G8), how settings relate (`where minimum ≤ maximum`, S9),
and which inputs may be left out (S8). Run: python3 test_outright.py"""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, increments, same
import slice as cut
from diffs.owners import may_apply
from diffs.toggles import Unguardable, toggled_spec
from stories.compare import Story

SPEC = '''context Heating

glossary
  Clerk is a Person: someone who runs the building.
    since date
  Room: a place to heat.
    target count, lowest count, note optional text

settings
  minimum 5, maximum 30
  where minimum ≤ maximum
  step 2

commands
  add(new Room id) by Clerk
    then create Room id with target = minimum, lowest = minimum, note = none  [A1]

  hottest(known room) by Clerk
    then room.target becomes maximum                                 [B1]

invariants
  I1 integrity every Room r: r.target ≥ r.lowest and r.lowest ≤ minimum
'''
WHERE = '  where minimum ≤ maximum\n'


def codes(text, kind='error', light=False):
    return [(c, m) for k, c, m in fllc.check_text(text, light=light).findings if k == kind]


def changed(old, new):
    assert old in SPEC
    return SPEC.replace(old, new)


def apply(text, *lines):
    return increments.apply(text, increments.Increment('increment H-1\n' + ''.join(f'  {l}\n' for l in lines)))[0]


WAITS = changed('\nsettings\n', '''  Watch: a Clerk who looks after a Room.
    clerk Clerk fixed, room Room fixed

settings
''').replace('commands\n', '''commands
  hire(new Clerk id)
    then create Clerk id with since = today                          [H1]

  watch(new Watch id, known room) by Clerk
    then create Watch id with clerk = actor, room                    [W1]

''')


class WhoMayDoIt(unittest.TestCase):
    """a guarantee may lean on who may do an action (`by Clerk`): nobody can write a rank on that, so it can never be too light (F20)"""
    def test_a_thing_of_the_one_who_asks(self):
        self.assertEqual(codes(WAITS), [])

    def test_a_mandatory_guarantee_may_lean_on_it(self):
        self.assertEqual(codes(WAITS + '  I2 mandatory every Watch w: w.clerk.since ≥ 0\n'), [])

    def test_without_it_the_guarantee_breaks(self):
        self.assertIn('P3', {c for c, _ in codes(WAITS.replace('watch(new Watch id, known room) by Clerk', 'watch(new Watch id, known room)'))})


class Person(unittest.TestCase):
    def terms(self, *lines):
        return {n: t['person'] for n, t in fllc.check_text(SPEC.replace('  Room: a place', '\n'.join(lines) + '\n  Room: a place'), light=True).terms.items()}

    def test_only_the_marker_makes_a_person(self):
        got = self.terms('  Badge: a person can open a door with it.', '  Night guard is a Person: the one who is there at night.', '  Person: somebody.',
                         '  Vote: a Person\'s choice.')
        self.assertEqual({n for n, p in got.items() if p}, {'Clerk', 'NightGuard', 'Person'})
        self.assertIn('Badge', got)

    def test_a_definition_in_the_old_way_is_an_error(self):
        for words in ('a Person who runs it.', 'any other Person.'):
            found = codes(changed('Clerk is a Person: someone who runs the building.', f'Clerk: {words}'), light=True)
            self.assertIn('G8', [c for c, _ in found], words)
            self.assertIn('Clerk is a Person: …', dict(found)['G8'])

    def test_a_thing_gives_no_command(self):
        found = codes(changed('add(new Room id) by Clerk', 'add(new Room id) by Room'), light=True)
        self.assertEqual([c for c, _ in found], ['W1', 'W1'][:len(found)])
        self.assertIn('Room is a thing, not a person', found[0][1])

    def test_a_word_that_is_taken_stays_a_person(self):
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('staff', 'context Staff\npublishes Night guard(since), Badge\n\nglossary\n  Night guard is a Person: someone at night.\n    since date\n  Badge: a card.\n    code text\n'),
                               ('shop', 'context Shop\nuses Staff\n  Staff: Night guard, Badge\n\nglossary\n  Box: a box.\n    size count\n\ncommands\n'
                                        '  add(new Box id, size) by Night guard\n    then create Box id with size  [A1]\n')):
                with open(os.path.join(d, name + '.fll'), 'w', encoding='utf-8') as f:
                    f.write(text)
            shop = os.path.join(d, 'shop.fll')
            s = fllc.check_text(fllc.read_spec(shop), light=True, path=shop)
            self.assertEqual([f for f in s.findings if f[0] == 'error'], [])
            self.assertEqual((s.terms['NightGuard']['person'], s.terms['Badge']['person']), (True, False))

    def test_in_a_story(self):
        new = apply(SPEC, 'add term Night guard is a Person: someone at night.', 'set Clerk.definition to "someone who works here.", was "someone who runs the building."')
        got = fllc.check_text(new, light=True)
        self.assertEqual([f for f in got.findings if f[0] == 'error'], [])
        self.assertTrue(got.terms['NightGuard']['person'] and got.terms['Clerk']['person'])
        self.assertIn('Clerk is a Person: someone who works here.', new)


class Where(unittest.TestCase):
    def test_a_proof_leans_on_it(self):
        self.assertEqual(codes(SPEC), [])
        self.assertIn('I1', ' '.join(m for _, m in codes(changed(WHERE, ''))))
        self.assertNotEqual(codes(changed(WHERE, '  where maximum ≥ step\n')), [])       # another one does not help

    def test_what_it_may_say(self):
        for line, why in (('where maximum ≤ minimum', 'do not keep to it'), ('where minimum ≤ highest', ''), ('where minimum ≤ now', ''), ('where some Room r: r.target > minimum', ''),
                          ('where 1 < 2', 'of nothing else')):
            found = codes(changed('where minimum ≤ maximum', line), light=True)
            self.assertIn('S9', [c for c, _ in found], line)
            self.assertIn(why, dict(found)['S9'])
        self.assertEqual(codes(changed('where minimum ≤ maximum', 'where minimum + step ≤ maximum and step > 0')), [])

    def test_a_wrong_one_proves_nothing(self):
        found = codes(changed('where minimum ≤ maximum', 'where maximum < minimum'))
        self.assertEqual({'S9'} & {c for c, _ in found}, {'S9'})
        self.assertIn('I1', ' '.join(m for _, m in found))

    def test_two_versions(self):
        without = changed(WHERE, '')
        self.assertEqual(same.compare(SPEC, SPEC)[0], 0)
        for old, new, side in ((SPEC, without, 'old'), (without, SPEC, 'new')):
            code, lines = same.compare(old, new)
            self.assertEqual(code, 1)
            self.assertIn(f'✗ `where minimum ≤ maximum` is only in the {side} version', lines)

    def test_what_is_built_again(self):
        """without it nothing that was proved is sure any more; a new one, or one that says as much, takes nothing away"""
        whole = changed('r.target ≥ r.lowest and ', '')                  # a spec that is right without it too
        without, turned = whole.replace(WHERE, ''), whole.replace(WHERE, '  where maximum ≥ minimum\n')
        built = lambda old, new: {c: how for c, (how, _) in Story(old, new).run().commands.items()}
        self.assertEqual(built(whole, without), {'add': 'rebuild', 'hottest': 'rebuild'})
        self.assertEqual(built(without, whole), {'add': 'keep', 'hottest': 'keep'})
        self.assertEqual(built(whole, turned), {'add': 'keep', 'hottest': 'keep'})

    def test_an_owner_guards_it(self):
        inc = increments.Increment('increment H-1\n  remove setting where minimum ≤ maximum\n')
        self.assertTrue(may_apply(SPEC, inc, 'olga', ['olga'])[0])
        may, why = may_apply(SPEC, inc, 'bo', ['olga'])
        self.assertFalse(may)
        self.assertIn('`where minimum ≤ maximum`', why)

    def test_a_part_of_the_spec(self):
        """a setting comes with the ones it is tied to, and with the line that ties them"""
        small = cut.part(SPEC, ['add'])
        small = small if isinstance(small, str) else small[0]
        self.assertEqual((sorted(fllc.Spec(small).settings), fllc.Spec(small).relations), (['maximum', 'minimum'], ['minimum ≤ maximum']))

    def test_no_switch_can_guard_it(self):
        inc = increments.Increment('increment H-1\n  toggle tied\n  add setting where minimum ≤ maximum\n')
        with self.assertRaises(Unguardable):
            toggled_spec(changed(WHERE, ''), [inc])

    def test_in_a_story(self):
        without = changed(WHERE, '')
        self.assertEqual(fllc.check_text(apply(without, 'add setting where minimum ≤ maximum'), light=True).relations, ['minimum ≤ maximum'])
        gone = apply(SPEC, 'remove setting where minimum ≤ maximum')
        self.assertEqual((fllc.check_text(gone, light=True).relations, list(fllc.check_text(gone, light=True).settings)), ([], ['minimum', 'maximum', 'step']))
        for text, line in ((SPEC, 'add setting where minimum ≤ maximum'), (without, 'remove setting where minimum ≤ maximum')):
            with self.assertRaises(increments.IncError):
                apply(text, line)
        s = fllc.check_text(apply(SPEC, 'set setting.maximum to 25, was 30', 'add setting night 3'), light=True)
        self.assertEqual((s.settings['maximum']['default'], s.settings['night']['default'], s.relations), (25, 3, ['minimum ≤ maximum']))


class LeftOut(unittest.TestCase):
    def test_which_inputs(self):
        named = '\n  tell(known room, note{}) by Clerk\n    then room.note becomes note  [C1]\n\ninvariants'
        notes = lambda kind: [m for c, m in codes(SPEC.replace('\ninvariants', named.format(kind)), 'info', True) if c == 'S8']
        self.assertEqual(len(notes('')), 1)
        self.assertIn('tell(note)', notes('')[0])
        self.assertEqual(notes(' text') + notes(' optional text'), [])        # it is said: nothing to tell
        self.assertEqual([c for c, _ in codes(SPEC, 'info', True) if c == 'S8'], [])


if __name__ == '__main__':
    unittest.main()
