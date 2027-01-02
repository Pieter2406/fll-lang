#!/usr/bin/env python3
"""Specs as a .NET solution (`fll dotnet`, ../apptest/contract.py and dotnet.py; F39 of self/fll.fll). What needs the .NET SDK is left out where that is not there, and says so.
Run: python3 test_dotnet.py"""
import glob, json, os, re, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BANK = os.path.join(ROOT, 'examples', 'bank')
sys.path[:0] = [HERE, os.path.join(ROOT, 'apptest')]
import contract, dotnet, gate, judged, kit

ENV = {**os.environ, 'PYTHONPATH': ROOT, 'PYTHONDONTWRITEBYTECODE': '1', 'DOTNET_CLI_TELEMETRY_OPTOUT': '1', 'DOTNET_NOLOGO': '1', 'DOTNET_SKIP_FIRST_TIME_EXPERIENCE': '1'}
ODD = '''context Odd.Things
uses Kernel.Templates, Kernel.Person, Kernel.Time

glossary
  Task: something to do, for a < b & c.
    size small | very_small | last_3, hold count, slot period, due optional date, price money fixed, why text

settings
  opens 09:00, most 7, bosses [ann]

commands
  add(new Task id, size, hold, slot, due, price, why)
    then create Task id with size, hold, slot, due, price, why; emits task.made(id, by = actor, twice = hold × 2, cost = price + price, from = slot.start, big = hold > 3, note = "a, (b")  [A1]
  hold(known task, hold)
    refuses hold > most as too_much                                     [H1]
    then task.hold becomes hold; emits hold(task, due = task.due)       [H2]
  resize(known task, size)
    then task.size becomes size; emits task.made(task)                  [S1]
'''


