package bank.payments;

import bank.accounts.contract.Accounts.AccountId;
import bank.accounts.contract.Accounts.AccountStatus;
import bank.accounts.contract.Accounts.AccountView;
import bank.kernel.PersonId;
import bank.kernel.Refused;
import bank.payments.contract.Payments.PaymentId;
import bank.payments.contract.Payments.PaymentStatus;
import bank.payments.contract.Payments.Reason;
import bank.payments.contract.Payments.Request;
import java.math.BigDecimal;
import java.util.Optional;

public final class Payment {
    private final PaymentId id;
    private final AccountId source;
    private final AccountId target;
    private final BigDecimal amount;
    private final PersonId requester;
    private PersonId approver;
    private PaymentStatus status;

    public Payment(PaymentId id, AccountId source, AccountId target, BigDecimal amount, PersonId requester, Optional<PersonId> approver, PaymentStatus status) {
        this.id = id;
        this.source = source;
        this.target = target;
        this.amount = amount;
        this.requester = requester;
        this.approver = approver.orElse(null);
        this.status = status;
    }

    static Payment request(Request r, PersonId actor, AccountView source, BigDecimal largeFrom) {
        refuseIf(!actor.equals(source.holder()), Reason.NOT_YOURS);                            // P1
        refuseIf(r.source().equals(r.target()), Reason.SAME_ACCOUNT);                          // P2
        refuseIf(r.amount().signum() <= 0, Reason.NO_AMOUNT);                                  // P3
        refuseIf(source.status() != AccountStatus.OPEN, Reason.SOURCE_NOT_OPEN);               // P4
        PaymentStatus first = r.amount().compareTo(largeFrom) >= 0 ? PaymentStatus.WAITING : PaymentStatus.APPROVED;
        return new Payment(r.id(), r.source(), r.target(), r.amount(), actor, Optional.empty(), first);
    }

    void approve(PersonId actor) {
        refuseIf(status != PaymentStatus.WAITING, Reason.NOT_WAITING);                         // P7
        refuseIf(actor.equals(requester), Reason.FOUR_EYES);                                   // P8
        status = PaymentStatus.APPROVED;
        approver = actor;
    }

    void end(PaymentStatus how) {
        refuseIf(status != PaymentStatus.APPROVED, Reason.NOT_APPROVED);                       // P10
        status = how;
    }

    private static void refuseIf(boolean wrong, Reason reason) { if (wrong) throw new Refused(reason); }

    public PaymentId id() { return id; }

    public AccountId source() { return source; }

    public AccountId target() { return target; }

    public BigDecimal amount() { return amount; }

    public PersonId requester() { return requester; }

    public Optional<PersonId> approver() { return Optional.ofNullable(approver); }

    public PaymentStatus status() { return status; }
}
