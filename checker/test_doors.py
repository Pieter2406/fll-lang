#!/usr/bin/env python3
"""What an app can do and no spec speaks of (F22 in self/fll.fll): the `doors` of an adapter. Run: python3 test_doors.py"""
import json, os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'apptest')]
import play

DOCKING, APP = os.path.join(ROOT, 'examples', 'docking.fll'), os.path.join(ROOT, 'examples', 'docking-app')
MORE = ("'board': Desk.board}", "'board': Desk.board, 'erase': Desk.leave}")            # somebody gave the app one thing more to do


class Doors(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.app = shutil.copytree(APP, os.path.join(d.name, 'app'), ignore=shutil.ignore_patterns('__pycache__'))
        self.spec = os.path.join(self.app, 'tests', 'spec')
        self.adapter = os.path.join(self.spec, 'adapter.py')

    def change(self, name, *what):
        path = os.path.join(self.app, name)
        with open(path, encoding='utf-8') as f:
            text = f.read()
        self.assertEqual(text.count(what[0]), 1)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text.replace(*what))

    def run_it(self, tool, *args):
        r = subprocess.run([sys.executable, tool, *args, '--', sys.executable, self.adapter], capture_output=True, text=True)
        self.assertNotIn('Traceback', r.stderr)
        return r.returncode, r.stdout + r.stderr

    def gate(self):
        return self.run_it(os.path.join(self.spec, 'gate.py'))

    def play(self):
        with open(os.path.join(self.app, 'none.json'), 'w', encoding='utf-8') as f:
            f.write('[]')
        return self.run_it(os.path.join(ROOT, 'apptest', 'play.py'), DOCKING, f.name, '--once')[1]

    def test_an_app_that_does_no_more(self):
        self.assertEqual(self.gate()[0], 0)
        self.assertIn('6 things that this app can do: 6 stand in the spec, 0 apart on purpose, 0 that no spec speaks of', self.play())

    def test_something_new_in_the_app_stops_the_release(self):
        self.change('desk.py', *MORE)
        code, said = self.gate()
        self.assertEqual(code, 1, said)
        self.assertIn('erase: the app can do this, and the spec does not speak of it', said)
        self.assertIn('6 stand in the spec, 0 apart on purpose, 1 that no spec speaks of', self.play())

    def test_nothing_is_packed_while_there_is_one(self):
        self.change('desk.py', *MORE)
        with open(os.path.join(self.spec, 'kept.json.gz'), 'rb') as f:
            before = f.read()
        code, said = self.run_it(os.path.join(ROOT, 'apptest', 'pack.py'), DOCKING, self.spec)
        self.assertEqual(code, 1, said)
        self.assertIn('erase: the app can do this', said)
        with open(os.path.join(self.spec, 'kept.json.gz'), 'rb') as f:
            self.assertEqual(f.read(), before)

    def test_apart_on_purpose(self):
        self.change('desk.py', *MORE)
        self.change(os.path.join('tests', 'spec', 'adapter.py'), "'board': 'board'}", "'board': 'board', 'erase': {'apart': 'only for whoever runs the desk'}}")
        self.assertEqual(self.gate()[0], 0)
        self.assertIn('apart      erase: only for whoever runs the desk', self.play())

    def test_a_name_that_the_spec_does_not_have(self):
        self.change(os.path.join('tests', 'spec', 'adapter.py'), "'board': 'board'}", "'board': 'plan'}")
        code, said = self.gate()
        self.assertEqual(code, 1, said)
        self.assertIn('board: the adapter says that this is plan, and the spec has no such command or query', said)

    def test_a_command_that_nobody_can_reach(self):
        self.change('desk.py', "'leave': Desk.leave, ", '')
        self.assertIn('no door    depart: ', self.play())

    def test_an_adapter_that_does_not_tell(self):
        self.change(os.path.join('tests', 'spec', 'adapter.py'), ", 'doors': DOORS", '')
        self.assertEqual(self.gate()[0], 0)
        self.assertIn('What this app can do beside this is not known', self.play())

    def test_what_doors_may_say(self):
        for right in ({}, {'a': 'x'}, {'a': ['x', 'y']}, {'a': None}, {'a': {'apart': 'why'}}):
            self.assertTrue(play.doors_right(right), right)
        for wrong in ([], 'x', None, {'a': 1}, {'a': []}, {'a': [1]}, {'a': {}}, {'a': {'apart': ' '}}, {'a': {'apart': 'x', 'b': 1}}, {'a': ''}):
            self.assertFalse(play.doors_right(wrong), wrong)

    def test_an_answer_that_cannot_be_read_stops_it(self):
        self.change(os.path.join('tests', 'spec', 'adapter.py'), "'doors': DOORS", "'doors': list(DOORS)")
        code, said = self.gate()
        self.assertEqual(code, 2)
        self.assertIn('hello is answered with', said)


if __name__ == '__main__':
    unittest.main()
