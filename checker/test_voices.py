#!/usr/bin/env python3
"""What two people said of examples on two branches goes together, and nothing that anybody said gets lost (voices.py, F38).
Run: python3 test_voices.py"""
import functools, json, os, subprocess, sys, tempfile, unittest

import test_merging, voices                                    # (its class of tests is not named here: then it would run here too)
from test_merging import APP, ROOT


@functools.lru_cache(1)
def made():
    """the examples of the spec, made once"""
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, 'app.fll'), 'w', encoding='utf-8') as f:
            f.write(APP)
        subprocess.run([sys.executable, '-m', 'fll', 'examples', 'gen', 'app.fll'], cwd=d, env={**os.environ, 'PYTHONPATH': ROOT}, check=True, capture_output=True)
        with open(os.path.join(d, 'app.examples.json'), encoding='utf-8') as f:
            return f.read()


class Voices(unittest.TestCase):
    setUp, git, commit, write, read, fll, story, history = (getattr(test_merging.Merge, n) for n in ('setUp', 'git', 'commit', 'write', 'read', 'fll', 'story', 'history'))

    def start(self):
        self.write('app.examples.json', made())
        self.commit('examples')
        self.all = [e['id'] for e in json.loads(made())]
        self.git('checkout', '-qb', 'other')

    def says(self, what, *ids):
        code, said = self.fll('examples', what, 'app.fll', *ids)
        self.assertEqual(code, 0, said)
        self.commit(f'{what} {ids}')

    def now(self):
        return {e['id']: e['status'] for e in json.loads(self.read('app.examples.json'))}

    def test_different_examples(self):
        self.start()
        a, b, c, d = self.all[:4]
        self.says('approve', a, b)
        self.git('checkout', '-q', 'main')
        self.says('reject', c)
        self.says('approve', b, d)
        said = self.fll('merge', '--with', 'other')
        self.assertEqual(said[0], 0, said)
        self.assertIn('app.examples.json', said[1])
        self.git('merge', '--no-commit', '--no-ff', 'other', ok=False)
        code, said = self.fll('merge')
        self.assertEqual(code, 0, said)
        self.assertEqual({k: v for k, v in self.now().items() if v != 'proposed'}, {a: 'approved', b: 'approved', c: 'rejected', d: 'approved'})
        self.assertEqual(len(self.now()), len(self.all))

    def test_a_yes_and_a_no(self):
        self.start()
        a, b = self.all[:2]
        self.says('approve', a, b)
        self.git('checkout', '-q', 'main')
        self.says('reject', a)
        code, said = self.fll('merge', '--with', 'other')
        self.assertEqual(code, 1, said)
        self.git('merge', 'other', ok=False)
        code, said = self.fll('merge')
        self.assertEqual(code, 1, said)
        self.assertRegex(said, rf'{a} .*rejected here and approved on the other side')
        self.assertIn('fll examples show app.fll', said)
        self.assertEqual((self.now()[a], self.now()[b]), ('proposed', 'approved'))
        code, said = self.fll('merge')                             # nobody decided yet
        self.assertEqual(code, 1, said)
        self.assertRegex(said, rf'{a} .*rejected here and approved on the other side')
        self.assertEqual(self.fll('examples', 'approve', 'app.fll', a)[0], 0)
        code, said = self.fll('merge')                             # once more: what was decided in between stays
        self.assertEqual((code, self.now()[a]), (0, 'approved'), said)

    def test_another_mind_after_the_merge(self):
        """what somebody says after the first time is the last word, also when that is what one of the two sides says already"""
        self.start()
        a, b = self.all[:2]
        for how in ('approve', 'reject'):
            with self.subTest(how):
                no = {'approve': 'reject', 'reject': 'approve'}[how]
                self.git('checkout', '-q', '-B', 'begin', 'main')
                self.says(no, a)
                self.git('checkout', '-q', '-B', 'other')
                self.says('approve', b)
                self.git('checkout', '-q', 'begin')
                self.says(how, a)
                self.git('merge', '--no-commit', '--no-ff', 'other', ok=False)
                self.assertEqual(self.fll('merge')[0], 0)
                self.assertEqual(self.fll('examples', no, 'app.fll', a)[0], 0)
                said = self.read('app.examples.json')
                code, out = self.fll('merge')
                self.assertEqual((code, self.read('app.examples.json')), (0, said), out)
                self.assertEqual(self.fll('merge', '--anyway')[0], 0)                       # all over again
                self.assertNotEqual(self.read('app.examples.json'), said)
                self.git('merge', '--abort')
                self.git('merge', '--no-commit', '--no-ff', 'other', ok=False)              # another merge, of which nothing was decided yet
                self.assertEqual(self.fll('merge')[0], 0)
                self.assertEqual((self.now()[a], self.now()[b]), (how.rstrip('e') + 'ed', 'approved'))
                self.git('merge', '--abort')

    def sure(self):
        return next(e['id'] for e in json.loads(made()) if e['situation']['cmd'] == 'book' and not e['expect']['reasons'])

    def test_a_yes_there_and_a_story_here(self):
        """git sees nothing in conflict, and the approved example is refused now"""
        for turned in (False, True):
            with self.subTest(turned):
                self.setUp()
                self.start()
                if turned:
                    self.git('checkout', '-q', 'main')
                self.says('approve', self.sure())
                self.git('checkout', '-q', 'other' if turned else 'main')
                self.story('ONE', '  add rule to book: requires people ≥ 1000000 else nobody [B5]')
                self.git('checkout', '-q', 'main')
                code, said = self.fll('merge', '--with', 'other')
                self.assertEqual(code, 1, said)
                self.assertRegex(said, rf'{self.sure()} is approved, and comes out otherwise')
                self.git('merge', '--no-commit', '--no-ff', 'other')
                code, said = self.fll('merge')
                self.assertEqual(code, 1, said)
                self.assertRegex(said, rf'{self.sure()} is approved, and comes out otherwise')

    def test_another_name_for_the_spec(self):
        self.start()
        a, b = self.all[:2]
        self.says('approve', a, b)
        self.git('checkout', '-q', 'main')
        for ends in ('fll', 'examples.json'):
            self.git('mv', f'app.{ends}', f'new.{ends}')
        self.fll('examples', 'reject', 'new.fll', a)
        self.commit('another name')
        code, said = self.fll('merge', '--with', 'other')
        self.assertEqual(code, 1, said)
        self.assertRegex(said, rf'{a} was rejected here and approved on the other side')
        self.git('merge', '--no-commit', '--no-ff', 'other', ok=False)
        code, said = self.fll('merge')
        self.assertEqual(code, 1, said)
        got = {e['id']: e['status'] for e in json.loads(self.read('new.examples.json'))}
        self.assertEqual((got[a], got[b]), ('proposed', 'approved'))

    def test_a_folder_with_a_space(self):
        """what is told to type works as it stands there, also in a folder inside"""
        self.start()
        self.git('checkout', '-q', 'main')
        os.makedirs(os.path.join(self.dir, 'in', 'my specs'))
        for f in ('app.fll', 'app.examples.json'):
            self.git('mv', f, f'in/my specs/{f}')
        self.commit('moved')
        self.git('checkout', '-q', '-B', 'other')
        top, self.dir = self.dir, os.path.join(self.dir, 'in')
        for branch, what in (('other', 'approve'), ('main', 'reject')):
            self.git('checkout', '-q', branch)
            self.assertEqual(self.fll('examples', what, 'my specs/app.fll', self.all[0])[0], 0)
            self.commit(what)
        self.git('merge', 'other', ok=False)
        said = self.fll('merge')[1]
        self.assertIn("fll examples show 'my specs/app.fll'", said)
        self.assertIn("git add 'my specs/app.examples.json'", said)
        self.dir = top

    def test_examples_that_one_side_took_away(self):
        for way in ('rm', 'add'):
            with self.subTest(way):
                self.setUp()
                self.start()
                self.says('approve', self.all[0])
                self.git('checkout', '-q', 'main')
                self.git('rm', '-q', 'app.examples.json')
                self.commit('no examples')
                self.git('merge', 'other', ok=False)
                code, said = self.fll('merge')
                self.assertEqual(code, 1, said)
                self.assertIn(f'git rm app.examples.json', said)
                self.git(way, 'app.examples.json')
                code, said = self.fll('merge')
                self.assertEqual(code, 0, said)

    def test_it_comes_out_otherwise_now(self):
        """approved on one side, and the story of the other side changes it"""
        self.start()
        sure = next(e['id'] for e in json.loads(made()) if e['situation']['cmd'] == 'book' and not e['expect']['reasons'])
        self.says('approve', sure)
        self.git('checkout', '-q', 'main')
        self.story('ONE', '  add rule to book: requires people ≥ 1000000 else nobody [B5]')
        self.says('approve', self.all[0])
        self.git('merge', '--no-commit', '--no-ff', 'other', ok=False)
        code, said = self.fll('merge')
        self.assertEqual(code, 1, said)
        self.assertIn(sure, said)
        self.assertIn('otherwise', said)
        self.assertEqual(self.now()[sure], 'approved')

    def ex(self, id, status='proposed', about='accepted', n=0):
        return {'id': id, 'about': about, 'status': status, 'expect': {'reasons': []}, 'situation': {'cmd': 'book', 'n': n}}

    def test_one_name_for_two_examples(self):
        """each side made new ones, and they got the same number"""
        ours, theirs = [self.ex('book-1', 'approved'), self.ex('book-2', 'approved', 'x', 1)], [self.ex('book-1', 'approved'), self.ex('book-2', 'rejected', 'y', 2)]
        got = voices.together([self.ex('book-1')], ours, theirs)
        self.assertEqual([(e['id'], e['status'], e['situation']['n']) for e in got.all], [('book-1', 'approved', 0), ('book-2', 'approved', 1), ('book-3', 'rejected', 2)])
        self.assertEqual((got.renamed, got.both), ({'book-2': 'book-3'}, []))

    def test_two_of_one_name_in_the_file(self):
        """git can put two lists together so: then nobody knows which one a yes is for"""
        import approved
        self.assertIn('two examples are called book-1', approved.shape([self.ex('book-1'), self.ex('book-1', n=1)]))

    def test_what_one_side_took_back_or_out(self):
        was = [self.ex('book-1', 'approved'), self.ex('book-2', 'approved', n=1), self.ex('book-3', n=2), self.ex('book-4', n=3)]
        ours = [self.ex('book-1', 'rejected'), self.ex('book-2', 'approved', n=1), self.ex('book-4', n=3)]      # another opinion on 1; 3 is made again and gone
        theirs = [self.ex('book-1', 'approved'), self.ex('book-3', 'approved', n=2), self.ex('book-4', n=3)]   # 2 is taken out; 3 is approved
        got = {e['id']: e['status'] for e in voices.together(was, ours, theirs).all}
        self.assertEqual(got, {'book-1': 'rejected', 'book-3': 'approved', 'book-4': 'proposed'})


if __name__ == '__main__':
    unittest.main()
