#!/usr/bin/env python3
"""A "proved" never lies. With FLL_CROSS=1 the checker tries every proof (P3) against worlds of 2 and 3 things of each kind,
in which every count and sum is added up for real; a case found there against a proof is a fault in the checker (X0).
Here: the cross-check has teeth, and specs bent on purpose (a rule dropped, a comparison turned) or damaged at random
give no X0. Run: python3 test_cross.py (about a minute)
A longer run: python3 test_cross.py 40   (40 damaged copies per seed instead of 6)

  FLL_CROSS=1 python3 fllc.py spec.fll        the same on one spec
"""
import multiprocessing, os, random, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ['FLL_CROSS'] = '1'
import z3
import fllc, test_totals
from test_robust import damage

KEPT = """context T
glossary
  Msg: a message.
    n count, heavy count
  Button: a button of a message.
    message Msg, gone yes/no, weight count
settings
  top 2
commands
  add_msg(id)
  add_button(id, msg, weight)
  drop(button)
  move(button, msg)
  drop_all(msg)
  add_msg
    apply Unique(Msg)
  add_msg
    then create Msg id with n = 0, heavy = 0  [M1]
  add_button
    apply Unique(Button)
  add_button
    apply Exists(Msg)
  add_button
    refuses count of (Button b: b.message = msg and not b.gone) ≥ top as full  [R1]
  add_button
    then create Button id with message = msg, gone = no, weight; msg.n becomes msg.n + 1;
        msg.heavy becomes msg.heavy + weight  [R2]
  drop
    apply Exists(Button)
  drop
    refuses button.gone as gone  [D0]
  drop
    then button.gone becomes yes; button.message.n becomes button.message.n - 1;
        button.message.heavy becomes button.message.heavy - button.weight  [D1]
  move
    apply Exists(Button)
  move
    apply Exists(Msg)
  move
    refuses button.gone or button.message = msg as gone  [V0]
  move
    refuses count of (Button b: b.message = msg and not b.gone) ≥ top as full  [V1]
  move
    then button.message becomes msg; msg.n becomes msg.n + 1; button.message.n becomes button.message.n - 1;
        msg.heavy becomes msg.heavy + button.weight; button.message.heavy becomes button.message.heavy - button.weight  [V2]
  drop_all
    apply Exists(Msg)
  drop_all
    then for every Button b with b.message = msg: b.gone becomes yes; msg.n becomes 0; msg.heavy becomes 0  [A1]
invariants
  I1 functional every Msg m: m.n = count of (Button b: b.message = m and not b.gone)
  I2 functional every Msg m: count of (Button b: b.message = m and not b.gone) ≤ top
  I3 functional every Msg m: m.heavy = sum of b.weight over (Button b: b.message = m and not b.gone)
  I4 functional no Button b: b.message.n = 0 and not b.gone
"""
SPECS = {'limits': test_totals.SPEC.format(add=test_totals.ADD, move=test_totals.MOVE), 'kept': KEPT}


TURNS = [('≥', '>'), ('≤', '<'), ('>', '≥'), ('<', '≤'), ('≥', '≤'), ('+ 1', '- 1'), ('- 1', '+ 1'), ('+ 1', '+ 2'), ('not ', ''),
         ('= yes', '= no'), ('= no', '= yes'), ('becomes yes', 'becomes no'), ('becomes no', 'becomes yes'), (' and ', ' or '),
         ('= 0', '= 1'), ('becomes 0', 'becomes 1'), ('b.message = msg', 'b.message ≠ msg'), ('button.weight', '1'),
         ('+ weight', '+ 1')]
RULE_LINE = re.compile(r'    (refuses|requires|then) ')


