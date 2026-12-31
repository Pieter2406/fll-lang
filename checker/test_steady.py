#!/usr/bin/env python3
"""The same file gives the same answer: every question that goes to the solver is the same one in every run, so no proof hangs on chance.
Run: python3 test_steady.py (a minute)"""
import os, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.join(HERE, '..', 'examples')

ASKED = """
import hashlib, sys
sys.path.insert(0, sys.argv[1])
import z3
check, seen = z3.Solver.check, hashlib.sha256()
def asked(self, *a):
    seen.update((self.sexpr() + ' '.join(map(str, a))).encode())
    return check(self, *a)
z3.Solver.check = asked
import fllc, optimize, story
from core import patience
patience.spread = lambda what, play, jobs, *a, **k: [play(j) for j in jobs]          # (a worker of its own keeps its own count)
if len(sys.argv) == 3:
    s, ck = fllc.check_text(fllc.read_spec(sys.argv[2]), path=sys.argv[2], keep=True)
    optimize.forgotten(ck)
    print(s.findings)
else:
    old, new, path, _ = story.versions(sys.argv[2:])
    print(story.story(old, new, path, tests=False))
print(seen.hexdigest())
"""


class Steady(unittest.TestCase):
    def asked(self, *files):
        """what two runs ask and answer: Python orders a set otherwise in each"""
        runs = [subprocess.Popen([sys.executable, '-c', ASKED, HERE, *files], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                 env={**os.environ, 'PYTHONHASHSEED': seed}) for seed in '12']
        said = [r.communicate() for r in runs]
        self.assertEqual([r.returncode for r in runs], [0, 0], said)
        return [out for out, _ in said]

    def test_a_spec(self):
        for name in ('docking', 'room-booking', 'leave', 'screen-parts'):
            with self.subTest(name):
                one, two = self.asked(os.path.join(EXAMPLES, name + '.fll'))
                self.assertGreater(len(one), 200)
                self.assertEqual(one, two)

    def test_a_story(self):
        one, two = self.asked(os.path.join(EXAMPLES, 'docking.fll'), os.path.join(EXAMPLES, 'docking.DOCK-7.fli'))
        self.assertGreater(len(one), 200)
        self.assertEqual(one, two)

    def test_the_tests_of_a_story(self):
        """as somebody runs it, with its workers: which worker was free first has no say in what is written"""
        with tempfile.TemporaryDirectory() as d:
            story = os.path.join(d, 'R-1.fli')
            with open(story, 'w', encoding='utf-8') as f:
                f.write('increment R-1 for story "A booking has a colour", based on 000000000000\n  add field to Booking: colour red | blue | green\n')
            runs = [subprocess.Popen([sys.executable, os.path.join(HERE, 'story.py'), os.path.join(EXAMPLES, 'room-booking.fll'), story, '-o', os.path.join(d, seed)],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env={**os.environ, 'PYTHONHASHSEED': seed}) for seed in '123']
            said = [r.communicate() for r in runs]
            self.assertEqual([r.returncode for r in runs], [0, 0, 0], said)
            written = []
            for seed in '123':
                for name in ('tests.json', 'story.json'):
                    with open(os.path.join(d, seed, name), encoding='utf-8') as f:
                        written.append(f.read())
        self.assertGreater(len(written[0]), 1000)
        self.assertEqual(written[:2], written[2:4])
        self.assertEqual(written[:2], written[4:])


if __name__ == '__main__':
    unittest.main()
