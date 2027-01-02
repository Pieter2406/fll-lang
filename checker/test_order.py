#!/usr/bin/env python3
"""Which refusal comes first when more than one holds: the section `refusals` in a spec, in a story, in the tests that come from it and on an app that gives one reason."""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'apptest')]
import cause, english, fllc, increments as I
from core import order
from stories.making import tests_for

SPEC = '''context Desk
glossary
  Room: a room.
    size count, closed yes/no

settings
  keepers [ann]

refusals
  not_allowed, unknown_room,
  closed, too_many, duplicate_room

commands
  open(new Room id, size)
    requires actor in keepers else not_allowed  [R0]
    then create Room id with size, closed = no  [R1]

  book(known room, number count)
    refuses room.closed as closed  [R3]
    requires number ≤ room.size else too_many  [R4]
    then room.size becomes room.size - number  [R5]
'''
BUSY = '''context Desk
glossary
  Room: a room.
    size count, closed yes/no
  Guest: a guest.
    vip yes/no

refusals
  closed, too_many, unknown_room, duplicate_room, unknown_guest, vip_only

commands
  open(new Room id, size)
    then create Room id with size, closed = no  [R1]

  book(known room, known guest, number count)
    refuses room.closed as closed  [R3]
    requires number ≤ room.size else too_many  [R4]
    refuses not guest.vip as vip_only  [R7]
    then room.size becomes room.size - number  [R5]
'''
ORDER = SPEC[SPEC.index('refusals'):SPEC.index('commands')]
APP = '''
import json, sys
how = sys.argv[1]
for line in sys.stdin:
    asked = json.loads(line)
    if 'hello' in asked:
        print(json.dumps({'commands': ['open', 'book'], 'reasons': 'all' if how == 'all' else 'one'}), flush=True)
        continue
    t, no = asked['play'], []
    rooms, sent, cmd = t['given'].setdefault('Room', {}), t['when']['inputs'], t['when']['command']
    if cmd == 'open':
        if t['actor'] not in t['lists']['keepers']: no.append('not_allowed')
        if sent['id']['ref'] in rooms: no.append('duplicate_room')
    elif sent['room']['ref'] not in rooms: no.append('unknown_room')
    else:
        room = rooms[sent['room']['ref']]
        no = ['closed'] * room['closed'] + ['too_many'] * (sent['number'] > room['size'])
        if how == 'swapped': no.reverse()
    if not no and cmd == 'open': rooms[sent['id']['ref']] = {'size': sent['size'], 'closed': False}
    elif not no: room['size'] -= sent['number']
    print(json.dumps({'refused': no if how == 'all' else no[:1]} if no else {'state': t['given'], 'events': []}), flush=True)
'''


def found(text):
    return [(level, m) for level, code, m in fllc.check_text(text, keep=True, light=True)[0].findings if code == 'S10']


class TheSpec(unittest.TestCase):
    def test_it_is_read(self):
        self.assertEqual(fllc.Spec(SPEC).refusals, ['not_allowed', 'unknown_room', 'closed', 'too_many', 'duplicate_room'])
        self.assertEqual(found(SPEC), [])
        self.assertEqual(fllc.Spec(SPEC.replace(ORDER, '')).refusals, [])

    def test_what_is_wrong_with_it(self):
        self.assertIn(('error', 'refusals: no command is refused with close. Did you mean "closed"?'), found(SPEC.replace('  closed, too', '  close, too')))
        self.assertIn(('error', 'refusals: closed stands twice'), found(SPEC.replace('  closed, too', '  closed, closed, too')))
        (level, said), = found(SPEC.replace('  closed, too', '  too'))
        self.assertEqual((level, 'closed has no place in the order' in said), ('warn', True))

    def test_the_first(self):
        s = fllc.Spec(SPEC)
        self.assertEqual(s.first(['too_many', 'closed']), (['closed'], ['too_many']))
        self.assertEqual(s.first(['odd', 'too_many', 'closed']), (['closed', 'odd'], ['too_many']))      # one without a place may always be given
        self.assertEqual(fllc.Spec(SPEC.replace(ORDER, '')).first(['too_many', 'closed']), (['closed', 'too_many'], []))

    def test_in_plain_words(self):
        said = '\n'.join(english.Page(fllc.Spec(SPEC), 'x').lines())
        self.assertIn('the first one is told: “not allowed”, “unknown room”, “closed”', ' '.join(said.split()))


