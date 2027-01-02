// Connects Accounts to the tests of its spec: what `fll java` started, filled in. The store is a map here; an app with a database gives it an empty one.
package bank.spec;

import bank.accounts.Account;
import bank.accounts.AccountStore;
import bank.accounts.AccountsModule;
import bank.accounts.Entry;
import bank.accounts.contract.Accounts;
import bank.kernel.Event;
import bank.kernel.PersonId;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.function.Consumer;

public final class AccountsSpec extends SpecAdapter<AccountsSituation, AccountsSituation.Things, Accounts.Command> {
    private final InMemory store = new InMemory();
    private AccountsModule module;

    @Override
    protected void lay(AccountsSituation s, Consumer<Event> publish) {
        for (var a : s.there().accountRows()) {
            List<Entry> entries = s.there().entryRows().stream().filter(e -> e.account().equals(a.id())).map(e -> new Entry(e.id(), e.amount())).toList();
            store.add(new Account(a.id(), a.holder(), a.overdraft(), a.balance(), a.status(), entries));
        }
        module = new AccountsModule(store, s.clerks()::contains, BigDecimal.valueOf(s.maxOverdraft(), 2), publish);
    }

    @Override
    protected void act(Accounts.Command command, PersonId actor) { module.handle(command, actor); }

    @Override
    protected Record runsWith() { return AccountsModule.STARTS_WITH; }

    /** Every public method of the front door. A new one has no name here yet, and then the tests ask what it is */
    @Override
    protected Map<String, String> doors() {
        Map<String, String> all = new LinkedHashMap<>();
        for (Method m : AccountsModule.class.getDeclaredMethods())
            if (Modifier.isPublic(m.getModifiers())) all.put(m.getName(), switch (m.getName()) {
                case "handle" -> "open_account, block, close, credit, debit, transfer";
                case "find" -> "apart: shows another context what the spec publishes";
                default -> "";
            });
        return all;
    }

    @Override
    protected AccountsSituation.Things holds() {
        return new AccountsSituation.Things(
            store.all.values().stream().map(a -> new AccountsSituation.AccountRow(a.id(), a.holder(), a.balance(), a.overdraft(), a.status())).toList(),
            store.all.values().stream().flatMap(a -> a.entries().stream().map(e -> new AccountsSituation.EntryRow(e.id(), a.id(), e.amount()))).toList());
    }

    private static final class InMemory implements AccountStore {
        final Map<Accounts.AccountId, Account> all = new LinkedHashMap<>();

        @Override public Optional<Account> find(Accounts.AccountId id) { return Optional.ofNullable(all.get(id)); }

        @Override public boolean knows(Accounts.EntryId entry) { return all.values().stream().anyMatch(a -> a.entries().stream().anyMatch(e -> e.id().equals(entry))); }

        @Override public void add(Account a) { all.put(a.id(), a); }
    }
}
