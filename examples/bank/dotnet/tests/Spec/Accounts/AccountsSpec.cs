// Connects Accounts to the tests of its spec: what `fll dotnet` started, filled in. The store is a dictionary here; an app with a database gives it an empty one.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading.Tasks;
using Bank.Accounts;
using Bank.Accounts.Contracts;
using Bank.Kernel;
namespace Bank.Spec;

public sealed class AccountsSpec : SpecAdapter<AccountsSituation>
{
    readonly InMemory store = new();
    AccountsModule? module;

    protected override Task Lay(AccountsSituation s, Action<IEvent> publish)
    {
        foreach (var a in s.AccountRows)
            store.Add(new(a.Id, a.Holder, a.Overdraft, a.Balance, a.Status, s.EntryRows.Where(e => e.Account == a.Id).Select(e => new Entry(e.Id, e.Amount))));
        module = new(store, s.Clerks.Contains, s.MaxOverdraft / 100m, publish);
        return Task.CompletedTask;
    }

    protected override Task Do(ICommand command, PersonId actor)
    {
        module!.Handle(command, actor);
        return Task.CompletedTask;
    }

    protected override Task<AccountsSituation> Holds() => Task.FromResult(new AccountsSituation
    {
        AccountRows = [.. store.Values.Select(a => new AccountsAccountRow(a.Id, a.Holder, a.Balance, a.Overdraft, a.Status))],
        EntryRows = [.. store.Values.SelectMany(a => a.Entries.Select(e => new AccountsEntryRow(e.Id, a.Id, e.Amount)))],
    });

    protected override object? RunsWith() => AccountsModule.StartsWith;

    /// <summary>Every public method of the front door. A new one has no name here yet, and then the tests ask what it is</summary>
    protected override IReadOnlyDictionary<string, string?> Doors() => typeof(AccountsModule).GetMethods(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly).Select(m => m.Name).Distinct().ToDictionary(n => n, n => n switch
    {
        nameof(AccountsModule.Handle) => "open_account, block, close, credit, debit, transfer",
        nameof(AccountsModule.Find) => "apart: shows another context what the spec publishes",
        _ => null,
    });

    sealed class InMemory : Dictionary<AccountId, Account>, IAccounts
    {
        public Account? Find(AccountId id) => this.GetValueOrDefault(id);
        public bool Knows(EntryId entry) => Values.Any(a => a.Entries.Any(e => e.Id == entry));
        public void Add(Account a) => Add(a.Id, a);
    }
}
