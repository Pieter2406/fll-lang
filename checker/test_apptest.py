#!/usr/bin/env python3
"""apptest/: the tests of a spec played on an app, whatever its language. An app in JavaScript (loop/rooms/product) and one in Python (here),
each also with a mistake in it that must be seen; and the report says of a rule that it is tested only when that is so."""
import copy, json, os, shutil, subprocess, sys, tempfile, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'loop'), os.path.join(ROOT, 'apptest')]
import fuller, pack, places, play, shown, story

ROOMS = os.path.join(ROOT, 'loop', 'rooms', 'specs', '5.fll')
PRODUCT = os.path.join(ROOT, 'loop', 'rooms', 'product')

# an app in Python that knows two commands of the rooms, says one reason at a time in its own words, and keeps no capacity
APP = '''
import json, sys
def play(t):
    rooms, me = t["given"]["Room"], t["actor"]
    room = t["when"]["inputs"]["room"]["ref"]
    if me not in t["lists"]["admins"]: return "go-away"
    if room not in rooms: return "what-room"
    if t["when"]["command"] == "reopen_room":
        if rooms[room]["open"] == True: return "is-open"
        rooms[room]["open"] = True
    return None
for line in sys.stdin:
    ask = json.loads(line)
    if "hello" in ask:
        out = {"commands": ["reopen_room"], "reasons": "one", "words": {"go-away": ["forbidden"], "what-room": ["unknown_room"], "is-open": ["already_open"]}}
    else:
        t = ask["play"]
        assert "then" not in t and "about" not in t
        no = play(t)
        for r in t["given"]["Room"].values(): r["capacity"] = {"unseen": "not kept"}
        out = {**({"refused": [no]} if no else {}), "state": t["given"], "events": [] if no else [{"event": "room.reopened", "with": {"room": t["when"]["inputs"]["room"]}}]}
    print(json.dumps(out), flush=True)
'''


def tests_of(*commands):
    with open(ROOMS, encoding='utf-8') as f:
        text = f.read()
    return [t for _, tests, _ in story.tests_for([(text, None, c) for c in commands]) for t in tests]


def run(tests, command):
    adapter = play.Adapter(command)
    try:
        played = play.play(tests, adapter)
        return played, shown.of(ROOMS, played, adapter.hello['reasons'] == 'one', adapter.words)
    finally:
        adapter.close()


def hows(played):
    return {how for _, how, *_ in played}


class Apps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tests = tests_of('reopen_room', 'cancel')
        cls.dir = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, cls.dir)

    def python(self, code):
        path = os.path.join(self.dir, 'app.py')
        with open(path, 'w') as f:
            f.write(code)
        return [sys.executable, path]

    def test_javascript(self):
        played, rules = run(self.tests, ['node', os.path.join(ROOT, 'apptest', 'product.mjs'), PRODUCT])
        self.assertEqual(hows(played), {'passed'})
        self.assertEqual({r['is'] for r in rules if r['rule'] != 'by'}, {'tested'})

    def test_javascript_with_a_mistake(self):
        """the same tests fail here as in loop/play.mjs"""
        app = os.path.join(self.dir, 'product')
        shutil.copytree(PRODUCT, app)
        file = os.path.join(app, 'commands', 'cancel.mjs')
        with open(file, encoding='utf-8') as f:
            code = f.read()
        self.assertIn("'cancelled'", code)
        with open(file, 'w', encoding='utf-8') as f:
            f.write(code.replace("'cancelled'", "'active'"))
        played, _ = run(self.tests, ['node', os.path.join(ROOT, 'apptest', 'product.mjs'), app])
        path = os.path.join(self.dir, 'tests.json')
        with open(path, 'w') as f:
            json.dump(self.tests, f)
        old = subprocess.run(['node', os.path.join(ROOT, 'loop', 'play.mjs'), app, path], capture_output=True, text=True)
        failed = [t['id'] for t, how, *_ in played if how == 'otherwise']
        self.assertTrue(failed)
        self.assertIn(f'"failed":{len(failed)}', old.stdout)

    def test_python(self):
        played, rules = run(self.tests, self.python(APP))
        self.assertEqual({(t['when']['command'], how) for t, how, *_ in played}, {('reopen_room', 'passed'), ('cancel', 'not built')}, [p[2] for p in played])
        self.assertEqual({r['is'] for r in rules if r['command'] == 'cancel'}, {'not built'})
        self.assertEqual({r['is'] for r in rules if r['command'] == 'reopen_room'} - {'at the door'}, {'tested'})

    def test_python_with_a_mistake(self):
        """a check that the app forgot: a test sees it, and that rule is not called tested"""
        played, rules = run(self.tests, self.python(APP.replace('== True: return', '== None: return')))
        self.assertIn('otherwise', hows(played))
        self.assertIn('otherwise', {r['is'] for r in rules if r['command'] == 'reopen_room'})

    def test_an_adapter_that_breaks_off(self):
        with self.assertRaisesRegex(play.Broken, 'stopped'):
            run(self.tests, self.python(APP.replace('no = play(t)', 'raise SystemExit("bye")')))
        long = 'import sys; sys.stderr.write("No such folder: /spec\\n" + "   at Some.Library.Call()\\n" * 400 + "the end"); raise SystemExit(1)'
        with self.assertRaisesRegex(play.Broken, r'(?s)stopped: No such folder: /spec.*characters more.*the end$'):      # .NET says it first, Python last
            run(self.tests, self.python(APP.replace('no = play(t)', long)))
        with self.assertRaisesRegex(play.Broken, 'no JSON'):
            run(self.tests, self.python('print("hi", flush=True)'))
        with self.assertRaisesRegex(play.Broken, 'no answer'):
            play.Adapter(self.python('import time; time.sleep(60)'), patience=1)
        with self.assertRaisesRegex(play.Broken, 'does not start'):
            play.Adapter(['no-such-program-here'])


