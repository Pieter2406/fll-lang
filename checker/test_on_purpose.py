#!/usr/bin/env python3
"""A story says what the product does not do, on purpose (F21 in self/fll.fll): an axiom that begins with `Not:`. Run: python3 test_on_purpose.py"""
import json, os, re, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SPEC = '''context Lending

glossary
  Member is a Person: whoever has a card.
    since date
  Book: something to lend.
    title text
  Shelf: where books stand.
    name text
  Loan: a book that somebody has.
    book Book, member Member, status out | back, due date

commands
  lend(new Loan id, known book, due) by Member
    refuses some Loan l: l.book = book and l.status is out as taken  [R1]
    then create Loan id with book, member = actor, status = out, due  [R2]

  bring(known loan)
    then loan.status becomes back  [R3]

  name(known shelf, name) by Member
    then shelf.name becomes name  [R4]

axioms
  A1 functional A loan is easy to find. about Loan
  N1 functional Not: a Loan does not come back by itself when it is late, and nobody
    gets a message about it. about Loan
  N2 functional Not: a Shelf has no limit on how many books it holds. about Shelf
  N3 functional Not: there is no page for visitors.
'''
KEEP = '''increment KEEP-1 for story "Keep a book longer", based on BASE
  add command extend(known loan, due) by Member
  add rule to extend: then loan.due becomes due  [K1]
  add axiom N4 functional Not: nobody else is told that it is kept longer. about Loan
  add axiom A2 functional The new day is easy to read. about Loan
'''
CASE = {'says': 'nobody was told', 'given': {'Book': {'b': {'title': 'x'}}, 'Loan': {'l': {'book': {'ref': 'b'}, 'member': 'ann', 'status': 'out', 'due': '2026-12-01'}}},
        'now': '2026-12-31 10:00', 'actor': 'ann', 'when': {'command': 'remind', 'inputs': {'loan': {'ref': 'l'}}}, 'expected': {'accepted': True}}
CHAPTER = 'What it does not do, on purpose'


class OnPurpose(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.TemporaryDirectory()
        cls.addClassCleanup(d.cleanup)
        cls.dir = d.name
        cls.write('app.fll', SPEC)
        base = subprocess.run([sys.executable, os.path.join(HERE, 'increments.py'), 'hash', 'app.fll'], capture_output=True, text=True, cwd=cls.dir).stdout.split()[-1]
        cls.write('KEEP-1.fli', KEEP.replace('BASE', base))
        cls.write('GONE-1.fli', KEEP.replace('BASE', base).replace('KEEP-1', 'GONE-1').replace('  add axiom N4', '  retire N1\n  add axiom N4'))
        cls.write('bug.json', json.dumps(CASE))

    @classmethod
    def write(cls, name, text):
        with open(os.path.join(cls.dir, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def run_it(self, tool, *args):
        r = subprocess.run([sys.executable, os.path.join(ROOT, tool), 'app.fll', *args], capture_output=True, text=True, cwd=self.dir)
        self.assertNotIn('Traceback', r.stderr)
        return r.stdout + r.stderr

    def chapter(self, text, title):
        """the lines under a title, on one line"""
        got = re.search(rf'(?ms)^## {re.escape(title)}\n(.*?)(?=^## |^Behind a line|\Z)', text)
        return ' '.join(got[1].split()) if got else ''

    def test_the_spec_is_right(self):
        self.assertRegex(self.run_it('checker/fllc.py'), r' 0 errors')

    def test_a_reader_sees_it_in_a_chapter_of_its_own(self):
        said = self.run_it('checker/english.py')
        mine = self.chapter(said, CHAPTER)
        for line in ('- A Loan does not come back by itself when it is late, and nobody gets a message about it.', '- A Shelf has no limit', '- There is no page for visitors. (N3'):
            self.assertIn(line, mine)
        self.assertNotIn('easy to find', mine)
        self.assertIn('easy to find', self.chapter(said, 'What else counts'))
        self.assertNotIn('visitors', self.chapter(said, 'What else counts'))

    def test_a_spec_without_one_has_no_such_chapter(self):
        self.write('plain.fll', re.sub(r'(?ms)^  N1.*', '', SPEC))
        r = subprocess.run([sys.executable, os.path.join(HERE, 'english.py'), 'plain.fll'], capture_output=True, text=True, cwd=self.dir)
        self.assertEqual((r.returncode, CHAPTER in r.stdout), (0, False))

    def test_the_reading_of_a_story_tells_it(self):
        self.assertIn('- New: Nobody else is told that it is kept longer.', self.chapter(self.run_it('checker/english.py', 'KEEP-1.fli'), CHAPTER))
        self.assertIn('- Gone: A Loan does not come back by itself', self.chapter(self.run_it('checker/english.py', 'GONE-1.fli'), CHAPTER))

    def test_the_questions_say_what_was_decided_before(self):
        said = ' '.join(self.run_it('checker/unsaid.py', 'KEEP-1.fli').split())
        before, _, sentences = said.partition('Said in a sentence only (1)')
        self.assertIn('Decided before: the product does not do this, on purpose.', before)
        self.assertIn('N1: a Loan does not come back by itself when it is late, and nobody gets a message about it.', before)
        self.assertIn('N3: there is no page for visitors.', before)        # about nothing that the spec has a word for: always told
        self.assertNotIn('N2', said)                                       # the story touches no shelf
        self.assertNotIn('N4', said)                                       # the story says it itself: it was not forgotten
        self.assertIn('A2 (new)', sentences)
        self.assertIn('add axiom <id> <rank> Not: <what the product does not do>', said)

    def test_what_the_story_takes_away_is_not_told(self):
        got = json.loads(self.run_it('checker/unsaid.py', 'GONE-1.fli', '--json'))
        self.assertEqual([x['id'] for x in got['on_purpose']], ['N3'])

    def test_the_page_for_who_approves_shows_it(self):
        self.run_it('checker/storypage.py', 'KEEP-1.fli', '--minutes', '10')
        with open(os.path.join(self.dir, 'KEEP-1.html'), encoding='utf-8') as f:
            seen = ' '.join(re.sub(r'<[^>]*>', ' ', f.read()).split())
        self.assertRegex(seen, r'Decided before: it does not do this, on purpose .* a Loan does not come back by itself')

    def test_a_bug_that_was_decided(self):
        said = ' '.join(self.run_it('apptest/bug.py', 'bug.json').split())
        self.assertIn('Nobody ever said what must happen here', said)
        self.assertIn('N1: a Loan does not come back by itself', said)
        self.assertIn('there is nothing to mend', said)
        self.assertNotIn('N2', said)


if __name__ == '__main__':
    unittest.main()
