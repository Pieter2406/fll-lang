#!/usr/bin/env python3
"""missing.py: what a new spec leaves out of the old app, and the line of fllc.py about what is not proved.
Run: python3 test_missing.py"""
import json, os, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import grammar, missing
from core.plain import leans

OLD = """context Shop.Shelf
uses Kernel.Person, Kernel.Templates

glossary
  Member is a Person: someone who lives here.
    p is a Member means p in home
  Product: something in the cupboard.
    name text, stock count
  Barcode: a code on a pack.
    code text fixed, product Product fixed

settings
  home [ann, ben]

commands
  add_product(new Product id, name) by Member
    refuses name is empty as no_name                                               [P1a]
    then create Product id with name, stock = 0                                    [P1b]

  scan(new Barcode id, known product, code text) by Member
    refuses some Barcode b: b.code = code as scanned_before                        [B1a]  # B-1: a barcode belongs to one product
    then create Barcode id with code, product                                      [B1b]

axioms
  P2 functional A product that runs out is proposed for the groceries, never added.
  R1 functional A receipt from the supermarket fills the stock; its total must match.

queries
  shelf() gives every Product p with p.stock > 0
"""
NEW = """context Home
uses Kernel.Person, Kernel.Templates
# Barcodes and receipts: a comment says nothing.
# Answers
#   Q1 And the barcodes?   | assumed: as today    | V2
#   Q2 And the receipts?   | open                 |
#   Q3 Who may add?        | everyone at home     | add_product

glossary
  Member is a Person: someone who lives here.
    p is a Member means p in home
  Product: something at home.
    name text

settings
  home [ann, ben]

commands
  add_product(new Product id, name) by Member
    refuses name is empty as no_name                                               [N1]
    then create Product id with name                                               [N2]

axioms
  V1 business A product that runs out is proposed for the groceries.
  V2 business The home is tidy. Barcodes and receipts are as today.
"""


