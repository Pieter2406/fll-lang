#!/usr/bin/env python3
"""Specs that are right each by itself, played together (`fll flow`, ../apptest/flow.py and joined.py; F37 of self/fll.fll), on the bank of ../examples/bank.
Run: python3 test_flow.py"""
import copy, json, os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BANK = os.path.join(ROOT, 'examples', 'bank')
sys.path[:0] = [HERE, os.path.join(ROOT, 'apptest')]
import flow, joined


def data(name):
    with open(os.path.join(BANK, name), encoding='utf-8') as f:
        return json.load(f)


ONE, TWO = data('pay.flow.json'), data('two-steps.json')
BACK = {'do': 'Accounts.credit', 'with': {'id': 'new back', 'account': 'start.source', 'amount': 'event.amount'}}


class Bank(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = t.name
        for f in ('accounts.fll', 'payments.fll', 'accounts.meta.json', 'payments.meta.json'):
            shutil.copy(os.path.join(BANK, f), self.dir)

    def write(self, d, name='x.flow.json'):
        path = os.path.join(self.dir, name)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(d if isinstance(d, str) else json.dumps(d))
        return path

    def play(self, d, deep=1):
        self.flow = flow.Flow(self.write(d))
        return self.flow.play(deep)

    def steps(self, r):
        return [f'{x["what"][0].name}.{x["what"][1]}' + '!' * bool(x['refused']) + '*' * bool(x.get('between')) for x in r.steps]

    def fll(self, *args):
        r = subprocess.run([sys.executable, '-m', 'fll', *args], capture_output=True, text=True, cwd=self.dir, env={**os.environ, 'PYTHONPATH': ROOT, 'PYTHONDONTWRITEBYTECODE': '1'})
        self.assertNotIn('Traceback', r.stderr)
        self.assertNotIn('fault in FLL', r.stderr)
        return r.returncode, r.stdout, r.stderr

    def change(self, d, *path, to):
        """a copy of a flow with one thing changed; to=None takes it out"""
        d = at = copy.deepcopy(d)
        for p in path[:-1]:
            at = at[p]
        if to is None:
            del at[path[-1]]
        elif isinstance(at, list) and path[-1] == len(at):
            at.append(to)
        else:
            at[path[-1]] = to
        return d


class What_goes_wrong(Bank):
    def test_money_lost_between_two_steps(self):
        self.assertEqual(self.play(TWO, 0).wrong, ())              # with nobody in between it is right
        r = self.play(TWO)
        self.assertEqual(self.steps(r), ['Payments.request', 'Accounts.debit', 'Accounts.close*', 'Accounts.credit!'])
        self.assertEqual([(kind, now, was) for kind, _, now, was in r.wrong], [('same', 0, 4000), ('holds', None, None)])
        said = self.flow.tell(r)
        for s in ('Meanwhile clerk does “close” in Accounts (account B).', 'Accounts refuses it: is closed. The flow does not say what happens then.',
                  'Account.balance of Accounts together: 0, and it must be 4000', 'what happens when Accounts.credit is refused as is_closed'):
            self.assertIn(s, said)

    def test_giving_back_moves_the_hole(self):
        back = self.change(TWO, 'reacts', 1, 'if refused', to={'duplicate_entry': 'done', 'else': BACK})
        self.assertEqual(self.play(back, 1).wrong, ())
        r = self.play(back, 2)
        self.assertEqual(sorted(s for s in self.steps(r) if s.endswith('*')), ['Accounts.close*', 'Accounts.close*'])
        self.assertEqual(r.wrong[0][2:], (0, 4000))

    def test_one_step_holds(self):
        r = self.play(ONE, 2)
        self.assertEqual((r.wrong, r.whole, r.silent, r.never, r.skipped), ((), True, {}, [], []))
        self.assertGreater(r.ends, 50)
        said = self.flow.tell(r)
        self.assertTrue(said.startswith('✓'))
        self.assertIn('not proved', said)

    def test_a_message_that_comes_twice(self):
        d = {**self.change(TWO, 'reacts', 0, 'with', 'id', to='new out'), 'others': []}
        self.assertEqual(self.play(d, 2).wrong, ())                # the second entry has the name of the first, so it is refused
        d = {**d, 'specs': ['loose.fll', 'payments.fll']}
        with open(os.path.join(self.dir, 'accounts.fll'), encoding='utf-8') as f:
            text = f.read()
        loose = text.replace('create Entry id with account, amount = 0 - amount; account.balance', 'create Entry new with account, amount = 0 - amount; account.balance').replace(
            'debit(new Entry id,', 'debit(known account as_it Account,')
        loose = loose.replace('debit(known account as_it Account, known account, amount money)', 'debit(known account, amount money)').replace('account.debited(entry = id, account, amount)', 'account.debited(account, amount)')
        with open(os.path.join(self.dir, 'loose.fll'), 'w', encoding='utf-8') as f:
            f.write(loose)
        del d['reacts'][0]['with']['id'], d['reacts'][0]['if refused']['duplicate_entry']
        d['given']['Accounts']['Account']['A']['overdraft'] = 4000
        r = self.play(d)
        self.assertEqual(r.wrong[0][0], 'same')
        self.assertEqual([x for x in r.steps if x.get('twice')][0]['what'][1], 'debit')
        self.assertIn('let the action refuse what it did before', self.flow.tell(r))

    def test_two_at_once(self):
        d = self.change(ONE, 'start', to=[ONE['start'], {**ONE['start'], 'with': {**ONE['start']['with'], 'id': 'p2'}}])
        self.assertEqual(self.play(d, 0).wrong, ())
        del d['reacts'][0]['if refused']['else']
        r = self.play(d, 0)                                    # the second finds the account empty, and nobody tells Payments
        self.assertEqual(('Accounts.transfer!' in self.steps(r), [w[0] for w in r.wrong]), (True, ['holds']))

    def test_tried_again(self):
        d = {**self.change(TWO, 'reacts', 1, 'if refused', to='again'), 'others': [{'do': 'Accounts.close', 'by': 'clerk', 'with': {'account': 'B'}}]}
        r = self.play(d)                                       # closed stays closed, so trying again never helps
        self.assertTrue(r.wrong)

    def test_what_others_put_in_is_right(self):
        d = {**ONE, 'others': [{'do': 'Accounts.credit', 'with': {'id': 'gift', 'account': 'A', 'amount': 100}}]}
        r = self.play(d)
        self.assertEqual((r.wrong, r.whole), ((), True))

    def test_a_direct_call(self):
        """`on` may be an action: who calls another spec goes on with the answer"""
        d = {**ONE, 'reacts': [ONE['reacts'][0], {'on': 'Accounts.transfer', 'do': 'Payments.settle', 'with': {'payment': 'start.id'}, 'if refused': 'done'}], 'others': []}
        d['at the end'] = [{'Payments': 'p1.status is settled'}, {'Accounts': 'B.balance = 4000 and A.balance = 0'}]
        self.assertEqual(self.play(d).wrong, ())
        d['at the end'] = [{'Payments': 'p1.status is waiting'}]
        self.assertIn('p1.status is waiting', self.flow.__class__(self.write(d)).tell(self.play(d)))

    def test_what_is_told_when_all_is_right(self):
        d = {**self.change(ONE, 'reacts', 0, 'if refused', to={'duplicate_entry': 'done'}), 'at the end': [ONE['at the end'][0]]}
        r = self.play(d)
        self.assertEqual(r.wrong, ())
        self.assertIn('target_closed', str(r.silent))
        d['reacts'].append({'on': 'Payments.payment.failed', 'do': 'Payments.settle', 'with': {'payment': 'start.id'}})
        self.assertEqual(self.play(d).never, ['on Payments.payment.failed: Payments.settle'])

    def test_when_it_is_too_much(self):
        f = flow.Flow(self.write(ONE))
        r = f.play(2, most=60)
        self.assertFalse(r.whole)
        self.assertIn('not everything was tried', f.tell(r))
        self.assertEqual(f.data(r)['between'], r.deep - 1)


class How_it_is_written(Bank):
    def wrong(self, *path, to, says, on=ONE):
        with self.assertRaises(joined.Unread) as e:
            self.play(self.change(on, *path, to=to))
        self.assertIn(says, str(e.exception))

    def test_mistakes(self):
        for path, to, says in ((('start', 'do'), 'Payments.reqest', 'Did you mean "request"'), (('start', 'do'), 'request', 'written as Context.name'),
                               (('start', 'with', 'amout'), 4, 'has no input amout'), (('start', 'with', 'amount'), None, 'needs amount'),
                               (('reacts', 0, 'on'), 'Payments.payment.aproved', 'Did you mean "payment.approved"'),
                               (('reacts', 0, 'with', 'amount'), 'event.amout', 'does not carry amout'), (('reacts', 0, 'with', 'amount'), 'start.amout', 'no start is sent amout'),
                               (('reacts', 1, 'with', 'payment'), 'reason', 'only there in `if refused`'), (('reacts', 0, 'if refused', 'is_closed'), 'done', 'never refused as is_closed'),
                               (('reacts', 0, 'if refused', 'else'), 'later', '"again"'), (('extra',), 1, 'a flow has'), (('at the end',), [], 'is empty'),
                               (('at the end', 1, 'Payments'), 'no Payment p: p.stats is approved', 'cannot be worked out'), (('at the end', 0, 'same', 'Accounts'), 'Account.balanse', 'Did you mean "balance"'),
                               (('given', 'Accounts', 'Account', 'A', 'balance'), 1, 'can never be there: I2'), (('given', 'Accounts', 'Account', 'A', 'colour'), 1, 'colour'),
                               (('given', 'Payments'), {'Account': {}}, 'no Account of its own'), (('given', 'Bank'), {}, 'there is no spec of Bank'),
                               (('settings',), {'Payments.large': 1}, 'large_from'), (('start', 'by'), 'dan', 'nothing begins'), (('start',), [], '`start` says what sets it off')):
            with self.subTest(path=path, to=to):
                self.wrong(*path, to=to, says=says)
        with self.assertRaises(joined.Unread):
            self.play('{"specs": [], "specs": []}')

    def test_who_may_begin(self):
        self.wrong('start', to={'do': 'Accounts.block', 'by': 'eve', 'with': {'account': 'A'}}, on={**ONE, 'reacts': []}, says='Who may do it: Clerk')

    def test_settings_and_lists(self):
        d = {**ONE, 'settings': {'Payments.large_from': 1000}, 'lists': {'Payments.approvers': ['eve', 'zoe']}, 'others': [{'do': 'Payments.approve'}]}
        d['at the end'] = [{'Payments': 'p1.approver is none or p1.approver ≠ p1.requester'}, {'Payments': 'p1.status is waiting'}]
        r = self.play(d)
        self.assertEqual([x['by'] for x in r.steps if x.get('between')], ['zoe'])       # not eve: four eyes


class The_command(Bank):
    def test_how_it_ends(self):
        self.write(ONE), self.write(TWO, 'two.json'), self.write('{', 'no.json')
        self.assertEqual(self.fll('flow', 'x.flow.json', '--between', '1')[0], 0)
        code, out, _ = self.fll('flow', 'two.json', '--json')
        got = json.loads(out)
        self.assertEqual((code, got['is'], len(got['steps']), got['wrong'][0]['is'], got['wrong'][0]['must be']), (1, 'wrong', 4, 0, 4000))
        self.assertEqual(self.fll('flow', 'no.json')[0], 2)
        self.assertEqual(self.fll('flow', 'gone.json')[0], 2)
        self.assertEqual(self.fll('flow', 'two.json', '--between', 'x')[0], 2)

    def test_a_start(self):
        code, out, err = self.fll('flow', '--start', 'Payments.request', 'accounts.fll', 'payments.fll', '-o', 'new.flow.json')
        self.assertEqual((code, err), (0, ''))
        with open(os.path.join(self.dir, 'new.flow.json'), encoding='utf-8') as f:
            d = json.load(f)
        self.assertEqual([(r['on'], r['do']) for r in d['reacts']], [('Payments.payment.approved', 'Accounts.transfer'), ('Accounts.account.transferred', 'Payments.settle')])
        self.assertEqual((d['reacts'][0]['with']['amount'], d['reacts'][1]['with']['payment']), ('event.amount', 'start.id'))
        code, _, err = self.fll('flow', 'new.flow.json')       # not finished yet, and it says so
        self.assertEqual(code, 2)
        self.assertIn('say here, as under invariants', err)
        self.assertEqual(self.fll('flow', '--start', 'Payments.request', 'accounts.fll', 'payments.fll', '-o', 'new.flow.json')[0], 2)        # what is there stays
        self.assertIn('Did you mean "Payments.request"', self.fll('flow', '--start', 'Payments.reqest', 'accounts.fll', 'payments.fll')[2])

    def test_in_the_pipeline(self):
        self.write(ONE)
        code, out, _ = self.fll('ci', '--json')
        self.assertEqual((code, {f['file']: f['result'] for f in json.loads(out)['files']}['x.flow.json']), (0, 'right'))
        self.write(TWO)
        code, out, _ = self.fll('ci')
        self.assertEqual(code, 1)
        self.assertIn('✗ x.flow.json', out)
        self.assertIn('fll flow', out)
        self.assertEqual(self.fll('ci', '--skip', 'x.flow.json')[0], 0)


if __name__ == '__main__':
    unittest.main()
