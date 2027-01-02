package bank.accounts;

import bank.accounts.contract.Accounts.EntryId;
import java.math.BigDecimal;

public record Entry(EntryId id, BigDecimal amount) { }
