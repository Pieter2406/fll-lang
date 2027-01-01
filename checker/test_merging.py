#!/usr/bin/env python3
"""Two branches that each brought stories into a spec go together in one command, or nothing is written and it says why (merging.py, F32)."""
import json, os, re, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
import fllc, increments
from fll import cli

APP = cli.START.format(name='Rooms', file='app.fll')
FEW = '  add rule to book: requires people ≥ 1 else nobody [B5]'
CANCEL = '''  add field to Booking: cancelled yes/no
  add command cancel(b Booking)
    then b.cancelled becomes yes [C1]'''
OPEN = '  add rule to book: requires people ≤ 50 else too_many [B6]'


class Merge(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = os.path.realpath(t.name)
        self.git('init', '-q', '-b', 'main')
        self.write('app.fll', APP)
        self.commit('first')

    def git(self, *args, ok=True):
        r = subprocess.run(['git', '-c', 'user.name=a', '-c', 'user.email=a@b.c', '-c', 'core.editor=true', *args], cwd=self.dir, capture_output=True, text=True)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def commit(self, name):
        self.git('add', '-A')
        self.git('commit', '-qm', name)

    def write(self, name, text):
        with open(os.path.join(self.dir, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def read(self, name='app.fll'):
        with open(os.path.join(self.dir, name), encoding='utf-8') as f:
            return f.read()

    def fll(self, *args):
        r = subprocess.run([sys.executable, '-m', 'fll', *args], capture_output=True, text=True, cwd=self.dir, env={**os.environ, 'PYTHONPATH': ROOT})
        self.assertNotIn('fault in FLL', r.stderr)
        return r.returncode, r.stdout + r.stderr

    def story(self, name, body):
        """writes a story, brings it into the spec, and commits that"""
        self.write(f'{name}.fli', f'increment {name} for story "x", based on {increments.spec_hash(self.read())}\n{body}\n')
        code, said = self.fll('increments', 'apply', 'app.fll', f'{name}.fli')
        self.assertEqual(code, 0, said)
        self.commit(name)

    def branches(self, here, there):
        """main with the stories of `here`, and the branch `other` with those of `there`: (name, body) each"""
        self.git('checkout', '-qb', 'other')
        for s in there:
            self.story(*s)
        self.git('checkout', '-q', 'main')
        for s in here:
            self.story(*s)

    def history(self):
        return json.loads(self.read('app.history.json'))

    def test_two_people_two_stories(self):
        self.branches([('ONE', FEW)], [('TWO', CANCEL), ('THREE', OPEN)])
        code, said = self.fll('merge', '--with', 'other')
        self.assertEqual((code, 'ONE (here) and TWO and THREE (the other side) go together' in said), (0, True), said)
        self.assertEqual(self.git('status', '--short'), '')                                  # that only looked
        self.git('merge', 'other', ok=False)
        self.assertIn('<<<<', self.read('app.history.json'))
        self.assertIn('fll merge', self.fll('ci')[1])                                         # who meets it is told what to do
        code, said = self.fll('merge')
        self.assertEqual(code, 0, said)
        self.assertEqual([x['increment'] for x in self.history()], ['ONE', 'TWO', 'THREE'])
        spec, h = fllc.check_text(self.read()), self.history()
        self.assertEqual({'B5', 'B6', 'C1'} - {r['id'] for r in spec.rules}, set())
        self.assertEqual([a['after'] == b['before'] for a, b in zip(h, h[1:])], [True, True])
        self.assertEqual(h[-1]['after'], increments.spec_hash(self.read()))
        self.assertEqual(self.fll('ci')[0], 0, self.fll('ci')[1])
        self.assertEqual(self.fll('increments', 'revert', 'app.fll', 'TWO.fli')[0], 0)       # each can still be taken back
        self.assertNotIn('cancel', self.read())

    def test_in_a_rebase(self):
        self.branches([('ONE', FEW)], [('TWO', CANCEL), ('THREE', OPEN)])
        self.git('checkout', '-q', 'other')
        self.git('rebase', 'main', ok=False)
        for _ in range(2):
            self.assertEqual(self.fll('merge')[0], 0)
            self.git('add', '-A')
            self.git('rebase', '--continue', ok=False)
        self.assertEqual([x['increment'] for x in self.history()], ['ONE', 'TWO', 'THREE'])
        self.assertEqual(self.history()[-1]['after'], increments.spec_hash(self.read()))

    def refused(self, *words):
        was = None
        for args in (('merge', '--with', 'other'), ('merge',)):
            code, said = self.fll(*args)
            self.assertEqual(code, 1, said)
            for w in words:
                self.assertIn(w, said)
            if was is None:
                self.git('merge', 'other', ok=False)
                was = self.read(), self.read('app.history.json')
        self.assertEqual((self.read(), self.read('app.history.json')), was)

    def test_one_id_twice(self):
        self.branches([('ONE', FEW)], [('TWO', OPEN.replace('B6', 'B5'))])
        self.refused('ONE (here) and TWO (the other side) do not go together', 'B5')

    def test_the_same_setting_of_a_rule(self):
        change = lambda n: f'  set B2.requires to "people + {n} ≤ room.seats", was "people ≤ room.seats"'
        self.branches([('ONE', change(1))], [('TWO', change(2))])
        self.git('merge', 'other', ok=False)
        self.assertIn('fll merge', self.fll('check', 'app.fll')[1])
        self.git('merge', '--abort')
        self.refused('ONE (here) and TWO (the other side)', 'B2')

    def test_right_apart_and_wrong_together(self):
        shrink = ('  add command shrink(known room, seats count)\n    refuses some Booking b: b.room = room and b.people > seats as too_small [S1]\n'
                  '    then room.seats becomes seats [S2]')
        seat = '  add invariant I3 functional every Room r: r.seats ≥ 1\n  add rule to add_room: requires seats ≥ 1 else no_seats [A2]'
        self.branches([('ONE', shrink)], [('TWO', seat)])
        self.refused('each side is right, and the two together are not', 'I3 can be broken by shrink')

    def test_changed_by_hand(self):
        self.branches([('ONE', FEW)], [('TWO', CANCEL)])
        self.git('checkout', '-q', 'other')
        self.write('app.fll', self.read().replace('people ≤ room.seats', 'people < room.seats'))
        self.commit('by hand')
        self.git('checkout', '-q', 'main')
        self.refused('was changed by hand on the other side, without a story')

    def test_what_somebody_did_in_the_merge_stays(self):
        self.branches([('ONE', FEW)], [('TWO', CANCEL)])
        self.git('merge', 'other', ok=False)
        mine = self.read() + '\n# my own remark\n'
        self.write('app.fll', mine)
        code, said = self.fll('merge')
        self.assertEqual((code, self.read(), '--anyway' in said), (1, mine, True), said)
        self.assertEqual(self.fll('merge', '--anyway')[0], 0)

    def test_taken_back_and_taken_twice(self):
        self.branches([('ONE', FEW)], [('TWO', CANCEL), ('THREE', OPEN)])
        self.git('checkout', '-q', 'other')
        self.fll('increments', 'revert', 'app.fll', 'THREE.fli')
        self.commit('without THREE')
        self.git('checkout', '-q', 'main')
        self.git('merge', 'other', ok=False)
        code, said = self.fll('merge')
        self.assertEqual(code, 0, said)
        self.assertEqual([x['increment'] for x in self.history()], ['ONE', 'TWO'])
        self.assertNotIn('too_many', self.read())

    PLATFORM = 'context Platform\n\npublishes Room(seats)\n\nglossary\n  Room: a room.\n    seats count, floor count\n\ncommands\n  add_room(new Room id, seats, floor)\n    then create Room id with seats, floor [A1]\n'
    DESK = ('context Desk\n\nuses Platform: Room\n\nglossary\n  Booking: a use of a room.\n    room Room fixed, cost count\n\n'
            'commands\n  book(new Booking id, known room)\n    then create Booking id with room, cost = 0 [B1]\n')

    def two_specs(self, here, there):
        """app.fll builds on platform.fll. Each side: [(name, body, spec)]"""
        self.write('platform.fll', self.PLATFORM)
        self.write('app.fll', self.DESK)
        self.commit('two specs')
        self.git('checkout', '-qb', 'other')
        for stories, go_to in ((there, 'main'), (here, None)):
            for name, body, spec in stories:
                self.write(f'{name}.fli', f'increment {name} for story "x", based on {increments.spec_hash(self.read(spec))}\n{body}\n')
                code, said = self.fll('increments', 'apply', spec, f'{name}.fli')
                self.assertEqual(code, 0, said)
            self.commit(go_to or 'here')
            if go_to:
                self.git('checkout', '-q', go_to)

    CHARGE = ('ONE', '  add command charge(known booking, cost)\n    then booking.cost becomes cost [C1]', 'app.fll')
    LIMIT = ('TWO', '  add invariant I9 functional every Booking b: b.cost ≤ 100', 'app.fll')
    DOOR = ('ONE-P', '  add field to Room: closed yes/no', 'platform.fll')
    LAMP = ('TWO-P', '  add field to Room: lamps count', 'platform.fll')

    def test_a_spec_and_the_one_it_builds_on(self):
        """both are in conflict: the one is checked with the other as the merge makes it, not with the lines that git left"""
        self.two_specs([self.LIMIT, self.LAMP], [self.CHARGE, self.DOOR])
        for args in (('merge', '--with', 'other'), ('merge',)):
            code, said = self.fll(*args)
            self.assertEqual(code, 1, said)
            self.assertIn('I9 can be broken by charge', said)
            self.assertIn('✓ platform.fll', said)
            self.git('merge', 'other', ok=False)
        self.assertIn('<<<<', self.read('app.fll') + self.read('app.history.json'))

    def test_each_side_changed_another_spec(self):
        self.write('platform.fll', self.PLATFORM)
        self.write('app.fll', self.DESK)
        self.commit('two specs')
        self.git('checkout', '-qb', 'other')
        self.write('platform.fll', self.PLATFORM.replace('Room(seats)', 'Room(floor)'))
        self.commit('less to see')
        self.git('checkout', '-q', 'main')
        self.write('app.fll', self.DESK.replace('known room)\n', 'known room)\n    requires room.seats ≥ 1 else no_seats [B2]\n'))
        self.commit('asks for seats')
        code, said = self.fll('merge', '--with', 'other')
        self.assertEqual(code, 1, said)
        self.assertIn('✗ app.fll: each side is right, and the two together are not', said)
        self.assertIn('seats', said)
        self.write('app.fll', self.DESK)
        code, said = self.fll('merge', '--with', 'other')                                     # what is on the disk counts, also when it is not committed
        self.assertEqual(code, 0, said)

    def test_what_could_not_be_checked_is_no_yes(self):
        self.two_specs([('TWO', '  add field to Booking: paid yes/no', 'app.fll')], [self.CHARGE])
        for branch in ('other', 'main'):
            self.git('checkout', '-q', branch)
            os.remove(os.path.join(self.dir, 'platform.fll'))
            self.commit('gone')
        code, said = self.fll('merge', '--with', 'other')
        self.assertEqual(code, 2, said)
        self.assertNotIn('✓', said)

    def test_remarks_stay(self):
        self.branches([('ONE', FEW)], [('TWO', CANCEL)])
        self.git('checkout', '-q', 'other')
        self.write('app.fll', self.read().replace('commands\n', '# never rename Room (Ann)\ncommands\n', 1).replace('[C1]', '[C1]   # ask first'))
        self.commit('remarks')
        self.git('checkout', '-q', 'main')
        self.git('merge', 'other', ok=False)
        code, said = self.fll('merge')
        self.assertEqual(code, 0, said)
        for words in ('# never rename Room (Ann)', '# ask first', '[B5]', '[C1]'):
            self.assertIn(words, self.read())
        self.assertEqual(self.history()[-1]['after'], increments.spec_hash(self.read()))
        was = self.read()
        code, said = self.fll('merge')                                                       # a second time: there is nothing left to do
        self.assertEqual((code, self.read(), 'already' in said), (0, was, True), said)

    def test_remarks_that_have_no_place_are_named(self):
        self.write('app.fll', self.read().replace('commands\n', '# first\ncommands\n', 1))
        self.commit('a remark')
        self.branches([('ONE', FEW)], [('TWO', CANCEL)])
        for branch, words in (('other', '# theirs'), ('main', '# ours')):
            self.git('checkout', '-q', branch)
            self.write('app.fll', self.read().replace('# first', words))
            self.commit(words)
        self.git('merge', 'other', ok=False)
        code, said = self.fll('merge')
        self.assertEqual(code, 1, said)
        self.assertIn('# theirs', said)

    def test_one_commit_of_a_branch(self):
        """cherry-pick: the earlier stories of that branch are not here, and nobody changed anything by hand"""
        self.branches([('ONE', FEW)], [('TWO', CANCEL), ('THREE', OPEN)])
        self.git('cherry-pick', 'other', ok=False)
        code, said = self.fll('merge')
        self.assertEqual(code, 0, said)
        self.assertEqual([x['increment'] for x in self.history()], ['ONE', 'THREE'])
        self.assertNotIn('[C1]', self.read())
        self.assertIn('[B6]', self.read())

    def test_not_committed_yet_and_in_a_folder(self):
        os.mkdir(os.path.join(self.dir, 'docs'))
        self.git('mv', 'app.fll', 'docs/app.fll')
        self.commit('in a folder')
        top, self.dir = self.dir, os.path.join(self.dir, 'docs')
        self.branches([('ONE', FEW)], [('TWO', OPEN.replace('B6', 'B5x'))])
        self.write('LATE.fli', f'increment LATE for story "x", based on {increments.spec_hash(self.read())}\n{OPEN.replace("B6", "B5x")}\n')
        self.assertEqual(self.fll('increments', 'apply', 'app.fll', 'LATE.fli')[0], 0)
        code, said = self.fll('merge', '--with', 'other')
        self.assertEqual((code, 'LATE' in said), (1, True), said)
        self.git('checkout', '-q', '--', '.')
        self.git('merge', 'other', ok=False)
        code, said = self.fll('merge')
        self.assertEqual(code, 0, said)
        self.git('add', *re.search(r'git add (.*)', said)[1].split())

    def test_another_name_on_one_side(self):
        self.story('ZERO', '  add field to Room: floor count')
        self.branches([('ONE', FEW)], [('TWO', CANCEL)])
        self.git('mv', 'app.fll', 'rooms.fll')
        self.git('mv', 'app.history.json', 'rooms.history.json')
        self.commit('a better name')
        self.assertEqual(self.fll('merge', '--with', 'other')[0], 0)
        self.git('merge', 'other', ok=False)
        code, said = self.fll('merge')
        self.assertEqual(code, 0, said)
        for words in ('[B5]', '[C1]'):
            self.assertIn(words, self.read('rooms.fll'))

    def test_nothing_to_do(self):
        self.assertEqual(self.fll('merge')[0], 2)
        self.assertEqual(self.fll('merge', '--with', 'nowhere')[0], 2)
        self.assertEqual(self.fll('merge', '--wiht', 'x')[0], 2)
        self.branches([], [('TWO', CANCEL)])
        self.assertEqual(self.fll('merge', '--with', 'other')[0], 0)


if __name__ == '__main__':
    unittest.main()
