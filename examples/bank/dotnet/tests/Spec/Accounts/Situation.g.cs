// Made from accounts.fll by `fll dotnet`. Do not change it here: change the spec, and run that again.
#nullable enable
namespace Bank.Spec;
using global::System;
using global::System.Collections.Generic;
using global::System.Threading.Tasks;
using global::Bank.Kernel;
using global::Bank.Accounts.Contracts;

/// <summary>One Account</summary>
public sealed record AccountsAccountRow([Called("the name of the thing")] AccountId Id, PersonId Holder, decimal Balance, decimal Overdraft, AccountStatus Status);
/// <summary>One Entry</summary>
public sealed record AccountsEntryRow([Called("the name of the thing")] EntryId Id, AccountId Account, decimal Amount);

/// <summary>What is there, in a test of Accounts</summary>
public sealed record AccountsSituation
{
    [Called("Account")] public IReadOnlyList<AccountsAccountRow> AccountRows { get; init; } = [];
    [Called("Entry")] public IReadOnlyList<AccountsEntryRow> EntryRows { get; init; } = [];

    /// <summary>Let the app believe that it is this time</summary>
    [Called("now")] public DateTime Now { get; init; }
    [Called("actor")] public PersonId Actor { get; init; }
    /// <summary>A setting, the number as the spec has it: of money that is cents</summary>
    [Called("settings max_overdraft")] public long MaxOverdraft { get; init; }
    /// <summary>Who is in this list</summary>
    [Called("lists clerks")] public IReadOnlySet<PersonId> Clerks { get; init; } = new HashSet<PersonId>();
}