class Example(unittest.TestCase):
    """examples/docking-app: an app that was not written to look like its spec, with the check in it as a team would have it"""
    APP = os.path.join(ROOT, 'examples', 'docking-app')
    MISTAKES = {                                               # one at a time, in the code of the app
        "if vessel['cargo'] == 'explosives'": "if vessel['cargo'] == 'fireworks'",
        "vessel['metres'] > place['metres']": "vessel['metres'] >= place['metres']",
        "if stop <= start": "if stop < start",
        "start % DAY < self.opens": "start < self.opens",
        "and vessel['cargo'] != 'medicine'": "",
        "arm = ? and not gone and start < ? and ? < stop": "arm = ? and start < ? and ? < stop",
        "start < ? and ? < stop and nr": "start <= ? and ? < stop and nr",
        "but=nr)": "but=None)",
        "set gone = 1 where nr = ?', (nr,)": "set gone = 1 where nr >= ?', (nr,)",
        "if visit['gone']": "if False",
        "            self.call(f'medics to visit {nr}')": "            pass"}

    def gate(self, app):
        spec = os.path.join(app, 'tests', 'spec')
        r = subprocess.run([sys.executable, os.path.join(spec, 'gate.py'), '--spec', os.path.join(ROOT, 'examples', 'docking.fll'), '--', sys.executable, os.path.join(spec, 'adapter.py')],
                           capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_it_keeps_every_rule(self):
        code, said = self.gate(self.APP)
        self.assertEqual(code, 0, said)
        with open(os.path.join(self.APP, 'tests', 'spec', 'rules.json'), encoding='utf-8') as f:
            self.assertEqual({r['is'] for r in json.load(f)['rules'].values()}, {'tested'})
        for name in ('gate.py', 'play.py'):
            with open(os.path.join(self.APP, 'tests', 'spec', name)) as a, open(os.path.join(ROOT, 'apptest', name)) as b:
                self.assertEqual(a.read(), b.read(), f'{name} of the example is an old one: run pack.py')

    def test_a_mistake_stops_the_release(self):
        with open(os.path.join(self.APP, 'desk.py'), encoding='utf-8') as f:
            good = f.read()
        with open(os.path.join(self.APP, 'README.md'), encoding='utf-8') as f:
            told = f.read()
        for right, wrong in self.MISTAKES.items():
            with self.subTest(right), tempfile.TemporaryDirectory() as d:
                app = shutil.copytree(self.APP, os.path.join(d, 'app'), ignore=shutil.ignore_patterns('__pycache__'))
                self.assertEqual(good.count(right), 1)
                self.assertIn(f'| `{right.strip()}` | ' + (f'`{wrong.strip()}` |' if wrong else '(taken out) |'), told)
                with open(os.path.join(app, 'desk.py'), 'w', encoding='utf-8') as f:
                    f.write(good.replace(right, wrong))
                self.assertEqual(self.gate(app)[0], 1)


class TwoLanguages(unittest.TestCase):
    """examples/rooms-app: one app as a server in Go and in PHP, and one check for both, that only talks to it over HTTP"""
    APP = os.path.join(ROOT, 'examples', 'rooms-app')
    GO = {'case !o.isKeeper(who):': 'case false:',
          '|| from.Weekday() == time.Sunday': '',
          'to.Sub(from) > time.Duration(o.Rules.Longest)': 'to.Sub(from) >= time.Duration(o.Rules.Longest)',
          'at(x.From).Before(to)': '!at(x.From).After(to)',
          'x.By == who && at(x.To).After(now)': 'x.By == who',
          'case b.Cancelled:': 'case false:',
          'mine >= o.Rules.PerPerson': 'mine > o.Rules.PerPerson'}
    PHP = {"max([0, ...array_column($this->data['bookings'], 'nr')])": "max(0, ...array_column($this->data['bookings'], 'nr'))",
           "format('N') > 5": "format('N') > 6",
           "->modify('midnight')": '',
           "$b['room'] === $room['code'] && at": 'at',
           "$sent['people'] > $room['seats']": "$sent['people'] >= $room['seats']",
           'if ($i === false)': 'if (!$i)',
           "<= $this->data['rules']['lateMinutes']": "< $this->data['rules']['lateMinutes']"}

    def gate(self, language, mistake=('', '')):
        """what the check says of the server in this language, with one mistake in it"""
        if not shutil.which(language):
            self.skipTest(f'no {language} here')
        spec, name = os.path.join(self.APP, 'tests', 'spec'), {'go': 'main.go', 'php': 'index.php'}[language]
        with tempfile.TemporaryDirectory() as d:
            app = shutil.copytree(os.path.join(self.APP, language), os.path.join(d, 'app'))
            with open(os.path.join(app, name), encoding='utf-8') as f:
                good = f.read()
            with open(os.path.join(app, name), 'w', encoding='utf-8') as f:
                f.write(good.replace(*mistake, 1) if mistake[0] else good)
            command = [os.path.join(d, 'server')] if language == 'go' else ['php', '-S', '127.0.0.1:{port}', os.path.join(app, name)]
            if language == 'go':
                subprocess.run(['go', 'build', '-o', command[0], '.'], cwd=app, check=True)
            r = subprocess.run([sys.executable, os.path.join(spec, 'gate.py'), '--spec', os.path.join(ROOT, 'examples', 'room-booking.fll'), '--',
                                sys.executable, os.path.join(spec, 'adapter.py'), *command], capture_output=True, text=True)
        self.assertEqual(good.count(mistake[0]) if mistake[0] else 1, 1)
        return r.returncode, r.stdout + r.stderr

    def test_both_keep_every_rule(self):
        for language in ('go', 'php'):
            with self.subTest(language):
                code, said = self.gate(language)
                self.assertEqual(code, 0, said)
                self.assertIn(' 0 otherwise', said)

    def test_the_check_is_the_newest(self):
        with open(os.path.join(self.APP, 'tests', 'spec', 'rules.json'), encoding='utf-8') as f:
            rules = json.load(f)['rules']
        self.assertEqual({name for name, r in rules.items() if r['is'] != 'tested'}, {'by of book', 'by of cancel'})        # everybody may do these
        for name in ('gate.py', 'play.py'):
            with open(os.path.join(self.APP, 'tests', 'spec', name)) as a, open(os.path.join(ROOT, 'apptest', name)) as b:
                self.assertEqual(a.read(), b.read(), f'{name} of the example is an old one: run pack.py')

    def test_a_mistake_stops_the_release(self):
        with open(os.path.join(self.APP, 'README.md'), encoding='utf-8') as f:
            told = f.read().replace('\\|', '|')
        for language, mistakes in (('go', self.GO), ('php', self.PHP)):
            for right, wrong in mistakes.items():
                with self.subTest(right):
                    self.assertIn(f'| `{right}` | ' + (f'`{wrong}` |' if wrong else '(taken out) |'), told)
                    code, said = self.gate(language, (right, wrong))
                    self.assertEqual(code, 1, said)
                    self.assertIn('otherwise', said)


class Fuller(unittest.TestCase):
    SPEC = '''context Goals
glossary
  Goal: a goal.
    name text, secret yes/no, inside optional Goal tree
  Step: a step to a Goal.
    goal Goal, name text, habit yes/no
invariants
  J1 business every Goal g: g.inside is none or not g.inside.secret or g.secret
commands
  hide(known goal)
    refuses goal.secret as secret  [H1]
    refuses some Goal g: g.inside = goal as has_goals  [H3]
    then goal.secret becomes yes  [H2]
  add(new Step id, known goal, name, habit yes/no)
    then create Step id with goal, name, habit  [S1]
'''
    APP = '''
import json, sys
for line in sys.stdin:
    ask = json.loads(line)
    if "hello" in ask: print(json.dumps({"commands": ["hide", "add"], "reasons": "all"}), flush=True); continue
    t = ask["play"]; now = t["given"]; i = t["when"]["inputs"]; g = i["goal"]["ref"]; no = []
    goals, steps = now["Goal"], now.setdefault("Step", {})
    if t["when"]["command"] == "hide":
        no = ["unknown_goal"] if g not in goals else ["secret"] * goals[g]["secret"] + ["has_goals"] * any(x["inside"] == {"ref": g} for x in goals.values())
        if not no:
            goals[g]["secret"] = True
            # hidden
    else:
        no = ["unknown_goal"] * (g not in goals) + ["duplicate_step"] * (i["id"]["ref"] in steps)
        if not no: steps[i["id"]["ref"]] = {"goal": i["goal"], "name": i["name"], "habit": i["habit"]}
    print(json.dumps({**({"refused": no} if no else {}), "state": now, "events": []}), flush=True)
'''

    def test_what_hangs_under_a_thing(self):
        """an app that forgets the steps of a goal that is hidden, and what holds in every situation"""
        old = [t for _, ts, _ in story.tests_for([(self.SPEC, None, c) for c in ('hide', 'add')]) for t in ts]
        new = fuller.of(self.SPEC, old)
        self.assertEqual(new, fuller.of(self.SPEC, old))
        self.assertTrue(new)
        for t in new:
            goals = t['given']['Goal']
            for i, g in goals.items():
                up = g['inside'] and g['inside']['ref']
                self.assertFalse(up and goals[up]['secret'] and not g['secret'], t)
                self.assertNotEqual(up, i)
        self.assertEqual(self.fails(old + new, self.APP), [])
        wrong = self.APP.replace('# hidden', 'now["Step"] = {k: s for k, s in steps.items() if s["goal"] != {"ref": g}}')
        self.assertNotEqual(wrong, self.APP)
        self.assertEqual(self.fails(old, wrong), [])
        self.assertTrue(self.fails(new, wrong))

    def fails(self, tests, code):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'app.py'), 'w') as f:
                f.write(code)
            adapter = play.Adapter([sys.executable, f.name])
            try:
                return [(t['id'], said) for t, how, said, *_ in play.play(tests, adapter) if how != 'passed']
            finally:
                adapter.close()


