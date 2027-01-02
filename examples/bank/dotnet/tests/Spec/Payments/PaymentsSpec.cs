// Connects Payments to the tests of its spec: what `fll dotnet` started, filled in. Accounts is not there: what it publishes is all that Payments may know.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Bank.Accounts.Contracts;
using Bank.Kernel;
using Bank.Payments;
using Bank.Payments.Contracts;
namespace Bank.Spec;

public sealed class PaymentsSpec : SpecAdapter<PaymentsSituation>
{
    readonly InMemory store = new();
    PaymentsSituation before = new();
    PaymentsModule? module;

    protected override Task Lay(PaymentsSituation s, Action<IEvent> publish)
    {
        before = s;
        foreach (var p in s.PaymentRows) store.Add(new(p.Id, p.Source, p.Target, p.Amount, p.Requester, p.Approver, p.Status));
        module = new(store, new Published(s.AccountRows), s.Approvers.Contains, s.LargeFrom / 100m, publish);
        return Task.CompletedTask;
    }

    protected override Task Do(ICommand command, PersonId actor) => module!.Handle(command, actor);

    protected override Task<PaymentsSituation> Holds() => Task.FromResult(new PaymentsSituation
    {
        AccountRows = before.AccountRows,                      // Payments has no way to change them
        PaymentRows = [.. store.Values.Select(p => new PaymentsPaymentRow(p.Id, p.Source, p.Target, p.Amount, p.Requester, p.Approver, p.Status))],
    });

    protected override object? RunsWith() => PaymentsModule.StartsWith;

    sealed class InMemory : Dictionary<PaymentId, Payment>, IPayments
    {
        public Payment? Find(PaymentId id) => this.GetValueOrDefault(id);
        public void Add(Payment p) => Add(p.Id, p);
    }

    sealed class Published(IReadOnlyList<PaymentsAccountRow> accounts) : IReadAccount
    {
        public Task<AccountView?> Find(AccountId id) => Task.FromResult(accounts.Where(a => a.Id == id).Select(a => new AccountView(a.Holder, a.Status)).SingleOrDefault());
    }
}
