# Play the tests of a spec on a real app, in any language

A spec can prove itself right while the app does something else. So the tests that `story.py` makes of a spec are played on the app, and the
report says for every rule whether these tests would notice it broken.

```sh
fll play app.fll -- node my-adapter.mjs                                   # or: python3 apptest/play.py app.fll -- node my-adapter.mjs
```

Everything after `--` starts the **adapter**: a small program that lays a situation down as the app keeps it, runs the app's own code and tells what came out. All else is here, once for
every app: what is right, what is compared, what is counted.

**Start with `fll adapter app.fll -o adapter.py`** (or `adapter.mjs`). It writes the adapter as far as the spec tells it: every thing with its fields, every action with what is sent and how it
may refuse, and the form that each value has in a test. It runs at once. Fill in one function after the other; what is not filled in yet counts as not played, and `fll play` names it. An app in
another language that runs as a server is reached over HTTP from either of the two.

**In .NET and Java** there is more: [`fll dotnet`](../examples/bank/dotnet/README.md) and [`fll java`](../examples/bank/java/README.md) make a contract from each spec, and an adapter with the types of that contract.

Whole ones, in the repository of FLL: [the one of the example app](../examples/docking-app/tests/spec/adapter.py) in Python, for an app with names, ids and a database of its own;
[the one of the rooms app](../examples/rooms-app/tests/spec/adapter.py), for an app that runs as a server, so the same adapter checks that app in Go and in PHP; and `product.mjs` (30 lines), for
an app in JavaScript that keeps things as its spec tells them.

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


## Something went wrong

A bug is not always a mistake in the app. `fll bug` takes one case of what went wrong and says which it is, before anybody changes anything:

```sh
fll bug app.fll --start land -o bug.json                         # a case of the action `land`: put in what was there, what was done, what you expected and what came
fll bug app.fll bug.json                                         # or: python3 apptest/bug.py app.fll bug.json
fll bug app.fll bug.json -o test.json -- node my-adapter.mjs     # ask the app itself, and keep the case as a test
fll bug app.fll ONE.fli bug.json                                 # does this story mend it?
```

| It says | What it means | What to do |
|---|---|---|
| The app breaks the spec | the app does something else than the rules say | change the app. No story |
| The spec says something else than what was expected | a rule decides this case, or speaks of it and leaves this case out | a person says which is right; when it is the spec, a story |
| Nobody ever said what must happen here | no rule speaks of it | a person decides, and a story writes it down |
| It went wrong before this | by the rules this situation can never be there | look for what made it so |

```
✗ The app breaks the spec.

The spec lets it through; the app refuses it as “closed”.
The spec speaks of it, and this case falls outside:
  - the time of day of the start of the given slot is at least the setting “open from”. This does not count when M1 applies, so when the
    given ship’s cargo is medicine. Otherwise: “closed” (R4, business)
  In this case: “open from” is 06:00

Then: change the app, not the spec. `-o test.json` keeps this case as a test.
```

Under a rule stands whether a person ever decided it, when the spec keeps its questions (`# Answers`): "Nobody decided this, the writer assumed it". `test.json` is a test as any
other: `fll play app.fll test.json -- …` plays it.

**A mended bug stays mended.** Write the test beside what `fll pack` made, `-o tests/spec/bugs/night.json`, and the release check of the app plays it every time. When a story later says
something else of that case, `fll pack` stops and names the bug: was that the meaning, then take the file away.

**Is it right about it?** Tried where the answer was known. With each of the eleven mistakes of [the example app](../examples/docking-app/README.md) in the code it blames the app. With one mistake
at a time in the spec of that app, and of the rooms app, it never blamed the app in about 200 cases that came out otherwise. Both specs are small.

What it does not do: find the line in the code, or read a bug that is told in words; an AI or you write the case. One action a case: what came before it stands in `given`. Of what an app sends
only the names are compared. It cannot work out a case that asks for something outside the spec, unless `functions` says what that was.

## An app with toggles in it

