// Made from accounts.fll by `fll java`. Do not change it here: change the spec, and run that again.
package bank.accounts.contract;

import bank.kernel.Called;
import bank.kernel.Id;
import bank.kernel.PersonId;
import java.math.BigDecimal;
import java.util.Optional;

/** What Accounts says to who uses it: names and types, no behaviour */
public final class Accounts {
    private Accounts() { }

    /** money that the bank keeps for one holder. */
    public record AccountId(String value) implements Id { @Override public String toString() { return value; } }
    /** one change of the balance of an Account, kept for ever. */
    public record EntryId(String value) implements Id { @Override public String toString() { return value; } }
    public enum AccountStatus { OPEN, BLOCKED, CLOSED }

    /** Why Accounts may refuse something */
    public enum Reason implements bank.kernel.Reason { ALREADY_CLOSED, DUPLICATE_ACCOUNT, DUPLICATE_ENTRY, FORBIDDEN, INSUFFICIENT_FUNDS, IS_CLOSED, NEGATIVE_OVERDRAFT, NO_AMOUNT, NOT_EMPTY, NOT_OPEN, OVERDRAFT_TOO_HIGH, SAME_ACCOUNT, SOURCE_NOT_OPEN, TARGET_CLOSED, UNKNOWN_ACCOUNT, UNKNOWN_SOURCE, UNKNOWN_TARGET }

    /** The numbers that Accounts runs with, as the spec writes them: of money that is cents, of a time the minutes after midnight, and of a day such as 03-31 the number 331 */
    public record Settings(long maxOverdraft) {
        /** What the spec says now. Code that takes its numbers from here never has another one */
        public static final Settings OF_THE_SPEC = new Settings(500000L);
    }

    /** All that can be asked of Accounts. A switch over it needs no default: a new one in the spec does not compile until the code knows it */
    public sealed interface Command extends bank.kernel.Command { }

    /** All that can happen in Accounts. A switch over it needs no default: a new one in the spec does not compile until the code knows it */
    public sealed interface Event extends bank.kernel.Event { }

    /** May be refused: FORBIDDEN (by Clerk), DUPLICATE_ACCOUNT, NEGATIVE_OVERDRAFT (R1), OVERDRAFT_TOO_HIGH (R2) */
    public record OpenAccount(AccountId id, PersonId holder, BigDecimal overdraft) implements Command { }

    /** May be refused: FORBIDDEN (by Clerk), UNKNOWN_ACCOUNT, NOT_OPEN (R4) */
    public record Block(AccountId account) implements Command { }

    /** May be refused: FORBIDDEN (by Clerk), UNKNOWN_ACCOUNT, ALREADY_CLOSED (R6), NOT_EMPTY (R7) */
    public record Close(AccountId account) implements Command { }

    /** May be refused: DUPLICATE_ENTRY, UNKNOWN_ACCOUNT, IS_CLOSED (R10), NO_AMOUNT (R9) */
    public record Credit(EntryId id, AccountId account, BigDecimal amount) implements Command { }

    /** May be refused: DUPLICATE_ENTRY, UNKNOWN_ACCOUNT, NOT_OPEN (R12), INSUFFICIENT_FUNDS (R13), NO_AMOUNT (R9) */
    public record Debit(EntryId id, AccountId account, BigDecimal amount) implements Command { }

    /** May be refused: DUPLICATE_ENTRY, UNKNOWN_SOURCE, UNKNOWN_TARGET, NO_AMOUNT (R18), SAME_ACCOUNT (R19), SOURCE_NOT_OPEN (R21), TARGET_CLOSED (R22), INSUFFICIENT_FUNDS (R23) */
    public record Transfer(EntryId id, AccountId source, AccountId target, BigDecimal amount) implements Command { }

    @Called("account.opened")
    public record AccountOpened(AccountId id, PersonId holder) implements Event { }

    @Called("account.blocked")
    public record AccountBlocked(AccountId account) implements Event { }

    @Called("account.closed")
    public record AccountClosed(AccountId account) implements Event { }

    @Called("account.credited")
    public record AccountCredited(EntryId entry, AccountId account, BigDecimal amount) implements Event { }

    @Called("account.debited")
    public record AccountDebited(EntryId entry, AccountId account, BigDecimal amount) implements Event { }

    @Called("account.transferred")
    public record AccountTransferred(EntryId entry, AccountId source, AccountId target, BigDecimal amount) implements Event { }

    /** All that another context may know of Account */
    public record AccountView(PersonId holder, AccountStatus status) { }

    public interface ReadAccount { Optional<AccountView> find(AccountId id); }
}
