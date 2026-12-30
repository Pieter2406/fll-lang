# fll2qnt: FLL to Quint

`fll2qnt.py` compiles an FLL context to a [Quint](https://quint.sh) model and checks it with Quint. fllc
**proves** what Z3 can prove in one step (P1-P5, invariants by induction). fll2qnt **checks** what needs runs:
promises in time, invariants over many commands with exact counts and sums, and stories that take several steps.

```sh
npm i -g @informalsystems/quint            # Quint 0.35 or newer; Java 21 for Apalache
pip install z3-solver                      # fll2qnt reuses fllc's parser
python3 quint/fll2qnt.py quint/examples/approval.fll
python3 quint/fll2qnt.py examples/leave.fll --opaque quint/examples/leave.opaque.json
python3 quint/test_fll2qnt.py              # 8 tests, about a minute
```

Options: `--out model.qnt` keeps the model, `--runs` (3000) and `--steps` (15) size the simulation,
`--apalache N` searches N steps deep for what simulation missed (4, `0` = off), `--budget` caps that search
in seconds (300), `--no-run` only writes the model. Exit code 1 on an error.

## What it reports
| Check | Says | Evidence |
|---|---|---|
| QT | the generated model typechecks | |
| Q1 | each promise is kept, see below | checked by simulation |
| Q2 | every invariant, and I0 (references point to existing things), holds in every run | checked by simulation |
| Q3 | every reject reason, status value, guarded effect and promise deadline is reached in some run | simulation, then Apalache for what it missed |

A broken check shows the run as a story: each command with its inputs, the time, and accepted or the reasons.
All checks hold for one small world: 3 people (`p1` is in every list setting), keys 1-3, the default settings,
and whole numbers taken from the constants of the spec. That is weaker than fllc's proofs, and says so.

## Promises
fll2qnt reads one promise form (a proposal for the language):
```text
P1 business every submitted Request leaves submitted within 5 days by expire
P2 business every submitted Request leaves submitted within 2 days about people
```
- `by <command>`: the system keeps the promise. In the model, time cannot pass a deadline before the system acts,
  and Q1 checks that at every deadline `<command>` is accepted for that thing (for some actor and inputs), and that
  it sets the status to another value. If it is rejected there (in `approval.fll`, change `<` into `≤` in R6),
  the promise breaks and the run is shown.
- `about people`: only people can keep it (approve in time). Q1 reports it as *monitored*, never as checked, with
  the run in which nobody acts.
- Neither: an error, because nothing makes the promise true. Other promise texts are reported as not compiled.

`within N days | hours | minutes`; `working days` count as days for now.

## How FLL maps to Quint
| FLL | Quint |
|---|---|
| a thing | a map from key to record: a person-thing (`Clerk is a Person: …`) is keyed by the person, others by a number |
| field types | `count`, `money` … → `int`; `text`, choices `a \| b` → `str`; `period` → two ints; `optional` adds `<f>_set` |
| an empty value | as in fllc: every test on it carries `<f>_set and …`, so it equals nothing; `≠` is `not(=)` |
| a status field | also gets a ghost `<f>_since`: when it last changed (for promises) |
| setting | `pure val c_<name>` = its default; a list setting is `Set("p1")` |
| command | `action <cmd>(inputs, actor)`; `def reasons_<cmd>(…)` gives the set of all reasons |
| `Unique`, `Exists` | checked first: when one applies only those reasons are given (other rules cannot be read) |
| `refuses … unless R as x`, `requires … unless R else x` | the condition under which it rejects, and not R's |
| `then …` | updates that read the state before the command; fields not named keep their value |
| `for every T x with …: …` | `mapBy` over the existing keys; `create … new with …` puts one new thing per x |
| `count of`, `sum of` | exact: `filter(…).size()`, `fold` |
| opaque function (`gives`) | `pure def f_<name>` with the Quint body from `--opaque`, else 0 (reported) |
| time | `now` in minutes; `tick(d)` moves it by an hour, a day, or a setting's number of days |
| emits, effects that fired | `last_events`, `last_fired`; `last_cmd`, `last_reasons` for what the command answered |

## Known limits
- Simulation is random: a story that needs a rare input or many steps can be missed. Apalache then searches
  `--apalache` steps symbolically, which takes 10 s to 2 min per item; `--budget` stops it, and the report says
  which items were not searched.
- The stub bodies in `examples/leave.opaque.json` are guesses (a working Slot is any Slot, entitlement is 40);
  with them `approve_A6` (team capacity) cannot happen, and closing a year needs more than 15 steps.
- Not yet: other promise forms (`eventually`, `until`, `after`), liveness with TLC, examples as `quint test`
  runs, and traces (`quint run --mbt --out-itf`) as conformance tests for built apps.
