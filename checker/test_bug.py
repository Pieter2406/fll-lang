#!/usr/bin/env python3
"""`fll bug` (../apptest/bug.py): one case of what went wrong, and whether the app is wrong, the spec is, or nobody ever said it.

The docking desk is the ground truth. Its app is right, so with a mistake in the code each case of it must be the app's; and with a mistake in the spec
each case must be the spec's, or be called unsaid when the rule is not there at all."""
import copy, gzip, json, os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'apptest')]
import bug, cause, fllc, mistakes, play
from test_apptest import Example, PRODUCT, ROOMS, tests_of

DOCKING = os.path.join(ROOT, 'examples', 'docking.fll')
APP = os.path.join(ROOT, 'examples', 'docking-app')
DAY = '2026-12-31 '
GIVEN = {'Dock': {'A1': {'length': 100}, 'A2': {'length': 100}}, 'Ship': {'Aurora': {'length': 80, 'cargo': 'medicine'}, 'Bo': {'length': 80, 'cargo': 'food'}},
         'Stay': {s: {'dock': {'ref': d}, 'ship': {'ref': 'Bo'}, 'slot': {'start': DAY + '08:00', 'end': DAY + '10:00'}, 'status': 'docked'} for s, d in (('s1', 'A1'), ('s2', 'A2'))}}
DEPART = {'command': 'depart', 'inputs': {'stay': {'ref': 's1'}}}


def land(ship, a, b):
    return {'command': 'land', 'inputs': {'id': {'ref': 'n'}, 'dock': {'ref': 'A1'}, 'ship': {'ref': ship}, 'slot': {'start': DAY + a, 'end': DAY + b}}}


def adapter(app=APP):
    return [sys.executable, os.path.join(app, 'tests', 'spec', 'adapter.py')]