class Missing(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        os.mkdir(os.path.join(self.dir.name, 'old'))
        self.write('old/shelf.fll', OLD)
        self.write('new.fll', NEW)

    def write(self, name, text):
        with open(os.path.join(self.dir.name, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def read(self, name):
        with open(os.path.join(self.dir.name, name), encoding='utf-8') as f:
            return f.read()

    def run_it(self, *more, tool='missing.py', files=('new.fll', 'old')):
        got = subprocess.run([sys.executable, os.path.join(HERE, tool), *(os.path.join(self.dir.name, f) for f in files), *more],
                             capture_output=True, text=True)
        self.assertNotIn('Traceback', got.stderr)
        return got.returncode, got.stdout + got.stderr

    def data(self):
        return json.loads(self.run_it('--json')[1])

    def test_specs_are_fll(self):
        self.assertEqual((grammar.check(OLD), grammar.check(NEW)), ([], []))

    def test_a_rule_with_its_parts_is_one_point(self):
        self.assertEqual(set(self.data()['points']), {f'Shop.Shelf.{n}' for n in ('P1', 'B1', 'P2', 'R1', 'shelf')})

    def test_what_is_said_and_what_is_not(self):
        pts = {n.split('.')[-1]: p for n, p in self.data()['points'].items()}
        self.assertEqual({n: pts[n]['state'] for n in ('P1', 'P2', 'B1', 'R1')},
                         {'P1': 'look', 'P2': 'look', 'B1': 'not mentioned', 'R1': 'not mentioned'})
        self.assertEqual(pts['P2']['near'], 'V1')

    def test_a_sentence_as_today_a_comment_and_an_answer_say_nothing(self):
        got = self.data()
        self.assertEqual(got['leans'], {'V2': 'Barcodes and receipts are as today.'})
        self.assertIn('barcode', got['points']['Shop.Shelf.B1']['unsaid'])

    def test_open_until_decided(self):
        self.assertEqual(self.run_it()[0], 1)
        self.write('new.old.txt', '# decided\nShop.Shelf.* | kept | all of it\nShop.Shelf.B1 | left out | we never scan\n'
                                  'Shop.Shelf.P2 | said | V1\n')
        code, out = self.run_it('--pin')
        self.assertEqual(code, 0, out)
        self.assertIn('1 said, 3 kept as they are, 1 left out, 0 open', out)               # the longest name wins
        self.assertRegex(self.read('new.old.txt'), r'(?m)^Shop\.Shelf\.P2 \| said \| V1 \| [0-9a-f]{8}$')

    def test_a_change_opens_it_again(self):
        self.write('new.old.txt', 'Shop.Shelf.* | kept | all\nShop.Shelf.P2 | said | V1\n')
        self.assertEqual(self.run_it('--pin')[0], 0)
        self.write('new.fll', NEW.replace('is proposed for the groceries', 'is told once'))
        code, out = self.run_it()
        self.assertEqual(code, 1)
        self.assertIn('Shop.Shelf.P2 was decided about another text', out)
        self.assertIn('1 open', out)
        self.write('new.fll', NEW)
        self.write('old/shelf.fll', OLD.replace('its total must match', 'its total is not read'))
        self.assertIn('Shop.Shelf.* was decided about another text', self.run_it()[1])

    def test_wrong_decisions(self):
        for line, says in {'Shop.Shelf.P9 | kept | x': 'no such rule', 'Shop.Shelf.P2 | said | V9': 'said by V9', 'Shop.Shelf.P2 | said |': 'which statements',
                           'Shop.Shelf.P2 | left out |': 'why?', 'Shop.Shelf.P2 | gone | x': 'is no decision', 'Shop.Shelf.P2': 'is no decision'}.items():
            self.write('new.old.txt', line + '\n')
            code, out = self.run_it()
            self.assertEqual(code, 1)
            self.assertIn(says, out, line)
            self.assertIn('5 open', out, line)

    def test_a_question_that_waits_stays_open(self):
        self.write('new.old.txt', 'Shop.Shelf.* | kept | all\nShop.Shelf.R1 | open | do we scan receipts?\n')
        code, out = self.run_it('--list')
        self.assertEqual(code, 1)
        self.assertIn('asked: do we scan receipts?', out)
        self.assertNotIn('Shop.Shelf.P1', out)

    def test_list_by_name(self):
        out = self.run_it('--list', 'Shop.Shelf.B')[1]
        self.assertIn('a barcode belongs to one product', out)
        self.assertNotIn('Shop.Shelf.R1', out)
        self.assertIn('no rule that starts with Nope', self.run_it('--list', 'Nope')[1])

    def test_files_that_do_not_read(self):
        self.assertIn('✗', self.run_it(files=('new.fll', 'nothing.fll'))[1])
        self.write('bad.fll', 'context X\nrules rules\n')
        self.assertIn('line', self.run_it(files=('bad.fll', 'old'))[1])

    def test_leaning(self):
        for text in ('Orders are as today.', "Whatever today's Shop does, it does too.", 'The rules of today for the night hold.',
                     'It works as it does today, on both phones.', "All other rules of today's Shelf hold.", 'Search is as now.'):
            self.assertTrue(leans(text), text)
        for text in ('Typing stays as quick as today.', "It names today's trip.", 'The rows stay as they are.', 
                     "Afterwards today's Shop is only read.", 'It is shown as today the shop is closed.'):
            self.assertFalse(leans(text), text)

    def test_the_checker_says_what_is_not_proved(self):
        out = self.run_it(tool='fllc.py', files=('new.fll',))[1]
        self.assertIn('  not proved: 2 statements in plain words, of which 1 leans on an old app ("as today"): V2; '
                      'of 3 answers 1 assumed and 1 open\n  = ', out)
        self.write('bare.fll', NEW[:NEW.index('axioms')].replace('# Answers', '#'))
        self.assertNotIn('not proved', self.run_it(tool='fllc.py', files=('bare.fll',))[1])


if __name__ == '__main__':
    unittest.main()
