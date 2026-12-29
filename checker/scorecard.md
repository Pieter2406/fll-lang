# Scorecard of the example specs

How many small planted mistakes ("mutants") the proofs and the approved examples catch. `python3 checker/scorecard.py` measures again and adds a table.
This one was made when rules were still written in an older notation, so line, token and mutant counts differ a little today.

| spec | lines | tokens | proved | errors | warnings | opaque/abstract | rules relied on by proofs | mutants caught by proofs | … by proofs + examples | other mutants (number +1, or→and) | approved examples |
|---|---|---|---|---|---|---|---|---|---|---|---|
| room-booking.fll | 56 | 701 | 15 | 0 | 0 | 1 | 4/18 | 4/29 | 29/29 | 2/2 | 31 (0 fail) |
| leave.fll | 120 | 1796 | 47 | 0 | 1 | 9 | 6/33 | 8/50 | 49/50 | 7/10 | 51 (0 fail) |
| fll.fll | 148 | 2056 | 322 | 0 | 0 | 0 | 22/48 | 23/56 | 54/56 | 8/8 | 67 (0 fail) |
