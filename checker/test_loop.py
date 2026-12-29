#!/usr/bin/env python3
"""The story loop (loop/): code that an AI wrote from the spec alone passes the tests made from that spec, and the brief says
what to build. Run: python3 test_loop.py (needs node; under a minute)"""
import json, multiprocessing, os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
LOOP = os.path.join(HERE, '..', 'loop')
sys.path[:0] = [HERE, LOOP]
import fllc, increments, loop, story
from test_same import SPEC, change

spec = lambda n: loop.read(os.path.join(LOOP, 'rooms', 'specs', f'{n}.fll'))


@unittest.skipUnless(shutil.which('node'), 'node is not installed here')
class Product(unittest.TestCase):
    def play(self, tests, product=os.path.join(LOOP, 'rooms', 'product')):
        with tempfile.NamedTemporaryFile('w', suffix='.json') as f:
            json.dump(tests, f); f.flush()
            p = subprocess.run(['node', os.path.join(LOOP, 'play.mjs'), product, f.name],
                               capture_output=True, text=True)
        self.assertEqual(p.stderr, '')
        *wrong, counts = [json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual(counts['tests'], len(tests))
        return {w['id'] for w in wrong}

    def test_a_function_that_the_spec_only_names_comes_from_the_test(self):
        code = ('export default function (world, inputs) {\n'
                '  return world.functions.similar(world.state.Note.n1.title, inputs.title) ? ["seen"] : []\n}\n')
        test = lambda i, title, answers, other, then: {
            'id': f't{i}', 'about': '', 'given': {'Note': {'n1': {'title': 'text1'}}}, 'now': 0, 'actor': 'p', 'settings': {},
            'functions': {'similar': {'answers': answers, 'else': other}}, 'when': {'command': 'look', 'inputs': {'title': title}}, 'then': then}
        tests = [test(1, 'text2', [[['text1', 'text2'], True]], False, {'rejected': ['seen']}),
                 test(2, 'text3', [[['text1', 'text2'], True]], False, {'after': {}}),
                 test(3, 'text3', [], True, {'rejected': ['seen']}),
                 test(4, 'text2', [[['text2', 'text1'], True]], False, {'rejected': ['seen']})]      # the other way round: not said
        with tempfile.TemporaryDirectory() as product:
            os.mkdir(os.path.join(product, 'commands'))
            with open(os.path.join(product, 'commands', 'look.mjs'), 'w') as f:
                f.write(code)
            self.assertEqual(self.play(tests, product), {'t4'})

    def test_a_field_that_no_rule_sets_is_the_builders_to_choose(self):
        """whatever a new thing gets there passes, also in a thing whose name the product picks; a field that a rule sets does not"""
        from test_story import SHED
        code = """export default function (world, inputs) {
  if (Object.hasOwn(world.state.Box, inputs.id.ref)) return ['duplicate_box']
  world.state.Box[inputs.id.ref] = { size: SIZE, BOX }
  world.state.Tag[world.newId()] = { box: inputs.id, TAG }
  return []
}
"""
        tests = story.tests_of((SHED, None, 'place'))[1]
        let_in = {t['id'] for t in tests if t['then'].get('accepted')}
        for size, box, tag, fail in (('inputs.size', '', '', set()), ('inputs.size', "open: false, colour: 'red', slot: { start: 1, end: 2 }", 'seen: true', set()),
                                     ('inputs.size + 1', 'open: false', 'seen: true', let_in), ('inputs.size', 'open: false', 'box: null', let_in)):
            with tempfile.TemporaryDirectory() as d:
                os.mkdir(os.path.join(d, 'commands'))
                loop.write(os.path.join(d, 'commands', 'place.mjs'), code.replace('SIZE', size).replace('BOX', box).replace('TAG', tag))
                self.assertEqual(self.play(tests, d), fail, (size, box, tag))

    def test_the_product_does_what_the_spec_says(self):
        tests = loop.all_tests(spec(5))
        self.assertGreater(len(tests), 60)
        self.assertEqual(self.play(tests), set())

    def test_a_careless_lookup_is_caught(self):
        """`things[id]` finds a "constructor" that nobody stored; every other test of the command passes on such code"""
        tests = [t for c in ('add_room', 'close_room') for t in story.tests_of((spec(5), None, c))[1]]
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(os.path.join(LOOP, 'rooms', 'product'), d, dirs_exist_ok=True)
            for c in ('add_room', 'close_room'):
                path = os.path.join(d, 'commands', f'{c}.mjs')
                with open(path) as f:
                    code = f.read()
                careless = code.replace('Object.hasOwn(', '((things, id) => things[id] !== undefined)(')
                self.assertNotEqual(code, careless)
                loop.write(path, careless)
            self.assertEqual(self.play(tests, d), {t['id'] for t in tests if '"constructor"' in t['about']})
        self.assertEqual(sum('"constructor"' in t['about'] for t in tests), 2)

    def test_a_text_as_it_was_sent(self):
        """`text trimmed cut at 80`: the tests of the command send the text with spaces around it, as spaces only and too long. Code
        that reads it as it was typed fails those and no other, and so does code that asks a function of the glossary about it"""
        from test_story import NOTES
        write = """export default function (world, inputs) {
  const text = READ, notes = world.state.Note, why = []
  if (Object.hasOwn(notes, inputs.id.ref)) why.push('duplicate_note')
  if (text === '') why.push('no_text')
  if (Object.values(notes).some(n => n.text === text)) why.push('twice')
  if (text === 'Stop') why.push('stopped')
  if (!why.length) notes[inputs.id.ref] = { text, by: inputs.by, short: text === 'Hi' }
  return why
}
"""
        rename = """export default function (world, inputs) {
  const name = inputs.name.trim(), motto = inputs.motto === null ? null : inputs.motto.slice(0, 3)
  const people = world.state.Person, why = []
  if (!inputs.person || !Object.hasOwn(people, inputs.person.ref)) why.push('unknown_person')
  if (name === '') why.push('no_name')
  if (!why.length) Object.assign(people[inputs.person.ref], { name: world.functions.loud(ASKED), motto })
  return why
}
"""
        tests = [t for c in ('write', 'rename') for t in story.tests_of((NOTES, None, c))[1]]
        kinds = lambda ids: {i.split('-', 2)[2] for i in ids}
        all3 = {'text-spaces', 'text-blank', 'text-long'}
        for read, asked, fail in (('inputs.text.trim().slice(0, 80)', 'name', set()), ('inputs.text.slice(0, 80)', 'name', all3),
                                  ('inputs.text.trim()', 'name', {'text-long'}), ('inputs.text', 'name', all3),
                                  ('inputs.text.slice(0, 80).trim()', 'name', {'text-long'}),                      # cut first, then trimmed
                                  ("inputs.text.replace(/^ +| +$/g, '').slice(0, 80)", 'name', all3),               # a tab is white space too
                                  ("inputs.text.trim().replace(/\\s+/g, ' ').slice(0, 80)", 'name', {'text-spaces'}),   # more than the spec says
                                  ('inputs.text.trim().slice(0, 80)', 'inputs.name', {'name-spaces'})):
            with tempfile.TemporaryDirectory() as d:
                os.mkdir(os.path.join(d, 'commands'))
                loop.write(os.path.join(d, 'commands', 'write.mjs'), write.replace('READ', read))
                loop.write(os.path.join(d, 'commands', 'rename.mjs'), rename.replace('ASKED', asked))
                self.assertEqual(kinds(self.play(tests, d)), fail, (read, asked))
                if asked != 'name':                                # what the player says of it
                    with tempfile.NamedTemporaryFile('w', suffix='.json') as f:
                        json.dump(tests, f); f.flush()
                        out = subprocess.run(['node', os.path.join(LOOP, 'play.mjs'), d, f.name], capture_output=True, text=True).stdout
                    said = [json.loads(line)['wrong'] for line in out.splitlines()[:-1]]
                    self.assertTrue(said and all(w.startswith('loud(…) was asked about [" \\t') and w.endswith(
                        '\\n "]: that is the text as it was sent, before it was trimmed or cut') for w in said), said)
        self.assertEqual(sorted(kinds(t['id'] for t in tests if t['id'].count('-') > 1) - {'id', 'person'}),
                         ['motto-long', 'name-blank', 'name-spaces', 'text-blank', 'text-long', 'text-spaces'])
        test = {'id': 'pair-1', 'about': 'accepted', 'given': {'Note': {}}, 'now': 0, 'actor': 'p', 'settings': {}, 'unread': ['  a  '],
                'functions': {'alike': {'answers': [], 'else': False}}, 'when': {'command': 'pair', 'inputs': {'text': '  a  '}},
                'then': {'accepted': True, 'after': {}, 'events': []}}
        for asked, wrong in (("inputs.text.trim(), 'b'", []), ("'b', 'c'", []),                                # a function of two texts: either of them
                             ("inputs.text, 'b'", ['alike(…) was asked about ["  a  "]']), ("'b', inputs.text", ['alike(…) was asked about ["  a  "]']),
                             ("inputs.text, 'b'), world.functions.alike('b', 'c'", ['alike(…) was asked about ["  a  "]'])):     # and once more, rightly
            with tempfile.TemporaryDirectory() as d:
                os.mkdir(os.path.join(d, 'commands'))
                loop.write(os.path.join(d, 'commands', 'pair.mjs'), f'export default function (world, inputs) {{ world.functions.alike({asked}); return [] }}\n')
                with tempfile.NamedTemporaryFile('w', suffix='.json') as f:
                    json.dump([test, {k: v for k, v in test.items() if k != 'unread'}], f); f.flush()        # without `unread`: nothing to say
                    out = subprocess.run(['node', os.path.join(LOOP, 'play.mjs'), d, f.name], capture_output=True, text=True).stdout
                self.assertEqual([json.loads(line)['wrong'].split(': that is')[0] for line in out.splitlines()[:-1]], wrong, asked)

    def test_code_for_a_later_story_fails_an_earlier_one(self):
        """the player can tell: closing a room did not cancel bookings before story 5"""
        _, tests, _ = story.tests_of((spec(4), None, 'close_room'))
        now = {t['id'] for t in self.play_later(tests)}
        self.assertTrue(now)

    def play_later(self, tests):
        """an accepted `close_room` for a room with a booking to come"""
        out = []
        for t in tests:
            if t['then'].get('accepted'):
                room = t['when']['inputs']['room']
                t = json.loads(json.dumps(t))
                t['given']['Booking'] = {'b1': {'room': room, 'user': {'ref': 'p9'}, 'attendees': 1, 'status': 'active',
                                                'slot': {'start': t['now'] + 60, 'end': t['now'] + 120}}}
                out.append(t)
        wrong = self.play(out)
        return [t for t in out if t['id'] in wrong]


class Brief(unittest.TestCase):
    def test_a_first_build(self):
        words, s = loop.brief(None, SPEC)
        self.assertEqual(words.count(': write it'), len(fllc.Spec(SPEC).commands))
        self.assertTrue(s['tests'])

    def test_an_input_that_may_be_empty_is_said(self):
        """an input called after an optional field is optional too: its line does not show that it may be left out"""
        for name, want in (('screen-parts', {'add': [('parent', False)]}), ('leave', {'add_employee': [('manager', False)]}), ('docking', {})):
            with open(os.path.join(HERE, '..', 'examples', name + '.fll'), encoding='utf-8') as f:
                empty = loop.may_be_empty(f.read())
            self.assertEqual({c: x for c, x in empty.items() if x}, want, name)

    def test_what_to_build(self):
        words, s = loop.brief(spec(4), spec(5))
        self.assertIn('`commands/close_room.mjs`: bring it in line with the spec\n  - rules new: R50, R51', words)
        self.assertNotIn('commands/book.mjs', words)
        self.assertEqual({t['when']['command'] for t in s['tests']}, {'close_room'})

    def test_a_forgotten_limit_is_asked(self):
        """`move` came without the limit on how far ahead a booking may be; that it may not overlap itself is no such thing"""
        ask = story.story(spec(3), spec(4), tests=False)['ask']
        self.assertEqual([q.split(':')[0] for q in ask], ['move can make of a Booking what book refuses as too_far'])
        self.assertEqual(story.story(spec(4), spec(5), tests=False)['ask'], [])          # asked once, with the story that brought it
        limit = '    refuses slot.start < now as in_past                                                  [R47]\n'
        fixed = change(spec(4), [(limit, limit + '    refuses date(slot.start) - today > max_days_ahead as too_far  [R52 business]\n')])
        self.assertEqual(story.story(spec(3), fixed, tests=False)['ask'], [])

    def test_what_happens_to_stored_things_is_asked(self):
        ask = lambda *swaps: story.story(SPEC, change(SPEC, list(swaps)), tests=False)['ask']
        self.assertEqual(len(ask(('since date', 'since date, colour count'), ('since = today', 'since = today, colour = 1'))), 1)
        self.assertEqual(ask(('since date', 'since date, colour optional count')), [])
        self.assertIn('another type', ask(('since date', 'since moment'))[0])
        self.assertIn('loses waiting', ask(('waiting | placed', 'placed'))[0])


if __name__ == '__main__':
    unittest.main()
