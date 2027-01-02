// Connects Payments to the tests of its spec: what `fll java` started, filled in. Accounts is not there: what it publishes is all that Payments may know.
package bank.spec;

import bank.accounts.contract.Accounts.AccountView;
import bank.kernel.Event;
import bank.kernel.PersonId;
import bank.payments.Payment;
import bank.payments.PaymentStore;
import bank.payments.PaymentsModule;
import bank.payments.contract.Payments;
import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.function.Consumer;

public final class PaymentsSpec extends SpecAdapter<PaymentsSituation, PaymentsSituation.Things, Payments.Command> {
    private final InMemory store = new InMemory();
    private PaymentsSituation before;
    private PaymentsModule module;

    @Override
    protected void lay(PaymentsSituation s, Consumer<Event> publish) {
        before = s;
        for (var p : s.there().paymentRows()) store.add(new Payment(p.id(), p.source(), p.target(), p.amount(), p.requester(), p.approver(), p.status()));
        module = new PaymentsModule(store, id -> s.there().accountRows().stream().filter(a -> a.id().equals(id)).map(a -> new AccountView(a.holder(), a.status())).findFirst(),
            s.approvers()::contains, BigDecimal.valueOf(s.largeFrom(), 2), publish);
    }

    @Override
    protected void act(Payments.Command command, PersonId actor) { module.handle(command, actor); }

    @Override
    protected Record runsWith() { return PaymentsModule.STARTS_WITH; }

    @Override
    protected PaymentsSituation.Things holds() {
        return new PaymentsSituation.Things(
            store.all.values().stream().map(p -> new PaymentsSituation.PaymentRow(p.id(), p.source(), p.target(), p.amount(), p.requester(), p.approver(), p.status())).toList(),
            before.there().accountRows());                     // Payments has no way to change them
    }

    private static final class InMemory implements PaymentStore {
        final Map<Payments.PaymentId, Payment> all = new LinkedHashMap<>();

        @Override public Optional<Payment> find(Payments.PaymentId id) { return Optional.ofNullable(all.get(id)); }

        @Override public void add(Payment p) { all.put(p.id(), p); }
    }
}