class Places(unittest.TestCase):
    SPEC = '''context Desk
glossary
  Desk: a desk.
    name text
  Booking: a desk that is taken for a while.
    desk Desk, slot period
commands
  book(new Booking id, known desk, slot)
    refuses some Booking b: b.desk = desk and b.slot overlaps slot as taken  [B1]
    then create Booking id with desk, slot  [B2]
'''
    APP = '''
import json, sys
for line in sys.stdin:
    ask = json.loads(line)
    if "hello" in ask: print(json.dumps({"commands": ["book"], "reasons": "all"}), flush=True); continue
    now = ask["play"]["given"]; i = ask["play"]["when"]["inputs"]; all = now.setdefault("Booking", {}); s = i["slot"]
    over = [b["desk"] == i["desk"] and b["slot"]["start"] < s["end"] and s["start"] < b["slot"]["end"] for b in all.values()]
    no = ["unknown_desk"] * (i["desk"]["ref"] not in now.get("Desk", {})) + ["duplicate_booking"] * (i["id"]["ref"] in all) + ["taken"] * any(over)
    if not no: all[i["id"]["ref"]] = {"desk": i["desk"], "slot": s}
    print(json.dumps({**({"refused": no} if no else {}), "state": now, "events": []}), flush=True)
'''

    def again(self, code, spec=SPEC):
        """(how many tests fail as they are, how many of the others fail in another place, how many replays)"""
        tests = [t for _, ts, _ in story.tests_for([(spec, None, 'book')]) for t in ts]
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'app.py'), 'w') as f:
                f.write(code)
            command = [sys.executable, f.name]
            adapter = play.Adapter(command)
            played = play.play(tests, adapter)
            adapter.close()
            wrong, n = places.again(spec, played, command)
        return len([1 for _, how, *_ in played if how != 'passed']), wrong, n

    def test_an_app_that_is_right(self):
        failed, wrong, n = self.again(self.APP)
        self.assertEqual((failed, wrong), (0, {}))
        self.assertGreater(n, 5)

    def test_an_app_that_only_looks_at_the_first_two(self):
        """right in every test as it is, for no test has three bookings"""
        failed, wrong, _ = self.again(self.APP.replace('any(over)', 'any(over[:2])'))
        self.assertEqual(failed, 0)
        self.assertTrue(wrong)
        self.assertIn('others before them', ' '.join(wrong.values()))

    def test_a_moment_that_is_no_time_of_day(self):
        """on the first day there is, 07:00 and that moment are one number"""
        spec = self.SPEC.replace('commands', 'settings\n  open_from 06:00\ncommands').replace('as taken  [B1]', 'as taken  [B1]\n    refuses minute(slot.start) < open_from as closed  [B3]')
        right = self.APP.replace('+ ["taken"]', '+ ["closed"] * (s["start"] % 1440 < ask["play"]["settings"]["open_from"]) + ["taken"]')
        self.assertNotEqual(right, self.APP)
        self.assertEqual(self.again(right, spec)[:2], (0, {}))
        failed, wrong, _ = self.again(right.replace(' % 1440', ''), spec)
        self.assertEqual(failed, 0)
        self.assertIn('days later', ' '.join(wrong.values()))

    def test_one_right_after_the_other(self):
        """on either side: one that starts when the other ends, and one that ends when the other starts"""
        for right, wrong in (('s["start"] < b', 's["start"] <= b'), ('b["slot"]["start"] < s', 'b["slot"]["start"] <= s')):
            self.assertIn(right, self.APP)
            self.assertGreater(self.again(self.APP.replace(right, wrong))[0], 0, wrong)

    def test_what_others_may_not_change(self):
        """one that is changed too, or that makes it refused for another reason, is no bystander"""
        checker = shown.fllc.check_text(self.SPEC, keep=True, light=True)[1]
        t = {'id': 'x', 'given': {'Desk': {'desk1': {'name': 'text1'}}, 'Booking': {}}, 'now': 0, 'actor': 'person1', 'lists': {}, 'settings': {},
             'when': {'command': 'book', 'inputs': {'id': {'ref': 'booking1'}, 'desk': {'ref': 'desk1'}, 'slot': {'start': 1, 'end': 3}}}}
        beside = lambda start: {**t, 'given': {**t['given'], 'Booking': {'booking2': {'desk': {'ref': 'desk1'}, 'slot': {'start': start, 'end': start + 1}}}}}
        right, them = places.comes_out(checker, t), {('Booking', 'booking2')}
        self.assertEqual(places.comes_out(checker, beside(5), them), right)
        self.assertNotEqual(places.comes_out(checker, beside(2), them), right)


