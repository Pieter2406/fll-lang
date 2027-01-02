package bank.accounts;

import bank.accounts.contract.Accounts.*;
import bank.kernel.PersonId;
import bank.kernel.Refused;
import java.math.BigDecimal;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import java.util.function.Predicate;

/** The front door of this context */
public final class AccountsModule implements ReadAccount {
    /** The numbers that the app starts with: those of the spec, so they cannot be others */
    public static final Settings STARTS_WITH = Settings.OF_THE_SPEC;

    private final AccountStore accounts;
    private final Predicate<PersonId> isClerk;
    private final BigDecimal maxOverdraft;
    private final Consumer<? super Event> publish;

    public AccountsModule(AccountStore accounts, Predicate<PersonId> isClerk, BigDecimal maxOverdraft, Consumer<? super Event> publish) {
        this.accounts = accounts;
        this.isClerk = isClerk;
        this.maxOverdraft = maxOverdraft;
        this.publish = publish;
    }

    @Override
    public Optional<AccountView> find(AccountId id) { return accounts.find(id).map(a -> new AccountView(a.holder(), a.status())); }

    public void handle(Command command, PersonId actor) {
        boolean ofClerks = command instanceof OpenAccount || command instanceof Block || command instanceof Close;
        if (ofClerks && !isClerk.test(actor)) throw new Refused(Reason.FORBIDDEN);
        publish.accept(done(command));
    }

    /** No default here: an action that the spec gets does not compile until it has its case */
    private Event done(Command command) {
        return switch (command) {
            case OpenAccount c -> {
                if (accounts.find(c.id()).isPresent()) throw new Refused(Reason.DUPLICATE_ACCOUNT);
                accounts.add(Account.open(c, maxOverdraft));
                yield new AccountOpened(c.id(), c.holder());
            }
            case Block c -> {
                known(c.account(), Reason.UNKNOWN_ACCOUNT).block();
                yield new AccountBlocked(c.account());
            }
            case Close c -> {
                known(c.account(), Reason.UNKNOWN_ACCOUNT).close();
                yield new AccountClosed(c.account());
            }
            case Credit c -> {
                isNew(c.id());
                known(c.account(), Reason.UNKNOWN_ACCOUNT).credit(c.id(), c.amount());
                yield new AccountCredited(c.id(), c.account(), c.amount());
            }
            case Debit c -> {
                isNew(c.id());
                known(c.account(), Reason.UNKNOWN_ACCOUNT).debit(c.id(), c.amount());
                yield new AccountDebited(c.id(), c.account(), c.amount());
            }
            case Transfer c -> {
                isNew(c.id());
                Account source = known(c.source(), Reason.UNKNOWN_SOURCE), target = known(c.target(), Reason.UNKNOWN_TARGET);
                source.transferTo(target, c.id(), new EntryId(UUID.randomUUID().toString()), c.amount());
                yield new AccountTransferred(c.id(), c.source(), c.target(), c.amount());
            }
        };
    }

    private Account known(AccountId id, Reason otherwise) { return accounts.find(id).orElseThrow(() -> new Refused(otherwise)); }

    /** A message may come twice: the same entry is booked once */
    private void isNew(EntryId entry) { if (accounts.knows(entry)) throw new Refused(Reason.DUPLICATE_ENTRY); }
}
