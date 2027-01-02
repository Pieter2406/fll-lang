// Made from payments.fll by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

import bank.accounts.contract.Accounts;
import bank.kernel.Called;
import bank.kernel.PersonId;
import bank.payments.contract.Payments;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;
import java.util.Set;

/** What is there, in a test of Payments */
public record PaymentsSituation(
        @Called("given") PaymentsSituation.Things there,
        /** Let the app believe that it is this time */
        @Called("now") LocalDateTime now,
        @Called("actor") PersonId actor,
        /** A setting, the number as the spec has it: of money that is cents */
        @Called("settings large_from") long largeFrom,
        /** Who is in this list */
        @Called("lists approvers") Set<PersonId> approvers) {

    /** One Payment */
    public record PaymentRow(@Called("the name of the thing") Payments.PaymentId id, Accounts.AccountId source, Accounts.AccountId target, BigDecimal amount, PersonId requester, Optional<PersonId> approver, Payments.PaymentStatus status) { }

    /** One Account, of which Payments only knows this */
    public record AccountRow(@Called("the name of the thing") Accounts.AccountId id, PersonId holder, Accounts.AccountStatus status) { }

    /** All that Payments holds */
    public record Things(@Called("Payment") List<PaymentRow> paymentRows, @Called("Account") List<AccountRow> accountRows) { }
}
