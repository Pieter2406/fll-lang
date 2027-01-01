#!/usr/bin/env python3
"""One command for a whole repository (F27 of self/fll.fll): every spec with its approved examples and its answers, every story that waits, one end number.
Run: python3 test_ci.py"""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
import increments
from fll import cli

APP = cli.START.format(name='Rooms', file='app.fll')
WRONG = APP.replace('    refuses some Booking b: b has same room and b.slot overlaps slot\n      as taken                                                               [B3 integrity]\n', '')
with open(os.path.join(ROOT, 'examples', 'leave.fll'), encoding='utf-8') as f:
    UNSURE = f.read()                                          # three things in it are not proved
ONE = '  add field to Room: floor count'


class Repository(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = t.name

    def write(self, name, text):
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(text if isinstance(text, bytes) else text.encode())

    def read(self, name):
        with open(os.path.join(self.dir, name), encoding='utf-8') as f:
            return f.read()

    def story(self, name, body, on=APP, id=None):
        self.write(name, f'increment {id or os.path.basename(name)[:-4]} for story "x", based on {increments.spec_hash(on)}\n{body}\n')

    def fll(self, *args):
        r = subprocess.run([sys.executable, '-m', 'fll', *args], capture_output=True, text=True, cwd=self.dir, env={**os.environ, 'PYTHONPATH': ROOT, 'PYTHONDONTWRITEBYTECODE': '1'})
        self.assertNotIn('Traceback', r.stderr)
        return r.returncode, r.stdout, r.stderr

    def data(self, *args):
        code, out, _ = self.fll('ci', '--json', *args)
        got = json.loads(out)
        self.assertEqual(got['ends'], code)
        return code, {f['file']: f for f in got['files']}, got

    def test_all_right(self):
        self.write('app.fll', APP)
        self.write('deep/er/other.fll', APP)
        self.story('stories/ONE.fli', ONE)
        code, out, _ = self.fll('ci')
        self.assertEqual(code, 0, out)
        self.assertTrue(out.startswith('✓ '), out)
        self.assertIn('2 specs', out.split('\n')[0])
        self.assertIn('1 story', out.split('\n')[0])

    def test_the_worst_end_counts_and_the_others_are_checked(self):
        self.write('a.fll', b'\xff\xfe\x00bad')
        self.write('b.fll', WRONG)
        self.write('c.fll', 'this is no spec\n')
        self.write('d.fll', APP)
        code, files, _ = self.data()
        self.assertEqual({f: x['result'] for f, x in files.items()}, {'a.fll': 'not read', 'b.fll': 'to mend', 'c.fll': 'to mend', 'd.fll': 'right'})
        self.assertEqual(code, 2)
        found = files['b.fll']['found'][0]
        self.assertEqual((found['code'], found['kind']), ('P3', 'to mend'))
        self.assertIn('book(', WRONG.split('\n')[found['line'] - 1] + 'book(')
        self.assertGreater(found['line'], 1)
        self.assertEqual(files['c.fll']['found'][0]['line'], 1)
        os.remove(os.path.join(self.dir, 'a.fll'))
        code, out, _ = self.fll('ci')
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith('✗ '), out)
        self.assertIn('fll check b.fll', out)
        self.assertIn('d.fll', out)

    def test_no_spec_is_no_good_end(self):
        for args in ((), ('nowhere',)):
            code, out, err = self.fll('ci', *args)
            self.assertEqual(code, 2)
            self.assertNotIn('✓', out + err)
        self.story('ONE.fli', ONE)
        self.assertEqual(self.fll('ci')[0], 2)

    def test_not_proved(self):
        self.write('app.fll', UNSURE)
        code, out, _ = self.fll('ci')
        self.assertEqual(code, 0, out)
        self.assertTrue(out.startswith('? '), out)
        self.write('app.fll', APP)
        self.story('OLD.fli', ONE, on=APP + '\n# another\nx')
        self.assertEqual([self.fll('ci', *strict)[0] for strict in ((), ('--strict',))], [0, 1])

    def test_examples_and_answers(self):
        self.write('app.fll', APP)
        self.assertEqual(self.fll('examples', 'gen', 'app.fll')[0], 0)
        self.assertEqual(self.fll('ci')[0], 0)                  # nobody approved one
        self.fll('examples', 'approve', 'app.fll')
        self.assertEqual(self.data()[0], 0)
        self.assertGreater(self.data()[1]['app.fll']['examples'], 0)
        self.write('app.fll', APP.replace('people ≤ room.seats else', 'people < room.seats else'))
        code, files, _ = self.data()
        self.assertEqual(code, 1, files)
        self.assertIn('example', {f['code'] for f in files['app.fll']['found']})
        os.remove(os.path.join(self.dir, 'app.examples.json'))
        self.write('app.fll', APP + '\n# Answers\n#   Q1 May two people share a room?  | open\n')
        code, files, _ = self.data()
        self.assertEqual([f['code'] for f in files['app.fll']['found']], ['answers'])
        self.assertEqual(code, 1)

    def test_a_story_that_waits(self):
        self.write('app.fll', APP)
        self.story('GOOD.fli', ONE)
        self.story('BAD.fli', '  retire B3')
        self.story('SPLIT.fli', '  add fld to Room: floor count')
        self.story('OLD.fli', ONE, on=APP + '\n# another\nx')
        code, files, _ = self.data()
        self.assertEqual({f: x['result'] for f, x in files.items()}, {'app.fll': 'right', 'GOOD.fli': 'right', 'BAD.fli': 'to mend', 'SPLIT.fli': 'to mend', 'OLD.fli': 'not known'})
        self.assertEqual(files['GOOD.fli']['spec'], 'app.fll')
        self.assertIn('I1', files['BAD.fli']['found'][0]['says'])
        self.assertEqual(self.read('app.fll'), APP)            # only tried

    def test_a_story_and_what_came_since(self):
        self.write('app.fll', APP)
        self.story('ONE.fli', ONE)
        self.story('TWO.fli', '  add field to Room: lift yes/no')
        self.story('SAME.fli', '  add field to Room: floor text')
        self.assertEqual(self.fll('increments', 'apply', 'app.fll', 'ONE.fli')[0], 0)
        _, files, _ = self.data()
        self.assertEqual({f: x['result'] for f, x in files.items()}, {'app.fll': 'right', 'ONE.fli': 'in the spec', 'TWO.fli': 'right', 'SAME.fli': 'to mend'})

    def test_a_story_that_leans_on_another(self):
        self.write('app.fll', APP)
        self.story('A.fli', '  depends on B\n  add rule to book: refuses room.floor > 3 as too_high  [A9]')
        code, files, _ = self.data()
        self.assertEqual(files['A.fli']['result'], 'not known')
        self.assertIn('B', files['A.fli']['found'][0]['says'])
        self.story('B.fli', ONE)
        self.assertEqual(self.data()[1]['A.fli']['result'], 'right')
        self.story('B.fli', ONE + '\n  depends on A')           # in a circle: it ends all the same
        code, files, _ = self.data()
        self.assertEqual(code, 1)
        self.assertIn('wait for each other', files['A.fli']['found'][0]['says'])

    def test_one_story_over_two_specs(self):
        for f in ('CARD-1.loans.fli', 'CARD-1.members.fli', 'loans.fll', 'members.fll'):
            with open(os.path.join(ROOT, 'examples', 'two-files', f), encoding='utf-8') as x:
                self.write(f, x.read())
        code, files, _ = self.data()
        self.assertEqual({x['result'] for x in files.values()}, {'right'}, files)
        self.assertEqual(code, 0)

    def test_what_is_passed_over_is_said(self):
        self.write('app.fll', APP)
        self.write('node_modules/x/bad.fll', 'no spec')
        self.write('.hidden/bad.fll', 'no spec')
        self.write('wrong/on-purpose.fll', WRONG)
        self.assertEqual(self.fll('ci')[0], 1)
        code, out, _ = self.fll('ci', '--skip', 'wrong')
        self.assertEqual(code, 0, out)
        self.assertIn('wrong', out)
        code, files, got = self.data('--skip', 'wrong')
        self.assertEqual(list(files), ['app.fll'])
        self.assertEqual(got['passed over'], ['.hidden', 'node_modules', 'wrong'])

    def test_named_files_and_wrong_words(self):
        self.write('app.fll', APP)
        self.write('b.fll', WRONG)
        self.assertEqual(self.fll('ci', 'app.fll')[0], 0)
        self.assertEqual(self.fll('ci', '--jsn')[0], 2)
        self.assertEqual(self.fll('ci', '--skip')[0], 2)


if __name__ == '__main__':
    unittest.main()