class Kit(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = t.name
        for f in ('accounts.fll', 'payments.fll'):
            shutil.copy(os.path.join(BANK, f), self.dir)

    def path(self, *p):
        return os.path.join(self.dir, *p)

    def read(self, *p):
        with open(self.path(*p), encoding='utf-8') as f:
            return f.read()

    def write(self, text, *p):
        with open(self.path(*p), 'w', encoding='utf-8') as f:
            f.write(text)

    def change(self, old, new, *p):
        text = self.read(*p)
        self.assertEqual(text.count(old), 1, old)
        self.write(text.replace(old, new), *p)

    def run_(self, *args):
        r = subprocess.run(args, capture_output=True, text=True, cwd=self.dir, env=ENV)
        self.assertNotIn('Traceback', r.stderr)
        self.assertNotIn('fault in FLL', r.stderr)
        return r.returncode, r.stdout + r.stderr

    def fll(self, *args):
        return self.run_(sys.executable, '-m', 'fll', *args)

    def kit(self, *more, ends=0):
        code, said = self.fll('dotnet', 'accounts.fll', 'payments.fll', '-o', 'app', *more)
        self.assertEqual(code, ends, said)
        return said


class What_is_written(Kit):
    def test_the_contract(self):
        self.kit('--name', 'Bank')
        text = self.read('app', 'src', 'Payments.Contracts', 'Contract.g.cs')
        for line in ('public sealed record Request(PaymentId Id, AccountId Source, AccountId Target, decimal Amount) : ICommand;', 'FourEyes (P8)', 'Forbidden (by Approver)',
                     '[Called("payment.approved")]\npublic sealed record PaymentApproved(PaymentId Id, AccountId Source, AccountId Target, decimal Amount) : IEvent;', 'using global::Bank.Accounts.Contracts;'):
            self.assertIn(line, text)
        self.assertNotIn('struct AccountId', text)             # that type is of Accounts
        self.assertIn('public sealed record AccountView(PersonId Holder, AccountStatus Status);', self.read('app', 'src', 'Accounts.Contracts', 'Contract.g.cs'))
        self.assertIn('PersonId Holder, AccountStatus Status);', self.read('app', 'tests', 'Spec', 'Payments', 'Situation.g.cs'))

    def test_names_that_get_in_each_others_way(self):
        self.write(ODD, 'odd.fll')
        self.assertEqual(self.fll('dotnet', 'odd.fll', '-o', 'odd')[0], 0)
        text = self.read('odd', 'src', 'Odd.Things.Contracts', 'Contract.g.cs')
        for line in ('enum TaskSize { Small, VerySmall, [Called("last_3")] Last3 }', 'for a &lt; b &amp; c', '[Called("hold")]\npublic sealed record HoldCommand(TaskId Task, long Hold)', '[Called("hold")]\npublic sealed record HoldEvent(TaskId Task, DateOnly? Due)',
                     # what is not sent each time may be empty; id and task are two names, so neither is always there
                     'TaskMade(TaskId? Id, PersonId? By, long? Twice, decimal? Cost, DateTime? From, bool? Big, string? Note, TaskId? Task)', 'record Add(TaskId Id, TaskSize Size, long Hold, Period Slot, DateOnly? Due, decimal Price, string Why)'):
            self.assertIn(line, text)
        self.assertIn('namespace Odd.Odd.Things.Contracts', text)

    def test_again(self):
        self.kit()
        said = self.kit()
        self.assertIn('0 files made from the specs, 0 started for you, 11 of yours left as they are', said)
        mine = '// mine'
        self.write(mine, 'app', 'tests', 'Spec', 'Accounts', 'AccountsSpec.cs')
        self.assertIn('say what the specs say', self.kit('--check'))
        self.change('close(known account)', 'shut(known account)', 'accounts.fll')
        self.assertIn('Contract.g.cs is not what the specs say now', self.kit('--check', ends=1))
        self.assertNotIn('record Shut', self.read('app', 'src', 'Accounts.Contracts', 'Contract.g.cs'))
        self.assertIn('the compiler says so', self.kit())
        self.assertIn('record Shut(AccountId Account)', self.read('app', 'src', 'Accounts.Contracts', 'Contract.g.cs'))
        self.assertEqual(self.read('app', 'tests', 'Spec', 'Accounts', 'AccountsSpec.cs'), mine)
        self.kit('--check')

    def test_what_cannot_be(self):
        say = lambda *args: self.fll('dotnet', *args)
        code, said = say('payments.fll', '-o', 'app')
        self.assertEqual((code, 'reads Account of Accounts' in said), (2, True))
        self.assertFalse(os.path.exists(self.path('app')))
        self.assertEqual(say('accounts.fll')[0], 2)
        self.assertEqual(say('gone.fll', '-o', 'app')[0], 2)
        self.assertEqual(say('accounts.fll', '-o', 'app', '--name', 'my-bank')[0], 2)
        self.assertIn('the same context', say('accounts.fll', 'accounts.fll', '-o', 'app')[1])
        self.write(self.read('accounts.fll').replace('balance = 0', 'balans = 0'), 'bad.fll')
        code, said = say('bad.fll', '-o', 'app')
        self.assertEqual((code, 'fll check bad.fll' in said), (1, True))
        os.makedirs(self.path('app', 'src', 'Kernel'))
        self.write('mine', 'app', 'src', 'Kernel', 'Kernel.g.cs')
        self.assertIn('not made by this command', say('accounts.fll', '-o', 'app')[1])
        self.assertEqual(self.read('app', 'src', 'Kernel', 'Kernel.g.cs'), 'mine')

    def test_an_event_in_two_kinds(self):
        self.write(ODD.replace('emits task.made(task) ', 'emits task.made(by = "robot") '), 'odd.fll')
        code, said = self.fll('dotnet', 'odd.fll', '-o', 'odd')
        self.assertEqual((code, 'task.made carries by in two kinds' in said), (1, True))

    def test_the_example_is_of_today(self):
        made, own = dotnet.files([contract.Contract(os.path.join(BANK, f)) for f in ('accounts.fll', 'payments.fll')], 'Bank', 'net10.0', os.path.join(BANK, 'dotnet'))
        self.assertEqual([p for p, text in made.items() if kit.read(p) != text], [])
        self.assertEqual([p for p in own if not os.path.exists(p)], [])
        for c in ('Accounts', 'Payments'):
            pack = os.path.join(BANK, 'dotnet', 'tests', 'Rules', 'packs', c)
            self.assertEqual(gate.read(pack)[0]['file'], gate.mark(os.path.join(BANK, f'{c.lower()}.fll')), 'make them again: fll pack')
            for f in ('gate.py', 'play.py'):
                self.assertEqual(kit.read(os.path.join(pack, f)), kit.read(os.path.join(ROOT, 'apptest', f)))


@unittest.skipUnless(shutil.which('dotnet'), 'the .NET SDK is not here')
class What_it_does(Kit):
    def setUp(self):
        super().setUp()
        shutil.copytree(os.path.join(BANK, 'dotnet'), self.path('bank', 'dotnet'), ignore=shutil.ignore_patterns('bin', 'obj'))
        for f in ('accounts.fll', 'payments.fll'):
            shutil.copy(os.path.join(BANK, f), self.path('bank'))

    def build(self, *at, ends=0):
        code, said = self.run_('dotnet', 'build', self.path(*at), '-o', self.path('bin'))
        self.assertEqual(code, ends, said)
        return said

    def play(self, context, app='Bank'):
        pack = self.path('bank', 'dotnet', 'tests', 'Rules', 'packs', context)
        return self.run_(sys.executable, os.path.join(pack, 'gate.py'), '--', 'dotnet', self.path('bin', f'{app}.Spec.dll'), context)

    def test_the_bank(self):
        """right as it is, and each of these mistakes is noticed"""
        self.build('bank', 'dotnet', 'tests', 'Spec')
        for context in ('Accounts', 'Payments'):
            code, said = self.play(context)
            self.assertEqual((code, ' 0 otherwise' in said), (0, True), said)
        self.assertEqual(self.run_('dotnet', self.path('bin', 'Bank.Spec.dll'), 'boundaries')[0], 0)
        src = ('bank', 'dotnet', 'src')
        self.change('if (Balance != 0) throw', 'if (Balance < 0) throw', *src, 'Accounts', 'Account.cs')
        self.change('        target.Book(other, amount);\n', '', *src, 'Accounts', 'Account.cs')
        self.change('if (actor == Requester) throw new Refused(FourEyes);', '', *src, 'Payments', 'Payment.cs')
        self.change('if (payment.Status == PaymentStatus.Approved) publish(Approved(payment));', 'publish(Approved(payment));', *src, 'Payments', 'PaymentsModule.cs')
        self.change('Contracts/Bank.Payments.Contracts.csproj" />', 'Contracts/Bank.Payments.Contracts.csproj" />\n    <ProjectReference Include="../Accounts/Bank.Accounts.csproj" />', *src, 'Payments', 'Bank.Payments.csproj')
        self.change('StartsWith = AccountsSettings.OfTheSpec;', 'StartsWith = new(5000000);', *src, 'Accounts', 'AccountsModule.cs')
        self.write('namespace Bank.Payments;\npublic static class Peek { public static decimal At(Bank.Accounts.Account a) => a.Balance; }\n', *src, 'Payments', 'Peek.cs')
        self.build('bank', 'dotnet', 'tests', 'Spec')
        code, said = self.play('Accounts')
        self.assertEqual((code, 'close: accepted, must be refused as not_empty' in said, 'transfer: ' in said), (1, True, True), said)
        self.assertIn('max_overdraft: the app runs with 5000000, and the spec says 500000', said)
        code, said = self.play('Payments')
        self.assertEqual((code, 'four_eyes' in said, 'request: ' in said), (1, True, True), said)
        code, said = self.run_('dotnet', self.path('bin', 'Bank.Spec.dll'), 'boundaries')
        self.assertEqual((code, 'Bank.Payments uses Bank.Accounts: of another context it may only use the contract' in said), (1, True), said)

    LOOK = """using System;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using Bank.Rules;
Console.OutputEncoding = new System.Text.UTF8Encoding(false);
if (args[0] == "judge")
    foreach (var x in File.ReadLines(args[1]).Select(l => JsonNode.Parse(l)!.AsArray()))
    {
        var said = Judge.Otherwise(x[0]!.AsObject(), x[1]!.AsObject(), out var hidden);
        Console.WriteLine(new JsonArray(said, new JsonArray([.. hidden.Select(h => (JsonNode)h)])).ToJsonString());
    }
else
    foreach (var context in new[] { "Accounts", "Payments" })
    {
        var pack = new Pack(context);
        foreach (var name in pack.Tests.Keys) if (await pack.Wrong(name) is { } wrong) Console.WriteLine($"{context} {name}|{wrong.Split('\\n')[0]}");
        Console.WriteLine($"{context} {pack.Tests.Count} {await pack.SaysSomething()} {pack.Made == Bank.Spec.Contexts.Made[context]}");
        foreach (var door in pack.Unspoken()) Console.WriteLine($"door {context} {door}");
    }
"""

    def look(self, *args):
        """what `dotnet test` is made of, without xunit: that would have to be fetched"""
        at = ('bank', 'dotnet', 'tests', 'Look')
        os.makedirs(self.path(*at), exist_ok=True)
        self.write(self.LOOK, *at, 'Look.cs')
        self.write(dotnet.project('net10.0', ['../Spec/Bank.Spec.csproj'], '    <OutputType>Exe</OutputType>\n', extra='    <Compile Include="../Rules/Judge.g.cs" />\n    <Compile Include="../Rules/Pack.g.cs" />\n    '
                                  '<None Include="../Rules/packs/**" LinkBase="packs" CopyToOutputDirectory="PreserveNewest" />\n'), *at, 'Look.csproj')
        self.build(*at)
        code, said = self.run_('dotnet', self.path('bin', 'Look.dll'), *args)
        self.assertEqual(code, 0, said)
        return said.splitlines()

    def test_the_judge_in_c_sharp_says_what_the_one_in_python_says(self):
        """of right and wrong answers to real tests, and to tests in which it is hard to tell which new thing is which"""
        cases = judged.cases([os.path.dirname(p) for p in sorted(glob.glob(os.path.join(ROOT, 'examples', '**', 'kept.json.gz'), recursive=True)) if 'bin' not in p.split(os.sep)], 6000)
        self.write('\n'.join(map(json.dumps, cases)), 'cases.txt')
        said = self.look('judge', self.path('cases.txt'))
        self.assertEqual(len(said), len(cases))
        must = [judged.verdict(*c) for c in cases]
        self.assertEqual([(c, m, s) for c, m, s in zip(cases, must, said) if m != json.loads(s)][:2], [])
        self.assertTrue(1000 < sum(m[0] is None for m in must) < 5000)

    def test_the_kept_tests_without_python(self):
        """the same tests go wrong as with gate.py; what is known may be, and a bug that was mended may not"""
        self.assertEqual(self.look('packs'), ['Accounts 130 True True', 'Payments 210 True True'])
        self.change('if (Balance != 0) throw', 'if (Balance < 0) throw', 'bank', 'dotnet', 'src', 'Accounts', 'Account.cs')
        self.change('        target.Book(other, amount);\n', '', 'bank', 'dotnet', 'src', 'Accounts', 'Account.cs')
        wrong = [line for line in self.look('packs') if '|' in line]
        _, said = self.play('Accounts')
        self.assertEqual(sorted(re.search(r'^Accounts (\S+): ', w)[1] for w in wrong), sorted(re.findall(r'(?m)^ +test (\S+): ', said)))
        self.assertEqual(sorted({w.split('|')[1] for w in wrong}), sorted(set(re.findall(r'(?m)^  ✗ (.*)', said))))
        pack = self.path('bank', 'dotnet', 'tests', 'Rules', 'packs', 'Accounts')
        with open(os.path.join(pack, 'known.json'), 'w', encoding='utf-8') as f:
            json.dump({'differences': {w.split('|')[1]: 'we know' for w in wrong}, 'gaps': {}}, f)
        os.makedirs(os.path.join(pack, 'bugs'))
        bug = next(t for t in gate.read(pack)[0]['tests'] if wrong[0].startswith(f'Accounts {t["id"]}: '))
        with open(os.path.join(pack, 'bugs', 'one.json'), 'w', encoding='utf-8') as f:
            json.dump([bug], f)
        wrong = [line for line in self.look('packs') if '|' in line]
        self.assertEqual((len(wrong), 'bugs/one.json' in wrong[0], 'a bug that was mended is back' in wrong[0]), (1, True, True), wrong)

    def test_a_door_that_no_rule_speaks_of(self):
        """a new public method is seen by itself; what is said of a door must be a name of the spec"""
        module, spec = (('bank', 'dotnet', *p) for p in (('src', 'Accounts', 'AccountsModule.cs'), ('tests', 'Spec', 'Accounts', 'AccountsSpec.cs')))
        self.change('    Account Known(AccountId', '    public void Erase() { }\n    public void Erase(AccountId one) { }\n    public void Wipe() { }\n    Account Known(AccountId', *module)
        self.change('credit, debit, transfer"', 'credit, debit, move"', *spec)
        self.change('"apart: shows another context what the spec publishes"', '"apart: "', *spec)
        self.change('        _ => null,', '        "Wipe" => " , ",\n        _ => null,', *spec)
        said = [line for line in self.look('packs') if line.startswith('door')]
        must = ['Erase: the app can do this, and the spec does not speak of it', 'Find: the app can do this, and the spec does not speak of it',
                'Handle: the adapter says that this is move, and the spec has no such command or query', 'Wipe: the app can do this, and the spec does not speak of it']
        self.assertEqual(said, [f'door Accounts {x}' for x in must])
        code, told = self.play('Accounts')
        self.assertEqual((code, [x for x in must if x in told]), (1, must), told)

    def test_a_changed_spec_stops_the_build(self):
        self.change('close(known account)', 'shut(known account)', 'bank', 'accounts.fll')
        self.assertEqual(self.fll('dotnet', 'bank/accounts.fll', 'bank/payments.fll', '-o', 'bank/dotnet')[0], 0)
        self.assertRegex(self.build('bank', 'dotnet', 'src', 'Accounts', ends=1), r"AccountsModule\.cs.*'Close'")

    def test_a_start_runs_and_proves_nothing(self):
        self.write(ODD, 'odd.fll')
        self.assertEqual(self.fll('dotnet', 'odd.fll', '-o', 'odd')[0], 0)
        self.build('odd', 'tests', 'Spec')
        code, said = self.fll('play', 'odd.fll', '--once', '--', 'dotnet', self.path('bin', 'Odd.Spec.dll'), 'Odd.Things')
        self.assertEqual(code, 1, said)
        self.assertIn('0 passed, 0 otherwise', said)
        self.assertIn('OddThingsSpec.Lay is not filled in yet', said)
        # an app that keeps what it is given and changes nothing: every kind of value comes back as it went in, and every refusal and change is missed
        text = self.read('odd', 'tests', 'Spec', 'Odd.Things', 'OddThingsSpec.cs')
        for name, now in (('Lay', 'kept = s; return Task.CompletedTask;'), ('Do', 'if (command is HoldCommand h && h.Hold > kept!.Most) throw new Refused(OddThingsReason.TooMuch); return Task.CompletedTask;'), ('Holds', 'return Task.FromResult(kept!);')):
            text = text.replace(f'throw new Todo("OddThingsSpec.{name}");', now)
        self.write(text.replace('    protected override Task Lay', '    OddThingsSituation? kept;\n    protected override Task Lay'), 'odd', 'tests', 'Spec', 'Odd.Things', 'OddThingsSpec.cs')
        self.build('odd', 'tests', 'Spec')
        code, said = self.fll('play', 'odd.fll', '--once', '--', 'dotnet', self.path('bin', 'Odd.Spec.dll'), 'Odd.Things')
        self.assertEqual((code, 'crashed' in said, bool(re.search(r'[1-9]\d* passed', said))), (1, False, True), said)
        self.assertNotRegex(said, r'Task task1\.(slot|due|price|why)')


if __name__ == '__main__':
    unittest.main()
