using Bank.Accounts.Contracts;
using Bank.Kernel;
using Bank.Payments.Contracts;
using static Bank.Payments.Contracts.PaymentsReason;
namespace Bank.Payments;

public interface IPayments { Payment? Find(PaymentId id); void Add(Payment payment); }

/// <summary>The front door of this context. Of an account it knows only what Accounts publishes</summary>
public sealed class PaymentsModule(IPayments payments, IReadAccount accounts, Func<PersonId, bool> isApprover, decimal largeFrom, Action<IEvent> publish)
{
    /// <summary>The numbers that the app starts with: those of the spec, so they cannot be others</summary>
    public static readonly PaymentsSettings StartsWith = PaymentsSettings.OfTheSpec;

    public async Task Handle(ICommand command, PersonId actor)
    {
        switch (command)
        {
            case Request c:
                if (payments.Find(c.Id) is not null) throw new Refused(DuplicatePayment);
                var source = await accounts.Find(c.Source) ?? throw new Refused(UnknownSource);
                if (await accounts.Find(c.Target) is null) throw new Refused(UnknownTarget);
                var payment = Payment.Request(c, actor, source, largeFrom);
                payments.Add(payment);
                if (payment.Status == PaymentStatus.Approved) publish(Approved(payment));
                break;
            case Approve c:
                if (!isApprover(actor)) throw new Refused(Forbidden);
                var waiting = Known(c.Payment);
                waiting.Approve(actor);
                publish(Approved(waiting));
                break;
            case Settle c:
                Known(c.Payment).End(PaymentStatus.Settled);
                publish(new PaymentSettled(c.Payment));
                break;
            case Fail c:
                Known(c.Payment).End(PaymentStatus.Refused);
                publish(new PaymentFailed(c.Payment, c.Why));
                break;
            default: throw new NotImplementedException();
        }
    }

    static PaymentApproved Approved(Payment p) => new(p.Id, p.Source, p.Target, p.Amount);

    Payment Known(PaymentId id) => payments.Find(id) ?? throw new Refused(UnknownPayment);
}
