#!/usr/bin/env python3
"""An app with switches in it, tested against its spec (`fll toggles -o`, then `fll play`): the docking desk of examples/docking-app with two toggles
built in. The right app passes, and each forgotten or wrongly read switch fails. Run: python3 test_switches.py (about 40 s)"""
import contextlib, io, os, shutil, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'apptest')]
import increments, play, shown, toggles

SPEC = os.path.join(ROOT, 'examples', 'docking.fll')
STORIES = {'SHORT-1': '''  toggle short
  add rule to land: refuses slot.end - slot.start > 600 as too_much  [R7]''',
           'ROOM-1': '''  toggle spare-room
  set V1.requires to "stay.ship.length < dock.length", was "stay.ship.length ≤ dock.length"
  add command lengthen(known dock, length)
    refuses length < dock.length as smaller  [N1]
    then dock.length becomes length  [N2]'''}
BUILT = {'desk.py': [('call=print):', 'call=print, short=0, spare=0):\n        self.short, self.spare = short, spare'),
                     ('            if start % DAY <', "            if self.short and stop - start > 600:\n                raise No('too much')\n            if start % DAY <"),
                     ("""['metres'] > place['metres']:
                raise No('ship too long')
            self.free(arm, visit""", """['metres'] > place['metres'] - (1 if self.spare else 0):
                raise No('ship too long')
            self.free(arm, visit"""),
                     ('    def board(', """    def lengthen(self, code, metres):
        with self.db:
            arm = self.one('arms', 'code', code, 'no such arm')
            if not self.spare:
                raise No('off')
            if metres < arm['metres']:
                raise No('smaller')
            self.db.execute('update arms set metres = ? where code = ?', (metres, code))

    def board(""")],
         'tests/spec/adapter.py': [('call=called.append)', "call=called.append, short=t['settings']['toggle_short'], spare=t['settings']['toggle_spare_room'])"),
                                   ("'already gone': ['not_docked']", "'already gone': ['not_docked'], 'too much': ['too_much'], 'off': ['toggled_off'], 'smaller': ['smaller']"),
                                   ("'depart': lambda", "'lengthen': lambda: desk.lengthen(ref('dock'), sent['length']),\n          'depart': lambda"),
                                   ("'move', 'depart']", "'move', 'depart', 'lengthen']")]}
MISTAKES = {'a new rule that is always on': ('if self.short and stop', 'if stop'), 'a new rule that never comes on': ('if self.short and stop', 'if False and stop'),
            'a changed rule that is always on': ('(1 if self.spare else 0)', '1'), 'a changed rule that never comes on': ('(1 if self.spare else 0)', '0'),
            'a new action that is always there': ('if not self.spare:', 'if False:'), 'a new action that never comes': ('if not self.spare:', 'if True:'),
            'the wrong switch': ('if self.short and stop', 'if self.spare and stop'),
            'an action that no toggle speaks of breaks with one on': ("if self.one('visits', 'nr', nr, 'no such visit')['gone']:\n                raise No('already gone')\n            self.db.execute('update visits set gone",
                                                                     "if self.short or self.one('visits', 'nr', nr, 'no such visit')['gone']:\n                raise No('already gone')\n            self.db.execute('update visits set gone"),
            'and one that breaks only with both on': ("            self.db.execute('insert into arms", "            if self.short and self.spare:\n                raise No('arm exists')\n            self.db.execute('insert into arms")}


def put(text, changes):
    for was, now in changes:
        assert text.count(was) == 1, was
        text = text.replace(was, now)
    return text


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


class AnAppWithSwitches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.app, cls.spec = os.path.join(cls.dir, 'app'), os.path.join(cls.dir, 'switched.fll')
        shutil.copytree(os.path.join(ROOT, 'examples', 'docking-app'), cls.app, ignore=shutil.ignore_patterns('__pycache__'))
        for name, changes in BUILT.items():
            write(os.path.join(cls.app, name), put(read(os.path.join(cls.app, name)), changes))
        cls.desk = read(os.path.join(cls.app, 'desk.py'))
        files, based = [], increments.spec_hash(read(SPEC))
        for name, body in STORIES.items():
            files.append(os.path.join(cls.dir, f'{name}.fli'))
            write(files[-1], f'increment {name} for story "{name}", based on {based}\n{body}\n')
        with contextlib.redirect_stdout(io.StringIO()):
            assert toggles.main([SPEC, *files, '-o', cls.spec]) == 0
        cls.command = [sys.executable, '-B', os.path.join(cls.app, 'tests', 'spec', 'adapter.py')]
        adapter = play.Adapter(cls.command)
        cls.tests = play.read_or_make([cls.spec], adapter, cls.command)
        adapter.close()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir)

    def played(self, desk):
        write(os.path.join(self.app, 'desk.py'), desk)
        adapter = play.Adapter(self.command)
        try:
            return play.play(self.tests, adapter), adapter.words
        finally:
            adapter.close()

    def test_the_right_app_keeps_every_rule_in_every_mix(self):
        played, words = self.played(self.desk)
        self.assertEqual([(t['id'], said) for t, how, said, *_ in played if how != 'passed'], [])
        self.assertEqual([r for r in shown.of(self.spec, played, True, words) if r['is'] != 'tested'], [])

    def test_every_action_is_played_in_every_mix(self):
        mixes = {}
        for t in self.tests:
            mixes.setdefault(t['when']['command'], set()).add((t['settings']['toggle_short'], t['settings']['toggle_spare_room']))
        self.assertEqual({c: len(m) for c, m in mixes.items()}, dict.fromkeys(('add_dock', 'register', 'land', 'move', 'depart', 'lengthen'), 4))

    def test_a_forgotten_switch_is_seen(self):
        for what, change in MISTAKES.items():
            with self.subTest(what):
                played, _ = self.played(put(self.desk, [change]))
                self.assertTrue([1 for _, how, *_ in played if how == 'otherwise'])


if __name__ == '__main__':
    unittest.main()