class Told(unittest.TestCase):
    """what a person gets to read"""
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)

    def file(self, name, text):
        path = os.path.join(self.dir, name)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text if isinstance(text, str) else json.dumps(text))
        return path

    def run_it(self, *args):
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'apptest', 'bug.py'), *args], capture_output=True, text=True)
        self.assertNotIn('Traceback', r.stderr)
        return r.returncode, r.stdout + r.stderr

    def bug(self, when, expected, got=None, spec=(DOCKING,), tail=(), **more):
        return self.run_it(*spec, self.file('case.json', {'says': 'it went wrong', 'given': GIVEN, 'now': DAY + '02:00', 'when': when, 'expected': expected, **({'got': got} if got else {}), **more}), *tail)

    def test_the_app_is_wrong(self):
        code, said = self.bug(land('Aurora', '03:00', '05:00'), {'accepted': True}, {'refused': 'closed'})
        self.assertEqual((code, said.split('\n')[0]), (1, '✗ The app breaks the spec.'))
        for line in ('The spec lets it through; the app refuses it as “closed”.', 'when the given ship’s cargo is medicine', '(R4, business)', '“open from” is 06:00', 'change the app, not the spec'):
            self.assertIn(line, said)
        self.assertNotIn('fll new', said)

    def test_the_spec_says_otherwise(self):
        code, said = self.bug(land('Bo', '03:00', '05:00'), {'accepted': True}, tail=('--', *adapter()))
        self.assertEqual((code, said.split('\n')[0]), (1, '✗ The spec says something else than what was expected.'))
        for line in ('The spec refuses it as “closed”; expected was that it is let through.', 'What decides it:', 'The app does what the spec says.', 'fll new BUG-1.fli',
                     'set R4.requires to "…", was "minute(slot.start) ≥ open_from"'):
            self.assertIn(line, said)

    def test_the_spec_speaks_of_it_and_not_of_this_case(self):
        said = self.bug(land('Bo', '10:00', '11:00'), {'refused': 'dock_taken'}, {'accepted': True})[1]
        self.assertIn('The spec speaks of it, and this case falls outside:', said)
        self.assertIn('(R3, fixed)', said)

    def test_nobody_ever_said_it(self):
        for expected, line in (({'refused': True}, 'No rule of “depart” stops this.'), ({'refused': 'closed'}, 'Another action does refuse for that reason: land.'),
                               ({'after': {'Stay': {'s2': {'status': 'left'}}}}, 'No rule of “depart” changes it'),       # another one than who departs
                               ({'after': {'Stay': {'s1': {'gone_at': 3}}}}, 'a stay has no “gone at”')):
            code, said = self.bug(DEPART, expected, tail=('--', *adapter()))
            self.assertEqual((code, said.split('\n')[0]), (1, '✗ Nobody ever said what must happen here: the spec does not speak of it.'))
            self.assertIn(line, said)
        self.assertIn('The spec has no action “refuel”.', self.bug({'command': 'refuel'}, {'accepted': True})[1])

    def test_it_went_wrong_before(self):
        given = copy.deepcopy(GIVEN)
        given['Stay']['s2']['dock']['ref'] = 'A1'
        code, said = self.bug(DEPART, {'accepted': True}, {'accepted': True}, given=given)
        self.assertEqual((code, said.split('\n')[0]), (1, '✗ It went wrong before this: by the rules this situation can never be there.'))
        self.assertIn('(I1, fixed)', said)

    def test_nothing_to_mend(self):
        code, said = self.bug(land('Bo', '11:00', '12:00'), {'after': {'Stay': {'n': {'status': 'docked'}}}, 'events': []}, tail=('--', *adapter()))
        self.assertEqual((code, said.split('\n')[0]), (0, '✓ Nothing to mend in this case.'))
        self.assertIn('What the app does was not told', self.bug(DEPART, {'accepted': True})[1])

    def test_two_things_at_once(self):
        """the app breaks the spec, and what was expected is not in it either; or the app does what was expected and the spec does not say so"""
        said = self.bug(DEPART, {'refused': True}, {'after': {'Stay': {'s1': {'status': 'docked'}}}})[1]
        self.assertTrue(said.startswith('✗ The app breaks the spec.'))
        self.assertIn('something else again: that needs a story', said)
        said = self.bug(land('Bo', '03:00', '05:00'), {'accepted': True}, {'accepted': True})[1]
        self.assertTrue(said.startswith('✗ The spec says something else'))
        self.assertIn('The app does what was expected.', said)

    def test_what_is_sent(self):
        said = self.bug(land('Aurora', '03:00', '05:00'), {'events': ['medics.called']}, {'events': []})[1]
        self.assertTrue(said.startswith('✗ The app breaks the spec.'))
        self.assertIn('The spec sends medics.called; the app: nothing.', said)
        self.assertIn('(M1, fixed, mandatory)', said)

    def test_who_may_do_it(self):
        spec = os.path.join(ROOT, 'examples', 'room-booking.fll')
        when = {'command': 'add_room', 'inputs': {'id': {'ref': 'r'}, 'name': 'Attic', 'capacity': 4}}
        said = self.bug(when, {'accepted': True}, {'refused': 'forbidden'}, spec=(spec,), given={}, actor='bob', lists={'admins': ['ann']})[1]
        self.assertIn('What decides it:\n  - Who: admin', said)

    def test_did_a_person_decide_it(self):
        with open(DOCKING, encoding='utf-8') as f:
            text = f.read()
        for answer, line in (('assumed: from six', 'Nobody decided this, the writer assumed it: “When?” from six'), ('from six', 'Decided: “When?” from six')):
            spec = self.file('docking.fll', text.replace('\nglossary', f'\n# Answers\n#   Q1 When? | {answer} | R4\n\nglossary', 1))
            self.assertIn(line, self.bug(land('Bo', '03:00', '05:00'), {'accepted': True}, spec=(spec,))[1])

    def test_does_a_story_mend_it(self):
        """the story lets ships stick out: expected before it was built"""
        given = copy.deepcopy(GIVEN)
        given['Ship']['Bo']['length'] = 105
        del given['Stay']
        case = land('Bo', '11:00', '12:00'), {'accepted': True}, {'refused': 'too_long'}
        self.assertTrue(self.bug(*case, given=given)[1].startswith('✗ The spec says something else'))
        said = self.bug(*case, given=given, spec=(DOCKING, os.path.join(ROOT, 'examples', 'docking.DOCK-7.fli')))[1]
        self.assertTrue(said.startswith('✗ The app breaks the spec.'), said)
        self.assertIn('it does not do yet what the story says', said)

    def test_it_is_kept_as_a_test(self):
        test = os.path.join(self.dir, 'test.json')
        self.bug(land('Bo', '03:00', '05:00'), {'accepted': True}, tail=('-o', test))
        self.assertFalse(os.path.exists(test))                 # the spec does not say so: it would hold the app to what nobody wants
        for when, expected in ((land('Aurora', '03:00', '05:00'), {'accepted': True}), (land('Bo', '03:00', '05:00'), {'refused': 'closed'})):
            self.bug(when, expected, tail=('-o', test))
            r = subprocess.run([sys.executable, os.path.join(ROOT, 'apptest', 'play.py'), DOCKING, test, '--', *adapter()], capture_output=True, text=True)
            self.assertIn('1 tests: 1 passed', r.stdout, r.stderr)

    def test_a_case_to_fill_in(self):
        for spec, cmd in ((DOCKING, 'land'), (DOCKING, 'depart'), (os.path.join(ROOT, 'examples', 'room-booking.fll'), 'book'), (os.path.join(ROOT, 'examples', 'leave.fll'), 'add_employee')):
            path = os.path.join(self.dir, cmd + '.json')
            self.assertEqual(self.run_it(spec, '--start', cmd, '-o', path)[0], 0)
            self.assertIn('The spec lets it through; the app refuses it.', self.run_it(spec, path)[1])
            self.assertIn('File exists', self.run_it(spec, '--start', cmd, '-o', path)[1])      # what was filled in stays

    def test_a_case_that_cannot_be_read(self):
        for change, line in (({'when': {'command': 'departt'}}, 'Did you mean "depart"?'), ({'expected': {'after': {'Stay': {'s1': {'statu': 'left'}}}}}, 'Did you mean "status"?'),
                             ({'now': 'yesterday'}, 'is no moment'), ({'given': {'Dock': {'A1': {'size': 3}}}}, 'a Dock has no field size'), ({'expected': {}}, '`expected`'),
                             ({'expected': {'refused': True, 'after': {}}}, '`expected`'), ({'settings': {'x': 1}}, 'no setting x'), ({'when': {}}, '`when`'), ({'odd': 1}, 'and no odd'), ({'when': {'command': 'depart'}}, 'needs stay')):
            with self.subTest(line):
                code, said = self.bug(**{'when': DEPART, 'expected': {'accepted': True}, **change})
                self.assertEqual((code, said[:2]), (2, '✗ '), said)
                self.assertIn(line, said)
        self.assertEqual(self.run_it(DOCKING, self.file('x.json', '{'))[0], 2)
        self.assertEqual(self.run_it(DOCKING, os.path.join(self.dir, 'nothing.json'))[0], 2)


