#!/usr/bin/env python3
"""The judge of the rules in plain words (judge.py, `fll judge`): what it asks, which answers it takes, and what stays as it was (F31)."""
import json, os, re, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = '''context Letters

glossary
  Person: somebody who works here.
  Letter: a text for somebody.
    words text, sent yes/no

commands
  write(new Letter id, words)
    then create Letter id with words, sent = no                    [W1]
  send(l Letter)
    requires not l.sent else already_sent                          [S1]
    then l.sent becomes yes                                        [S2]

axioms
  X1 business a letter is polite.  about Letter
  X2 mandatory nobody reads a letter of another.  about Letter

queries
  letters() gives every Letter
'''


class Judge(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path, self.beside = os.path.join(t.name, 'letters.fll'), os.path.join(t.name, 'letters.verdicts.json')
        self.write(SPEC)

    def write(self, text, path=None):
        with open(path or self.path, 'w', encoding='utf-8') as f:
            f.write(text)

    def judge(self, *args, given=None, tool='judge'):
        r = subprocess.run([sys.executable, os.path.join(HERE, tool + '.py'), *args], capture_output=True, text=True, input=given)
        self.assertNotIn('fault in FLL', r.stderr)
        return r.returncode, r.stdout + r.stderr

    def asked(self, *more):
        out = self.judge(self.path, *more)[1]
        m = re.search(r'AXIOMS TO JUDGE: (.*)', out)
        return m[1].split(', ') if m else []

    def answer(self, *verdicts, mark=None, judge='other-ai', author='my-ai', more=(), around='{}'):
        """gives the judge's answer: (axiom, answer, grounds) each"""
        mark = mark or re.search(r'"spec": "(\w+)"', self.judge(self.path, '--all')[1])[1]
        text = json.dumps({'spec': mark, 'verdicts': [{'axiom': a, 'answer': b, 'citations': c, 'reason': f'{a} because.', 'case': ''} for a, b, c in verdicts]})
        return self.judge(self.path, '-', '--judge', judge, '--author', author, *more, given=around.replace('{}', text))

    def kept(self):
        if not os.path.exists(self.beside):
            return {}
        with open(self.beside, encoding='utf-8') as f:
            return {v['axiom']: v for v in json.load(f)}

    def check(self):
        return self.judge(self.path, tool='fllc')[1]

    def test_a_rule_of_another_spec_that_changes(self):
        """what another spec asks of this one stands in its file; a judgment leans on it all the same"""
        other = os.path.join(os.path.dirname(self.path), 'platform.fll')
        asks = 'context Platform\n\nobligations\n  O1 mandatory behaviour: a letter is {} by somebody.\n'
        self.write(asks.format('read'), other)
        self.write(SPEC.replace('\nglossary', '\nuses Platform\n\nglossary'))
        self.assertEqual(self.asked(), ['X1', 'X2', 'Platform.O1'])
        self.answer(('X1', 'satisfied', ['W1']), ('X2', 'satisfied', ['W1', 'Platform.O1']), ('Platform.O1', 'satisfied', ['S1']))
        self.assertEqual(self.asked(), [])
        self.write(asks.format('signed'), other)
        self.assertEqual(self.asked(), ['X2', 'Platform.O1'])
        self.assertNotRegex(self.check(), r'O1 judged satisfied')
        self.write(asks.format('read'), other)
        self.assertEqual(self.asked(), [])
        old = os.path.join(os.path.dirname(self.path), 'old.txt')                            # a rewording that changes nothing keeps them (increments.py repin)
        self.write(SPEC.replace('\nglossary', '\nuses Platform\n\nglossary'), old)
        self.write(SPEC.replace('\nglossary', '\nuses Platform\n\nglossary').replace('not l.sent', 'l.sent = no'))
        self.assertEqual(self.asked(), ['Platform.O1'])
        code, said = self.judge('repin', self.path, old, tool='increments')
        self.assertEqual((code, self.asked()), (0, []), said)

    def test_an_answer_about_an_older_rule_of_another_spec(self):
        other = os.path.join(os.path.dirname(self.path), 'platform.fll')
        asks = 'context Platform\n\nobligations\n  O1 mandatory behaviour: a letter is {} by somebody.\n'
        self.write(asks.format('read'), other)
        self.write(SPEC.replace('\nglossary', '\nuses Platform\n\nglossary'))
        mark = re.search(r'"spec": "(\w+)"', self.judge(self.path, '--all')[1])[1]
        self.write(asks.format('read and signed'), other)
        code, said = self.answer(('Platform.O1', 'satisfied', ['S1']), mark=mark)
        self.assertEqual((code, self.kept()), (2, {}), said)
        self.assertIn('Ask again', said)

    def test_ask_answer_and_keep(self):
        self.assertEqual(self.asked(), ['X1', 'X2'])
        code, said = self.answer(('X1', 'satisfied', ['W1']), ('X2', 'cannot_tell', ['letters']), around='Here it is:\n```json\n{}\n```\nDone {x}.')
        self.assertEqual(code, 1, said)
        self.assertIn('✓ X1: the spec keeps to it', said)
        self.assertIn('--decide', said)
        self.assertIn('X1 judged satisfied by other-ai (cites W1)', self.check())
        self.assertEqual(self.asked(), [])                                                   # the same text: nothing to ask
        self.answer(('X2', 'satisfied', ['letters']), more=['--all'])
        self.assertEqual(self.judge(self.path), (0, f'✓ {self.path}: the spec keeps to every rule in plain words, by judgments that still hold\n'))

    def test_only_what_changed_is_asked_again(self):
        self.answer(('X1', 'satisfied', ['W1']), ('X2', 'satisfied', ['S1']))
        was = self.kept()
        self.write(SPEC.replace('already_sent', 'sent_before'))
        self.assertEqual(self.asked(), ['X2'])
        self.assertEqual(self.asked('--all'), ['X1', 'X2'])
        code, said = self.answer(('X2', 'satisfied', ['S1']), ('X1', 'violated', ['W1']))
        self.assertEqual(code, 0, said)
        self.assertEqual(self.kept()['X1'], was['X1'])
        self.assertIn('X1: has a judgment that still holds', said)
        self.assertEqual(self.answer(('X1', 'violated', ['W1']), more=['--all'])[0], 1)
        self.assertEqual(self.kept()['X1']['answer'], 'violated')

    def test_what_was_not_right_is_asked_again_after_any_change(self):
        self.answer(('X1', 'violated', ['W1']), ('X2', 'satisfied', ['S1']))
        self.write(SPEC.replace('works here', 'works there'))                                 # what mends it may stand anywhere
        self.assertEqual(self.asked(), ['X1'])

    def test_what_is_added_later_was_never_judged(self):
        """an action that came after a judgment may break the rule, whoever judged it and whatever it named as its ground"""
        self.answer(('X1', 'satisfied', ['W1']), ('X2', 'satisfied', ['S1']))
        self.judge(self.path, '--decide', 'X1', 'yes', 'We read them.', '--by', 'Ann')
        for old, new in (('axioms\n', '  shout(known letter)\n    then emits everybody.told(letter.words) [T1]\n\naxioms\n'), ('queries\n', 'queries\n  all() gives every Letter\n'),
                         ('    then l.sent becomes yes                                        [S2]\n', '')):
            with self.subTest(new or 'taken away'):
                text = SPEC.replace(old, new)
                self.assertNotEqual(text, SPEC)
                self.write(text)
                self.assertEqual(self.asked(), ['X1', 'X2'])
                self.assertEqual(self.check().count('came or went since'), 2)
        self.write('# a remark\n' + SPEC)
        self.assertEqual(self.asked(), [])

    def test_no_tick_beside_what_is_wrong(self):
        self.answer(('X1', 'satisfied', ['W1']), ('X2', 'cannot_tell', ['S1']))
        code, said = self.judge(self.path)
        self.assertEqual((code, '✓' in said, '! X2: the judge cannot tell' in said, '--decide' in said), (1, False, True, True), said)
        self.judge(self.path, '--decide', 'X1', 'no', 'It is rude.', '--by', 'Ann')
        self.assertIn('✗ X1: the spec does not keep to it. It is rude.', self.judge(self.path)[1])

    def test_a_pipe_with_nothing_to_ask(self):
        """fll judge app.fll | ai | fll judge app.fll - …: nothing was asked, so nothing comes in"""
        record = lambda: self.judge(self.path, '-', '--judge', 'a', '--author', 'b', given='')
        self.assertEqual(record()[0], 2)
        self.answer(('X1', 'satisfied', ['W1']), ('X2', 'satisfied', ['S1']))
        self.assertEqual(record()[0], 0)

    def test_an_odd_answer(self):
        mark = re.search(r'"spec": "(\w+)"', self.judge(self.path)[1])[1]
        for name in (['X1'], {}, None, 3):
            with self.subTest(name):
                code, said = self.judge(self.path, '-', '--judge', 'a', '--author', 'b', given=json.dumps({'spec': mark, 'verdicts': [{'axiom': name}]}))
                self.assertEqual((code, self.kept()), (1, {}), said)

    def test_answers_that_are_not_taken(self):
        good = ('X1', 'satisfied', ['W1'])
        for words, got in (('another text', self.answer(good, mark='0' * 12)), ('may not judge it', self.answer(good, judge='My-AI ')), ('twice', self.answer(good, good)),
                           ('not the JSON', self.judge(self.path, '-', '--judge', 'a', '--author', 'b', given='I think it is fine {"verdicts": 3}')),
                           ('not the JSON', self.judge(self.path, '-', '--judge', 'a', '--author', 'b', given='{' * 50))):
            with self.subTest(words):
                self.assertEqual((got[0], words in got[1], self.kept()), (2, True, {}), got[1])

    def test_without_a_ground_the_judge_cannot_tell(self):
        for grounds in ([], ['X1'], ['X2'], ['X1', 'X2'], ['Z9'], 'W1', [3], [['W1']]):
            with self.subTest(grounds):
                self.assertEqual(self.answer(('X1', 'satisfied', grounds), more=['--all'])[0], 1)
                self.assertEqual(self.kept()['X1']['answer'], 'cannot_tell')
        self.answer(('X1', 'sure', ['W1']), more=['--all'])
        self.assertEqual(self.kept()['X1']['answer'], 'cannot_tell')

    def test_what_the_answer_leaves_out_stays_open(self):
        code, said = self.answer(('X1', 'satisfied', ['W1']), ('X7', 'satisfied', ['W1']))
        self.assertEqual(code, 1)
        self.assertIn('X2: the answer does not speak of it', said)
        self.assertIn('X7: the spec has no such rule', said)
        self.assertEqual(self.asked(), ['X2'])

    def test_a_person_decides(self):
        decide = lambda *a: self.judge(self.path, '--decide', *a)
        self.answer(('X1', 'cannot_tell', ['W1']), ('X2', 'satisfied', ['S1']))
        self.assertEqual(decide('X1', 'yes', 'We read each of them.', '--by', 'Ann')[0], 0)
        self.assertIn('X1 judged satisfied by Ann (cites W1)', self.check())
        code, said = self.answer(('X1', 'violated', ['W1']), more=['--all'])                 # an AI does not go over it
        self.assertIn('X1: Ann decided it, and that stays', said)
        self.assertEqual(self.kept()['X1']['judge_model'], 'Ann')
        self.assertEqual(decide('X1', 'no', 'It is rude.', '--by', 'Bo')[0], 1)               # a person does
        self.assertIn('X1 does not hold, says Bo: It is rude.', self.check())
        self.write(SPEC.replace('sent = no', 'sent = yes'))
        self.assertEqual(self.asked(), ['X1'])

    def test_who_decides_a_strong_rule(self):
        decide = lambda by: self.judge(self.path, '--decide', 'X2', 'yes', 'nobody can', '--by', by)
        code, said = decide('Ann')
        self.assertEqual((code, self.kept()), (2, {}))
        self.assertIn('an owner decides it', said)
        self.write('Ann\n', os.path.join(os.path.dirname(self.path), 'fll-owners.txt'))
        self.assertEqual(decide('Bo')[0], 2)
        self.assertEqual(decide('Ann')[0], 0)
        self.write(SPEC.replace('already_sent', 'sent_before'))                              # it rests on the whole spec when no AI named a ground
        self.assertIn('X2', self.asked())

    def test_what_is_typed_wrong(self):
        for args in ((), ('--decide', 'X9', 'yes', 'w', '--by', 'A'), ('--decide', 'X1', 'maybe', 'w', '--by', 'A'), ('--decide', 'X1', 'yes', ' ', '--by', 'A'), ('a.json',),
                     ('--al',), ('-o',), ('--decide', 'X1', 'yes', 'why')):
            with self.subTest(args):
                self.assertEqual(self.judge(*([self.path, *args] if args else []))[0], 2)
        self.assertEqual(self.judge(self.path, '-o', self.path)[0], 2)
        with open(self.path, encoding='utf-8') as f:
            self.assertEqual(f.read(), SPEC)
        self.write(SPEC.replace('yes/no', 'yes or no'))
        self.assertIn('fll check', self.judge(self.path)[1])
        self.write(SPEC)
        self.write('{"a": 1', self.beside)
        code, said = self.judge(self.path)
        self.assertEqual((code, 'is damaged' in said), (2, True))

    def test_nothing_to_judge(self):
        self.write(re.sub(r'(?s)axioms\n.*?queries', 'queries', SPEC))
        code, said = self.judge(self.path)
        self.assertEqual((code, 'nothing to judge' in said), (0, True))


if __name__ == '__main__':
    unittest.main()
