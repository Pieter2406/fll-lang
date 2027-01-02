#!/usr/bin/env python3
"""Specs as a Java project (`fll java`, ../apptest/contract.py and java.py; F40 of self/fll.fll). What needs the JDK is left out where that is not there, and says so.
Maven is not used here: all that it runs is played by hand, but for the few lines of RulesTest.java. The judge in Java is held to the one in Python. Run: python3 test_java.py"""
import glob, json, os, re, shutil, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'apptest')]
import contract, gate, java, judged, kit
from test_dotnet import BANK, ODD, ROOT
from test_dotnet import Kit as Folder

MAIN, TEST = ('src', 'main', 'java'), ('src', 'test', 'java')


class Kit(Folder):
    def kit(self, *more, ends=0):
        code, said = self.fll('java', 'accounts.fll', 'payments.fll', '-o', 'app', *more)
        self.assertEqual(code, ends, said)
        return said


class What_is_written(Kit):
    def test_the_contract(self):
        self.kit('--name', 'com.example.bank')
        at = ('app', *MAIN, 'com', 'example', 'bank')
        text = self.read(*at, 'payments', 'contract', 'Payments.java')
        for line in ('package com.example.bank.payments.contract;', 'import com.example.bank.accounts.contract.Accounts;', 'FOUR_EYES (P8)', 'FORBIDDEN (by Approver)',
                     'public record Request(PaymentId id, Accounts.AccountId source, Accounts.AccountId target, BigDecimal amount) implements Command { }',
                     '@Called("payment.approved")\n    public record PaymentApproved(PaymentId id, Accounts.AccountId source, Accounts.AccountId target, BigDecimal amount) implements Event { }'):
            self.assertIn(line, text)
        self.assertNotIn('record AccountId', text)             # that type is of Accounts
        self.assertIn('record AccountView(PersonId holder, AccountStatus status)', self.read(*at, 'accounts', 'contract', 'Accounts.java'))
        self.assertIn('PersonId holder, Accounts.AccountStatus status)', self.read('app', *TEST, 'com', 'example', 'bank', 'spec', 'PaymentsSituation.java'))
        self.assertIn('<groupId>com.example</groupId>\n  <artifactId>bank</artifactId>', self.read('app', 'pom.xml'))

    def test_names_that_get_in_each_others_way(self):
        self.write(ODD.replace('why text\n', 'why text, default yes/no\n').replace('a < b & c', 'a < b & c */ \\u0041 @x').replace('price, why)', 'price, why, default)').replace('price, why;', 'price, why, default;'), 'odd.fll')
        code, said = self.fll('java', 'odd.fll', '-o', 'odd')
        self.assertEqual(code, 0, said)
        text = self.read('odd', *MAIN, 'odd', 'odd', 'things', 'contract', 'OddThings.java')
        for line in ('enum TaskSize { SMALL, VERY_SMALL, LAST_3 }', 'for a &lt; b &amp; c *&#47; &#92;u0041 &#64;x', '@Called("hold")\n    public record HoldEvent(TaskId task, Optional<LocalDate> due)', 'record Hold(TaskId task, long hold)',
                     'Optional<Boolean> big', 'Optional<Long> twice', '@Called("default") boolean default_) implements Command'):
            self.assertIn(line, text)

    def test_again(self):
        self.kit()
        self.assertIn('0 files made from the specs, 0 started for you, 4 of yours left as they are', self.kit())
        mine, spec = '// mine', ('app', *TEST, 'app', 'spec', 'AccountsSpec.java')
        self.write(mine, *spec)
        self.assertIn('say what the specs say', self.kit('--check'))
        self.change('close(known account)', 'shut(known account)', 'accounts.fll')
        self.assertIn('Accounts.java is not what the specs say now', self.kit('--check', ends=1))
        self.assertIn('the compiler says so', self.kit())
        self.assertIn('record Shut(AccountId account)', self.read('app', *MAIN, 'app', 'accounts', 'contract', 'Accounts.java'))
        self.assertEqual(self.read(*spec), mine)
        self.kit('--check')

    def test_what_cannot_be(self):
        say = lambda *args: self.fll('java', *args)
        self.assertEqual(say('payments.fll', '-o', 'app')[0], 2)
        self.assertFalse(os.path.exists(self.path('app')))
        for name in ('my-bank', 'com.class.bank', 'Bank', 'bank.'):
            self.assertEqual(say('accounts.fll', '-o', 'app', '--name', name)[0], 2, name)
        self.assertEqual(say('accounts.fll', '-o', 'app', '--release', '11')[0], 2)
        self.write(self.read('accounts.fll').replace('context Accounts', 'context Kernel.Money'), 'kernel.fll')
        self.assertEqual(say('kernel.fll', '-o', 'app')[0], 2)
        self.kit()
        self.assertIn('holds app already', self.kit('--name', 'bank', ends=2))
        self.write('mine', 'app', *MAIN, 'app', 'kernel', 'Id.java')
        self.assertIn('not made by this command', self.kit(ends=2))

    def test_the_example_is_of_today(self):
        at = os.path.join(BANK, 'java')
        made, own = java.files([contract.Contract(os.path.join(BANK, f)) for f in ('accounts.fll', 'payments.fll')], 'bank', '21', at)
        self.assertEqual([p for p, text in made.items() if kit.read(p) != text], [])
        self.assertEqual([p for p in own if not os.path.exists(p)], [])
        for c in ('Accounts', 'Payments'):
            pack = os.path.join(at, 'src', 'test', 'packs', c)
            self.assertEqual(gate.read(pack)[0]['file'], gate.mark(os.path.join(BANK, f'{c.lower()}.fll')), 'make them again: fll pack')
            for f in ('gate.py', 'play.py'):
                self.assertEqual(kit.read(os.path.join(pack, f)), kit.read(os.path.join(ROOT, 'apptest', f)))