`fll toggles app.fll ONE.fli TWO.fli -o app.switched.fll` writes one spec with a setting `toggle_…` for each toggle. Play that one: `fll play app.switched.fll -- …`. Each test says
in `settings` which toggles are on (1) and off (0), and the adapter hands that to the app. Each rule behind a switch is tested on and off, and every action, also one that no
toggle speaks of, with each toggle the other way and with all of them on. An action that is not there while its toggle is off must be refused then (`toggled_off`; the
adapter's `words` say how the app calls that). On the docking app with two toggles built in, all of nine mistakes with a switch are noticed
(forgotten, always on, never on, the wrong one, another action that breaks): [`test_switches.py`](../checker/test_switches.py).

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

`hello` may also give `"settings"`, such as `{"max_open": 4, "closes": 1020}`: the numbers that **the app itself starts with**. A test gives the app numbers of its own, to come at every limit, so
all tests pass when the spec says 2500 and the app still has 5000. With this `fll play`, `fll pack` and the release check say so. Let the adapter read them where the app does; typed by hand they
show nothing. Each is a whole number, as in the tests: a time in minutes after midnight, money in cents, 03-31 as 331. Leave a list out. For the
tests that `fll story … -o out` writes, they are held to the numbers of the story. A difference that is meant goes into `known.json`, with why.

`hello` may also give `"doors"`: everything that this app can do, by its own name, with the command or query of the spec that it is. That is what finds
[code that nobody asked for](#can-the-app-do-more-than-the-spec-says).

- `{"state": {…}, "events": […]}`: accepted, with everything the app then holds, in the form of `given`. A thing the app named itself keeps its own name.
- `{"refused": ["its-word"], "state": {…}}`: the state too, so that a refusal that leaves something behind is seen.
- `{"cannot": "why"}`: this situation cannot be made in the app. It counts as not played, never as passed.
- `{"crashed": "…"}`, or `{"wrong": "…"}` for a fault that only the adapter can see, such as a secret that hangs where the other can read it.

In place of a field, of all things of a kind or of `events` it may say `{"unseen": "why"}`: the app does not keep this. Then it is not compared and
the report names it. The form of a situation is that of [the tests of a story](../checker/README.md#the-tests-of-a-story).

**The adapter never gets what must come out**, nor what the test is about. So it cannot be made to agree by accident.

## Can the app do more than the spec says?

The tests go from the spec to the app. So a page, a route or a button that no rule speaks of stays unseen, and nobody ever said what it may do. An adapter that answers `hello` with `doors` shows it:

```json
{"commands": ["land", "depart"], "reasons": "one",
 "doors": {"land": "land", "leave": "depart", "board": "board", "health": {"apart": "only says that the app is up"}, "erase": null}}
```

- A door is a command or a query of the spec (or a list of them), stands `apart` with the reason, or is `null`: nobody knows. `fll play` names those, `fll pack` writes nothing while there is one,
  and the release check stops at one. A command that no door leads to is named too.
- **Let the adapter read its doors from the app**: the routes of its router, the public functions of a class, the actions of a menu. With a list typed by hand a new route is as unseen as before.
  [The example app](../examples/docking-app/tests/spec/adapter.py) takes them from one table in the app, and what has no name in the spec yet becomes `null` by itself.
- With `fll dotnet` and `fll java` it is the method `Doors` or `doors` of your spec class, and `dotnet test` or `mvn test` fails on such a door as well. For the routes of ASP.NET there is
  [an example](../examples/bank/dotnet/README.md#in-over-http).
- It says that something is there, not what it does. Whether a door does more than its command shows in the tests of that command.

## What the report says

Of a test: `passed`, `otherwise`, `cannot`, `not built`. Of a rule: `tested` when the spec without that rule fails a test that the app passed. The
rule is broken in the spec and not in the code, so this works for any language. The other words stand in [`shown.py`](shown.py).

What it does not say:
- `tested` holds for the mistakes that `checker/mistakes.py` knows (a rule or a part of it forgotten, `<` for `≤`). The fuller
  situations go further, by chance. Break the code itself now and then to measure what still slips through.
- What an app *sends* is compared in the tests of `story.py`, not in the fuller ones.
- `otherwise` is a difference, not yet a fault of the app. The adapter or the spec can be wrong too: look at each one.
- Which refusal comes first when several hold is only looked at when the spec says it (`refusals`, `fll guide language`).
- What the app can do beside the spec is only known when the adapter tells its `doors`; without them the report says so.
- Not played yet: queries, what must always hold, sentences in plain words, and the front door (its own screens; and who may use the app, unless the adapter asks as a login would, such as the one of the rooms app).
