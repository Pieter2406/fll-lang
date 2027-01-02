#!/usr/bin/env python3
"""answers.py: every question of an interview has an answer and a place in the spec, and what nobody was asked is named.
Run: python3 test_answers.py"""
import json, os, re, subprocess, sys, tempfile, unittest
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

    def test_what_was_meant(self):
        """the spec has it, and only by another name"""
        for new, hint in (('too_many', 'it is a reason to refuse. Name the rule that gives it, R'), ('is_Member', 'Do you mean Member?'), ('Loan.statsu', 'Do you mean Loan.status?'), ('zzz', 'What can stand there: an id, a setting')):
            code, got = self.but('Loan.status', new)
            self.assertEqual(code, 1)
            self.assertIn(hint, got)

    def test_numbers(self):
        code, got = self.but('Q3 How', 'Q2 How')
        self.assertEqual(code, 1)
        self.assertIn('✗ Q2 is there twice', got)
        self.assertIn('✗ missing: Q3 ', got)

    def beside(self, files, *args):
        """answers.py on the first of these files, which lie in one folder"""
        with tempfile.TemporaryDirectory() as d:
            for name, text in files.items():
                os.makedirs(os.path.dirname(os.path.join(d, name)) or d, exist_ok=True)
                with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                    f.write(text)
            got = [subprocess.run([sys.executable, os.path.join(HERE, 'answers.py'), os.path.join(d, n)], capture_output=True, text=True).stdout for n in files if n.endswith('.fll')]
            return [[x for x in g.split('\n') if x.startswith('✗')] for g in got]

    def far(self, first, skip=(), name='Shelf'):
        """the spec, with its four questions numbered from `first`, without some of them"""
        lines = SPEC.replace('context Shelf', f'context {name}').split('\n')
        for n in (1, 2, 3, 4):
            i = next(i for i, x in enumerate(lines) if x.startswith(f'#   Q{n} '))
            lines[i] = lines[i].replace(f'Q{n} ', f'Q{first + n - 1} ', 1)
            if n in skip:
                lines[i] = '#'
        return '\n'.join(lines)

    def test_numbers_that_run_on_in_another_file(self):
        """one interview, written down in several specs and in stories that are still to come"""
        story = 'increment B-1 for story "x", based on 000000000000\n  # Answers\n  #   Q5 One more? | no | R1\n  #   Q6 And this? | no | R1\n'
        self.assertEqual(self.beside({'a.fll': self.far(1), 'b.fll': self.far(7, name='Other'), 'stories/B-1.fli': story}), [[], []])

    def test_a_number_that_is_nowhere_is_told_once(self):
        got = self.beside({'a.fll': self.far(1), 'b.fll': self.far(9, name='Other'), 'c.fll': self.far(13, name='Third')})
        self.assertEqual(got, [[], ['✗ missing: Q5 to Q8 (a question that was asked stays, also when it no longer matters)'], []], 'in the spec with the first question after it')

    def test_another_interview_hides_nothing(self):
        """each with numbers of its own, from Q1: then a hole in one is not filled by the other"""
        other = self.far(1, name='Other')
        for n, ask in ((1, 'Who?'), (2, 'What?'), (3, 'When?'), (4, 'Where?')):
            other = '\n'.join(re.sub(r'Q\d+ [^|]*', f'Q{n} {ask} ', x) if x.startswith(f'#   Q{n} ') else x for x in other.split('\n'))
        lines = [x for x in SPEC.split('\n') if not x.startswith('#   Q3 ')]
        got = self.beside({'a.fll': '\n'.join(lines), 'b.fll': other})
        self.assertEqual(len(got[0]), 1)
        self.assertIn('missing: Q3 (', got[0][0])

    def test_what_a_later_story_took_away(self):
        """the question stays, and where it led to is gone: that is no mistake of who wrote it down. It is told, with the story"""
        text = SPEC.replace('| R1, I1', '| R1, R9, I1').replace('| A1\n', '| A8, A1\n')
        history = [{'increment': 'B-2', 'story': 'Fewer rules', 'before': 'x', 'after': 'y', 'retired': {'R9': {'section': 'rules'}}}]
        story = 'increment B-1 for story "Other words", based on 000000000000\n  retire A8\n  add axiom A1 functional The app looks calm and shows big covers.\n'
        other = story.replace('B-1', 'C-1').replace('A8', 'R8').replace('The app looks', 'The shop looks')
        with tempfile.TemporaryDirectory() as d:
            for name, said in (('a.fll', text), ('a.history.json', json.dumps(history)), ('B-1.fli', story), ('C-1.fli', other), ('b.fll', text.replace('| R1, R9', '| R8, R1'))):
                with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                    f.write(said)
            got, b = (subprocess.run([sys.executable, os.path.join(HERE, 'answers.py'), os.path.join(d, n)], capture_output=True, text=True) for n in ('a.fll', 'b.fll'))
        self.assertIn('✗ Q2 points to R8, and the spec has no such thing', b.stdout, 'a story of another spec took that away, not this one')
        self.assertEqual(got.returncode, 0, got.stdout + got.stderr)
        self.assertIn('· Q2 led to R9, which story B-2 took away\n', got.stdout)
        self.assertIn('· Q4 led to A8, which story B-1 took away\n', got.stdout)
        self.assertNotIn('✗', got.stdout)

    def told(self, files, name):
        """everything answers.py says of this file, with these beside it"""
        with tempfile.TemporaryDirectory() as d:
            for n, said in files.items():
                os.makedirs(os.path.dirname(os.path.join(d, n)), exist_ok=True)
                with open(os.path.join(d, n), 'w', encoding='utf-8') as f:
                    f.write(said)
            return subprocess.run([sys.executable, os.path.join(HERE, 'answers.py'), os.path.join(d, name)], capture_output=True, text=True).stdout

    def test_what_went_with_its_action(self):
        """a story that takes an action away takes its rules along, and so does one that is taken back"""
        text = SPEC.replace('| R1, I1', '| R1, X7, X8, I1')
        history = [{'increment': 'B-2', 'before': 'x', 'after': 'y', 'retired': {'sweep': {'section': 'commands', 'lines': ['  sweep(known shelf)', '    then emits swept [X7]  # as in [X9]']}}},
                   {'increment': 'B-3', 'before': 'y', 'after': 'z', 'retired': {}, 'source': 'increment B-3 for story "x", based on y\n  add rule to put: refuses shelf is closed as closed [X8 integrity]\n'},
                   {'increment': 'revert B-3', 'before': 'z', 'after': 'y', 'retired': {}}]
        got = self.told({'a.fll': text, 'a.history.json': json.dumps(history)}, 'a.fll')
        self.assertNotIn('✗', got)
        self.assertIn('· Q2 led to X7, which story B-2 took away\n', got)
        self.assertIn('· Q2 led to X8, which went when story B-3 was taken back\n', got)
        history.append({'increment': 'B-3', 'before': 'y', 'after': 'z', 'retired': {}, 'source': history[1]['source']})
        self.assertIn('✗ Q2 points to X8', self.told({'a.fll': text, 'a.history.json': json.dumps(history)}, 'a.fll'), 'it came back, and is not in the spec')

    def test_numbers_in_a_folder_beside(self):
        """the files of one repository, whatever folder they lie in"""
        files = {'.git/HEAD': 'x', 'a/a.fll': self.far(1), 'b/b.fll': self.far(6, name='Other')}
        self.assertEqual([x for x in self.told(files, 'b/b.fll').split('\n') if x.startswith('✗')], ['✗ missing: Q5 (a question that was asked stays, also when it no longer matters)'])
        self.assertNotIn('✗', self.told(files, 'a/a.fll'))

    def test_many_numbers_in_few_words(self):
        code, got = self.play(self.far(40))
        self.assertIn('✗ missing: Q1 to Q39 (', got)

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
