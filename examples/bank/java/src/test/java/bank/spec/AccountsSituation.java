// Made from accounts.fll by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

import bank.accounts.contract.Accounts;
import bank.kernel.Called;
import bank.kernel.PersonId;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Set;

/** What is there, in a test of Accounts */
public record AccountsSituation(
        @Called("given") AccountsSituation.Things there,
        /** Let the app believe that it is this time */
        @Called("now") LocalDateTime now,
        @Called("actor") PersonId actor,
        /** A setting, the number as the spec has it: of money that is cents */
        @Called("settings max_overdraft") long maxOverdraft,
        /** Who is in this list */
        @Called("lists clerks") Set<PersonId> clerks) {

    /** One Account */
    public record AccountRow(@Called("the name of the thing") Accounts.AccountId id, PersonId holder, BigDecimal balance, BigDecimal overdraft, Accounts.AccountStatus status) { }

    /** One Entry */
    public record EntryRow(@Called("the name of the thing") Accounts.EntryId id, Accounts.AccountId account, BigDecimal amount) { }

    /** All that Accounts holds */
    public record Things(@Called("Account") List<AccountRow> accountRows, @Called("Entry") List<EntryRow> entryRows) { }
}
