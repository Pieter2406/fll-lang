#!/usr/bin/env python3
"""What did a rule say on that day? In a small repository of its own, with days that are made up. Run: python3 checker/test_history.py"""
import os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import history
from rulebook.reading import Ask
from test_rules import HOUSE, SHOP

OLD = """context Shop
uses Kernel.Templates
glossary
  Box: a crate.
    size count
commands
  put(id, size)
rules
  apply Unique(Box) on put
  B1 functional put rejects too_big when size > 5
    and size > 4    # two lines
  B3 functional put does: Box id exists with size
"""


class Repo(unittest.TestCase):
    """a folder in git; `commit` takes the day on which it was"""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.realpath(tmp.name)
        self.specs = os.path.join(self.root, 'specs')
        os.mkdir(self.specs)
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.email', 'a@example.com')
        self.git('config', 'user.name', 'a')
        self.git('config', 'commit.gpgsign', 'false')

    def git(self, *a, day=None):
        env = {**os.environ, **({'GIT_COMMITTER_DATE': f'{day}T12:00:00Z', 'GIT_AUTHOR_DATE': f'{day}T12:00:00Z'} if day else {})}
        return subprocess.run(['git', *a], cwd=self.root, env=env, check=True, capture_output=True, text=True).stdout.strip()

    def write(self, name, text):
        path = os.path.join(self.specs, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
        return path

    def commit(self, day, subject, **files):
        for name, text in files.items():
            path = name.replace('__', '/') + '.fll'
            self.write(path, text) if text is not None else os.remove(os.path.join(self.specs, path))
        self.git('add', '-A')
        self.git('commit', '-q', '--allow-empty', '-m', subject, day=day)

    def run_it(self, tool, *a):
        got = subprocess.run([sys.executable, os.path.join(HERE, tool), *a], capture_output=True, text=True)
        self.assertNotIn('Traceback', got.stderr)
        return got


class History(Repo):
    def setUp(self):
        super().setUp()
        self.commit('2026-01-01', 'a shop', shop=SHOP, house=HOUSE)
        self.commit('2026-02-01', 'bigger boxes', shop=SHOP.replace('size > max_size as too_big', 'size ≥ max_size as too_big').replace('max_size 5', 'max_size 6'))

    def ask(self, name, on=None, place=None):
        db = history.source(place or self.specs)
        self.addCleanup(db.close)
        return history.asked(db, name, history.moment(on) if on else None)

    def dump(self, db):
        return sorted(db.execute(history.ROWS + '1 = 1').fetchall(), key=str)

    def test_each_version_with_its_days_and_what_brought_it(self):
        new, old = self.ask('B1').split('\n\n')
        self.assertIn('Shop.B1 (rule)  2026-02-01 12:00 until now  specs/shop.fll', new)
        self.assertIn('refuses size ≥ max_size', new)
        self.assertIn(': bigger boxes', new)
        self.assertIn('2026-01-01 12:00 until 2026-02-01 12:00', old)
        self.assertIn('refuses size > max_size', old)
        self.assertRegex(old, r'came with \w{7}: a shop\n  went with \w{7}: bigger boxes')
        self.assertEqual(self.ask('Shop.B1'), self.ask('B1'))
        self.assertEqual(len(self.ask('B2').split('\n\n')), 1)
        self.assertIn('max_size 5', self.ask('max_size'))

    def test_what_it_said_on_a_day(self):
        self.assertIn('size > max_size', self.ask('B1', '2026-01-31'))
        self.assertIn('size ≥ max_size', self.ask('B1', '2026-02-01'))           # the end of that day
        self.assertIn('size > max_size', self.ask('B1', '2026-02-01T11:59'))
        self.assertIn('size ≥ max_size', self.ask('B1', '2026-02-01T14:00+02:00'))
        for name, on, says in (('B1', '2025-12-31', 'did not stand there'), ('NOPE', '2026-01-31', 'nothing was ever called'), ('Shop', None, 'is a context'), ('B1', 'yesterday', 'is no day')):
            with self.assertRaisesRegex(Ask, says):
                self.ask(name, on)

    def test_a_whole_spec_of_then(self):
        then = self.ask('Shop', '2026-01-15')
        self.assertIn('Shop on 2026-01-15 23:59: ', then)
        self.assertIn('size > max_size', then)
        self.assertNotIn('size ≥ max_size', then)
        self.assertNotIn('House.KEEP', then)

    def test_a_remark_a_space_or_another_place_is_no_new_version(self):
        moved = history.increments.read(os.path.join(self.specs, 'shop.fll')).replace('as too_big  [B1]', 'as  too_big [B1]  # why')
        self.commit('2026-03-01', 'looks', shop=None, shop__main='# new\n' + moved)
        self.assertEqual(len(self.ask('B1').split('\n\n')), 2)
        self.assertIn('until now  specs/shop/main.fll', self.ask('B1'))

    def test_what_is_gone_is_still_found(self):
        self.commit('2026-03-01', 'no shop', shop=None)
        self.assertIn('until 2026-03-01 12:00', self.ask('B1'))
        db = history.build(self.specs)
        self.addCleanup(db.close)
        self.assertIn('Shop.X1 (axiom)  2026-01-01 12:00 until 2026-03-01', history.find(db, 'label Dutch'))
        self.assertEqual(history.find(db, 'label Dutch', history.moment('2026-03-02')), 'nothing found')

    def test_a_rule_that_comes_back(self):
        self.commit('2026-03-01', 'no shop', shop=None)
        self.commit('2026-04-01', 'a shop again', shop=SHOP)
        self.assertEqual(len(self.ask('B1').split('\n\n')), 3)
        with self.assertRaises(Ask):
            self.ask('B1', '2026-03-15')

    def test_an_index_that_is_carried_on_is_the_same(self):
        db = os.path.join(self.root, 'h.db')
        history.build(self.specs, db).close()
        self.commit('2026-03-01', 'moved', shop=None, till=HOUSE.replace('House', 'Till'), shop__a=SHOP)
        self.commit('2026-03-02', 'broken', till='context Till\n\tx: y')
        again, anew = history.build(self.specs, db), history.build(self.specs)
        self.addCleanup(again.close)
        self.addCleanup(anew.close)
        self.assertEqual(self.dump(again), self.dump(anew))
        self.assertEqual(again.execute('select count(*) from moment').fetchone(), (4,))

    def test_an_index_of_another_branch_is_made_again(self):
        db = os.path.join(self.root, 'h.db')
        self.git('checkout', '-q', '-b', 'side')
        self.commit('2026-03-01', 'side', shop=SHOP.replace('max_size 5', 'max_size 9'))
        history.build(self.specs, db).close()
        self.git('checkout', '-q', 'main')
        again = history.build(self.specs, db)
        self.addCleanup(again.close)
        self.assertNotIn('max_size 9', history.asked(again, 'max_size'))

    def test_a_branch_counts_from_the_merge(self):
        self.git('checkout', '-q', '-b', 'side')
        self.commit('2026-03-01', 'on a branch', house=HOUSE.replace('is lost', 'is ever lost'))
        self.git('checkout', '-q', 'main')
        self.commit('2026-03-05', 'meanwhile', till=SHOP.replace('context Shop', 'context Till'))
        self.git('merge', '-q', '--no-ff', '-m', 'the merge', 'side', day='2026-03-10')
        self.assertIn('2026-03-10 12:00 until now', self.ask('KEEP'))

    def test_the_notation_of_before_is_in_it(self):
        self.commit('2026-03-01', 'old', shop=OLD)
        self.assertIn('B1 functional put rejects too_big when size > 5\n    and size > 4\n  came', self.ask('B1', '2026-03-02'))
        self.assertIn('Box: a crate.', self.ask('Shop.Box', '2026-03-02'))
        self.assertIn('Box id exists', self.ask('B3', '2026-03-02'))

    def test_a_file_that_cannot_be_read_is_named(self):
        self.commit('2026-03-01', 'broken', shop='nothing of a spec')
        self.commit('2026-04-01', 'mended', shop=SHOP)
        got = self.run_it('history.py', self.specs, '-o', os.path.join(self.root, 'h.db'))
        self.assertIn('specs/shop.fll could not be read from 2026-03-01 12:00 until 2026-04-01 12:00: it has no context', got.stdout)
        got = self.run_it('history.py', self.specs, 'KEEP', '--on', '2026-03-15')
        self.assertEqual(got.returncode, 0)
        self.assertIn('not in this history: specs/shop.fll', got.stderr)
        self.assertEqual(self.run_it('history.py', self.specs, 'KEEP', '--on', '2026-04-15').stderr, '')

    def test_a_clock_that_runs_back(self):
        self.commit('2026-01-15', 'a wrong clock', shop=SHOP)
        self.assertIn('2026-02-01 12:00 until now', self.ask('B1'))

    def test_from_the_command_line(self):
        self.assertIn('Shop.B1', self.run_it('history.py', self.specs, '--find', 'max', 'size', '--on', '2026-01-02').stdout)
        for args, end, says in ((('nope', 'B1'), 1, 'there is no nope'), ((self.specs,), 2, 'history.py FOLDER'), ((self.specs, 'B1', '--on'), 2, 'history.py FOLDER'),
                                ((os.path.join(self.specs, 'shop.fll'), 'B1'), 1, 'is no history'), ((self.specs, '-o', 'x.fll'), 2, 'never the place')):
            got = self.run_it('history.py', *args)
            self.assertEqual((got.returncode, says in got.stderr), (end, True), got.stderr)

    def test_git_with_only_the_last_commits(self):
        got = os.path.join(self.root, 'few')
        self.git('clone', '-q', '--depth', '1', 'file://' + self.root, got)
        with self.assertRaisesRegex(Ask, 'unshallow'):
            history.build(os.path.join(got, 'specs'))


if __name__ == '__main__':
    unittest.main()
