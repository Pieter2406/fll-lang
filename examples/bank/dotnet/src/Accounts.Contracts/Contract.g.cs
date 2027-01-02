// Made from accounts.fll by `fll dotnet`. Do not change it here: change the spec, and run that again.
#nullable enable
namespace Bank.Accounts.Contracts;
using global::System;
using global::System.Collections.Generic;
using global::System.Threading.Tasks;
using global::Bank.Kernel;

/// <summary>money that the bank keeps for one holder.</summary>
public readonly record struct AccountId(string Value) : IId { public override string ToString() => Value; }
/// <summary>one change of the balance of an Account, kept for ever.</summary>
public readonly record struct EntryId(string Value) : IId { public override string ToString() => Value; }
public enum AccountStatus { Open, Blocked, Closed }

/// <summary>Why Accounts may refuse something</summary>
public enum AccountsReason { AlreadyClosed, DuplicateAccount, DuplicateEntry, Forbidden, InsufficientFunds, IsClosed, NegativeOverdraft, NoAmount, NotEmpty, NotOpen, OverdraftTooHigh, SameAccount, SourceNotOpen, TargetClosed, UnknownAccount, UnknownSource, UnknownTarget }

/// <summary>The numbers that Accounts runs with, as the spec writes them: of money that is cents, of a time the minutes after midnight, and of a day such as 03-31 the number 331</summary>
public sealed record AccountsSettings(long MaxOverdraft)
{
    /// <summary>What the spec says now. Code that takes its numbers from here never has another one</summary>
    public static readonly AccountsSettings OfTheSpec = new(500000);
}

/// <summary>May be refused: Forbidden (by Clerk), DuplicateAccount, NegativeOverdraft (R1), OverdraftTooHigh (R2)</summary>
public sealed record OpenAccount(AccountId Id, PersonId Holder, decimal Overdraft) : ICommand;

/// <summary>May be refused: Forbidden (by Clerk), UnknownAccount, NotOpen (R4)</summary>
public sealed record Block(AccountId Account) : ICommand;

/// <summary>May be refused: Forbidden (by Clerk), UnknownAccount, AlreadyClosed (R6), NotEmpty (R7)</summary>
public sealed record Close(AccountId Account) : ICommand;

/// <summary>May be refused: DuplicateEntry, UnknownAccount, IsClosed (R10), NoAmount (R9)</summary>
public sealed record Credit(EntryId Id, AccountId Account, decimal Amount) : ICommand;

/// <summary>May be refused: DuplicateEntry, UnknownAccount, NotOpen (R12), InsufficientFunds (R13), NoAmount (R9)</summary>
public sealed record Debit(EntryId Id, AccountId Account, decimal Amount) : ICommand;

/// <summary>May be refused: DuplicateEntry, UnknownSource, UnknownTarget, NoAmount (R18), SameAccount (R19), SourceNotOpen (R21), TargetClosed (R22), InsufficientFunds (R23)</summary>
public sealed record Transfer(EntryId Id, AccountId Source, AccountId Target, decimal Amount) : ICommand;

[Called("account.opened")]
public sealed record AccountOpened(AccountId Id, PersonId Holder) : IEvent;

[Called("account.blocked")]
public sealed record AccountBlocked(AccountId Account) : IEvent;

[Called("account.closed")]
public sealed record AccountClosed(AccountId Account) : IEvent;

[Called("account.credited")]
public sealed record AccountCredited(EntryId Entry, AccountId Account, decimal Amount) : IEvent;

[Called("account.debited")]
public sealed record AccountDebited(EntryId Entry, AccountId Account, decimal Amount) : IEvent;

[Called("account.transferred")]
public sealed record AccountTransferred(EntryId Entry, AccountId Source, AccountId Target, decimal Amount) : IEvent;

/// <summary>All that another context may know of Account</summary>
public sealed record AccountView(PersonId Holder, AccountStatus Status);
public interface IReadAccount { Task<AccountView?> Find(AccountId id); }
