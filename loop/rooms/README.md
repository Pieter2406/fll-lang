# A measurement of the story loop (December 2026)

A small app that books rooms, built from `specs/0.fll` (3 commands), and then five stories. For each story: `loop.py brief` says what to
build again, a fresh AI (Claude Sonnet, Claude Haiku) writes only those files without seeing the tests, and `play.mjs` plays the tests of the story once.

| | Story | To build | Kept | Tests | Sonnet | Haiku |
|---|---|---|---|---|---|---|
| 0 | the first build | 3 commands | | 31 | passes | 9 fail: one mistake (an id sent bare in an event), in two files |
| 1 | a room can be closed | 2 again, 2 new | 1 | 43 | passes | passes |
| 2 | big rooms are for big groups | 1 again | 4 | 30 | passes | passes |
| 3 | check in | 2 again, 1 new | 3 | 55 | passes | passes |
| 4 | move a booking | 1 new | 6 | 17 | passes | 2 fail: an unknown booking hides the other reasons |
| 5 | closing a room cancels its bookings | 1 again | 6 | 10 | passes, second run | passes |

**First-try pass rate: 9 of 10 stories** (Sonnet 5 of 5, Haiku 4 of 5), counted with the tests as they are now. How to read that:
- Haiku's mistake in story 4 was not seen by the tests of that moment (15). It showed when "many reasons at once" was added because of what
  was seen here; those tests were then played on the code of all earlier stories as well.
- Sonnet's first try at story 5 failed on a **test that was wrong**: it asked for an event argument called `·`. The tool and the contract were
  put right, and the story was built again by a fresh Sonnet. Haiku got story 5 only after that.
- The code that was kept, never touched, passed all tests of every later spec: `keep` was right every time.
- It is a small app with small stories, and the specs were written by the same hand as the tool. It says that the loop works; it does not say
  what the rate is on a real product.

## What it showed, and what was done about it
| Seen | Done |
|---|---|
| The two AIs filled a gap each in their own way: rooms stored before story 1 have no `open`. Sonnet took them as open, Haiku as closed; no test could see it | `story.py` now asks what stored things get for a new field (also for another type, a value that goes, an optional field that no longer is) and the brief says a command may not guess it |
| An event argument without a usable name in `for every Booking b …: emits x(b)` | it is called after its kind: `booking` |
| No test with an unknown thing and other reasons together | tests with as many reasons at once as can be |
| The brief named one reason to build again, while a second rule was new as well | the brief lists every rule that is new, changed or gone |
| The contract did not say what `by Admin` gives, or when two periods overlap | it does now |
| Both builders of story 4 noted that `move` lacks two rules that `book` has: not too far ahead, and not in a closed room. The spec is proved and yet it is not what anyone wants | `story.py` now asks it with the story ("move can make of a Booking what book refuses as too_far: is that meant?"). The closed room it does not ask: a move does not change the room |

Later the tests became stricter (one for every mistake put into a rule on purpose). What Sonnet built passes those too; the stories were not
built again, and Haiku's code was not played again.

Not measured: queries (the tests cover commands only), a user interface, moving stored data, and stories that touch more than one spec file.

`stories/` holds the five stories as increments: applied one after another they give `specs/1.fll` to `5.fll` (tested).

`product/` is what Sonnet built. `checker/test_loop.py` plays all tests of the last spec on it, so it also guards the making of tests: this
code was written from the spec alone.
