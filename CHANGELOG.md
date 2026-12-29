# What changed

The version is that of the tools. The notation is [v0.4](language-v0.4.md) and did not change: a spec that worked keeps working.

**In the next version**
- `fll check` warns about an action that can never happen, because nothing in the spec ever leads there (P9). Before, it said of such an action "can be accepted".
- **FLL and its neighbours**: FLL next to other tools and research, what it took over and what it found. ([related.md](related.md))
- `fll pack` keeps the tests it made when it stops, so after you mended what it named the next run takes a minute, not the whole time again.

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
