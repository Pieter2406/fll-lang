#!/usr/bin/env python3
"""The start of an adapter that is made from a spec (../apptest/starter.py, `fll adapter`): it runs at once, filled in it connects an app, and it is never written over (F33)."""
import os, re, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
from fll import cli

SPEC = cli.START.format(name='Rooms', file='app.fll').replace('people ≤ room.seats else', 'people ≤ room.seats and people ≤ most else').replace('commands\n', 'settings\n  most 9\n\ncommands\n', 1)
# an app that keeps things as the spec tells them: what somebody would type at each `raise Todo`
PYTHON = {'start': "return {'most': t['settings']['most'], 'Room': {}, 'Booking': {}}", 'lay_room': "app['Room'][name] = it", 'lay_booking': "app['Booking'][name] = it",
          'all_room': "return app['Room']", 'all_booking': "return app['Booking']",
          'do_add_room': """if sent['id']['ref'] in app['Room']:
        raise No('there is one')
    app['Room'][sent['id']['ref']] = {'name': sent['name'], 'seats': sent['seats']}""",
          'do_book': """room, slot, all = sent['room']['ref'], sent['slot'], app['Booking']
    for wrong, why in ((sent['id']['ref'] in all, 'there is one'), (room not in app['Room'], 'unknown_room'), (slot['end'] <= slot['start'], 'ends_too_soon'),
                       (any(b['room'] == sent['room'] and b['slot']['start'] < slot['end'] and slot['start'] < b['slot']['end'] for b in all.values()), 'taken'),
                       (sent['people'] > min(app['most'], app['Room'].get(room, {'seats': 0})['seats']), 'too_small')):
        if wrong:
            raise No(why)
    all[sent['id']['ref']] = {'room': sent['room'], 'who': {'ref': actor}, 'slot': slot, 'people': sent['people']}"""}
NODE = {'start': 'return { most: t.settings.most, Room: {}, Booking: {} }', 'lay_room': 'app.Room[name] = it', 'lay_booking': 'app.Booking[name] = it', 'all_room': 'return app.Room',
        'all_booking': 'return app.Booking', 'do_add_room': "if (Object.hasOwn(app.Room, sent.id.ref)) throw new No('there is one')\n  app.Room[sent.id.ref] = { name: sent.name, seats: sent.seats }",
        'do_book': """const has = Object.hasOwn, room = has(app.Room, sent.room.ref) && app.Room[sent.room.ref], all = app.Booking, { start: a, end: z } = sent.slot
  const no = has(all, sent.id.ref) ? 'there is one' : !room ? 'unknown_room' : z <= a ? 'ends_too_soon' : sent.people > Math.min(app.most, room.seats) ? 'too_small'
    : Object.values(all).some(b => b.room.ref === sent.room.ref && b.slot.start < z && a < b.slot.end) ? 'taken' : ''
  if (no) throw new No(no)
  all[sent.id.ref] = { room: sent.room, who: { ref: actor }, slot: sent.slot, people: sent.people }"""}


MINI = '''context Mini
uses Kernel.Templates

glossary
  Employee is a Person: somebody who works here.
    hours count
  Shift: a turn at the desk.
    who Employee fixed, size count fixed

commands
  hire(new Employee id, hours)
    then create Employee id with hours   [A1]
  plan(new Shift id, known who Employee, size)
    requires size ≤ who.hours else too_much [B1]
    then create Shift id with who, size [B2]
'''