class Right(unittest.TestCase):
    """is it right about what is wrong?"""
    @classmethod
    def setUpClass(cls):
        with gzip.open(os.path.join(APP, 'tests', 'spec', 'kept.json.gz'), 'rt', encoding='utf-8') as f:
            kept = json.load(f)
        cls.tests = [t for ts in kept['stories'].values() for t in ts] if isinstance(kept['stories'], dict) else kept['tests']
        with open(DOCKING, encoding='utf-8') as f:
            cls.text = f.read()

    def case(self, t):
        then = t['then']
        return {**{k: t[k] for k in play.SHOWN if k in t},
                'expected': {'refused': then['rejected']} if 'rejected' in then else {'after': then.get('after', {}), **({'events': [e['event'] for e in then['events']]} if 'events' in then else {})}}

    def test_a_mistake_in_the_app(self):
        """every mistake of the example, on the first tests that notice it: the app is wrong, and no story is asked for"""
        with open(os.path.join(APP, 'desk.py'), encoding='utf-8') as f:
            good = f.read()
        for right, wrong in Example.MISTAKES.items():
            with self.subTest(right), tempfile.TemporaryDirectory() as d:
                app = shutil.copytree(APP, os.path.join(d, 'app'), ignore=shutil.ignore_patterns('__pycache__'))
                with open(os.path.join(app, 'desk.py'), 'w', encoding='utf-8') as f:
                    f.write(good.replace(right, wrong))
                a = play.Adapter(adapter(app))
                caught = [t for t, how, *_ in play.play(self.tests, a) if how == 'otherwise'][:3]
                a.close()
                self.assertTrue(caught)
                for t in caught:
                    c = cause.Cause(self.text, self.case(t))
                    c.ask(adapter(app))
                    self.assertEqual((c.sort()[0], c.sort()[2]), ('app', []), t['id'])

    def test_an_app_that_gives_all_its_reasons(self):
        """of a booking that is not there it says nothing more, and that is right"""
        text, tests = fllc.read_spec(ROOMS), tests_of('cancel')
        a = play.Adapter(['node', os.path.join(ROOT, 'apptest', 'product.mjs'), PRODUCT])
        self.addCleanup(a.close)
        for t in tests:
            c = cause.Cause(text, self.case(t))
            c.hear(a, a.ask({'play': {k: c.t[k] for k in play.SHOWN if k in c.t}}))
            self.assertEqual(c.sort(), ('right', [], []), t['id'])

    def test_a_mistake_in_the_spec(self):
        """the app is right and so is what was expected; one rule of the spec is forgotten or one off. Then the app is never blamed"""
        a = play.Adapter(adapter())
        self.addCleanup(a.close)
        count = {}
        for cmd in ('land', 'move', 'depart'):
            its = [t for t in self.tests if t['when']['command'] == cmd and not t.get('place') and ('events' in t['then'] or 'rejected' in t['then'])]   # (one that does not say what is sent leaves a doubt)
            for rule, bends in mistakes.in_rules(self.text, cmd).items():
                for what, bent in bends:
                    for t in its if bent else []:
                        try:
                            c = cause.Cause(bent, self.case(t))
                        except (cause.Unread, fllc.SpecError):
                            continue
                        c.hear(a, a.ask({'play': {k: c.t[k] for k in play.SHOWN if k in c.t}}))
                        kind, _, want = c.sort()
                        if want:
                            count.setdefault((rule, what.endswith(' forgotten')), set()).add(kind)
                            self.assertIn(kind, ('spec', 'unsaid', 'earlier'), (rule, what, t['id']))
                            self.assertTrue(c.agree())
                        else:
                            self.assertIn(kind, ('right', 'earlier'), (rule, what, t['id']))
        self.assertGreater(len(count), 12)
        self.assertEqual({k: v for k, v in count.items() if k[1] and k[0] in ('R1', 'R2', 'R3', 'R4', 'V1', 'V2', 'V3', 'L1')},
                         {(r, True): {'unsaid'} for r in ('R1', 'R2', 'R3', 'R4', 'V1', 'V2', 'V3', 'L1')})


if __name__ == '__main__':
    unittest.main()
