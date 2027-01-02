package bank.payments;

import bank.payments.contract.Payments.PaymentId;
import java.util.Optional;

public interface PaymentStore {
    Optional<Payment> find(PaymentId id);

    void add(Payment payment);
}
