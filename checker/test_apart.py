#!/usr/bin/env python3
"""From MANY commands on, the proofs are made in four processes side by side (core/proofs.py): the same is found, in the same order, with and without
a system that can do that, and nothing of one command is left on the next."""
import multiprocessing, os, re, subprocess, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc
from core import proofs

BOX = '''  Box{n}: a box of the kind {n}.
    size count, state open | shut, kept yes/no fixed
'''
ON = '''  add{n}(new Box{n} id, size, kept)
    requires size > 0 else empty{n}                                   [A{n} integrity]
    then create Box{n} id with size, kept, state open                 [B{n}]
  grow{n}(known box Box{n}, more count)
    requires box.state is open else shut{n}                           [C{n}]
    then box.size becomes box.size {sign} more                        [D{n}]
  shut{n}(known box Box{n})
    requires count of (Box{n} b: b.state is shut) < most else many{n}  [E{n} integrity]
    then box.state becomes shut                                       [F{n}]
'''


def spec(kinds=14, wrong=()):
    """three commands for each kind; for a kind in `wrong`, growing can make a box smaller"""
    return ('context Boxes\nuses Kernel.Templates\n\nglossary\n' + ''.join(BOX.format(n=n) for n in range(kinds)) + '\nsettings\n  most 2\n\ncommands\n'
            + ''.join(ON.format(n=n, sign='-' if n in wrong else '+') for n in range(kinds)) + '\ninvariants\n'
            + ''.join(f'  I{n} integrity every Box{n} b: b.size > 0\n  J{n} integrity count of (Box{n} b: b.state is shut) ≤ most\n' for n in range(kinds)))


def found(text, many=proofs.MANY, lacking=False):
    """what is found, with the case of a counterexample left out: which of many cases it is depends on what the solver did before"""
    with mock.patch.object(proofs, 'MANY', many):
        s, ch = fllc.check_text(text, keep=True, lacking=lacking)
    return [(level, code, re.sub(r'(counterexample with ).*|(relies on ).*', r'\1\2', msg, flags=re.S)) for level, code, msg in s.findings], s, ch


class Apart(unittest.TestCase):
    def setUp(self):
        self.assertGreaterEqual(3 * 14, proofs.MANY)

    def test_the_same_is_found(self):
        for wrong in ((), (0, 5, 13)):
            with self.subTest(wrong):
                text = spec(wrong=wrong)
                (one, s1, c1), (four, s4, c4) = found(text, 10 ** 6), found(text)
                self.assertEqual(one, four)
                self.assertEqual(s1.metrics, s4.metrics)
                self.assertEqual(c1.protected, c4.protected)
                self.assertEqual({m.split()[0] for level, code, m in four if level == 'error' and code == 'P3' and m[0] == 'I'}, {f'I{n}' for n in wrong})

    def test_it_was_apart(self):
        with mock.patch.object(proofs, 'spread', side_effect=proofs.spread) as spread:
            found(spec())
            self.assertEqual(spread.call_count, 1)
            found(spec(3))
            self.assertEqual(spread.call_count, 1)

    def test_twice_is_the_same(self):
        with tempfile.NamedTemporaryFile('w', suffix='.fll', encoding='utf-8') as f:
            f.write(spec(wrong=(3,)))
            f.flush()
            one, two = (subprocess.run([sys.executable, fllc.__file__, f.name], capture_output=True, text=True).stdout for _ in range(2))
        self.assertIn('I3 can be broken by grow3: counterexample with', one)
        self.assertEqual(one, two)

    def test_where_a_system_cannot(self):
        text = spec(wrong=(3,))
        four = found(text)[0]
        with mock.patch.object(multiprocessing, 'get_all_start_methods', return_value=['spawn']):
            self.assertEqual(found(text)[0], four)

    def test_a_statement_that_is_missing(self):
        """`fll check` looks for it in what the four processes found too"""
        text = spec(wrong=(3,))
        for many in (10 ** 6, proofs.MANY):
            got, s, ch = found(text, many, lacking=True)
            self.assertEqual([(k.name, inv['id']) for k, inv, *_ in ch.kept_for[1] if inv['id'][0] == 'I'], [('grow3', 'I3')])

    def test_a_command_that_cannot_be_read(self):
        text = spec().replace('then box.state becomes shut                                       [F7]', 'then box.state becomes gone                                       [F7]')
        one, four = found(text, 10 ** 6)[0], found(text)[0]
        self.assertEqual(sorted(one), sorted(four))
        self.assertTrue(any(code == 'T4' for _, code, _ in four))


if __name__ == '__main__':
    unittest.main()
