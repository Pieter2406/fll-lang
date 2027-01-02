#!/usr/bin/env python3
"""Does the app run with the numbers of the spec (`settings` of the adapter), in `fll play`, `fll pack` and the check of a release? A test gives the app numbers of its own, so no test shows it."""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = '''context Shop
uses Kernel.Time
glossary
  Order: what somebody asks for.
    amount money, at moment

settings
  most 2500, closes 17:00

commands
  ask(new Order id, amount)
    requires amount ≤ most else too_much  [R1]
    requires minute(now) < closes else closed  [R2]
    then create Order id with amount, at = now  [R3]
'''
APP = '''
import json, sys
told = json.loads(sys.argv[1])
for line in sys.stdin:
    asked = json.loads(line)
    if 'hello' in asked:
        print(json.dumps({'commands': ['ask'], 'reasons': 'all', **told}), flush=True)
        continue
    t = asked['play']
    orders, sent, no = t['given'].setdefault('Order', {}), t['when']['inputs'], []
    if sent['amount'] > t['settings']['most']: no.append('too_much')
    if t['now'] % 1440 >= t['settings']['closes']: no.append('closed')
    if sent['id']['ref'] in orders: no.append('duplicate_order')
    if not no: orders[sent['id']['ref']] = {'amount': sent['amount'], 'at': t['now']}
    print(json.dumps({'refused': no} if no else {'state': t['given'], 'events': []}), flush=True)
'''
RIGHT = {'most': 2500, 'closes': 17 * 60}


class Numbers(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.at = lambda *p: os.path.join(d.name, *p)
        for name, text in (('shop.fll', SPEC), ('app.py', APP)):
            with open(self.at(name), 'w', encoding='utf-8') as f:
                f.write(text)

    def run_(self, *command, told):
        r = subprocess.run([sys.executable, *command, '--', sys.executable, self.at('app.py'), json.dumps({} if told is None else {'settings': told})], capture_output=True, text=True, encoding='utf-8')
        return r.returncode, r.stdout + r.stderr

    def tool(self, name, *args, told):
        return self.run_(os.path.join(HERE, '..', 'apptest', f'{name}.py'), self.at('shop.fll'), *args, told=told)

    def test_play(self):
        code, said = self.tool('play', '--once', told=RIGHT)
        self.assertEqual((code, '2 settings: 2 as the spec says' in said), (0, True), said)
        code, said = self.tool('play', '--once', told={**RIGHT, 'most': 5000})
        self.assertEqual((code, 'most: the app runs with 5000, and the spec says 2500' in said), (1, True), said)
        code, said = self.tool('play', '--once', told=None)
        self.assertEqual((code, 'Not known whether the app runs with the numbers of the spec (closes, most)' in said), (0, True), said)
        code, said = self.tool('play', '--once', told={'most': 2500, 'least': 1})
        self.assertEqual((code, 'least: the adapter tells of this setting, and the spec has none' in said, '(closes)' in said), (1, True, True), said)

    def test_what_is_no_number(self):
        for told, why in (({'most': '2500'}, '`most` of its settings is "2500"'), ({'most': 25.0}, '`most` of its settings is 25.0'), ({'most': None}, '`most` of its settings is null'), (['most'], 'its settings are ["most"]')):
            code, said = self.tool('play', '--once', told=told)
            self.assertEqual((code, why in said, 'a whole number' in said), (2, True, True), said)

    def test_the_tests_of_a_story(self):
        """the app is built before the story is in the spec, so it runs with the numbers of the story"""
        with open(self.at('ONE.fli'), 'w', encoding='utf-8') as f:
            f.write('increment ONE for story "x"\n  set setting.most to 3000, was 2500\n  add setting least 5\n')
        r = subprocess.run([sys.executable, os.path.join(HERE, 'story.py'), self.at('shop.fll'), self.at('ONE.fli'), '-o', self.at('out')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        now = {**RIGHT, 'most': 3000, 'least': 5}
        code, said = self.tool('play', '--once', self.at('out', 'tests.json'), told=now)
        self.assertEqual((code, '3 settings: 3 as the story says' in said), (0, True), said)
        code, said = self.tool('play', '--once', self.at('out', 'tests.json'), told={**now, 'most': 2500})
        self.assertEqual((code, 'most: the app runs with 2500, and the story says 3000' in said), (1, True), said)

    def test_a_release(self):
        pack = self.at('pack')
        code, said = self.tool('pack', pack, told={**RIGHT, 'most': 5000})
        self.assertEqual((code, 'most: the app runs with 5000' in said, os.path.exists(pack)), (1, True, False), said)
        self.assertEqual(self.tool('pack', pack, told=RIGHT)[0], 0)
        gate = lambda told: self.run_(os.path.join(pack, 'gate.py'), told=told)
        self.assertEqual(gate(RIGHT)[0], 0)
        self.assertEqual(gate(None)[0], 0)                     # an adapter from before tells nothing, and its check goes on
        code, said = gate({**RIGHT, 'closes': 18 * 60})
        self.assertEqual((code, 'closes: the app runs with 1080, and the spec says 1020' in said), (1, True), said)
        with open(os.path.join(pack, 'known.json'), 'w', encoding='utf-8') as f:
            json.dump({'differences': {'closes: the app runs with 1080, and the spec says 1020': 'the shop in Ghent is open longer'}, 'gaps': {}}, f)
        self.assertEqual(gate({**RIGHT, 'closes': 18 * 60})[0], 0)
        code, said = self.tool('pack', pack, told={**RIGHT, 'closes': 18 * 60})
        self.assertEqual(code, 0, said)
        with open(os.path.join(pack, 'known.json'), encoding='utf-8') as f:
            self.assertEqual(len(json.load(f)['differences']), 1)


if __name__ == '__main__':
    unittest.main()
