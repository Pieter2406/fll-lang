#!/usr/bin/env python3
"""`fll tidy` lays a spec out in one way and changes nothing that it says (F9 in self/fll.fll). Run: python3 test_tidy.py"""
import glob, os, re, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import fllc, grammar, tidy
from fll import cli

START = cli.START.format(name='Rooms', file='rooms.fll')
UNTIDY = '''# a remark at the top

context Rooms
uses Kernel.Templates
glossary
\tRoom: a room, <= 20 people * or so.
\t\tname text,   seats count
commands
  # makes one
  add_room(new Room id,
      name, seats)
     requires seats >= 1 and seats != 3 else "x" [A0]
     then create Room id with name, seats [A1]   # why



  fill(known room,
    seats)   # more
      refuses seats * 2 > room.seats * 3
           and name_of(room) = "a <= b" as full [B1 integrity]
      then room.seats becomes seats [B2]
invariants
      I1 integrity every Room r: r.seats >= 0
             or r.seats < 0
'''.replace('else "x"', 'else no_seats').replace(' and name_of(room) = "a <= b"', ' and room.name = "a <= b"')
TIDY = '''# a remark at the top

context Rooms
uses Kernel.Templates

glossary
  Room: a room, <= 20 people * or so.
    name text,   seats count

commands
  # makes one
  add_room(new Room id,
      name, seats)
    requires seats ≥ 1 and seats ≠ 3 else no_seats                           [A0]
    then create Room id with name, seats                                     [A1]  # why

  fill(known room,
    seats)   # more
    refuses seats × 2 > room.seats × 3
         and room.name = "a <= b" as full                                    [B1 integrity]
    then room.seats becomes seats                                            [B2]

invariants
  I1 integrity every Room r: r.seats ≥ 0
         or r.seats < 0
'''


class Tidy(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, 'a.fll')

    def write(self, text):
        with open(self.path, 'w', encoding='utf-8', newline='') as f:
            f.write(text)

    def text(self):
        with open(self.path, encoding='utf-8', newline='') as f:
            return f.read()

    def run_it(self, *more):
        r = subprocess.run([sys.executable, '-m', 'fll', 'tidy', *more, 'a.fll'], capture_output=True, text=True, cwd=self.dir.name, env={**os.environ, 'PYTHONPATH': ROOT})
        self.assertEqual(r.stderr, '')
        return r.returncode, r.stdout

    def test_a_tab_inside_a_quoted_text_stays(self):
        spec = START.replace('requires people ≤ room.seats', 'requires\tpeople ≤ room.seats and room.name ≠ "a\tb"').replace('\ninvariants', '\t# more\there\n\ninvariants')
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'a.fll')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(spec)
            said, code = tidy.put_straight(path)
            with open(path, encoding='utf-8') as f:
                got = f.read()
        self.assertEqual(code, 0, said)
        self.assertIn('"a\tb"', got)
        self.assertEqual(got.count('\t'), 1)                           # everywhere else they are spaces

    def test_one_look(self):
        self.maxDiff = None
        self.write(UNTIDY)
        self.assertEqual(self.run_it('--look'), (1, '! a.fll can be laid out more neatly: `fll tidy a.fll`\n'))
        self.assertEqual(self.text(), UNTIDY)                       # looking changes nothing
        code, said = self.run_it()
        self.assertEqual(code, 0)
        self.assertIn('✓ a.fll is neat now', said)
        self.assertIn('it says the same', said)
        self.assertEqual(self.text(), TIDY)
        self.assertEqual(self.run_it(), (0, '✓ a.fll is neat\n'))

    def test_the_first_spec_and_the_example_are_neat(self):
        self.assertEqual(tidy.tidy(START), START)
        with open(os.path.join(ROOT, 'examples', 'docking.fll'), encoding='utf-8') as f:
            text = f.read()
        self.assertEqual(tidy.tidy(text), text)

    def test_every_spec_here_says_the_same_and_keeps_its_remarks(self):
        tried = 0
        for path in sorted(glob.glob(os.path.join(ROOT, '**', '*.fll'), recursive=True)):
            with open(path, encoding='utf-8') as f:
                text = f.read()
            if fllc.is_old(text) or grammar.check(text) or len(text) > 60000:       # the largest is one spec of 300 KB: left out for time
                continue
            with self.subTest(os.path.relpath(path, ROOT)):
                new = tidy.tidy(text)
                self.assertEqual(tidy.says(new, path), tidy.says(text, path))
                self.assertEqual(tidy.tidy(new), new)
                self.assertEqual(sorted(re.sub(r'\s', '', l) for l in new.replace('≤', '<=').replace('≥', '>=').replace('≠', '!=').replace('×', '*').replace('÷', '/').split('\n') if l.strip()),
                                 sorted(re.sub(r'\s', '', l) for l in text.replace('≤', '<=').replace('≥', '>=').replace('≠', '!=').replace('×', '*').replace('÷', '/').split('\n') if l.strip()))
                tried += 1
        self.assertGreater(tried, 3)

    def test_a_file_it_cannot_be_sure_of_stays_as_it_is(self):
        for text, says in ((START.replace('people ≤', 'people =='), 'line 17 is not written as FLL'), ('', 'no spec'), ('increment A for story "b", based on 000000000000\n', '✗')):
            with self.subTest(says):
                self.write(text)
                code, said = self.run_it()
                self.assertEqual(code, 1)
                self.assertIn(says, said)
                self.assertEqual(self.text(), text)

    def test_what_it_says_is_compared(self):
        """a fault in the laying out itself never reaches the file"""
        self.write(UNTIDY)
        was, tidy.signs = tidy.signs, lambda section, code: code.replace('>=', '>')
        try:
            said, end = tidy.put_straight(self.path)
        finally:
            tidy.signs = was
        self.assertEqual(end, 1)
        self.assertIn('stays as it is', said)
        self.assertEqual(self.text(), UNTIDY)

    def test_lines_that_end_as_on_windows(self):
        self.write(START.replace('\n', '\r\n'))
        self.assertEqual(self.run_it()[0], 0)
        self.assertEqual(self.text(), START)

    def test_an_invisible_mark_before_the_first_word(self):
        self.write('\ufeff' + START)
        with self.assertRaises(fllc.SpecError) as e:
            fllc.Spec(self.text())
        self.assertIn('an invisible mark (a BOM)', str(e.exception))
        self.assertIn('`fll tidy`', str(e.exception))
        self.assertEqual(self.run_it()[0], 0)
        self.assertEqual(self.text(), START)

    def test_a_tab_is_told_with_the_tool_that_mends_it(self):
        got = [m for _, code, m in fllc.Spec(START.replace('    requires people', '\trequires people')).findings if code == 'SY']
        self.assertIn('`fll tidy`', got[0])


if __name__ == '__main__':
    unittest.main()
