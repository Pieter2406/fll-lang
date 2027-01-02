// Made from payments.fll by `fll dotnet`. Do not change it here: change the spec, and run that again.
#nullable enable
namespace Bank.Payments.Contracts;
using global::System;
using global::System.Collections.Generic;
using global::System.Threading.Tasks;
using global::Bank.Kernel;
using global::Bank.Accounts.Contracts;

/// <summary>an order to move money from one Account to another.</summary>
public readonly record struct PaymentId(string Value) : IId { public override string ToString() => Value; }
public enum PaymentStatus { Waiting, Approved, Settled, Refused }

/// <summary>Why Payments may refuse something</summary>
public enum PaymentsReason { DuplicatePayment, Forbidden, FourEyes, NoAmount, NotApproved, NotWaiting, NotYours, SameAccount, SourceNotOpen, UnknownPayment, UnknownSource, UnknownTarget }

/// <summary>The numbers that Payments runs with, as the spec writes them: of money that is cents, of a time the minutes after midnight, and of a day such as 03-31 the number 331</summary>
public sealed record PaymentsSettings(long LargeFrom)
{
    /// <summary>What the spec says now. Code that takes its numbers from here never has another one</summary>
    public static readonly PaymentsSettings OfTheSpec = new(1000000);
}

/// <summary>May be refused: DuplicatePayment, UnknownSource, UnknownTarget, NotYours (P1), SameAccount (P2), NoAmount (P3), SourceNotOpen (P4)</summary>
public sealed record Request(PaymentId Id, AccountId Source, AccountId Target, decimal Amount) : ICommand;

/// <summary>May be refused: Forbidden (by Approver), UnknownPayment, NotWaiting (P7), FourEyes (P8)</summary>
public sealed record Approve(PaymentId Payment) : ICommand;

/// <summary>May be refused: UnknownPayment, NotApproved (P10)</summary>
public sealed record Settle(PaymentId Payment) : ICommand;

/// <summary>May be refused: UnknownPayment, NotApproved (P10)</summary>
public sealed record Fail(PaymentId Payment, string Why) : ICommand;

[Called("payment.approved")]
public sealed record PaymentApproved(PaymentId Id, AccountId Source, AccountId Target, decimal Amount) : IEvent;

[Called("payment.settled")]
public sealed record PaymentSettled(PaymentId Payment) : IEvent;

[Called("payment.failed")]
public sealed record PaymentFailed(PaymentId Payment, string Why) : IEvent;
