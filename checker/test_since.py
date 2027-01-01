#!/usr/bin/env python3
"""`fll read --since <version>` tells in plain English what the specs of a repository say otherwise (since.py, F34)."""
import os, unittest

import test_merging
from test_merging import APP, CANCEL, FEW, OPEN

UNIT = 'context Household\n\npublishes Owner(name)\n\nglossary\n  Owner: who {} the house.\n    name text\n'
HOUSE = 'context House\n\nuses Household: Owner\n\nglossary\n  Door: a door.\n    of Owner, open yes/no\n\ncommands\n  shut(known door)\n    then door.open becomes no [D1]\n'


class Since(unittest.TestCase):
    setUp, git, commit, write, read, fll, story, branches = (getattr(test_merging.Merge, n) for n in ('setUp', 'git', 'commit', 'write', 'read', 'fll', 'story', 'branches'))

    def since(self, *args, ends=0):
        code, said = self.fll('read', *args)
        self.assertEqual(code, ends, said)
        return ' '.join(said.split())

    def test_what_is_otherwise_and_by_which_story(self):
        self.git('tag', 'v1')
        self.assertIn('They say the same as then.', self.since('--since', 'v1'))
        self.story('CAN-1', CANCEL)
        self.story('FEW-1', FEW)
        for args in (('--since', 'v1'), ('app.fll', '--since', 'v1'), ('--since', 'v1', 'app.fll')):
            said = self.since(*args)
            for words in ('What the specs say otherwise since v1 (', '# Rooms Stories since then: - CAN-1: x - FEW-1: x', '## New: what can be done ### Cancel', '(B5)', '- **Booking** - New: cancelled: yes or no',
                          'What is not named here stayed as it was.'):
                self.assertIn(words, said)
            for words in ('(B1)', 'by hand', 'Taken back'):
                self.assertNotIn(words, said)
        self.assertNotIn('CAN-1', self.since('--since', 'HEAD~1'))

    def test_a_branch_that_went_on(self):
        self.branches([('OPEN-1', OPEN)], [('FEW-1', FEW)])
        said = self.since('--since', 'other')
        self.assertIn('OPEN-1', said)
        for words in ('FEW-1', 'B5', 'Gone'):
            self.assertNotIn(words, said)

    def test_what_is_not_committed_counts(self):
        self.write('app.fll', self.read().replace('people ≤ room.seats', 'people < room.seats'))
        said = self.since('--since', 'main')
        self.assertIn('is less than the given room’s seats', said)

    def test_a_change_without_a_story_is_told(self):
        self.story('CAN-1', CANCEL)
        self.git('tag', 'v1')
        self.write('app.fll', self.read().replace('people ≤ room.seats', 'people < room.seats'))
        self.assertIn('**No story brought this.**', self.since('--since', 'v1'))
        self.write('app.fll', self.read().replace('people < room.seats', 'people ≤ room.seats'))
        self.story('FEW-1', FEW)
        self.write('app.fll', self.read().replace('context Rooms', 'context Rooms\n# a remark'))
        self.assertNotIn('by hand', self.since('--since', 'v1'))
        self.write('app.fll', self.read().replace('people ≤ room.seats', 'people < room.seats'))
        said = self.since('--since', 'v1')
        self.assertIn('FEW-1: x', said)
        self.assertIn('**Not all of this came with a story.**', said)

    def test_a_team_that_writes_no_stories(self):
        self.git('tag', 'v1')
        self.write('app.fll', self.read().replace('people ≤ room.seats', 'people < room.seats'))
        self.assertIn('**No story brought this.**', self.since('--since', 'v1'))

    def test_no_spec_and_no_text(self):
        os.mkdir(os.path.join(self.dir, 'empty'))
        top, self.dir = self.dir, os.path.join(self.dir, 'empty')
        self.assertIn('there is no spec (.fll) in this folder', self.since('--since', 'main', ends=2))
        self.dir = top
        with open(os.path.join(self.dir, 'app.fll'), 'ab') as f:
            f.write(b'\xff')
        said = self.since('--since', 'main', ends=2)
        self.assertIn('not saved as UTF-8', said)
        self.assertNotIn('codec', said)

    def test_taken_back(self):
        self.story('CAN-1', CANCEL)
        self.git('tag', 'v1')
        self.story('FEW-1', FEW)
        for name in ('FEW-1', 'CAN-1'):
            self.assertEqual(self.fll('increments', 'revert', 'app.fll', f'{name}.fli')[0], 0)
        said = self.since('--since', 'v1')
        self.assertIn('Taken back since then: CAN-1.', said)
        self.assertIn('Gone: what can no longer be done - Cancel', said)
        for words in ('FEW-1', 'by hand'):
            self.assertNotIn(words, said)

    def test_new_gone_and_another_name(self):
        os.mkdir(os.path.join(self.dir, 'sub'))
        self.write('sub/old.fll', HOUSE.replace('uses Household: Owner\n\n', '').replace('of Owner, ', ''))
        self.commit('two')
        self.git('tag', 'v1')
        self.git('mv', 'app.fll', 'rooms.fll')
        self.git('rm', '-q', 'sub/old.fll')
        self.write('new.fll', APP.replace('context Rooms', 'context Halls'))                  # git does not know this one yet
        self.write('new.next.fll', APP)
        said = self.since('--since', 'v1')
        for words in ('This spec is gone: sub/old.fll.', '# Rooms It was called app.fll, and is rooms.fll now. It says the same as then.', '# Halls This spec is new, with 2 actions: `fll read new.fll` tells all of it.'):
            self.assertIn(words, said)
        self.assertNotIn('next', said)

    def test_a_spec_that_builds_on_another(self):
        """each version is read with the other specs of its own time"""
        self.write('unit.fll', UNIT.format('owns'))
        self.write('house.fll', HOUSE)
        self.commit('two')
        self.git('tag', 'v1')
        self.write('unit.fll', UNIT.replace('Owner', 'Keeper').format('keeps'))
        self.write('house.fll', HOUSE.replace('Owner', 'Keeper'))
        said = self.since('house.fll', '--since', 'v1')
        self.assertIn('Gone: **Owner**', said)
        self.assertIn('New: **Keeper**', said)

    def test_what_cannot_be_read_is_said(self):
        self.write('other.fll', APP.replace('context Rooms', 'context Others').replace('commands\n', 'comands\n'))
        self.commit('a spec that is no FLL')
        self.git('tag', 'v1')
        self.write('other.fll', APP.replace('context Rooms', 'context Others'))
        self.story('FEW-1', FEW)
        said = self.since('--since', 'v1', ends=2)
        self.assertIn('# other.fll **This one is not told.** as it was then, this version of FLL cannot read it', said)
        self.assertIn('(B5)', said)
        self.assertNotIn('What is not named here stayed', said)

    def test_what_cannot_be(self):
        for args, words in ((('--since', 'v9'), 'there is no version, branch or commit v9 here'), (('--since',), 'fll read --since main'), (('--since', '--all'), 'is not typed like that'),
                            (('app.fll', 'book', '--since', 'main'), 'book'), (('gone.fll', '--since', 'main'), 'gone.fll')):
            with self.subTest(args):
                self.assertIn(words, self.since(*args, ends=2))

    def test_in_a_file(self):
        self.git('tag', 'v1')
        self.story('FEW-1', FEW)
        self.assertEqual(self.since('--since', 'v1', '-o', 'news.md'), 'news.md is there')
        self.assertIn('FEW-1', self.read('news.md'))


if __name__ == '__main__':
    unittest.main()
