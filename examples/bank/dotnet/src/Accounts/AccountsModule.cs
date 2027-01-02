using Bank.Accounts.Contracts;
using Bank.Kernel;
using static Bank.Accounts.Contracts.AccountsReason;
namespace Bank.Accounts;

public interface IAccounts
{
    Account? Find(AccountId id);
    bool Knows(EntryId entry);
    void Add(Account account);
}

/// <summary>The front door of this context</summary>
public sealed class AccountsModule(IAccounts accounts, Func<PersonId, bool> isClerk, decimal maxOverdraft, Action<IEvent> publish) : IReadAccount
{
    /// <summary>The numbers that the app starts with: those of the spec, so they cannot be others</summary>
    public static readonly AccountsSettings StartsWith = AccountsSettings.OfTheSpec;

    public Task<AccountView?> Find(AccountId id) => Task.FromResult(accounts.Find(id) is { } a ? new AccountView(a.Holder, a.Status) : null);

    public void Handle(ICommand command, PersonId actor)
    {
        if (command is OpenAccount or Contracts.Block or Close && !isClerk(actor)) throw new Refused(Forbidden);
        publish(Done(command));
    }

    IEvent Done(ICommand command)
    {
        switch (command)
        {
            case OpenAccount c:
                if (accounts.Find(c.Id) is not null) throw new Refused(DuplicateAccount);
                accounts.Add(Account.Open(c, maxOverdraft));
                return new AccountOpened(c.Id, c.Holder);
            case Block c:
                Known(c.Account).Block();
                return new AccountBlocked(c.Account);
            case Close c:
                Known(c.Account).Close();
                return new AccountClosed(c.Account);
            case Credit c:
                New(c.Id);
                Known(c.Account).Credit(c.Id, c.Amount);
                return new AccountCredited(c.Id, c.Account, c.Amount);
            case Debit c:
                New(c.Id);
                Known(c.Account).Debit(c.Id, c.Amount);
                return new AccountDebited(c.Id, c.Account, c.Amount);
            case Transfer c:
                New(c.Id);
                Known(c.Source, UnknownSource).TransferTo(Known(c.Target, UnknownTarget), c.Id, new(Guid.NewGuid().ToString()), c.Amount);
                return new AccountTransferred(c.Id, c.Source, c.Target, c.Amount);
            default: throw new NotImplementedException();
        }
    }

    Account Known(AccountId id, AccountsReason otherwise = UnknownAccount) => accounts.Find(id) ?? throw new Refused(otherwise);

    /// <summary>A message may come twice: the same entry is booked once</summary>
    void New(EntryId entry) { if (accounts.Knows(entry)) throw new Refused(DuplicateEntry); }
}
