package bank.accounts;

import bank.accounts.contract.Accounts.AccountId;
import bank.accounts.contract.Accounts.EntryId;
import java.util.Optional;

public interface AccountStore {
    Optional<Account> find(AccountId id);

    boolean knows(EntryId entry);

    void add(Account account);
}
