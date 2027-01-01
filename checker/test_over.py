#!/usr/bin/env python3
"""A tool never writes over what somebody made (F28 of self/fll.fll). Run: python3 test_over.py"""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
import increments
from core import whole
from fll import cli

APP = cli.START.format(name='Rooms', file='app.fll')


class Over(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = t.name
        self.write('app.fll', APP)
        self.story('ONE', '  add field to Room: floor count')

    def write(self, name, text):
        with open(os.path.join(self.dir, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def files(self):
        out = {}
        for f in os.listdir(self.dir):
            with open(os.path.join(self.dir, f), encoding='utf-8') as x:
                out[f] = x.read()
        return out

    def story(self, name, body):
        self.write(name + '.fli', f'increment {name} for story "x", based on {increments.spec_hash(APP)}\n{body}\n')

    def start(self, *args):
        return subprocess.Popen([sys.executable, '-m', 'fll', *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=self.dir,
                                env={**os.environ, 'PYTHONPATH': ROOT, 'PYTHONDONTWRITEBYTECODE': '1'})

    def fll(self, *args):
        p = self.start(*args)
        said = p.communicate()[0]
        self.assertNotIn('Traceback', said)
        return p.returncode, said

    def test_a_page_in_the_place_of_a_spec_or_a_story(self):
        self.write('app.examples.json', '[]')
        self.write('other.fll', APP)
        was = self.files()
        for line in ('read app.fll -o app.fll', 'read app.fll -o ./app.fll', 'read app.fll -o other.fll', 'read app.fll ONE.fli -o ONE.fli', 'read app.fll -o app.examples.json',
                     'view app.fll -o app.fll', 'view app.fll --json app.fll', 'map app.fll -o app.fll', 'board app.fll ONE.fli -o ONE.fli', 'page app.fll ONE.fli -o ONE.fli',
                     'page app.fll ONE.fli -o app.fll', 'optimize app.fll --json app.fll', 'increments apply app.fll ONE.fli -o ONE.fli', 'toggles app.fll ONE.fli -o ONE.fli',
                     'rules index . -o app.fll', 'drift . -o app.fll'):
            with self.subTest(line):
                code, said = self.fll(*line.split())
                self.assertEqual((code, self.files()), (2, was), said)
                self.assertNotIn(' is there', said)
        self.assertEqual(self.fll('read', 'app.fll', '-o', 'app.md')[0], 0)
        self.assertEqual(self.fll('read', 'app.fll', 'ONE.fli', '-o', 'app.md')[0], 0)               # a page may be made again
        self.assertIn('floor', self.files()['app.md'])

    def test_a_word_that_the_tool_does_not_know(self):
        was = self.files()
        for line in ('increments apply app.fll ONE.fli --dry-run', 'increments apply app.fll ONE.fli -n', 'increments hash app.fll --bogus', 'same app.fll app.fll --bogus'):
            with self.subTest(line):
                code, said = self.fll(*line.split())
                self.assertEqual((code, self.files()), (2, was), said)
                self.assertIn(line.split()[-1], said)

    def test_two_at_the_same_time(self):
        self.story('TWO', '  add field to Room: lift yes/no')
        both = [self.start('increments', 'apply', 'app.fll', f'{n}.fli', '--by', 'x') for n in ('ONE', 'TWO')]
        said = [p.communicate()[0] for p in both]
        self.assertEqual([p.returncode for p in both], [0, 0], said)
        now = self.files()
        self.assertIn('floor count', now['app.fll'])
        self.assertIn('lift yes/no', now['app.fll'])
        self.assertEqual({h['increment'] for h in json.loads(now['app.history.json'])}, {'ONE', 'TWO'})

    def test_what_is_no_file(self):
        """a pipe or a device is written to, and never replaced by a file"""
        r, w = os.pipe()
        whole.put({f'/dev/fd/{w}': 'said'})
        os.close(w)
        self.assertEqual(os.read(r, 99), b'said')
        os.close(r)
        whole.put({os.devnull: 'x'})
        self.assertFalse(os.path.isfile(os.devnull))


if __name__ == '__main__':
    unittest.main()
