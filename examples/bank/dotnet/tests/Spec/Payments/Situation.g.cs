// Made from payments.fll by `fll dotnet`. Do not change it here: change the spec, and run that again.
#nullable enable
namespace Bank.Spec;
using global::System;
using global::System.Collections.Generic;
using global::System.Threading.Tasks;
using global::Bank.Kernel;
using global::Bank.Payments.Contracts;
using global::Bank.Accounts.Contracts;

/// <summary>One Payment</summary>
public sealed record PaymentsPaymentRow([Called("the name of the thing")] PaymentId Id, AccountId Source, AccountId Target, decimal Amount, PersonId Requester, PersonId? Approver, PaymentStatus Status);
/// <summary>One Account, of which Payments only knows this</summary>
public sealed record PaymentsAccountRow([Called("the name of the thing")] AccountId Id, PersonId Holder, AccountStatus Status);

/// <summary>What is there, in a test of Payments</summary>
public sealed record PaymentsSituation
{
    [Called("Payment")] public IReadOnlyList<PaymentsPaymentRow> PaymentRows { get; init; } = [];
    [Called("Account")] public IReadOnlyList<PaymentsAccountRow> AccountRows { get; init; } = [];

    /// <summary>Let the app believe that it is this time</summary>
    [Called("now")] public DateTime Now { get; init; }
    [Called("actor")] public PersonId Actor { get; init; }
    /// <summary>A setting, the number as the spec has it: of money that is cents</summary>
    [Called("settings large_from")] public long LargeFrom { get; init; }
    /// <summary>Who is in this list</summary>
    [Called("lists approvers")] public IReadOnlySet<PersonId> Approvers { get; init; } = new HashSet<PersonId>();
}
