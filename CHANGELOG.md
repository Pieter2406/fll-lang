# What changed

The version is that of the tools. The notation is [v0.4](language-v0.4.md). Version 0.7 asks for no change in your specs; 0.6 asked for one, its first point.

## 0.7.0

For everybody who writes, checks or approves a spec without knowing FLL by heart. New: `fll read`, `fll page` and `fll tidy`. And `fll check`,
`fll story`, `fll gaps` and `fll unsaid` now speak in plain words.

- A story after which the spec is wrong is told in one line, with the command that shows the mistake in plain words with a case, instead of a case in the words of the solver.
- **`fll gaps` also shows what a changed setting does**: an action whose code stays and that answers otherwise now, and a case that was let through before and is refused now. An action
  that is only built again, with no case that differs, is no longer called "changed".
- **The site shows FLL next to its plain English** (`read/`): the four example specs and a story as `fll read` writes them, part by part, and the page to approve that story.
- **A change in a story that is no FLL is told how to write it**: `remove rule B2`, `change B2: …`, `set max_people 30`, `add field Room.floor count`, `rename …`, and a `set` that
  does not say what it was. Before, you got a list of words that can stand there. And `fll tidy` takes away the invisible mark (a BOM) that some
  editors put before the first word.
- **`fll page app.fll ONE.fli` makes one web page for who approves a story**: what changes in plain English, every case to mark right or not right, and room for an answer under every
  question, also under what the writer assumed or left open and what is to decide first, and for a remark. A button gives back what that person said, as one text for the writer. The page is a file: it needs no network and sends nothing.
- `fll gaps` says so when no action does anything else after a story, instead of asking whether nothing is what you want.
- **`fll unsaid` asks in plain words**: actions, fields, reasons, rules and meanings as a person says them, instead of `refuses as too_small` and `no two Booking a, b: …`. The last line
  says where an answer goes. `--json` gives the same data as before.
- **`fll story` says in plain words what to build**: what is new, what to build again and because of what, what can stay, what to decide first, and how to get the tests. A rule
  that no longer holds is told by what it said, not only by its id. `-o DIR` writes the same data as before.
- **`fll gaps` shows its cases in plain words**, so who approves the story can say of each: right, or not. What is there before, what is asked, what happens then, and what
  happened until now stand under each other. The last line says what to do next.
- **`fll read app.fll ONE.fli` tells in plain English what a story changes**: what is new, what it was and is now, what is gone, and what the writer assumed without asking.
- `fll tidy` leaves a tab inside a quoted text alone.
- **`fll read` leaves nothing out**: who stands in a list such as `admins`, what kind of thing each input is, what an undo puts back, what other specs may use, what a sentence is
  about, and how heavy each rule weighs. A value that is called like an input is told as the value.
- **`fll check` never calls something proved that it could not read.** After a typo in a rule it says what is not known yet, shows that very line, and names the rules that together
  refuse everything. And 20 more writing mistakes come with the way to write it (`is less than`, `all Booking b`, `name: text`, `if … then`, `actions` for `commands`).
- **`fll <command> --help` is short**: what it is for, what to type, and what comes next. How the tool works is behind `--help --all`. And a report says "Boxes" now, not "Boxs".
- `fll unsaid` asks a question that counts for more than one action once, with the actions behind it. On a story with 13 actions that makes 51 questions of 81.
- **`fll tidy app.fll` lays a spec out neatly**: depth, ids under each other, `≤` for `<=`, spaces for tabs. It says the same afterwards, with every remark, and the tool checks that before it writes.
- **`fll read app.fll` writes a spec out in plain English**, for the person who approves it and does not read FLL: every word, setting, rule and statement, without signs. No AI
  writes it, so the same spec gives the same text, and what says something else reads otherwise.
- **`fll check` speaks plainly.** First the outcome: no mistakes found, or how many things to mend. Then of each: what is wrong, on which line, a case laid out as before, asked
  and then, and what to do about it. What may only follow from another mistake comes behind it. The full list of proofs is still there: `fll check --all`.

- **"Did you mean …?"** A misspelt field, word, setting, command or term is told with the one that you probably meant, in a spec, in a story and behind `fll`. Nothing
  looks like it: then you see what there is. And two kinds that don't go together are told in plain words: "comparing a number with a text".
- **A line that is no FLL is told how to write it**: `==`, `&&`, `string`, `require`, a rule without a reason or an id, a thing without its capital. Before, you only heard
  what the grammar expected there. A tab is told once, not twice.
- A test that `fll story` makes with an empty text now expects the refusal of `… is empty`. It did not when `""` stood in another rule of the spec.
  And a text such as `"fixed"` is no longer taken for one that may be empty.