class Calculating(unittest.TestCase):
    def test_a_some_in_what_the_things_must_be(self):
        """the `:` of a `some …`, between brackets or not, is not the one that ends `for every …`"""
        self.play('b.full and not (some Box c: c.inside = b and c.full)')
        self.play('b.full and no Box c: c.inside = b and c.full')

    def play(self, which):
        text = f'''context Boxes
glossary
  Box: a box.
    name text, inside optional Box, full yes/no
commands
  empty(known box)
    then for every Box b with {which}: b.full becomes no  [E1]
'''
        tests = [t for _, ts, _ in story.tests_for([(text, None, 'empty')]) for t in ts if t['then'].get('accepted')]
        checker = shown.fllc.check_text(text, keep=True, light=True)[1]
        self.assertTrue(any(t['then']['after'] for t in tests))
        self.assertEqual([play.judge(t, shown.as_app(checker, t))[0] for t in tests], [None] * len(tests))


class Gate(unittest.TestCase):
    """pack.py puts the tests in the repository of an app; gate.py there stops a release that breaks a rule"""
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.app, self.spec = os.path.join(self.dir, 'app.py'), os.path.join(self.dir, 'goals.fll')
        self.write(self.app, Fuller.APP.replace('["hide", "add"]', '["hide"]'))
        self.write(self.spec, Fuller.SPEC)

    def write(self, path, text):
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)

    def read(self, name):
        with open(os.path.join(self.dir, name), encoding='utf-8') as f:
            return f.read()

    def pack(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'apptest', 'pack.py'), self.spec, self.dir, '--', sys.executable, self.app], capture_output=True, text=True,
                           env={**os.environ, 'TMPDIR': self.dir})
        return r.returncode, r.stdout + r.stderr

    def gate(self, *more):
        """as in the repository of an app: only what stands there"""
        r = subprocess.run([sys.executable, '-S', os.path.join(self.dir, 'gate.py'), *more, '--', sys.executable, self.app], capture_output=True, text=True, cwd=self.dir)
        return r.returncode, r.stdout + r.stderr

    def test_a_release(self):
        code, said = self.pack()
        self.assertEqual(code, 0, said)
        with open(os.path.join(self.dir, 'rules.json'), encoding='utf-8') as f:
            self.assertEqual({r['is'] for r in json.load(f)['rules'].values()}, {'tested'})
        self.assertEqual(self.gate()[0], 0)
        good = Fuller.APP.replace('["hide", "add"]', '["hide"]')
        broken = good.replace('["secret"] * goals[g]["secret"] + ', '')
        self.assertNotEqual(broken, good)
        self.write(self.app, broken)
        code, said = self.gate()
        self.assertEqual(code, 1)
        self.assertIn('must be refused as secret', said)
        self.write(self.app, good.replace('t = ask["play"]; ', 't = ask["play"]; print(json.dumps({"cannot": "no more"}), flush=True); continue; '))
        code, said = self.gate()
        self.assertEqual(code, 1)
        self.assertIn('cannot be played any more', said)
        self.write(self.app, good.replace('["hide"]', '[]'))
        self.assertIn('does not know this command any more', self.gate()[1])
        self.write(self.app, 'raise SystemExit("bye")')
        self.assertEqual(self.gate()[0], 2)

    def test_a_spec_that_ran_ahead(self):
        """tests of an older text of the spec say nothing of a rule that came since"""
        self.assertEqual(self.pack()[0], 0)
        self.assertEqual(self.gate('--spec', self.spec)[0], 0)
        self.write(self.spec, Fuller.SPEC.replace('as secret  [H1]', 'as secret  [H1]\n    refuses goal.name is empty as no_name  [H4]'))
        self.assertEqual(self.gate()[0], 0)
        code, said = self.gate('--spec', self.spec)
        self.assertEqual(code, 1)
        self.assertIn('make them again', said)
        self.assertEqual(self.gate('--spec', self.spec + 'x')[0], 2)
        self.assertEqual(self.gate('--spek', self.spec)[0], 2)

    def test_a_readme_that_is_there_stays(self):
        self.assertEqual(self.pack()[0], 0)
        self.assertIn('stop a release', self.read('README.md'))
        self.write(os.path.join(self.dir, 'README.md'), 'mine')
        self.assertEqual(self.pack()[0], 0)
        self.assertEqual(self.read('README.md'), 'mine')

    def test_the_spec_changes(self):
        """only what changed is made again, and a new rule that the app does not keep, or that nothing shows, is not packed"""
        self.assertEqual(self.pack()[0], 0)
        self.assertIn('new tests for 0', self.pack()[1])
        self.write(self.spec, Fuller.SPEC.replace('  add(new Step', '  # a remark\n  add(new Step').replace('refuses goal.secret as secret  [H1]', 'refuses goal.secret as secret  [H1]\n    refuses goal.name is empty as no_name  [H4]'))
        code, said = self.pack()
        self.assertEqual(code, 1)
        self.assertIn('new tests for 1: hide', said)
        self.assertIn('H4 of hide has no proof', said)
        self.assertEqual(self.gate()[0], 0)                    # nothing was written: the old tests stand
        code, said = self.pack()                               # and what it made is there for the next run
        self.assertEqual(code, 1)
        self.assertIn('1 of them were made in a run before this one', said)
        self.assertIn('H4 of hide has no proof', said)

    def test_a_mended_bug_stays_mended(self):
        """the case of a bug, kept by `fll bug … -o bugs/one.json`, is played at every release; a story that turns it round is told"""
        self.assertEqual(self.pack()[0], 0)
        case = {'says': 'a secret goal was hidden all the same', 'given': {'Goal': {'g1': {'name': 'a', 'secret': True, 'inside': None}}}, 'actor': 'ann',
                'when': {'command': 'hide', 'inputs': {'goal': {'ref': 'g1'}}}, 'expected': {'refused': 'secret'}}
        self.write(os.path.join(self.dir, 'case.json'), json.dumps(case))
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'apptest', 'bug.py'), self.spec, os.path.join(self.dir, 'case.json'), '-o', os.path.join(self.dir, 'bugs', 'one.json')],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        code, said = self.gate()
        self.assertEqual(code, 0, said)
        self.assertIn('1 of them of a bug that was mended', said)
        good = self.read('app.py')
        self.write(self.app, good.replace('["secret"] * goals[g]["secret"] + ', ''))
        code, said = self.gate()
        self.assertEqual(code, 1)
        self.assertIn('bugs/one.json: a secret goal was hidden all the same', said)
        self.write(self.app, good.replace('t = ask["play"]; ', 't = ask["play"]; print(json.dumps({"cannot": "no more"}), flush=True); continue; '))
        self.assertIn('bugs/one.json', self.gate()[1])
        self.write(self.app, good)
        self.assertEqual(self.pack()[0], 0)
        self.write(self.spec, Fuller.SPEC.replace('refuses goal.secret as secret', 'refuses not goal.secret as secret'))
        code, said = self.pack()
        self.assertEqual(code, 1)
        self.assertIn('bugs/one.json', said)
        self.assertIn('says otherwise now', said)
        self.write(self.spec, Fuller.SPEC.replace('secret yes/no', 'hush yes/no').replace('goal.secret', 'goal.hush'))
        self.assertIn('bugs/one.json', self.pack()[1])
        self.write(os.path.join(self.dir, 'bugs', 'one.json'), '{')
        for code, said in (self.gate(), self.pack()):
            self.assertEqual(code, 1)
            self.assertIn('bugs/one.json', said)
            self.assertNotIn('Traceback', said)

    def test_a_gap_stays_until_its_rule_changes(self):
        gap = lambda text, is_='no proof': ([{'rule': 'H1', 'command': 'hide', 'is': is_}], {'H1': text})
        first = {'rules': {}}
        self.assertEqual(pack.open_ends(*gap('a'), first, {'gaps': {}}), ([], {'H1': pack.OLD}))
        later, old = {'rules': {'H1': {'text': 'a'}}}, {'gaps': {'H1': pack.OLD}}
        self.assertEqual(pack.open_ends(*gap('a'), later, old), ([], old['gaps']))
        self.assertEqual(len(pack.open_ends(*gap('b'), later, old)[0]), 1)
        self.assertEqual(len(pack.open_ends(*gap('a'), later, {'gaps': {}})[0]), 1)        # it was shown before
        self.assertEqual(pack.open_ends(*gap('a', 'tested'), later, old), ([], {}))


