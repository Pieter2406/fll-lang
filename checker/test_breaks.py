#!/usr/bin/env python3
"""loop/breaks.py: small mistakes in the code of a product, and which of them its tests catch. Run: python3 checker/test_breaks.py"""
import os, shutil, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'loop')]
import breaks


class Mistakes(unittest.TestCase):
    def said(self, code):
        """what is wrong, and the line it is in, as it then reads"""
        got = breaks.mistakes(code)
        self.assertEqual(len({bent for *_, bent in got}), len(got))
        return [(what, ' '.join(bent.split('\n')[line - 1].split())) for line, what, bent in got]

    def test_a_side_forgotten(self):
        self.assertEqual(self.said('if (a && (b || c(d, e))) return [1]'), [
            ('without (b || c(d, e))', 'if (a) return [1]'), ('without a', 'if ( (b || c(d, e))) return [1]'),
            ('without c(d, e)', 'if (a && (b)) return [1]'), ('without b', 'if (a && ( c(d, e))) return [1]')])

    def test_where_a_side_ends(self):
        for code, want in (('const x = a && b;', ['const x = a;', 'const x = b;']), ('return a?.k && b ? c : d', ['return a?.k ? c : d', 'return b ? c : d']),
                           ('f((x) => x.p && x.q, y)', ['f((x) => x.p, y)', 'f((x) => x.q, y)']), ('let y = {k: a.b === c && d}', ['let y = {k: a.b === c}', 'let y = {k: d}']),
                           ('returned && b', ['returned', 'b']), ('return a&&b', ['return a', 'return b']), ('{\na.b = 1;\na && b()\n}', ['a', 'b()']), ('go()\nx = a && b || c;\ngo()', ['x = a || c;', 'x = b || c;', 'x = a && b;', 'x = c;'])):
            self.assertEqual([line for _, line in self.said(code)], want, code)

        self.assertEqual([bent.split() for *_, bent in breaks.mistakes('return a\n  && b\n  || c')],            # over more than one line
                         [['return', 'a', '||', 'c'], ['return', 'b', '||', 'c'], ['return', 'a', '&&', 'b'], ['return', 'c']])

    def test_one_off(self):
        self.assertEqual(self.said('ok = a <= b\nno = c > d'), [('< for <= in ok = a <= b', 'ok = a < b'), ('>= for > in no = c > d', 'no = c >= d')])
        self.assertEqual(self.said('f = (x) => x === y << 2'), [])

    def test_not_in_a_text_or_a_comment(self):
        self.assertEqual(self.said('''// a && b\nx = 'c && d' + "e < \\" f" + `g || h` /* i\n> j */'''), [])
        self.assertEqual(self.said("/* two\nlines */ x = a && ';' + b"), [("without ';' + b", 'lines */ x = a'), ('without a', "lines */ x = ';' + b")])


@unittest.skipUnless(shutil.which('node'), 'node is not installed here')
class Measure(unittest.TestCase):
    CODE = 'export default (world, inputs) => {\n  return inputs.a == null || inputs.a !== null && inputs.a > 3 ? ["much"] : []\n}\n'
    TEST = lambda a, then: {'id': f'a{a}', 'about': '', 'given': {}, 'now': 0, 'actor': 'p', 'settings': {}, 'when': {'command': 'look', 'inputs': {'a': a}}, 'then': then}

    def measure(self, *sets):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(os.path.join(d, 'commands'))
            with open(os.path.join(d, 'commands', 'look.mjs'), 'w') as f:
                f.write(self.CODE)
            return breaks.measure(d, *sets)

    def test_which_tests_catch_it(self):
        T = Measure.TEST
        few, more = [T(9, {'rejected': ['much']}), {**T(1, {'after': {}}), 'when': {'command': 'other'}}], [T(9, {'rejected': ['much']}), T(3, {'after': {}}), T(None, {'rejected': ['much']})]
        got = {g['what']: g['failed'] for g in self.measure(few, more)}
        self.assertEqual(got, {
            'without inputs.a !== null && inputs.a > 3': [1, 1], 'without inputs.a == null': [0, 1], 'without inputs.a > 3': [0, 1],
            'without inputs.a !== null': [0, 0], '>= for > in return inputs.a == null || inputs.a !== null && inputs.a > 3 ? ["much"] : []': [0, 1]})
        self.assertEqual({(g['command'], g['line']) for g in self.measure(few)}, {('look', 2)})

    def test_code_that_fails_as_it_is(self):
        with self.assertRaisesRegex(SystemExit, 'look.mjs fails its tests as it is'):
            self.measure([Measure.TEST(9, {'after': {}})])


if __name__ == '__main__':
    unittest.main()
