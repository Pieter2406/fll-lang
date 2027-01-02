using Bank.Accounts.Contracts;
using Bank.Kernel;
using Bank.Payments.Contracts;
using static Bank.Payments.Contracts.PaymentsReason;
namespace Bank.Payments;

public sealed class Payment(PaymentId id, AccountId source, AccountId target, decimal amount, PersonId requester, PersonId? approver, PaymentStatus status)
{
    public PaymentId Id => id;
    public AccountId Source => source;
    public AccountId Target => target;
    public decimal Amount => amount;
    public PersonId Requester => requester;
    public PersonId? Approver { get; private set; } = approver;
    public PaymentStatus Status { get; private set; } = status;

    public static Payment Request(Request r, PersonId actor, AccountView source, decimal largeFrom)
    {
        if (actor != source.Holder) throw new Refused(NotYours);                     // P1
        if (r.Source == r.Target) throw new Refused(SameAccount);                    // P2
        if (r.Amount <= 0) throw new Refused(NoAmount);                              // P3
        if (source.Status != AccountStatus.Open) throw new Refused(SourceNotOpen);   // P4
        return new(r.Id, r.Source, r.Target, r.Amount, actor, null, r.Amount >= largeFrom ? PaymentStatus.Waiting : PaymentStatus.Approved);
    }

    public void Approve(PersonId actor)
    {
        if (Status != PaymentStatus.Waiting) throw new Refused(NotWaiting);          // P7
        if (actor == Requester) throw new Refused(FourEyes);                         // P8
        (Status, Approver) = (PaymentStatus.Approved, actor);
    }

    public void End(PaymentStatus status)
    {
        if (Status != PaymentStatus.Approved) throw new Refused(NotApproved);        // P10
        Status = status;
    }
}