class Judging(unittest.TestCase):
    GIVEN = {'Room': {'r': {'size': 1, 'open': True}}}

    def judge(self, then, answer, **more):
        return play.judge({'given': copy.deepcopy(self.GIVEN), 'then': then}, answer, **more)

    def test_a_refusal(self):
        then, no = {'rejected': ['a', 'b'], 'or_also': ['c']}, lambda *r, **m: {'refused': list(r), 'state': self.GIVEN, **m}
        self.assertIsNone(self.judge(then, no('a', 'b', 'c'))[0])
        self.assertIn('not refused as b', self.judge(then, no('a'))[0])
        self.assertIsNone(self.judge(then, no('a'), one=True)[0])
        self.assertIsNone(self.judge(then, no('x'), one=True, words={'x': ['b', 'z']})[0])
        self.assertIn('refused as d', self.judge(then, no('d'), one=True)[0])
        self.assertIn('without a reason', self.judge(then, no(), one=True)[0])
        self.assertIn('and yet', self.judge(then, no('a', 'b', state={'Room': {}}))[0])
        self.assertIn('must be refused', self.judge(then, {'state': self.GIVEN})[0])

    def test_a_state(self):
        then = {'accepted': True, 'after': {'Room': {'r': {'size': 2}}}, 'events': []}
        room = lambda **f: {'state': {'Room': {'r': {'size': 2, 'open': True, **f}}}, 'events': []}
        self.assertEqual(self.judge(then, room()), (None, []))
        self.assertIn('size is 1, must be 2', self.judge(then, room(size=1))[0])
        self.assertIn('open is 1', self.judge(then, room(open=1))[0])                      # yes is no number
        self.assertEqual(self.judge(then, room(size={'unseen': 'x'})), (None, ['Room r.size']))
        self.assertEqual(self.judge(then, room(open={'unseen': 'x'})), (None, []))         # this test is not about it
        self.assertEqual(self.judge(then, {'state': {'Room': {'unseen': 'x'}}, 'events': []}), (None, ['Room r.size']))
        self.assertIn('should not be made', self.judge(then, {'state': {'Room': {**room()['state']['Room'], 'q': {}}}, 'events': []})[0])

    def test_what_the_app_names_itself_and_sends(self):
        then = {'accepted': True, 'after': {'Room': {'·1': {'size': 3}}}, 'new': ['·1'], 'events': [{'event': 'made', 'with': {'room': {'ref': '·1'}}}]}
        got = {'state': {'Room': {**self.GIVEN['Room'], 'q7': {'size': 3}}}, 'events': [{'event': 'made', 'with': {'room': {'ref': 'q7'}}}]}
        self.assertIsNone(self.judge(then, got)[0])
        self.assertIn('did not send', self.judge(then, {**got, 'events': []})[0])
        self.assertEqual(self.judge(then, {**got, 'events': {'unseen': 'x'}}), (None, ['what is sent']))

    def many(self, n, **odd):
        """a command that makes n things, each one pointing to the next, and what an app says that gave them names of its own, in another order"""
        def things(name):
            return {name(i): {'size': i % 3, 'next': {'ref': name(i + 1)} if i + 1 < n else None} for i in range(n)}
        then = {'accepted': True, 'after': {'Room': things(lambda i: f'·{i}')}, 'new': [f'·{i}' for i in range(n)],
                'events': [{'event': 'made', 'with': {'room': {'ref': '·4'}}}]}
        have = things(lambda i: f'q{(i * 7 + 3) % n}')
        have.update({f'q{(int(i) * 7 + 3) % n}': {**have[f'q{(int(i) * 7 + 3) % n}'], **f} for i, f in odd.items()})
        return then, {'state': {'Room': {**self.GIVEN['Room'], **have}}, 'events': [{'event': 'made', 'with': {'room': {'ref': f'q{(4 * 7 + 3) % n}'}}}]}

    def test_many_new_things(self):
        """trying every order of 40 things would never end"""
        start = time.time()
        then, got = self.many(40)
        self.assertIsNone(self.judge(then, got)[0])
        self.assertIn('sent', self.judge(then, {**got, 'events': [{'event': 'made', 'with': {'room': {'ref': 'q0'}}}]})[0])
        then, got = self.many(40, **{'5': {'size': 9}})
        self.assertIn('size is 9, must be 2', self.judge(then, got)[0])
        then, got = self.many(40, **{'5': {'next': None}})
        self.assertIsNotNone(self.judge(then, got)[0])
        self.assertLess(time.time() - start, 20)

    def test_new_things_that_are_alike(self):
        """only what is sent tells them apart"""
        then = {'accepted': True, 'after': {'Room': {f'·{i}': {'size': 1} for i in range(12)}}, 'new': [f'·{i}' for i in range(12)], 'events': []}
        got = {'state': {'Room': {**self.GIVEN['Room'], **{f'q{i}': {'size': 1} for i in range(12)}}}, 'events': []}
        self.assertIsNone(self.judge(then, got)[0])
        then['events'], got['events'] = ([{'event': 'made', 'with': {'room': {'ref': i}}}] for i in ('·2', 'q1'))
        self.assertIsNone(self.judge(then, got)[0])
        then['events'], got['events'] = ([{'event': 'made', 'with': {'room': {'ref': f'{s}{i}'}}} for i in range(12)] for s in ('·', 'q'))
        self.assertIsNone(self.judge(then, {**got, 'events': got['events'][::-1]})[0])
        start = time.time()
        self.assertIn('sent', self.judge(then, {**got, 'events': got['events'][:11] + got['events'][:1]})[0])      # one is told twice, one never
        self.assertLess(time.time() - start, 20)


if __name__ == '__main__':
    unittest.main()