def bend(text, rnd):
    """a spec that says something else: a rule or an effect dropped, a comparison or a number turned"""
    lines = text.split('\n')
    start = next(i for i, l in enumerate(lines) if l.strip() == 'commands')
    op = rnd.randrange(4)
    if op == 0:                                                 # a rule gone (the line that names its command may stay)
        k = rnd.choice([i for i in range(start + 1, len(lines)) if RULE_LINE.match(lines[i])])
        del lines[k]
        while k < len(lines) and lines[k].startswith('     '):
            del lines[k]
    elif op == 1:                                               # one effect of several gone
        ks = [i for i in range(start + 1, len(lines)) if ';' in lines[i]]
        if ks:
            k = rnd.choice(ks)
            body, sep, tail = lines[k].rpartition('  [')        # the id at the end of the rule stays
            body, tail = (body, sep + tail) if sep and tail.endswith(']') else (lines[k], '')
            parts = body.split(';')
            del parts[rnd.choice([i for i in range(1, len(parts)) if parts[i].strip()] or [len(parts) - 1])]
            lines[k] = ';'.join(parts) + tail
    else:                                                       # a word turned
        for _ in range(20):
            a, b = rnd.choice(TURNS)
            ks = [i for i in range(start + 1, len(lines)) if a in lines[i]]
            if ks:
                k = rnd.choice(ks)
                lines[k] = lines[k].replace(a, b, 1)
                break
    return '\n'.join(lines)


def faults(job):
    """X0 findings and crashes in n damaged copies of a spec"""
    name, seed, n = job
    rnd, out = random.Random(seed), []
    for _ in range(n):
        t = bend(SPECS[name], rnd) if rnd.random() < 0.7 else damage(SPECS[name], rnd)
        try:
            s = fllc.check_text(t)
            out += [f'{name}: {m[:300]}\n{t}' for level, c, m in s.findings if c == 'X0']
        except fllc.SpecError:
            pass
        except Exception as e:
            out.append(f'{name}: {type(e).__name__}: {e}'[:200] + '\n' + t)
    return out


class Cross(unittest.TestCase):
    def test_the_clean_specs(self):
        for name, text in SPECS.items():
            s = fllc.check_text(text)
            self.assertFalse([f for f in s.findings if f[1] == 'X0'], name)
            if name == 'kept':
                self.assertFalse([f for f in s.findings if f[0] in ('error', 'warn')], name)

    def test_it_has_teeth(self):
        """a checker that thinks an invariant looks at nothing "proves" every one of them; the cross-check says so"""
        real = fllc.Checker.reads
        fllc.Checker.reads = lambda self, e: set()
        try:
            s = fllc.check_text(test_totals.SPEC.format(add='', move=test_totals.MOVE))
        finally:
            fllc.Checker.reads = real
        hits = [m for level, c, m in s.findings if c == 'X0']
        self.assertTrue(any(m.startswith('I1 is "proved" for add_button, but a small case breaks it') for m in hits), hits)
        self.assertTrue(any(m.startswith('I3 is "proved" for add_button') for m in hits), hits)

    def test_it_has_teeth_for_counts(self):
        """a checker that also believes a count never changes: caught where its belief is tried against the real numbers,
        although the small case that is looked for first hides the wrong proof"""
        real = fllc.Checker.link

        def wrong(self, eff, changes, things=None):
            out = real(self, eff, changes, things)
            for d in self.w.totals.values():
                a, b = self.w.total_fn(d, 'post'), self.w.total_fn(d, 'pre')
                same = a(*d['args']) == b(*d['args']) if d['args'] else a() == b()
                out.append(z3.ForAll(d['args'], same) if d['args'] and things is None else same)
            return out
        fllc.Checker.link = wrong
        try:
            s = fllc.check_text(SPECS['limits'])
        finally:
            fllc.Checker.link = real
        hits = [m for level, c, m in s.findings if c == 'X0']
        self.assertTrue(any(m.startswith('add_button: what the checker believes') for m in hits), hits)
        self.assertFalse(any(m.startswith('add_msg:') for m in hits), hits)      # add_msg changes no count: no alarm there

    def test_it_says_how_much_it_checked(self):
        s = fllc.check_text(SPECS['kept'])
        self.assertRegex(next(m for level, c, m in s.findings if c == 'X1'), r'cross-check: \d+ proofs, .* in 0 worlds')

    def test_damaged_specs(self):
        jobs = [(name, seed, N) for name in SPECS for seed in range(2)]
        with multiprocessing.Pool(4) as pool:
            found = [f for fs in pool.map(faults, jobs) for f in fs]
        self.assertFalse(found, '\n\n'.join(found[:3]))


N = 6
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        N = int(sys.argv.pop(1))
    unittest.main()
