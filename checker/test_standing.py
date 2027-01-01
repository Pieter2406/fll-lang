#!/usr/bin/env python3
"""A story that is in the spec already is told as such, by its history or by its words, and one that is not in it never is.
Run: python3 test_standing.py"""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
import increments
from fll import cli

APP = cli.START.format(name='Rooms', file='app.fll')
FIELD = 'increment S-1 for story "x", based on {}\n  add field to Room: floor count\n'


class Standing(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = t.name
        self.write('app.fll', APP)

    def write(self, name, text):
        with open(os.path.join(self.dir, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def fll(self, *args):
        r = subprocess.run([sys.executable, '-m', 'fll', *args], capture_output=True, text=True, cwd=self.dir, env={**os.environ, 'PYTHONPATH': ROOT, 'XDG_CACHE_HOME': self.dir + '/c'})
        self.assertNotIn('Traceback', r.stderr)
        return r.returncode, r.stdout + r.stderr

    def put_in(self, text=None):
        self.write('S-1.fli', text or FIELD.format(increments.spec_hash(APP)))
        self.assertEqual(self.fll('increments', 'apply', 'app.fll', 'S-1.fli', '-o', 'app.fll')[0], 0)

    def told(self, *args):
        code, said = self.fll(*args)
        self.assertEqual(code, 1, said)
        self.assertIn('S-1 is in app.fll already', said, args)
        self.assertIn('fll new', said)
        for wrong in ('there\n', 'already exists', 'was not written on this version', 'and apply it again'):
            self.assertNotIn(wrong, said.replace('stands there', ''), args)

    def test_by_its_history(self):
        self.put_in()
        for tool in ('gaps', 'unsaid', 'page', 'story', 'read'):
            self.told(tool, 'app.fll', 'S-1.fli')
        self.told('increments', 'apply', 'app.fll', 'S-1.fli')

    def test_by_its_words(self):
        self.put_in()
        os.remove(os.path.join(self.dir, 'app.history.json'))
        self.told('gaps', 'app.fll', 'S-1.fli')
        self.told('increments', 'apply', 'app.fll', 'S-1.fli')
        code, said = self.fll('ci', '--json')
        story = next(f for f in json.loads(said)['files'] if f['file'] == 'S-1.fli')
        self.assertEqual((code, story['result'], story['spec'], story['found']), (0, 'in the spec', 'app.fll', []))

    def test_a_history_that_misses_it(self):
        self.put_in()
        with open(os.path.join(self.dir, 'app.history.json'), encoding='utf-8') as f:
            h = json.load(f)
        h[0].update(increment='S-0', after='000000000000')         # somebody changed the spec by hand after S-0
        self.write('app.history.json', json.dumps(h))
        code, said = self.fll('ci', '--json')
        self.assertEqual((code, next(f['result'] for f in json.loads(said)['files'] if f['file'] == 'S-1.fli')), (0, 'in the spec'))

    def test_taken_back_is_not_in_it(self):
        self.put_in()
        self.assertEqual(self.fll('increments', 'revert', 'app.fll', 'S-1.fli', '-o', 'app.fll')[0], 0)
        self.assertNotIn('already', self.fll('unsaid', 'app.fll', 'S-1.fli')[1])

    def stands(self, body, text=APP):
        from diffs import standing
        return standing.by_words(text, increments.Increment(f'increment S-1 for story "x", based on 000000000000\n{body}\n')) == standing.SAME

    def test_half_of_it_is_not_in_it(self):
        there = '  add field to Room: name text'
        self.assertIn('name text', APP)
        self.assertTrue(self.stands(there))
        self.assertFalse(self.stands(there + '\n  add field to Room: floor count'))
        self.assertFalse(self.stands('  add field to Room: floor count'))
        self.assertFalse(self.stands('  retire Z9'), 'nobody knows whether it was ever there')
        self.assertFalse(self.stands(there + '\n  retire B3'), 'B3 still stands')

    def test_a_set_that_waits_is_not_in_it(self):
        there = '  add field to Room: name text\n'
        self.assertFalse(self.stands(there + '  set Room.name to "count", was "text"'))
        self.assertTrue(self.stands(there + '  set Room.name to "text", was "count"'))
        self.assertFalse(self.stands(there + '  set Room.name to "count", was "yes/no"'), 'a later story set it again, or this one clashes with it')

    def test_one_change_in_the_same_words_is_not_enough(self):
        """two stories beside each other that both add the field; only one of them is applied"""
        on = increments.spec_hash(APP)
        self.put_in(f'increment S-1 for story "x", based on {on}\n  add field to Room: floor count\n  add command clean(known room)\n    then emits room.cleaned(room) [X1]\n')
        self.write('S-2.fli', f'increment S-2 for story "y", based on {on}\n  add field to Room: floor count\n  add rule to add_room: refuses seats > 500 as far_too_large [X1]\n')
        for tool in (('gaps',), ('increments', 'apply')):
            self.assertNotIn('S-2 is in app.fll', self.fll(*tool, 'app.fll', 'S-2.fli')[1])
        os.remove(os.path.join(self.dir, 'app.history.json'))
        story = self.found('S-2.fli')
        self.assertEqual(story['result'], 'not known')
        self.assertIn('in other words', story['found'][0]['says'])

    def found(self, name):
        return next(f for f in json.loads(self.fll('ci', '--json')[1])['files'] if f['file'] == name)

    def test_taking_away_proves_nothing(self):
        self.assertFalse(self.stands('  remove field from Room: chekked yes/no'))
        self.assertFalse(self.stands('  remove from book.when: a is b'))
        self.assertFalse(self.stands('  add field to Room: name count'), 'the name of a room is a text')
        self.assertTrue(self.stands('  add field to Room: name text\n  remove field from Room: old_name text'))

    def test_another_story_with_its_name(self):
        self.put_in()
        with open(os.path.join(self.dir, 'app.fll'), encoding='utf-8') as f:
            now = f.read()
        self.write('S-2.fli', f'increment S-2 for story "y", based on {increments.spec_hash(now)}\n  add field to Room: door count\n')
        self.assertEqual(self.fll('increments', 'apply', 'app.fll', 'S-2.fli', '-o', 'app.fll')[0], 0)
        self.write('S-1.fli', f'increment S-1 for story "z", based on {increments.spec_hash(now)}\n  add field to Room: window count\n')
        self.assertNotIn('already', self.fll('increments', 'apply', 'app.fll', 'S-1.fli')[1])

    def test_many_specs(self):
        """how near a spec is, is worked out once for each of them, and not for each pair"""
        import ci
        from unittest import mock
        self.write('S-1.fli', FIELD.format('0' * 12))
        for n in range(40):
            os.makedirs(os.path.join(self.dir, f'd{n}'))
            self.write(f'd{n}/app.fll', APP)
        specs = [os.path.join(self.dir, f'd{n}/app.fll') for n in range(40)]
        with mock.patch.object(os.path, 'commonpath', side_effect=os.path.commonpath) as looked:
            ci.place([os.path.join(self.dir, 'S-1.fli')], specs)
        self.assertLess(looked.call_count, 200)


if __name__ == '__main__':
    unittest.main()
