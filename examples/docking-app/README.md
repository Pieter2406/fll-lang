# A small app, held to its spec

`desk.py` is the docking desk of a space station: 100 lines of Python that keep docks, ships and stays in a SQLite database. It was written the way people write
apps, with names of its own, and it stops at the first reason to say no. The rules stand in [docking.fll](../docking.fll). Does the app keep them?

```sh
python3 examples/docking-app/tests/spec/gate.py -- python3 examples/docking-app/tests/spec/adapter.py                         # the release check, a second
python3 apptest/play.py examples/docking.fll -- python3 examples/docking-app/tests/spec/adapter.py                            # every rule, in fuller situations
```

(With `fll` installed, the second is `fll play examples/docking.fll -- python3 examples/docking-app/tests/spec/adapter.py`.)

| File | What it is |
|---|---|
| `desk.py` | the app. It knows nothing of FLL |
| [`tests/spec/adapter.py`](tests/spec/adapter.py) | the only part you write yourself: it lays a situation down in the database, calls the app and tells what came out |
| [`tests/spec/`](tests/spec/README.md) | the rest is made by `fll pack`: the tests, and the check that stops a release |

## Now break it

Make one of these mistakes in `desk.py` and run the release check again. It stops, and names the rule.

| In `desk.py` | becomes |
|---|---|
| `if vessel['cargo'] == 'explosives'` | `if vessel['cargo'] == 'fireworks'` |
| `vessel['metres'] > place['metres']` | `vessel['metres'] >= place['metres']` |
| `if stop <= start` | `if stop < start` |
| `start % DAY < self.opens` | `start < self.opens` |
| `and vessel['cargo'] != 'medicine'` | (taken out) |
| `arm = ? and not gone and start < ? and ? < stop` | `arm = ? and start < ? and ? < stop` |
| `start < ? and ? < stop and nr` | `start <= ? and ? < stop and nr` |
| `but=nr)` | `but=None)` |
| `set gone = 1 where nr = ?', (nr,)` | `set gone = 1 where nr >= ?', (nr,)` |
| `if visit['gone']` | `if False` |
| `self.call(f'medics to visit {nr}')` | `pass` |

`python3 checker/test_apptest.py` makes each of them and sees that the check stops.
