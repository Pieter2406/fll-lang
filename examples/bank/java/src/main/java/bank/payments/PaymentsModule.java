package bank.payments;

import bank.accounts.contract.Accounts.AccountView;
import bank.accounts.contract.Accounts.ReadAccount;
import bank.kernel.PersonId;
import bank.kernel.Refused;
import bank.payments.contract.Payments.*;
import java.math.BigDecimal;
import java.util.function.Consumer;
import java.util.function.Predicate;

/** The front door of this context. Of an account it knows only what Accounts publishes */
public final class PaymentsModule {
    /** The numbers that the app starts with: those of the spec, so they cannot be others */
    public static final Settings STARTS_WITH = Settings.OF_THE_SPEC;

    private final PaymentStore payments;
    private final ReadAccount accounts;
    private final Predicate<PersonId> isApprover;
    private final BigDecimal largeFrom;
    private final Consumer<? super Event> publish;

    public PaymentsModule(PaymentStore payments, ReadAccount accounts, Predicate<PersonId> isApprover, BigDecimal largeFrom, Consumer<? super Event> publish) {
        this.payments = payments;
        this.accounts = accounts;
        this.isApprover = isApprover;
        this.largeFrom = largeFrom;
        this.publish = publish;
    }

    /** No default here: an action that the spec gets does not compile until it has its case */
    public void handle(Command command, PersonId actor) {
        switch (command) {
            case Request c -> {
                if (payments.find(c.id()).isPresent()) throw new Refused(Reason.DUPLICATE_PAYMENT);
                AccountView source = accounts.find(c.source()).orElseThrow(() -> new Refused(Reason.UNKNOWN_SOURCE));
                if (accounts.find(c.target()).isEmpty()) throw new Refused(Reason.UNKNOWN_TARGET);
                Payment payment = Payment.request(c, actor, source, largeFrom);
                payments.add(payment);
                if (payment.status() == PaymentStatus.APPROVED) publish.accept(approved(payment));
            }
            case Approve c -> {
                if (!isApprover.test(actor)) throw new Refused(Reason.FORBIDDEN);
                Payment waiting = known(c.payment());
                waiting.approve(actor);
                publish.accept(approved(waiting));
            }
            case Settle c -> {
                known(c.payment()).end(PaymentStatus.SETTLED);
                publish.accept(new PaymentSettled(c.payment()));
            }
            case Fail c -> {
                known(c.payment()).end(PaymentStatus.REFUSED);
                publish.accept(new PaymentFailed(c.payment(), c.why()));
            }
        }
    }

    private static PaymentApproved approved(Payment p) { return new PaymentApproved(p.id(), p.source(), p.target(), p.amount()); }

    private Payment known(PaymentId id) { return payments.find(id).orElseThrow(() -> new Refused(Reason.UNKNOWN_PAYMENT)); }
}
