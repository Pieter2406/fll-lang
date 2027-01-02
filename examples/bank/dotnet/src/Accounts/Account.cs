using Bank.Accounts.Contracts;
using Bank.Kernel;
using static Bank.Accounts.Contracts.AccountsReason;
namespace Bank.Accounts;

public sealed record Entry(EntryId Id, decimal Amount);

/// <summary>The aggregate: nothing else changes a balance</summary>
public sealed class Account(AccountId id, PersonId holder, decimal overdraft, decimal balance, AccountStatus status, IEnumerable<Entry> entries)
{
    readonly List<Entry> entries = [.. entries];
    public AccountId Id => id;
    public PersonId Holder => holder;
    public decimal Overdraft => overdraft;
    public decimal Balance { get; private set; } = balance;
    public AccountStatus Status { get; private set; } = status;
    public IReadOnlyList<Entry> Entries => entries;

    public static Account Open(OpenAccount c, decimal maxOverdraft)
    {
        if (c.Overdraft < 0) throw new Refused(NegativeOverdraft);                   // R1
        if (c.Overdraft > maxOverdraft) throw new Refused(OverdraftTooHigh);         // R2
        return new(c.Id, c.Holder, c.Overdraft, 0, AccountStatus.Open, []);
    }

    public void Block()
    {
        if (Status != AccountStatus.Open) throw new Refused(NotOpen);                // R4
        Status = AccountStatus.Blocked;
    }

    public void Close()
    {
        if (Status == AccountStatus.Closed) throw new Refused(AlreadyClosed);        // R6
        if (Balance != 0) throw new Refused(NotEmpty);                               // R7
        Status = AccountStatus.Closed;
    }

    public void Credit(EntryId entry, decimal amount)
    {
        if (amount <= 0) throw new Refused(NoAmount);                                // R9
        if (Status == AccountStatus.Closed) throw new Refused(IsClosed);             // R10
        Book(entry, amount);
    }

    public void Debit(EntryId entry, decimal amount)
    {
        if (amount <= 0) throw new Refused(NoAmount);                                // R9
        if (Status != AccountStatus.Open) throw new Refused(NotOpen);                // R12
        if (Balance - amount < -Overdraft) throw new Refused(InsufficientFunds);     // R13
        Book(entry, -amount);
    }

    /// <summary>Out of one account and into the other: done whole or not at all</summary>
    public void TransferTo(Account target, EntryId entry, EntryId other, decimal amount)
    {
        if (amount <= 0) throw new Refused(NoAmount);                                // R18
        if (target == this) throw new Refused(SameAccount);                          // R19
        if (Status != AccountStatus.Open) throw new Refused(SourceNotOpen);          // R21
        if (target.Status == AccountStatus.Closed) throw new Refused(TargetClosed);  // R22
        if (Balance - amount < -Overdraft) throw new Refused(InsufficientFunds);     // R23
        Book(entry, -amount);
        target.Book(other, amount);
    }

    void Book(EntryId entry, decimal amount)
    {
        entries.Add(new(entry, amount));
        Balance += amount;
    }
}
