// Made from payments.fll by `fll java`. Do not change it here: change the spec, and run that again.
package bank.payments.contract;

import bank.accounts.contract.Accounts;
import bank.kernel.Called;
import bank.kernel.Id;
import java.math.BigDecimal;

/** What Payments says to who uses it: names and types, no behaviour */
public final class Payments {
    private Payments() { }

    /** an order to move money from one Account to another. */
    public record PaymentId(String value) implements Id { @Override public String toString() { return value; } }
    public enum PaymentStatus { WAITING, APPROVED, SETTLED, REFUSED }

    /** Why Payments may refuse something */
    public enum Reason implements bank.kernel.Reason { DUPLICATE_PAYMENT, FORBIDDEN, FOUR_EYES, NO_AMOUNT, NOT_APPROVED, NOT_WAITING, NOT_YOURS, SAME_ACCOUNT, SOURCE_NOT_OPEN, UNKNOWN_PAYMENT, UNKNOWN_SOURCE, UNKNOWN_TARGET }

    /** The numbers that Payments runs with, as the spec writes them: of money that is cents, of a time the minutes after midnight, and of a day such as 03-31 the number 331 */
    public record Settings(long largeFrom) {
        /** What the spec says now. Code that takes its numbers from here never has another one */
        public static final Settings OF_THE_SPEC = new Settings(1000000L);
    }

    /** All that can be asked of Payments. A switch over it needs no default: a new one in the spec does not compile until the code knows it */
    public sealed interface Command extends bank.kernel.Command { }

    /** All that can happen in Payments. A switch over it needs no default: a new one in the spec does not compile until the code knows it */
    public sealed interface Event extends bank.kernel.Event { }

    /** May be refused: DUPLICATE_PAYMENT, UNKNOWN_SOURCE, UNKNOWN_TARGET, NOT_YOURS (P1), SAME_ACCOUNT (P2), NO_AMOUNT (P3), SOURCE_NOT_OPEN (P4) */
    public record Request(PaymentId id, Accounts.AccountId source, Accounts.AccountId target, BigDecimal amount) implements Command { }

    /** May be refused: FORBIDDEN (by Approver), UNKNOWN_PAYMENT, NOT_WAITING (P7), FOUR_EYES (P8) */
    public record Approve(PaymentId payment) implements Command { }

    /** May be refused: UNKNOWN_PAYMENT, NOT_APPROVED (P10) */
    public record Settle(PaymentId payment) implements Command { }

    /** May be refused: UNKNOWN_PAYMENT, NOT_APPROVED (P10) */
    public record Fail(PaymentId payment, String why) implements Command { }

    @Called("payment.approved")
    public record PaymentApproved(PaymentId id, Accounts.AccountId source, Accounts.AccountId target, BigDecimal amount) implements Event { }

    @Called("payment.settled")
    public record PaymentSettled(PaymentId payment) implements Event { }

    @Called("payment.failed")
    public record PaymentFailed(PaymentId payment, String why) implements Event { }
}
