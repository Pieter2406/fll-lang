#!/usr/bin/env python3
"""Does the list of proved rules (apptest/shown.py) give a rule the proof that it has? Each spec here is played on an app that keeps every rule, in Python: so every rule is tested."""
import os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = '''context Desk
glossary
  Room: a room.
    keeper Person, size count, seats count, note optional text

settings
  keepers [ann]

commands
  open(new Room id, keeper, size, seats optional count)
    requires actor in keepers else not_allowed  [R1]
    then create Room id with keeper, size, note = none  [R2]
    then when seats is given, create Room id with seats  [R3]
    then when seats is not given, create Room id with seats = 0  [R4]

  add_room(id Room, keeper)
    refuses id is known as there_already  [R5]
    then create Room id with keeper, size = 1, seats = 1, note = none  [R6]

  grow(known room, more count)
    requires more ≤ room.size else too_much  [R7]
    then room.size becomes room.size + more  [R8]
'''
APP = '''
import json, sys
for line in sys.stdin:
    asked = json.loads(line)
    if 'hello' in asked:
        print(json.dumps({'commands': ['open', 'add_room', 'grow'], 'reasons': 'all'}), flush=True)
        continue
    t = asked['play']
    rooms, sent, cmd, no = t['given'].setdefault('Room', {}), t['when']['inputs'], t['when']['command'], []
    if cmd == 'open' and t['actor'] not in t['lists']['keepers']: no.append('not_allowed')
    if cmd == 'open' and sent['id']['ref'] in rooms: no.append('duplicate_room')
    if cmd == 'add_room' and sent['id']['ref'] in rooms: no.append('there_already')
    if cmd == 'grow':
        room = rooms.get(sent['room']['ref'])
        if not room: no.append('unknown_room')
        elif sent['more'] > room['size']: no.append('too_much')
    if not no and cmd == 'grow': room['size'] += sent['more']
    elif not no: rooms[sent['id']['ref']] = {'keeper': sent['keeper'], 'size': sent.get('size', 1), 'seats': 1 if cmd == 'add_room' else sent['seats'] or 0, 'note': None}
    print(json.dumps({'refused': no} if no else {'state': t['given'], 'events': []}), flush=True)
'''


class Proof(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('desk.fll', SPEC), ('app.py', APP)):
                with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                    f.write(text)
            r = subprocess.run([sys.executable, os.path.join(HERE, '..', 'apptest', 'play.py'), os.path.join(d, 'desk.fll'), '--once', '--', sys.executable, os.path.join(d, 'app.py')],
                               capture_output=True, text=True, encoding='utf-8')
            cls.said = r.stdout + r.stderr

    def no_gap(self, rule):
        self.assertIn('rules of commands: ', self.said)
        self.assertIn(' 0 otherwise', self.said)
        self.assertNotIn(f' {rule} of ', self.said)

    def test_a_rule_beside_a_list_that_only_another_command_looks_at(self):
        self.no_gap('R7')
        self.no_gap('R8')

    def test_what_is_taken_when_nothing_is_sent(self):
        self.no_gap('R4')

    def test_the_only_rule_that_says_what_an_input_is(self):
        self.no_gap('R6')

    def test_a_spec_with_a_mistake(self):
        """then its tests prove nothing, so that is said first"""
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'desk.fll'), 'w', encoding='utf-8') as f:
                f.write(SPEC.replace('more ≤ room.size', 'more ≤ room.sizes'))
            for tool, more in (('play', []), ('pack', [os.path.join(d, 'pack')])):
                r = subprocess.run([sys.executable, os.path.join(HERE, '..', 'apptest', f'{tool}.py'), os.path.join(d, 'desk.fll'), *more, '--', sys.executable, '-c', 'pass'], capture_output=True, text=True, encoding='utf-8')
                self.assertEqual((r.returncode, 'desk.fll is not right yet, so first: fll check' in r.stderr), (2, True), r.stderr)


if __name__ == '__main__':
    unittest.main()
