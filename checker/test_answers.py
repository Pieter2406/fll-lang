#!/usr/bin/env python3
"""answers.py: every question of an interview has an answer and a place in the spec, and what nobody was asked is named.
Run: python3 test_answers.py"""
import json, os, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import increments

SPEC = """context Test.Shelf
uses Kernel.Person, Kernel.Templates
# Who has which book.
#
# Answers
#   Q1 Who may lend a book?                 | everyone at home       | Member, home, lend
#   Q2 Can a book be lent twice at once?    | no, first bring it
#      back                                 | R1, I1
#   Q3 How many books may one person have?  | assumed: three         | most, R2, Loan.status
#   Q4 What does it look like?              | calm, big covers       | A1

# a comment that is no question
glossary
  Member is a Person: someone who lives here.
    p is a Member means p in home
  Book: one book of the shelf.
    title text
  Loan: one Book that one Member has at home.
    book Book, by Member, status out | back

settings
  home [ann, ben], most 3

commands
  add_book(new Book id, title) by Member
    then create Book id with title                                                  [B1]

  lend(new Loan id, known book) by Member
    refuses some Loan l: l has same book and l.status is out as already_out         [R1 integrity]
    refuses count of (Loan l: l.by = actor and l.status is out) ≥ most as too_many  [R2 business]
    then create Loan id with book, by = actor, status out                           [R3]

  give_back(known loan) by Member
    requires loan.status is out else already_back                                   [G1]
    then loan.status becomes back                                                   [G2]

invariants
  I1 integrity no two out Loan a, b: a.book = b.book

axioms
  A1 functional The app looks calm and shows big covers.

queries
  shelf() gives every Book
"""
STORY = """increment BOOK-1 for story "Late books", based on {hash}
  # Answers
  #   Q1 When is a book late?     | after 21 days          | late_after
  #   Q2 May a guest lend?        | no longer asked: no    | G1
  add setting late_after 21
  set setting.most to 4, was 3
  retire G1
  add rule to lend: refuses book.title = "" as no_title  [R4]
"""


class Answers(unittest.TestCase):
    def play(self, text, story=None, *more):
        with tempfile.TemporaryDirectory() as d:
            files = [os.path.join(d, 'shelf.fll')]
            with open(files[0], 'w', encoding='utf-8') as f:
                f.write(text)
            if story:
                files.append(os.path.join(d, 'story.fli'))
                with open(files[1], 'w', encoding='utf-8') as f:
                    f.write(story.replace('{hash}', increments.spec_hash(text)))
            got = subprocess.run([sys.executable, os.path.join(HERE, 'answers.py'), *files, *more], capture_output=True, text=True)
            return got.returncode, got.stdout + got.stderr

    def but(self, old, new):
        self.assertIn(old, SPEC)
        return self.play(SPEC.replace(old, new))

    def test_whole(self):
        self.assertEqual(self.play(SPEC), (0, """\
· Q3 was not answered by a person: How many books may one person have? assumed: three
No question led to these. Tell the person, or ask:
  G1: give_back is refused: already_back
  add_book: a command
  give_back: a command
  shelf: a query
= 4 questions: 3 answered, 1 assumed, 0 open; 0 wrong
"""))

    def test_wrapped_line(self):
        code, got = self.play(SPEC, None, '--json')
        self.assertEqual(json.loads(got)['questions'][1], {'q': 2, 'question': 'Can a book be lent twice at once?',
                         'answer': 'no, first bring it back', 'state': 'answered', 'where': ['R1', 'I1']})

    def test_open(self):
        for said in ('open', 'Open', ''):
            code, got = self.but('| calm, big covers       | A1', f'| {said} |')
            self.assertEqual(code, 1)
            self.assertIn('? Q4 is open: What does it look like?\n', got)
            self.assertIn('2 answered, 1 assumed, 1 open; 0 wrong', got)

    def test_no_place(self):
        code, got = self.but('| calm, big covers       | A1', '| calm, big covers       |')
        self.assertEqual(code, 1)
        self.assertIn('✗ Q4 has an answer that no statement says', got)

    def test_place_that_is_not_there(self):
        for old, new in (('| A1\n', '| A9\n'), ('Loan.status', 'Loan.colour')):
            code, got = self.but(old, new)
            self.assertEqual(code, 1)
            self.assertIn(f'points to {new.strip("| " + chr(10))}, and the spec has no such thing', got)

    def test_numbers(self):
        code, got = self.but('Q3 How', 'Q2 How')
        self.assertEqual(code, 1)
        self.assertIn('✗ Q2 is there twice', got)
        self.assertIn('✗ missing: Q3 ', got)

    def test_too_many_parts(self):
        code, got = self.but('| A1\n', '| A1 | A1\n')
        self.assertEqual(code, 1)
        self.assertIn('✗ Q4 has 4 parts, not three', got)

    def test_no_block(self):
        code, got = self.but('# Answers\n', '#\n')
        self.assertEqual(code, 1)
        self.assertIn('✗ there is no Answers block', got)

    def test_a_line_that_is_no_question(self):
        code, got = self.but('#   Q1 Who', '#   Who')
        self.assertEqual(code, 1)
        self.assertIn('is no question', got)

    def test_story(self):
        """its own questions, its own ids, also one that it takes away; what was there before is not asked again"""
        self.assertEqual(self.play(SPEC, STORY), (0, """\
No question led to these. Tell the person, or ask:
  R4: lend is refused: no_title
  most: a setting
= 2 questions: 2 answered, 0 assumed, 0 open; 0 wrong
"""))


if __name__ == '__main__':
    unittest.main()
