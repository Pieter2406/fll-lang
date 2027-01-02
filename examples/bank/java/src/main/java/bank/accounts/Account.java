package bank.accounts;

import static bank.accounts.contract.Accounts.AccountStatus.BLOCKED;
import static bank.accounts.contract.Accounts.AccountStatus.CLOSED;
import static bank.accounts.contract.Accounts.AccountStatus.OPEN;
import static bank.accounts.contract.Accounts.Reason.*;

import bank.accounts.contract.Accounts.AccountId;
import bank.accounts.contract.Accounts.AccountStatus;
import bank.accounts.contract.Accounts.EntryId;
import bank.accounts.contract.Accounts.OpenAccount;
import bank.accounts.contract.Accounts.Reason;
import bank.kernel.PersonId;
import bank.kernel.Refused;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

/** The aggregate: nothing else changes a balance */
public final class Account {
    private final AccountId id;
    private final PersonId holder;
    private final BigDecimal overdraft;
    private final List<Entry> entries;
    private BigDecimal balance;
    private AccountStatus status;

    public Account(AccountId id, PersonId holder, BigDecimal overdraft, BigDecimal balance, AccountStatus status, List<Entry> entries) {
        this.id = id;
        this.holder = holder;
        this.overdraft = overdraft;
        this.balance = balance;
        this.status = status;
        this.entries = new ArrayList<>(entries);
    }

    static Account open(OpenAccount c, BigDecimal maxOverdraft) {
        refuseIf(c.overdraft().signum() < 0, NEGATIVE_OVERDRAFT);                              // R1
        refuseIf(c.overdraft().compareTo(maxOverdraft) > 0, OVERDRAFT_TOO_HIGH);               // R2
        return new Account(c.id(), c.holder(), c.overdraft(), BigDecimal.ZERO, OPEN, List.of());
    }

    void block() {
        refuseIf(status != OPEN, NOT_OPEN);                                                    // R4
        status = BLOCKED;
    }

    void close() {
        refuseIf(status == CLOSED, ALREADY_CLOSED);                                            // R6
        refuseIf(balance.signum() != 0, NOT_EMPTY);                                            // R7
        status = CLOSED;
    }

    void credit(EntryId entry, BigDecimal amount) {
        refuseIf(amount.signum() <= 0, NO_AMOUNT);                                             // R9
        refuseIf(status == CLOSED, IS_CLOSED);                                                 // R10
        book(entry, amount);
    }

    void debit(EntryId entry, BigDecimal amount) {
        refuseIf(amount.signum() <= 0, NO_AMOUNT);                                             // R9
        refuseIf(status != OPEN, NOT_OPEN);                                                    // R12
        refuseIf(tooMuch(amount), INSUFFICIENT_FUNDS);                                         // R13
        book(entry, amount.negate());
    }

    /** Out of one account and into the other: done whole or not at all */
    void transferTo(Account target, EntryId entry, EntryId other, BigDecimal amount) {
        refuseIf(amount.signum() <= 0, NO_AMOUNT);                                             // R18
        refuseIf(target == this, SAME_ACCOUNT);                                                // R19
        refuseIf(status != OPEN, SOURCE_NOT_OPEN);                                             // R21
        refuseIf(target.status == CLOSED, TARGET_CLOSED);                                      // R22
        refuseIf(tooMuch(amount), INSUFFICIENT_FUNDS);                                         // R23
        book(entry, amount.negate());
        target.book(other, amount);
    }

    private boolean tooMuch(BigDecimal amount) { return balance.subtract(amount).compareTo(overdraft.negate()) < 0; }

    private void book(EntryId entry, BigDecimal amount) {
        entries.add(new Entry(entry, amount));
        balance = balance.add(amount);
    }

    private static void refuseIf(boolean wrong, Reason reason) { if (wrong) throw new Refused(reason); }

    public AccountId id() { return id; }

    public PersonId holder() { return holder; }

    public BigDecimal overdraft() { return overdraft; }

    public BigDecimal balance() { return balance; }

    public AccountStatus status() { return status; }

    public List<Entry> entries() { return List.copyOf(entries); }
}