class EveryPair(unittest.TestCase):
    def test_each_goes_before_each(self):
        """also of a thing that is not there next to a number that is too high"""
        spec = fllc.Spec(BUSY)
        tests = [t for _, ts, _ in tests_for([(BUSY, None, 'book')]) for t in ts]
        seen = {(a, b) for t in tests if len(t['then'].get('rejected', [])) == 1 for a in t['then']['rejected'] for b in t['then'].get('behind', [])}
        self.assertEqual(set(order.pairs(spec, 'book')) - seen, set())
        self.assertIn(('too_many', 'unknown_guest'), seen)
        self.assertNotIn(('closed', 'unknown_room'), order.pairs(spec, 'book'))      # an unknown room is not closed


class AStory(unittest.TestCase):
    def both_ways(self, text, body):
        story = I.Increment('increment T-1 for story "x"\n' + body)
        new, undo = I.apply(text, story)
        back, _ = I.revert(new, story, [{'increment': 'T-1', 'retired': I.retired(undo)}])
        self.assertEqual(back, text)
        return fllc.Spec(new).refusals

    def test_another_order(self):
        was = 'not_allowed, unknown_room, closed, too_many, duplicate_room'
        now = self.both_ways(SPEC.replace('unknown_room,\n  closed', 'unknown_room, closed'), f'  set refusals.order to "not_allowed, unknown_room, too_many, closed, duplicate_room", was "{was}"\n')
        self.assertEqual(now[2:4], ['too_many', 'closed'])

    def test_one_reason_gets_its_place(self):
        """without the whole order, so that two stories can each do it"""
        more = SPEC.replace("    refuses room.closed as closed  [R3]\n", "    refuses room.closed as closed  [R3]\n    refuses number < 1 as none  [R6]\n")
        for line, at in (('none before closed', 2), ('none after closed', 3), ('none after unknown_room', 2), ('none after duplicate_room', 5), ('none before not_allowed', 0)):
            with self.subTest(line=line):
                now = self.both_ways(more, f'  add to refusals: {line}\n')
                self.assertEqual((now[at], len(now)), ('none', 6))
        self.assertEqual(self.both_ways(SPEC, '  remove from refusals: closed before too_many\n'), ['not_allowed', 'unknown_room', 'too_many', 'duplicate_room'])
        story = I.Increment('increment T-1 for story "x"\n  remove from refusals: closed after unknown_room\n')
        new = I.apply(SPEC, story)[0]
        self.assertEqual(fllc.Spec(new).refusals[2], 'too_many')
        self.assertEqual(fllc.Spec(I.revert(new, story, [])[0]).refusals, fllc.Spec(SPEC).refusals)      # (on the line of the one before it)
        for line, why in (('add to refusals: none before shut', 'shut has no place in the order'), ('add to refusals: closed before too_many', 'closed has a place already'),
                          ('remove from refusals: closed before duplicate_room', 'the order is not_allowed, unknown_room, closed'), ('remove from refusals: none before closed', 'none has no place in the order')):
            with self.assertRaisesRegex(I.IncError, why):
                I.apply(SPEC, I.Increment(f'increment T-1 for story "x"\n  {line}\n'))
        with self.assertRaisesRegex(I.IncError, 'add refusals none, closed'):
            I.apply(SPEC.replace(ORDER, ''), I.Increment('increment T-1 for story "x"\n  add to refusals: none before closed\n'))

    def test_two_stories_that_each_add_one(self):
        story = lambda n, rule, place: I.Increment(f'increment {n} for story "x"\n  add rule to book: {rule}\n  add to refusals: {place}\n')
        a, b = story('A-1', 'refuses number < 1 as none  [R6]', 'none before closed'), story('B-1', 'refuses number > 99 as silly  [R7]', 'silly after too_many')
        self.assertTrue(I.independent(SPEC, a, b)['independent'])
        both = I.apply_all(SPEC, [a, b])
        self.assertEqual(fllc.Spec(both).refusals, ['not_allowed', 'unknown_room', 'none', 'closed', 'too_many', 'silly', 'duplicate_room'])
        for first, second in ((a, b), (b, a)):                 # the first one goes, and the other stays as it is
            self.assertEqual(I.revert(I.apply_all(SPEC, [first, second]), first)[0], I.apply(SPEC, second)[0])
        same = I.independent(SPEC, a, story('B-1', 'refuses number > 99 as silly  [R7]', 'silly before closed'))
        self.assertFalse(same['independent'])
        self.assertIn('both put a refusal before closed', ' '.join(same['clashes']))

    def test_a_rule_that_goes_takes_its_reason_along(self):
        """the message says how"""
        (level, said), = found(SPEC.replace("    refuses room.closed as closed  [R3]\n", ""))
        self.assertIn('remove from refusals: closed before too_many', said)

    def test_it_comes_and_goes(self):
        bare = SPEC.replace(ORDER, '')
        new = I.apply(bare, I.Increment('increment T-1 for story "x"\n  add refusals closed, too_many\n'))[0]
        self.assertEqual(fllc.Spec(new).refusals, ['closed', 'too_many'])
        self.assertLess(new.index('refusals'), new.index('commands'))
        self.assertEqual(self.both_ways(SPEC, '  retire refusals\n'), [])

    def test_the_order_is_part_of_what_a_spec_says(self):
        self.assertNotEqual(I.Doc(SPEC).canonical(), I.Doc(SPEC.replace('closed, too_many', 'too_many, closed')).canonical())


