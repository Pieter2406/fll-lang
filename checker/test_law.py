#!/usr/bin/env python3
"""Is a law carried out, article by article: who proposes, who approves, and when an approval no longer counts. Run: python3 checker/test_law.py"""
import json, os, re, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import law, live
from rulebook.reading import Ask
from test_history import Repo
from test_rules import HOUSE, SHOP

CODE = {'title': 'The box code', 'version': '1', 'for': ['shop'], 'articles': {
    '1': {'title': 'Size', 'text': 'A box is never larger than allowed.'}, '1.1': {'text': 'A box is refused when it is too large.'},
    '2': {'text': 'Every box has a label in Dutch.'}, '3': {'text': 'A ship has a flag.'}}}
ANSWER = """```
1 <- I1: it always holds
1.1 <- B1, B2: refused
1.1 open: nobody tells the customer
2 <- Shop.X1: the label
3 no: there are no ships
```"""


class Law(Repo):
    def setUp(self):
        super().setUp()
        self.law(CODE)
        self.commit('2026-01-01', 'a shop', shop=SHOP.replace('context Shop', '# Box rules\ncontext Shop'), house=HOUSE)

    def law(self, data):
        self.write('BOX.law.json', json.dumps(data))

    def levels(self, when=None):
        return {nr: (at, *told) for nr, (at, told, _) in law.report(self.specs, 'BOX', 'shop', when)[1][0][1].items()}

    def at(self, when=None):
        return [v[0] for v in self.levels(when).values()]

    def propose(self, text=ANSWER):
        return law.propose(self.specs, 'BOX', 'shop', text, 'a model')

    def approve(self, *nrs, by='ann'):
        return law.decide(self.specs, 'BOX', 'shop', nrs, by, True)

    def test_a_proposal_counts_for_nothing(self):
        self.assertEqual(self.at(), ['not looked at'] * 4)
        self.propose()
        self.assertEqual(self.at(), ['not looked at'] * 4)
        self.assertIn('4 of them have a proposal that waits', self.run_it('law.py', 'show', self.specs, 'BOX').stdout)

    def test_the_levels(self):
        self.propose()
        self.approve('1', '1.1', '2', '3')
        self.assertEqual(self.levels(), {'1': ('proved or tested', 'I1'), '1.1': ('in the spec', 'B1, B2', 'open: nobody tells the customer'), '2': ('in the spec', 'X1'),
                                         '3': ('does not apply', 'there are no ships')})
        self.commit('2026-01-02', 'approved')
        live.record(self.specs, 'shop', '2026-01-03')
        self.assertEqual(self.at(), ['live', 'in the spec', 'in the spec', 'does not apply'])
        self.assertEqual(self.at(live.moment('2026-01-02')), ['proved or tested', 'in the spec', 'in the spec', 'does not apply'])
        self.assertIn('1 in the spec', ' '.join(self.run_it('law.py', 'show', self.specs, 'BOX').stdout.split()).replace('2 in', '1 in'))
        self.assertIn('in the spec, partly', self.run_it('law.py', 'show', self.specs, 'BOX').stdout)

    def test_live_is_about_what_was_deployed(self):
        """the spec went on since the last deployment: what is not live yet is not called live"""
        self.propose()
        self.approve('1')
        self.commit('2026-01-02', 'approved')
        live.record(self.specs, 'shop', '2026-01-03')
        self.write('shop.fll', SHOP.replace('I1 functional every Box b: b.size ≤ max_size', 'I1 functional every Box b: not b.size > max_size'))
        self.assertEqual(self.levels()['1'][0], 'look again')
        self.approve('1')
        self.assertEqual(self.levels()['1'][0], 'proved or tested')

    def test_an_approved_example_shows_a_rule(self):
        path = os.path.join(self.specs, 'shop.fll')
        self.assertEqual(self.run_it('examples.py', 'gen', path).returncode, 0)
        self.propose('1.1 <- B1: refused')
        self.approve('1.1')
        self.assertEqual(self.levels()['1.1'][0], 'in the spec')
        src = path[:-4] + '.examples.json'
        with open(src, encoding='utf-8') as f:
            text = f.read()
        with open(src, 'w', encoding='utf-8') as f:
            f.write(re.sub('"proposed"', '"approved"', text))
        self.assertEqual(self.levels()['1.1'][0], 'proved or tested')

    def test_nothing_is_proved_of_a_spec_that_is_wrong(self):
        self.propose()
        self.approve('1')
        self.write('shop.fll', SHOP.replace('refuses size > max_size as too_big  [B1]', 'refuses size > 100 as too_big  [B1]'))
        self.assertEqual(self.levels()['1'][0], 'in the spec')

    def test_another_text_makes_an_approval_void(self):
        self.propose()
        self.approve('1', '1.1', '2', '3')
        other = json.loads(json.dumps(CODE))
        other['version'], other['articles']['3']['text'], other['articles']['2']['text'] = '2', 'A ship or a shop has a flag.', ' Every box  has a label\nin Dutch.'
        self.law(other)
        self.write('shop.fll', SHOP.replace('refuses size > max_size as too_big  [B1]', 'refuses size ≥ max_size as too_big  [B1]  # why').replace('narrow  [B2]', 'narrow  [B2]  # a remark'))
        got = self.levels()
        self.assertEqual(got['1.1'], ('look again', 'B1 says something else since'))
        self.assertEqual(got['3'], ('look again', 'the article has another text since'))
        self.assertEqual(got['2'][0], 'in the spec')                  # other line ends are no other text
        self.write('shop.fll', SHOP.replace('  X1 functional The label on a Box is Dutch.\n', '  X2 functional The label on a Box is Dutch.\n'))
        self.assertEqual(self.levels()['2'], ('look again', 'X1 is gone'))
        with self.assertRaisesRegex(Ask, 'not in Shop any more'):
            self.approve('2')

    def test_a_limit_or_a_meaning_in_a_rule_is_part_of_it(self):
        self.propose('1.1 <- B1, B2: refused')
        self.approve('1.1')
        for a, b, says in (('max_size 5', 'max_size 50', 'B1'), ('wide_from 10', 'wide_from 2', 'B2'), ('s.size > wide_from', 's.size ≥ wide_from', 'B2')):
            self.write('shop.fll', SHOP.replace(a, b))
            self.assertEqual(self.levels()['1.1'], ('look again', f'{says} says something else since'))
        self.write('shop.fll', SHOP.replace('glossary\n', 'glossary\n  Hat: a hat.\n    size count\n'))
        self.assertEqual(self.levels()['1.1'][0], 'in the spec')

    def test_a_person_decides(self):
        self.propose()
        with self.assertRaisesRegex(Ask, 'somebody else has to approve'):
            self.approve('1', by='a model')
        with self.assertRaisesRegex(Ask, 'nothing was proposed for 1=B1'):
            self.approve('1=B1')
        with self.assertRaisesRegex(Ask, 'no article 9'):
            self.approve('1', '9')
        self.assertEqual(self.at(), ['not looked at'] * 4)            # and nothing of it was written
        law.decide(self.specs, 'BOX', 'shop', ['1.1=B2', '3'], 'ann', False)
        self.approve('1.1')
        self.assertEqual(self.levels()['1.1'], ('in the spec', 'B1', 'open: nobody tells the customer'))
        self.assertEqual(self.levels()['3'][0], 'not looked at')
        self.propose('3 open: nothing says it')
        self.approve('3')
        self.assertEqual(self.levels()['3'], ('not in the spec', 'open: nothing says it'))

    def test_two_approvals_that_cannot_both_be_right(self):
        self.propose('3 no: there are no ships\n3 <- X1: the flag')
        self.approve('3')
        self.assertEqual(self.levels()['3'][0], 'look again')

    def test_an_answer_is_taken_whole_or_not_at_all(self):
        for text, says in (('1 <- I1: yes\n9 <- I1: x', 'line 2 .*does not begin with an article'), ('1 <- NOPE: x', 'shop has no rule NOPE'), ('1 <- I1', 'line 1'), ('1 maybe: x', 'line 1'),
                           ('\n', 'is empty'), ('Here you are:\n1 <- I1: x', 'line 1')):
            with self.assertRaisesRegex(Ask, says):
                self.propose(text)
        self.assertFalse(os.path.exists(os.path.join(self.specs, 'shop.meta.json')))

    def test_twice_the_same_and_what_else_stands_there(self):
        self.write('shop.meta.json', json.dumps({'app': {'website': True}, 'relations': [{'from': 'put', 'kind': 'reacts to', 'to': 'House.KEEP'}]}))
        self.assertIn('6 proposals', self.propose())
        self.assertIn('0 proposals', self.propose())
        self.approve('1')
        got = json.load(open(os.path.join(self.specs, 'shop.meta.json'), encoding='utf-8'))
        self.assertEqual((got['app'], got['relations'][0]['to'], len(got['relations'])), ({'website': True}, 'House.KEEP', 7))
        self.assertEqual(self.run_it('rules.py', 'relations', self.specs).returncode, 0)

    def test_the_question_for_an_ai(self):
        text = law.ask(self.specs, 'BOX', 'shop')
        for part in ('### 1.1', 'A box is refused when it is too large.', '- B1: refuses size > max_size as too_big [B1]', '- X1: ', '3.1.3 no: '):
            self.assertIn(part, text)
        self.assertIn('with max_size 5', text)
        self.assertNotIn('KEEP', text)
        with self.assertRaisesRegex(Ask, 'no spec Till; it has Shop'):
            law.ask(self.specs, 'BOX', 'shop', ['Till'])
        self.propose()
        with self.assertRaisesRegex(Ask, 'every article'):
            law.ask(self.specs, 'BOX', 'shop')
        self.approve('1', '1.1', '2', '3')
        self.law({**CODE, 'articles': {**CODE['articles'], '2': {'text': 'Other.'}}})
        text = law.ask(self.specs, 'BOX', 'shop')
        self.assertIn('### 2', text)
        self.assertNotIn('### 1.1', text)

    def test_the_relations_check_knows_the_articles(self):
        self.propose()
        self.law({**CODE, 'articles': {'1': CODE['articles']['1']}})
        got = self.run_it('rules.py', 'relations', self.specs)
        self.assertEqual(got.returncode, 1)
        self.assertIn('BOX has no article 2', got.stdout)

    def test_from_the_command_line(self):
        ask, answer = os.path.join(self.root, 'ask.md'), os.path.join(self.root, 'answer.txt')
        with open(answer, 'w') as f:
            f.write(ANSWER)
        for args in (('ask', self.specs, 'BOX', 'shop', '-o', ask), ('propose', self.specs, 'BOX', 'shop', answer, '--ai', 'a model'), ('approve', self.specs, 'BOX', 'shop', '1', '--by', 'ann'),
                     ('show', self.specs, 'BOX', 'shop', '1', '--at', '2026-01-02')):
            got = self.run_it('law.py', *args)
            self.assertEqual(got.returncode, 0, got.stderr)
        self.assertIn('approved by ann on 20', got.stdout)
        for args, end, says in ((('show', self.specs, 'NOPE'), 1, 'there is BOX'), (('show', self.specs, 'BOX', 'nope'), 1, 'no app nope'), (('show', self.specs, 'BOX', 'shop', '9'), 1, 'no article 9'),
                                (('approve', self.specs, 'BOX', 'shop', '1'), 2, 'law.py show'), ((), 2, 'law.py show'), (('show', 'nope', 'BOX'), 2, 'no such folder')):
            got = self.run_it('law.py', *args)
            self.assertEqual((got.returncode, says in got.stderr), (end, True), got.stderr)


if __name__ == '__main__':
    unittest.main()