@unittest.skipUnless(shutil.which('javac'), 'the JDK is not here')
class What_it_does(Kit):
    def setUp(self):
        super().setUp()
        shutil.copytree(os.path.join(BANK, 'java'), self.path('bank', 'java'), ignore=shutil.ignore_patterns('target'))
        for f in ('accounts.fll', 'payments.fll'):
            shutil.copy(os.path.join(BANK, f), self.path('bank'))

    def build(self, folder, ends=0):
        """as Maven does: the code, and then the tests beside it"""
        shutil.rmtree(self.path('out'), ignore_errors=True)
        for part, at in (('main', MAIN), ('test', TEST)):
            those = [p for p in glob.glob(self.path(*folder, *at, '**', '*.java'), recursive=True) if not p.endswith('RulesTest.java')]
            code, said = self.run_('javac', '-Xlint:all,-path', '-encoding', 'UTF-8', '-cp', self.path('out', 'main'), '-d', self.path('out', part), *those)
            self.assertNotIn('warning:', said)
            if code:
                break
        self.assertEqual(code, ends, said)
        return said

    def start(self, app, context):
        return 'java', '-cp', self.path('out', 'main') + os.pathsep + self.path('out', 'test'), f'{app}.spec.Contexts', context

    def play(self, context):
        return self.run_(sys.executable, self.path('bank', 'java', 'src', 'test', 'packs', context, 'gate.py'), '--', *self.start('bank', context))

    LOOK = """package bank.spec;
import java.nio.file.*;
import java.util.*;
class Look {
    public static void main(String[] args) throws Exception {
        if (args[0].equals("boundaries")) Boundaries.broken("bank", Contexts.PACKAGES, Contexts.USES).forEach(System.out::println);
        else if (args[0].equals("judge"))
            for (String line : Files.readAllLines(Path.of(args[1]))) {
                List<?> x = (List<?>) Json.read(line);
                Judge said = Judge.of(Json.object(x.get(0)), Json.object(x.get(1)));
                System.out.println(Json.write(Arrays.asList(said.said(), said.hidden())));
            }
        else
            for (String context : Contexts.PLAYERS.keySet()) {
                Pack pack = new Pack(Path.of(args[1], context), Contexts.PLAYERS.get(context));
                for (String name : pack.names()) {
                    String wrong = pack.wrong(name);
                    if (wrong != null) System.out.println(context + " " + name + "|" + wrong.split("\\n")[0]);
                }
                for (String door : pack.unspoken()) System.out.println("door " + context + " " + door);
                System.out.println(context + " " + pack.names().size() + " " + pack.saysSomething() + " " + Contexts.MADE.get(context).equals(pack.made()));
            }
    }
}
"""

    def look(self, *args):
        """what RulesTest asks, without JUnit: that would have to be fetched"""
        self.write(self.LOOK, 'Look.java')
        path = self.path('out', 'main') + os.pathsep + self.path('out', 'test')
        code, said = self.run_('javac', '-cp', path, '-d', self.path('out', 'test'), self.path('Look.java'))
        self.assertEqual(code, 0, said)
        code, said = self.run_('java', '-cp', path, 'bank.spec.Look', *args)
        self.assertEqual(code, 0, said)
        return [line for line in said.split('\n') if line and not line.startswith('Picked up ')]

    def packs(self):
        return self.look('packs', self.path('bank', 'java', 'src', 'test', 'packs'))

    def test_the_judge_in_java_says_what_the_one_in_python_says(self):
        """of right and wrong answers to real tests, and to tests in which it is hard to tell which new thing is which"""
        self.build(('bank', 'java'))
        cases = judged.cases([os.path.dirname(p) for p in sorted(glob.glob(os.path.join(ROOT, 'examples', '**', 'kept.json.gz'), recursive=True)) if 'bin' not in p.split(os.sep)], 6000)
        self.write('\n'.join(map(json.dumps, cases)), 'cases.txt')
        said = self.look('judge', self.path('cases.txt'))
        self.assertEqual(len(said), len(cases))
        must = [judged.verdict(*c) for c in cases]
        self.assertEqual([(c, m, s) for c, m, s in zip(cases, must, said) if m != json.loads(s)][:2], [])
        self.assertTrue(1000 < sum(m[0] is None for m in must) < 5000)

    def test_the_kept_tests_without_python(self):
        """the same tests go wrong as with gate.py; what is known may be, and a bug that was mended may not"""
        self.build(('bank', 'java'))
        self.assertEqual(self.packs(), ['Accounts 130 true true', 'Payments 210 true true'])
        self.change('refuseIf(balance.signum() != 0, NOT_EMPTY);', 'refuseIf(balance.signum() < 0, NOT_EMPTY);', 'bank', 'java', *MAIN, 'bank', 'accounts', 'Account.java')
        self.build(('bank', 'java'))
        wrong = [line for line in self.packs() if '|' in line]
        _, said = self.play('Accounts')
        self.assertEqual(sorted(re.search(r'^Accounts (\S+): ', w)[1] for w in wrong), sorted(re.findall(r'(?m)^ +test (\S+): ', said)))
        self.assertEqual(sorted({w.split('|')[1] for w in wrong}), sorted(set(re.findall(r'(?m)^  ✗ (.*)', said))))
        pack = ('bank', 'java', 'src', 'test', 'packs', 'Accounts')
        self.write(json.dumps({'differences': {w.split('|')[1]: 'we know' for w in wrong}, 'gaps': {}}), *pack, 'known.json')
        os.makedirs(self.path(*pack, 'bugs'))
        self.write(json.dumps([next(t for t in gate.read(self.path(*pack))[0]['tests'] if wrong[0].startswith(f'Accounts {t["id"]}: '))]), *pack, 'bugs', 'one.json')
        wrong = [line for line in self.packs() if '|' in line]
        self.assertEqual((len(wrong), 'bugs/one.json' in wrong[0], 'a bug that was mended is back' in wrong[0]), (1, True, True), wrong)

    def test_a_door_that_no_rule_speaks_of(self):
        """a new public method is seen by itself; what is said of a door must be a name of the spec"""
        self.change('    private Account known(', '    public void erase() { }\n\n    public void erase(String one) { }\n\n    public void wipe() { }\n\n    private Account known(', 'bank', 'java', *MAIN, 'bank', 'accounts', 'AccountsModule.java')
        spec = ('bank', 'java', *TEST, 'bank', 'spec', 'AccountsSpec.java')
        self.change('credit, debit, transfer"', 'credit, debit, move"', *spec)
        self.change('"apart: shows another context what the spec publishes"', '"apart: "', *spec)
        self.change('                default -> "";', '                case "wipe" -> " , ";\n                default -> "";', *spec)
        self.build(('bank', 'java'))
        said = [line for line in self.packs() if line.startswith('door')]
        must = ['erase: the app can do this, and the spec does not speak of it', 'find: the app can do this, and the spec does not speak of it',
                'handle: the adapter says that this is move, and the spec has no such command or query', 'wipe: the app can do this, and the spec does not speak of it']
        self.assertEqual(said, [f'door Accounts {x}' for x in must])
        code, told = self.play('Accounts')
        self.assertEqual((code, [x for x in must if x in told]), (1, must), told)

    def test_the_bank(self):
        """right as it is, and each of these mistakes is noticed"""
        self.build(('bank', 'java'))
        for context in ('Accounts', 'Payments'):
            code, said = self.play(context)
            self.assertEqual((code, ' 0 otherwise' in said), (0, True), said)
        self.assertEqual(self.look('boundaries'), [])
        src = ('bank', 'java', *MAIN, 'bank')
        self.change('refuseIf(balance.signum() != 0, NOT_EMPTY);', 'refuseIf(balance.signum() < 0, NOT_EMPTY);', *src, 'accounts', 'Account.java')
        self.change('refuseIf(status != OPEN, SOURCE_NOT_OPEN);', 'refuseIf(status == CLOSED, SOURCE_NOT_OPEN);', *src, 'accounts', 'Account.java')
        self.change('refuseIf(actor.equals(requester), Reason.FOUR_EYES);', '', *src, 'payments', 'Payment.java')
        self.change('if (payment.status() == PaymentStatus.APPROVED) publish', 'publish', *src, 'payments', 'PaymentsModule.java')
        self.change('STARTS_WITH = Settings.OF_THE_SPEC;', 'STARTS_WITH = new Settings(5000000);', *src, 'accounts', 'AccountsModule.java')
        self.write('package bank.payments;\nfinal class Peek { java.util.List<bank.accounts.Account> all; }\n', *src, 'payments', 'Peek.java')
        self.write('package bank.accounts.more;\nfinal class Back { bank.payments.contract.Payments.PaymentId id; }\n', *src, 'accounts', 'Back.java')
        self.build(('bank', 'java'))
        code, said = self.play('Accounts')
        self.assertEqual((code, 'close: accepted, must be refused as not_empty' in said, 'transfer: accepted, must be refused as source_not_open' in said), (1, True, True), said)
        self.assertIn('max_overdraft: the app runs with 5000000, and the spec says 500000', said)
        code, said = self.play('Payments')
        self.assertEqual((code, 'four_eyes' in said, 'request: ' in said), (1, True, True), said)
        back, peek = self.look('boundaries')
        self.assertIn('bank.accounts.more.Back uses bank.payments.contract.Payments, and the spec of Accounts does not say that it uses Payments', back)
        self.assertIn('bank.payments.Peek uses bank.accounts.Account: of another context it may only use the contract, bank.accounts.contract', peek)

    def test_a_changed_spec_stops_the_build(self):
        again = lambda: self.assertEqual(self.fll('java', 'bank/accounts.fll', 'bank/payments.fll', '-o', 'bank/java')[0], 0)
        text = self.read('bank', 'accounts.fll')
        self.change('close(known account)', 'shut(known account)', 'bank', 'accounts.fll')
        again()
        self.assertRegex(self.build(('bank', 'java'), ends=1), r'AccountsModule\.java:\d+: error: cannot find symbol[^^]*Close')
        self.write(text.replace('  credit, debit\n', '  rename(known account) by Clerk\n    then account.holder stays\n\n  credit, debit\n').replace('account.holder stays', 'emits account.renamed(account)  [N1]'), 'bank', 'accounts.fll')
        again()
        self.assertRegex(self.build(('bank', 'java'), ends=1), r'AccountsModule\.java:\d+: error: the switch expression does not cover all possible input values')

    def test_a_start_runs_and_proves_nothing(self):
        self.write(ODD, 'odd.fll')
        self.assertEqual(self.fll('java', 'odd.fll', '-o', 'odd')[0], 0)
        self.build(('odd',))
        code, said = self.fll('play', 'odd.fll', '--once', '--', *self.start('odd', 'Odd.Things'))
        self.assertEqual(code, 1, said)
        self.assertIn('0 passed, 0 otherwise', said)
        self.assertIn('OddThingsSpec.lay is not filled in yet', said)
        # an app that keeps what it is given and changes nothing: every kind of value comes back as it went in, and every refusal and change is missed
        spec = ('odd', *TEST, 'odd', 'spec', 'OddThingsSpec.java')
        text = self.read(*spec)
        for name, now in (('lay', 'kept = s;'), ('act', 'if (command instanceof OddThings.Hold h && h.hold() > kept.most()) throw new odd.kernel.Refused(OddThings.Reason.TOO_MUCH);'), ('holds', 'return kept.there();')):
            text = text.replace(f'throw new Todo("OddThingsSpec.{name}");', now)
        self.write(text.replace('    @Override\n    protected void lay', '    private OddThingsSituation kept;\n\n    @Override\n    protected void lay'), *spec)
        self.build(('odd',))
        code, said = self.fll('play', 'odd.fll', '--once', '--', *self.start('odd', 'Odd.Things'))
        self.assertEqual((code, 'crashed' in said, bool(re.search(r'[1-9]\d* passed', said))), (1, False, True), said)
        self.assertNotRegex(said, r'Task task1\.(slot|due|price|why)')


if __name__ == '__main__':
    unittest.main()