class WhatAStoryChanges(unittest.TestCase):
    """the order is another one: who approves the story, who builds it and who compares two versions are told"""
    def said(self, old, new, *tool):
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('old.fll', old), ('new.fll', new)):
                with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                    f.write(text)
            r = subprocess.run([sys.executable, os.path.join(HERE, tool[0]), *tool[1:], os.path.join(d, 'old.fll'), os.path.join(d, 'new.fll')], capture_output=True, text=True, encoding='utf-8')
            return ' '.join((r.stdout + r.stderr).split())

    def test_another_order(self):
        turned = SPEC.replace('closed, too_many', 'too_many, closed')
        why = 'refused as “too many” when it could be refused as “closed” as well, was refused as “closed”'
        said = self.said(SPEC, turned, 'story.py', '--from')
        self.assertIn('again: book because ' + why, said)
        self.assertIn('the same - open', said)                 # this one never gives both
        self.assertIn('2 of them get another answer', said)
        self.assertNotIn('no test shows', said)                # a rule that is forgotten leaves a reason in the order that nothing gives
        self.assertIn('NOT proved the same', self.said(SPEC, turned, 'same.py'))
        self.assertIn('- Was: When more than one of these holds', self.said(SPEC, turned, 'english.py', '--from'))
        self.assertIn('then: refused: “too many” until now: refused: “closed”', self.said(SPEC, turned, 'gaps.py', '--from'))

    def test_an_order_that_comes_or_goes(self):
        bare = SPEC.replace(ORDER, '')
        self.assertIn('before, either was right', self.said(bare, SPEC, 'story.py', '--from'))
        self.assertIn('To build nothing', self.said(SPEC, bare, 'story.py', '--from'))      # what the app does is still right
        self.assertIn('NOT proved the same', self.said(SPEC, bare, 'same.py'))

    def test_an_order_that_makes_no_difference(self):
        same = SPEC.replace('not_allowed, unknown_room,', 'unknown_room, not_allowed,')
        self.assertIn('To build nothing', self.said(SPEC, same, 'story.py', '--from'))
        self.assertIn('the same behaviour, proved', self.said(SPEC, same, 'same.py'))


class OnAnApp(unittest.TestCase):
    def play(self, how, spec=SPEC):
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('desk.fll', spec), ('app.py', APP)):
                with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                    f.write(text)
            r = subprocess.run([sys.executable, os.path.join(HERE, '..', 'apptest', 'play.py'), os.path.join(d, 'desk.fll'), '--', sys.executable, os.path.join(d, 'app.py'), how],
                               capture_output=True, text=True, encoding='utf-8')
            return r.returncode, r.stdout + r.stderr

    def test_the_first_reason(self):
        code, said = self.play('right')
        self.assertEqual((code, '0 otherwise' in said, 'Which refusal comes first: 2 of 2 times' in said, 'rules of commands: 5 tested' in said), (0, True, True, True), said)
        code, said = self.play('swapped')
        self.assertEqual((code, 'refused as too_many, must be closed' in said), (1, True), said)

    def test_an_app_that_gives_all_reasons(self):
        code, said = self.play('all')
        self.assertEqual((code, '0 otherwise' in said), (0, True), said)

    def test_without_an_order(self):
        """then any of them will do, and it is said that nobody looks at it"""
        code, said = self.play('swapped', SPEC.replace(ORDER, ''))
        self.assertEqual((code, 'is not in the spec, so it is not tested' in said), (0, True), said)

    def test_a_bug_about_it(self):
        case = {'says': 'x', 'given': {'Room': {'r': {'size': 1, 'closed': True}}}, 'actor': 'ann', 'now': '2026-12-30 10:00', 'when': {'command': 'book', 'inputs': {'room': {'ref': 'r'}, 'number': 2}},
                'expected': {'refused': 'closed'}, 'got': {'refused': 'too_many'}}
        self.assertEqual(cause.Cause(SPEC, case).sort()[0], 'app')
        then = cause.Cause(SPEC, case).test()['then']
        self.assertEqual((then['rejected'], then['behind']), (['closed'], ['too_many']))


if __name__ == '__main__':
    unittest.main()
