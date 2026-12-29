# Coding patterns
How a part of an FLL spec is built well. Each pattern says what must hold and which checks prove it, without a programming language, and shows
one short example per language. They are for whoever builds the code: an AI or a person.

## Use it for a new app
```sh
python3 patterns/for_spec.py examples/pantry.fll --lang js -o patterns.md          # or python, racket
python3 patterns/for_spec.py examples/pantry.fll --lang js --with take-back,once-only -o patterns.md
```
Give `patterns.md` to the builder together with the spec. The construct patterns come along by themselves. Ideas that may fit are named on
the screen, the proven ones first, and you add the ones you want. In the story loop: `loop.py brief … --patterns js`.

## Use it while a story is written
```sh
python3 patterns/ask.py story.txt story.fli     # one or more files with the words of the story
```
It prints the questions of each idea that the story speaks of, and three that hold for every story ("How many may there be of each thing, and what happens with one more?"). Skip what the
story says already, and give the rest to the person who knows what is wanted. `checker/gaps.py` is the other half: it plays what a story *does* say, and cannot find what it does not
speak of.

## What is here
**Construct patterns** belong to a construct of FLL, so the link is made by the script. Examples in JavaScript, Python and Racket.

| Pattern | For |
|---|---|
| [known-thing](known-thing.md) | `known x` |
| [new-thing](new-thing.md) | `new X id`, `create X` |
| [by-role](by-role.md) | `by Role` |
| [all-reasons](all-reasons.md) | `requires`, `refuses` |
| [same-thing](same-thing.md) | `a = b` between things, `has same` |
| [days-and-minutes](days-and-minutes.md) | `date()`, `minute()`, `weekday()` |
| [overlap](overlap.md) | `overlaps` |
| [change-many](change-many.md) | `for every X x with …` |
| [inside-tree](inside-tree.md) | `is inside` |

**Ideas** are rules that many apps share. Examples in JavaScript. You choose them with `--with`.

*Proven:* without the pattern, builders made the mistake; with it, none did.

| Pattern | For | What went wrong without it (of 8 builds) |
|---|---|---|
| [person-gate](person-gate.md) | a person says yes first | the amount changed after the yes, and it was paid (4) |
| [valid-until](valid-until.md) | links, sessions and codes that expire | the page tells a stranger whether a code was wrong, used or expired (4) |
| [take-back](take-back.md) | undo | a second undo, or one over a later change by hand (3) |
| [money](money.md) | whole cents, VAT, splitting | half a cent below zero, `4,35` read wrongly, shares of a negative amount (2) |

*Candidates:* most builders did this right by themselves. Good as a checklist for who writes the spec; leave them out of what the builder gets.

| Pattern | For |
|---|---|
| [once-only](once-only.md) | a message or a retry that may arrive twice |
| [hidden-from-others](hidden-from-others.md) | what is private is not there for others |
| [archive-first](archive-first.md) | throwing away in two steps |
| [person-wins](person-wins.md) | a person's value beats a machine's |
| [one-alert](one-alert.md) | warn once until it is over |
| [match-or-ask](match-or-ask.md) | match by itself, or ask a person |

## What was measured (December 2026, 138 builds by Claude Haiku and Sonnet)
The specs of these builds describe a private app and are not in this repository, so take the numbers as what the authors saw.
- **Tests:** no difference. From a complete spec almost every build is right at the first try, with or without patterns.
- **A mistake that the tests do not see:** without patterns 4 of 8 builds of a kitchen app took the id `constructor` for an existing product. With
  the pattern that warns for it: 0 of 20, in any form.
- **Alike:** builds with patterns look more like each other, most of all on the larger spec (0.57 → 0.89).
- **Price:** about 12 % more per build. Only the patterns the spec needs costs 14 % less than the whole library, for the same result.
- **Language:** the code behaves the same with words only, an example in another language or one in the target language. But words only
  gave the longest code, and the example in the target language the most alike. So: words and checks once, plus one short example per language.
- **Ready-made functions instead of patterns** went wrong with Haiku in 12 of 13 builds, because it called them in a
  slightly wrong way. If the checker ever generates functions, they must accept what a builder expects, and be checked on every call.

**The ten ideas** (24 December 2026, 16 more builds: ten small features told as short as a story tells them, 44 hidden checks):
- With the patterns every build passed every check. Without them each Haiku build missed 3 to 7 of the 34 things that the story did not say, spread over five ideas; Sonnet only in match-or-ask,
  and there it was more careful than the pattern, which was put right.
- With the patterns the code was a quarter shorter, which pays for the longer brief: about the same price.

So a pattern earns its place when it **warns for a mistake that the tests miss**, or keeps many builds alike. Repeating what the spec says already is not enough.

## Add or change a pattern
1. One file `<id>.md`, with the header of the others: `for` is what a reader sees, `match` the expression that finds it in a spec.
2. The parts *What must hold*, *Steps* and *Checks* name no programming language, except to warn for a trap.
3. An example is under 20 lines and comes from another app than the ones you build now.
4. An idea also has *Ask*: one to three questions for who writes the story, and `words` in the header: the words, English and Dutch, by which a story speaks of it.
5. *Test* runs the JavaScript example. For a construct pattern, add cases for Python and Racket to `test_patterns.py`.
6. A new language: a part with its name in each construct pattern, and its line in `LANG` of `for_spec.py`.
7. Run `python3 patterns/test_patterns.py`. It also fails for a construct pattern that no spec here needs.

8. A new idea starts as a candidate. It becomes proven when builds without it go wrong and builds with it do not.

An idea becomes a construct when FLL gets a word for it. Then the link no longer depends on someone thinking of it.