class Starter(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = t.name
        self.write('app.fll', SPEC)

    def write(self, name, text):
        with open(os.path.join(self.dir, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def read(self, name):
        with open(os.path.join(self.dir, name), encoding='utf-8') as f:
            return f.read()

    def fll(self, *args):
        r = subprocess.run([sys.executable, '-m', 'fll', *args], capture_output=True, text=True, cwd=self.dir, env={**os.environ, 'PYTHONPATH': ROOT})
        self.assertNotIn('fault in FLL', r.stderr)
        return r.returncode, r.stdout + r.stderr

    def filled(self, name, todo, parts):
        text = self.read(name)
        for where, code in parts.items():
            self.assertEqual(text.count(todo.format(where)), 1, where)
            text = text.replace(todo.format(where), code)
        self.write(name, text)

    def connect(self, name, runs, todo, parts, words):
        """made, run as it is, half filled in, and whole"""
        self.assertEqual(self.fll('adapter', 'app.fll', '-o', name)[0], 0)
        play = lambda: self.fll('play', 'app.fll', '--once', '--', *runs, name)
        code, said = play()
        self.assertEqual(code, 1, said)                                                       # nothing was played: no good end
        self.assertIn('start is not filled in yet', said)
        self.filled(name, todo, {k: v for k, v in parts.items() if k != 'do_book'})
        code, said = play()
        self.assertRegex(said, r'do_book is not filled in yet')
        self.assertRegex(said, r'[1-9]\d* passed, 0 otherwise' if not words else r'[1-9]\d* otherwise')
        self.filled(name, todo, {'do_book': parts['do_book']})
        self.write(name, self.read(name).replace(*words))
        code, said = play()
        self.assertEqual(code, 0, said)
        self.assertRegex(said, r'[1-9]\d* passed, 0 otherwise, 0 cannot, 0 not built')
        self.assertRegex(said, r'rules of commands: \d+ tested\n')

    def test_a_release_check_of_nothing(self):
        """an adapter that is not filled in yet says nothing about the app, so no check may be made of it that says all is well"""
        self.assertEqual(self.fll('adapter', 'app.fll', '-o', 'adapter.py')[0], 0)
        code, said = self.fll('pack', 'app.fll', 'tests/spec', '--', sys.executable, 'adapter.py')
        self.assertEqual(code, 1, said)
        self.assertIn('nothing could be played', said)
        self.assertIn('start is not filled in yet', said)
        self.assertIn('Nothing is written', said)
        self.assertFalse(os.path.exists(os.path.join(self.dir, 'tests')))

    def test_a_release_of_which_nothing_can_be_played(self):
        """a check that was made before, when that was let through"""
        sys.path.insert(0, os.path.join(ROOT, 'apptest'))
        import gate
        test = {'id': 't1', 'about': 'done', 'when': {'command': 'book'}}
        kept, known = {'tests': [test], 'cannot': ['t1']}, {'differences': {}, 'gaps': {}}
        self.assertIn('nothing could be played', gate.stops(kept, known, [(test, 'cannot', 'start is not filled in yet')])[0])
        self.assertEqual(gate.stops(kept, known, [(test, 'cannot', 'x'), ({**test, 'id': 't2'}, 'passed', '')]), [])

    def test_an_app_in_python(self):
        self.connect('adapter.py', [sys.executable], "raise Todo('{}')", PYTHON, ('WORDS = {}', "WORDS = {'there is one': ['duplicate_room', 'duplicate_booking']}"))

    @unittest.skipUnless(shutil.which('node'), 'node is not here')
    def test_an_app_in_javascript(self):
        self.connect('adapter.mjs', ['node'], "throw new Todo('{}')", NODE, ('WORDS = {}', "WORDS = { 'there is one': ['duplicate_room', 'duplicate_booking'] }"))

    def test_people_who_have_something_of_their_own(self):
        """`Employee is a Person` with fields: a test calls them person1, and the fuller situations are made of them too"""
        self.write('mini.fll', MINI)
        self.assertEqual(self.fll('adapter', 'mini.fll', '-o', 'mini.py')[0], 0)
        self.assertIn('sent["who"]: {"ref": "person1"}', self.read('mini.py'))
        self.filled('mini.py', "raise Todo('{}')", {
            'start': "return {'Employee': {}, 'Shift': {}}", 'lay_employee': "app['Employee'][name] = it", 'lay_shift': "app['Shift'][name] = it",
            'all_employee': "return app['Employee']", 'all_shift': "return app['Shift']",
            'do_hire': """if sent['id']['ref'] in app['Employee']:
        raise No('duplicate_employee')
    app['Employee'][sent['id']['ref']] = {'hours': sent['hours']}""",
            'do_plan': """who = app['Employee'].get(sent['who']['ref'])
    for wrong, why in ((sent['id']['ref'] in app['Shift'], 'duplicate_shift'), (not who, 'unknown_who'), (who and sent['size'] > who['hours'], 'too_much')):
        if wrong:
            raise No(why)
    app['Shift'][sent['id']['ref']] = {'who': sent['who'], 'size': sent['size']}"""})
        code, said = self.fll('play', 'mini.fll', '--once', '--', sys.executable, 'mini.py')
        self.assertEqual(code, 0, said)
        self.assertRegex(said, r'[1-9]\d* passed, 0 otherwise, 0 cannot, 0 not built')

    def test_all_that_the_spec_tells_is_in_it(self):
        docking = os.path.join(ROOT, 'examples', 'docking.fll')
        self.fll('adapter', docking, '-o', 'a.py')
        text = self.read('a.py')
        for words in ('t["settings"]["open_from"]: 360', 'it["cargo"]: "food" or "passengers" or "medicine" or "explosives"', 'sent["ship"]: {"ref": "ship1"}', 'dock_taken', 'medics.called',
                      'it["slot"]: {"start": 28800000, "end": 28800060} (minutes)'):
            self.assertIn(words, text)

    def test_it_runs_for_every_spec(self):
        """also with an action that is called as a word of the language"""
        self.write('odd.fll', SPEC.replace('  book(', '  delete(').replace('add_room(', 'import('))
        for spec in ('odd.fll', *(os.path.join(ROOT, 'examples', f) for f in ('room-booking.fll', 'leave.fll', 'docking.fll'))):
            for name, runs in (('a.py', sys.executable), ('a.mjs', shutil.which('node'))):
                with self.subTest(f'{spec} {name}'):
                    if not runs:
                        continue
                    code, said = self.fll('adapter', spec, '-o', name)
                    self.assertEqual(code, 0, said)
                    r = subprocess.run([runs, name], input='{"hello": 1}\n{"play": {"given": {}, "now": 1, "actor": "person1", "settings": {}, "when": {}}}\n', capture_output=True, text=True, cwd=self.dir)
                    self.assertIn('"commands"', r.stdout, r.stderr)
                    self.assertIn('start is not filled in yet', r.stdout)
                    os.remove(os.path.join(self.dir, name))

    def test_in_a_folder_that_is_not_there(self):
        """the guide for a new service begins in an empty folder"""
        code, said = self.fll('adapter', 'app.fll', '-o', 'tests/deep/adapter.py')
        self.assertEqual((code, 'tests/deep/adapter.py is there' in said), (0, True), said)

    def test_what_somebody_filled_in_stays(self):
        self.write('adapter.py', 'mine')
        code, said = self.fll('adapter', 'app.fll', '-o', 'adapter.py')
        self.assertEqual((code, self.read('adapter.py'), 'there already' in said), (2, 'mine', True))

    def test_what_cannot_be(self):
        self.write('bad.fll', SPEC.replace('people ≤ room.seats', 'people ≤ room.size'))
        for args, ends, words in ((('app.fll', '-o', 'a.go'), 2, 'HTTP'), (('bad.fll', '-o', 'a.py'), 1, 'fll check bad.fll'), (('gone.fll', '-o', 'a.py'), 2, 'gone.fll'), (('app.fll',), 2, '-o')):
            with self.subTest(args):
                code, said = self.fll('adapter', *args)
                self.assertEqual((code, words in said), (ends, True), said)


if __name__ == '__main__':
    unittest.main()