- `fll gaps` shows cases for a spec with a text between quotes in its rules, such as `label is "heavy"`. Before, it said of each action there: could not be worked out.
- **The same file gives the same answer**, and a story gets the same tests in every run. Before, each run asked the solver in another order, and `fll story` wrote other tests
  each time. Left: a question that the solver gives up on after so many seconds can still get an answer on a faster machine.
- The tests of a story try both sides of "right after each other": one that starts when the other ends, and one that ends when the other starts. One of the two came by chance.
- **`fll unsaid` asks what a new state changes elsewhere.** A story lets a booking be called off: which rules and lists still count every booking? Each one that does is named.
  With a value more in a choice it also names the rules that look at that choice: on which side does the new value fall?
- A story can change a definition that goes on over more lines. Before, only its first line was read, and `set … was …` was refused.
- `fll story` names what always holds but was not proved. It leans on nothing of that, so a command that it calls `rebuild` may do the same as before.
- **A first story without help.** `fll new ONE.fli app.fll "What somebody can do"` writes a small story on your spec that works as it is. And a story that was written on another
  version of the spec is still read, but now that is said.
- `fll check` can prove a limit on a count that it called "could not decide (timeout)": after no answer to its first question it now asks the second one too.

## 0.6.0

- **Say outright who is a person: `Manager is a Person: someone who approves leave.`** Before, a definition that began with "a person" did it, and that went wrong without
  a word: `Badge: a person can open a door with it.` was a person too. *Your specs:* write `is a Person` behind every word that gives a command. `fll check` names
  each one it finds.
- **Say how settings relate**: `where minimum ≤ maximum`, on a line under `settings`. The proofs then no longer try a minimum above the maximum.
- `fll check` names the inputs that may be left out only because a field of that name is optional.
- `fll play` no longer takes forever on an action that makes many things with names of the app's own: 9 took 11 seconds and 12 would take hours, now a hundred take less than a second.
- **What does your new spec leave out?** `fll missing new.fll old.fll` holds every rule of the app you replace against the new spec, and keeps each one open until you
  decide: said, kept, or left out. ([guide](checker/README.md))
- `fll check` says what "0 errors" does not cover: statements in plain words, sentences that only say "as today", and answers that were assumed.
- `fll check` warns about an action that can never happen, because nothing in the spec ever leads there (P9). Before, it said of such an action "can be accepted".
- **FLL and its neighbours**: FLL next to other tools and research, what it took over and what it found. ([related.md](related.md))
- `fll pack` keeps the tests it made when it stops, so after you mended what it named the next run takes a minute, not the whole time again.
- The fuller tests of `fll pack` and `fuller.py` try every choice an input has, such as each kind of condition. By chance alone some never came.
  They also let somebody else ask, on a list of people or not, and try every day of the week when a rule names one. Where only the day
  makes the difference, each day gets a test of its own.
- **The same check for any language.** A new example app is a server, written once in Go and once in PHP. One adapter that only talks HTTP checks both.
  ([examples/rooms-app](examples/rooms-app/README.md))

## 0.5.0

**New**
- **Does your app keep its spec?** `fll play` plays the tests of a spec on a real app, in any language, and says for every rule whether a test would notice it broken.
  You write one small adapter. ([guide](apptest/README.md))
- **A release check.** `fll pack` puts those tests in your app. They need Python and nothing else, take seconds, and stop a release that breaks a rule.
- **Protected words.** A `mandatory` or `integrity` rule could already be changed only by an owner. Now that also holds for every word and setting it leans on.
  The owners stand in a file `fll-owners.txt`. ([owners](checker/README.md#owners))
- **An example app** to try it on, with a database and names of its own, and eleven mistakes to make in it. ([examples/docking-app](examples/docking-app/README.md))
- **One command.** `pip install`, and `fll` finds every tool. `fll new` gives you a small spec to start from.
- **What we learned**, in four lessons. ([lessons.md](lessons.md))

**Better**
- Tools that take long say how far they are, and `fll story` and `fll gaps` take `--minutes N`: they end with what there is by then. Before, some were silent for up to an hour.
- The tests notice more: a test is also played with other things before and behind its own, and on another day.
- `story.py` also tries the mistake "right after each other" counted as "at the same time".

**Mended**
- `gaps.py` and `examples.py` crashed when a story changed the kind of a field that was there, such as a number that becomes a text.
- An input with a list of choices of its own, for a field that has one too, ended in an error of the solver. Now the message says what to write.
- A mistake in a spec, a file that is not there and a story given as a spec are told in one line.

**To change when you come from an earlier version**
- `increments.py` had an owner built in. Now nobody is an owner until `fll-owners.txt` or `--owners` names one.

**Known limits**
- FLL is still a research prototype, tried by its authors and not yet by other teams.
- Not played on an app yet: queries, what must always hold, sentences in plain words, and the screens.

## 0.4 and before

There was no version of the tools yet, only of the notation.
