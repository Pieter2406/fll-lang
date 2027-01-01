#!/usr/bin/env python3
"""No tick for what was not looked at, or what was said of another text (F24 and F27 of self/fll.fll). Run: python3 test_seen.py"""
import json, os, shutil, unittest
import test_ci
from test_ci import APP, ONE, ROOT, WRONG


class Seen(unittest.TestCase):
    setUp, write, read, story, fll, data = (getattr(test_ci.Repository, f) for f in ('setUp', 'write', 'read', 'story', 'fll', 'data'))

    def judged(self, **change):
        for f in ('room-booking.fll', 'room-booking.verdicts.json'):
            shutil.copy(os.path.join(ROOT, 'examples', f), self.dir)
        said = json.loads(self.read('room-booking.verdicts.json'))
        said[0].update(change)
        self.write('room-booking.verdicts.json', json.dumps(said))

    def test_a_judgment_of_another_text(self):
        """what an AI judged counts while the text that it judged is the same"""
        self.judged(answer='satisfied')
        self.assertEqual(self.data('--strict')[0], 0)
        spec = self.read('room-booking.fll')
        line = next(l for l in spec.split('\n') if l.strip().startswith('A1 '))
        for answer in ('satisfied', 'violated'):
            self.judged(answer=answer)
            self.write('room-booking.fll', spec.replace(line, line + ' Also at night.'))
            code, files, _ = self.data('--strict')
            self.assertEqual((code, files['room-booking.fll']['result']), (1, 'not proved'), files)
            self.assertIn('judge it again', files['room-booking.fll']['found'][0]['says'])
            self.assertEqual(self.fll('ci')[0], 0)
            out = self.fll('check', 'room-booking.fll')[1]
            self.assertTrue(out.startswith('? '), out)
            self.assertIn('\nFor a person or an AI to decide:\n', out)

    def test_a_judge_that_cannot_tell(self):
        self.judged(answer='cannot_tell', why='the spec says nothing of it')
        self.assertEqual([self.fll('ci', *a)[0] for a in ((), ('--strict',))], [0, 1])

    def test_a_story_that_stands_in_another_spec(self):
        self.write('app.fll', APP)
        self.story('A.fli', ONE)
        self.assertEqual(self.fll('increments', 'apply', 'app.fll', 'A.fli', '-o', 'next.fll')[0], 0)
        self.assertEqual(self.data()[1]['A.fli']['spec'], 'app.fll')                # not in it yet, so it is tried on it
        self.write('app.fll', APP.replace('book(', 'reserve('))
        code, files, _ = self.data()
        self.assertEqual(files['A.fli']['result'], 'not known', files)
        self.assertIn('next.fll', files['A.fli']['found'][0]['says'])

    def test_a_story_in_two_folders(self):
        for d in ('one', 'two'):
            self.write(f'{d}/app.fll', APP)
            self.story(f'{d}/A.fli', ONE)
        self.assertEqual(self.fll('increments', 'apply', 'one/app.fll', 'one/A.fli')[0], 0)
        _, files, _ = self.data()
        self.assertEqual([(files[f'{d}/A.fli']['result'], files[f'{d}/A.fli']['spec']) for d in ('one', 'two')], [('in the spec', 'one/app.fll'), ('right', 'two/app.fll')])

    def test_the_word_for_approved(self):
        self.write('app.fll', APP)
        self.fll('examples', 'gen', 'app.fll')
        made = json.loads(self.read('app.examples.json'))
        self.assertIn(f'{len(made)} examples', self.fll('ci')[1])                   # nobody looked at them yet, and that is said
        self.write('app.examples.json', json.dumps([{**e, 'status': 'Approved'} for e in made]))
        self.assertEqual(self.fll('ci')[0], 1)
        code, out, _ = self.fll('examples', 'check', 'app.fll')
        self.assertEqual(code, 1)
        self.assertIn('Approved', out)
        for odd in ('{}', 'null', '[null]', '[{}]', '{"a":'):
            with self.subTest(odd):
                self.write('app.examples.json', odd)
                self.assertEqual([self.fll(*a)[0] for a in (('ci',), ('examples', 'check', 'app.fll'))], [1, 1])

    def test_a_history_that_is_damaged(self):
        self.write('app.fll', APP)
        for odd in ('{"a":', '{}', 'null', '[{}]'):
            with self.subTest(odd):
                self.write('app.history.json', odd)
                code, files, _ = self.data()
                self.assertEqual((code, files['app.fll']['found'][0]['code']), (1, 'history'))
        for odd in ('{"a":', '{}', '[null]'):
            with self.subTest(odd):
                self.write('app.history.json', '[]')
                self.write('app.verdicts.json', odd)
                self.assertEqual(self.fll('ci')[0], 1)

    def test_what_it_could_not_look_at(self):
        self.write('specs/app.fll', APP)
        self.write('elsewhere/bad.fll', WRONG)
        self.write('specs/BAD.FLL', WRONG)
        os.symlink('../elsewhere', os.path.join(self.dir, 'specs', 'link'))
        code, _, got = self.data('specs')
        self.assertEqual(got['passed over'], ['specs/BAD.FLL', 'specs/link'])
        self.assertEqual(self.fll('ci', 'specs', '--skip', 'spces/old')[0], 2)      # typed wrong: then it skips nothing, and somebody thinks that it does

    @unittest.skipIf(not hasattr(os, 'setuid') or os.getuid(), 'only as root: it becomes another user')
    def test_a_folder_that_may_not_be_read(self):
        self.write('app.fll', APP)
        self.write('closed/bad.fll', WRONG)
        os.chmod(self.dir, 0o755)
        os.chmod(os.path.join(self.dir, 'closed'), 0)
        import subprocess, sys
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'checker', 'ci.py'), '--json'], capture_output=True, text=True, cwd=self.dir, preexec_fn=lambda: os.setuid(65534),
                           env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        os.chmod(os.path.join(self.dir, 'closed'), 0o755)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('closed', [f['file'] for f in json.loads(r.stdout)['files']])


if __name__ == '__main__':
    unittest.main()
