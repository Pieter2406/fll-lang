# Play the tests of a spec on a real app, in any language

A spec can prove itself right while the app does something else. So the tests that `story.py` makes of a spec are played on the app, and the
report says for every rule whether these tests would notice it broken.

```sh
fll play app.fll -- node my-adapter.mjs                                   # or: python3 apptest/play.py app.fll -- node my-adapter.mjs
```

Everything after `--` starts the **adapter**: a small program in the language of the app, that lays a situation down as the app keeps it, runs
the app's own code and tells what came out. All else is here, once for every app: what is right, what is compared, what is counted.
Three to look at: [the one of the example app](../examples/docking-app/tests/spec/adapter.py) in Python, for an app with names, ids and a database of its own
(**start there**); [the one of the rooms app](../examples/rooms-app/tests/spec/adapter.py), for an app that runs
as a server: it only talks HTTP, so the same adapter checks that app in Go and in PHP; and `product.mjs` (30 lines), for an app in JavaScript that keeps things as its spec tells them.

`play.py` makes the tests from the spec first. `--keep FILE` saves them, and `play.py app.fll FILE -- …` plays saved ones. Making them takes
seconds for a small spec and minutes for a large one, and it says how far it is.

First [`story.py`](../checker/README.md#the-tests-of-a-story) makes one test for each mistake in a rule. Then [`fuller.py`](fuller.py) goes on, because `story.py` keeps every situation as small as it can: one test for each mistake in a rule. An app that forgets
what the spec never speaks of is then not seen, such as the budget of a goal that becomes secret. It hangs more under what is there and
tries other values, also right at a limit, and every choice an input has, somebody else who asks and, when a rule names a day of the week, every day of it. It puts a thing that is nearly the same beside it, and keeps a situation that shows something new. What must come out is worked out from the spec, never from the app.

`play.py` then plays every test that passed again, a few times, with its things in **other places** ([`places.py`](places.py)): the other way round, and with one,
two and three others of each kind before them, with others behind them, and everything that has a time more than a year later. A test has only one or two things of a kind and they come first, so without this an app that looks
only at the first two bookings passes. The others change nothing: by plain calculation the same comes out. An app that does otherwise in one of
those places fails the test. `--once` leaves this out.

How much it helps, on [docking.fll](../examples/docking.fll) written in C, Rust and AssemblyScript, with 635 mistakes planted one at a time in the compiled code (29 Dec 2026):

| | Mistakes noticed, of 635 |
|---|---|
| the tests of `story.py` | 425 (67 %) |
| with the fuller situations | 463 (73 %) |
| and all of it with the things in other places | 574 (90 %) |

## Stop a release that breaks a rule

```sh
fll pack app.fll path/to/the/app/tests/spec -- node path/to/the/app/tests/spec/adapter.mjs      # or: python3 apptest/pack.py …
```

`pack.py` makes the tests, plays them, and puts them in the repository of the app together with `gate.py`. The app then runs
`python3 tests/spec/gate.py -- <its adapter>` before every release: a few seconds, with Python alone and without the spec or the checker. It ends with 1 when a test comes out
otherwise, and when a test cannot be played any more. The adapter lives in the app, so that it changes together with the rules it calls.

Run `pack.py` again when the spec changed: only the commands that changed get new tests. It writes nothing when a rule that is new or changed is not shown by a
test. Gaps that were there at the first run may stay until their rule changes. What may be otherwise or without proof stands in `known.json`, each with why.
A run that stopped keeps the tests it made, so after you mended what it named the next run takes a minute.
`pack.py` keeps up to three of the other places of each test with it, so the release check plays those too, without the checker.

In a pipeline it is one step, next to the app's own tests:

```yaml
- run: python3 tests/spec/gate.py -- node tests/spec/adapter.mjs
```

Is the spec in the same repository, then say so: `gate.py --spec app.fll -- …` also stops when the spec changed and nobody made the tests again.
[The example app](../examples/docking-app/README.md) has the check in it, with eleven mistakes to make: it stops at each of them.

## What the two say to each other

One line of JSON each time, on the standard input and output of the adapter. Whatever it wants to print goes to standard error.

| Asked | Answered |
|---|---|
| `{"hello": 1}` | `{"commands": ["book", …], "reasons": "all" or "one"}`: the commands the app has, and whether it says no with all its reasons or with the first it meets. Also `"words": {"its-word": ["reason", …]}` when the app calls a reason otherwise |
| `{"play": {"given", "now", "actor", "settings", "lists", "functions", "when"}}` | one of the answers below |

The order in `given` counts: lay down first what comes first. Where the app keeps an order of its own, that is fine too.

- `{"state": {…}, "events": […]}`: accepted, with everything the app then holds, in the form of `given`. A thing the app named itself keeps its own name.
- `{"refused": ["its-word"], "state": {…}}`: the state too, so that a refusal that leaves something behind is seen.
- `{"cannot": "why"}`: this situation cannot be made in the app. It counts as not played, never as passed.
- `{"crashed": "…"}`, or `{"wrong": "…"}` for a fault that only the adapter can see, such as a secret that hangs where the other can read it.

In place of a field, of all things of a kind or of `events` it may say `{"unseen": "why"}`: the app does not keep this. Then it is not compared and
the report names it. The form of a situation is that of [the tests of a story](../checker/README.md#the-tests-of-a-story).

**The adapter never gets what must come out**, nor what the test is about. So it cannot be made to agree by accident.

## What the report says

Of a test: `passed`, `otherwise`, `cannot`, `not built`. Of a rule: `tested` when the spec without that rule fails a test that the app passed. The
rule is broken in the spec and not in the code, so this works for any language. The other words stand in [`shown.py`](shown.py).

What it does not say:
- `tested` holds for the mistakes that `checker/mistakes.py` knows (a rule or a part of it forgotten, `<` for `≤`). The fuller
  situations go further, by chance. Break the code itself now and then to measure what still slips through.
- What an app *sends* is compared in the tests of `story.py`, not in the fuller ones.
- `otherwise` is a difference, not yet a fault of the app. The adapter or the spec can be wrong too: look at each one.
- Not played yet: queries, what must always hold, sentences in plain words, and the front door (its own screens; and who may use the app, unless the adapter asks as a login would, such as the one of the rooms app).
