# FLL: specs that a checker can prove and an AI can build from

FLL (Formal LLM-based Language) describes what an app must do in controlled English. A checker proves the rules,
an AI writes the code from them, and every user story is a small change to the spec.
Ready-made for **[.NET](#net-and-java)** and **[Java](#net-and-java)**, and for any other language through a small adapter.

**[Learn it in a 10-minute game](https://pieter2406.github.io/fll-lang/game/)** · [Read a spec in plain English](https://pieter2406.github.io/fll-lang/read/) · [Explore a spec as a map](https://pieter2406.github.io/fll-lang/explore/) ·
[Read a spec in the visualizer](https://pieter2406.github.io/fll-lang/viz/) · [What is FLL?](https://pieter2406.github.io/fll-lang/) · [The grammar](https://pieter2406.github.io/fll-lang/grammar/) · [The language](language-v0.4.md)

## What a spec looks like

One command from [examples/docking.fll](examples/docking.fll), the docking desk of a space station:

```text
  land(new Stay id, known dock, known ship, slot)                 # rejects duplicate_stay, unknown_dock, unknown_ship
    requires ship.length ≤ dock.length else too_long                         [R1]
    refuses ship.cargo is explosives as explosives                           [R2 mandatory]
    requires no docked Stay s: s has same dock and s.slot overlaps slot
      else dock_taken                                                        [R3 integrity]
    requires minute(slot.start) ≥ open_from unless M1 else closed            [R4 business]
    requires slot.end > slot.start else no_time                              [R5]
    then create Stay id with dock, ship, slot, status docked                 [R6]
    then when ship.cargo is medicine, emits medics.called(id)                [M1 mandatory]
```

The same spec says what must always be true, for example that a docked ship fits its dock (`I2`). `move` needs a rule for that too. Forget it (`V1`), and the checker shows how it goes wrong (a part of what it says):

```text
I2 can be broken by move
   It can really come about. From the first day on:
     1. Add dock: a new dock 1, length 2
     2. Add dock: a new dock 2, length 1
     3. Register: a new ship 1, length 2, cargo medicine
     4. Land: a new stay 1, dock 1, ship 1, slot today at 10:30 to 12:00
     5. Move: stay 1, dock 2
   What to do: let move refuse this case (`requires … else …`), or change I2 when it asks too much
```

![The rules of the docking desk in the visualizer](viz/visualizer.png)

## Try it

You need Python 3.12 or newer. This gives you the command `fll` (version 1.0). `fll guide` shows all there is to read, for you or for your AI, and `fll` alone lists everything it can do:

```sh
pip install git+https://github.com/Pieter2406/fll-lang
fll new my-app.fll && fll check my-app.fll                 # a small spec to start from, and what is right or wrong in it
fll read my-app.fll                                        # in plain English, for who approves it; ONE.fli behind it: only what that story changes; --since v1: what changed since
fll new ONE.fli my-app.fll && fll page my-app.fll ONE.fli  # a first story (--from my-app.next.fll writes it from a copy that you changed), and one page for who approves it
fll play my-app.fll -- node adapter.mjs                    # does the app keep the rules? (fll adapter my-app.fll -o adapter.mjs starts that one)
fll setup && fll ci                                        # in your repository: a check for your pipeline, and your AI knows the way; fll merge: two people, one spec
```

Or try the example in a copy of this repository, with only the solver installed (`pip install -r requirements.txt`). Its story is "Ships may stick out up to 10 metres":

```sh
python3 checker/fllc.py examples/docking.fll                                      # 38 proved, 0 errors
python3 checker/story.py examples/docking.fll examples/docking.DOCK-7.fli -o out  # 3 to build again, 3 can stay
python3 checker/gaps.py examples/docking.fll examples/docking.DOCK-7.fli          # is this story what you want?
python3 checker/unsaid.py examples/docking.fll examples/docking.DOCK-7.fli        # and what does it not speak of?
```

## .NET and Java

| | One command | Then | Whole example |
|---|---|---|---|
| **.NET** | `fll dotnet accounts.fll payments.fll -o bank --name Bank` | `dotnet test` | [a bank in C#](examples/bank/dotnet/README.md) |
| **Java** | `fll java accounts.fll payments.fll -o bank --name com.example.bank` | `mvn test` | [the same bank in Java](examples/bank/java/README.md) |

Each spec becomes a contract with its actions, events and reasons to refuse as types: when the spec changes, code that no longer fits does not compile. The tests need no Python and no FLL. Start with [a new service](apptest/new-service.md) or with [one that you have](apptest/existing.md).

## How it works

1. **Write.** People say what they want, an AI drafts the FLL, a person approves it in plain English (`fll read`) and by examples. Every question that was asked stands in the spec with its answer ([`answers.py`](checker/README.md)). `missing.py` lists what it leaves out of an old app.
2. **Check.** The [grammar](grammar/fll.grammar) says whether every line is FLL, and where not. Then the checker (built on the Z3 solver) proves that every command can be accepted, no rule is dead and nothing that must always hold can be broken. Stories behind a toggle are proved for every mix of on and off ([`fll toggles`](checker/README.md#stories-behind-a-toggle)).
3. **Build.** One AI [picks the spec files](checker/README.md#from-a-story-to-code) that a story is about, one AI reads those whole and builds. `story.py` says which commands a story changes: only those are built again. The rest is proved to stay the same.
4. **Test.** The tests of the story come from the spec, as plain data for any programming language. [`apptest/`](apptest/README.md) plays them on a real app and says which rules they show, and stops a release that breaks one. [`fll bug`](apptest/README.md#something-went-wrong) sorts out what is behind a bug: the app, the spec, or a rule that nobody wrote. Try it on [a small app](examples/docking-app/README.md) with mistakes to make in it, or on [one app in Go and in PHP](examples/rooms-app/README.md) with one check for both.
5. **Guard.** A rule marked `mandatory` or `integrity`, and every word and setting it leans on, is [changed only by an owner](checker/README.md#owners).
6. **Look back, at any size.** With [very many specs](checker/scale.md) a script finds the files of a story, `fll history` tells what a rule said on a day, `fll live` which specs were deployed then, and `fll law` how far each article of a law is carried out. When services act on each other's events, `fll flow` looks for an order in which they go wrong together, as in [a small bank](examples/bank/README.md) that loses money.

What cannot be proved, such as "decisions are explained", stays plain text. An AI judge weighs it and must quote the rules it read.

## What we know so far

| Question | Result |
|---|---|
| Does an AI build a story right the first time from the spec? | [9 of 10](loop/rooms/README.md) on a small room-booking app: five stories, each built by two AI models that did not see the tests |
| Does the checker catch mistakes in a spec? | [11 of 11](checker/mutations.report.txt) bugs planted in the room-booking example |
| Does the release check notice a mistake in the app? | [11 of 11](examples/docking-app/README.md) made in the example app (8 before the tests were made better with them). In [635 mistakes](apptest/README.md) planted in compiled code, 90 % |
| Does FLL hold up on a language as its subject? | FLL's own rules are [written in FLL](self/fll.fll), and the checker proves [629 properties](self/fll.report.txt) of them |

These are small measurements, made by the authors of FLL themselves. FLL was also tried on larger, private apps. Those specs are not here, so nobody else can check that. [What we learned there](lessons.md): once the spec is right, building goes well; the weak spot is **writing a complete story**, so ask `gaps.py` and `unsaid.py`.

FLL is **young**. Specs of today [keep working in every version 1.x](promised/README.md), and the checks cover commands, not screens. What is open is in [the language, section 6](language-v0.4.md#6-still-open), and where it goes is in the [vision](VISION.md#next-milestone).

## Find your way

| Read | For |
|---|---|
| [VISION.md](VISION.md) | what FLL is for, for whom, and how a change is judged |
| [lessons.md](lessons.md), [frameworks.md](frameworks.md), [related.md](related.md) | what we learned; FLL next to Spec Kit, OpenSpec, BMAD and Kiro; and next to provers and research: what it took over |
| [apptest/new-service.md](apptest/new-service.md), [apptest/existing.md](apptest/existing.md) | how to begin: with a new service, or with one that is there and has no spec |
| [companies.md](companies.md), [promised/](promised/README.md), [SECURITY.md](SECURITY.md) | for a company: what the tools read and send, what stays the same in every 1.x, how to report a fault |
| [language-v0.4.md](language-v0.4.md), [increments-v0.2.md](increments-v0.2.md) | the whole language, and what the checker proves; stories as changes to a spec |
| [CHANGELOG.md](CHANGELOG.md) | what changed, per version |

| Folder | What is in it |
|---|---|
| [`checker/`](checker/README.md) | the checker and its tools: proofs, stories, gaps and open questions, comparing, rules over many apps |
| `grammar/`, `fll/` | the whole syntax of FLL in one file, which the checker and the website both follow; the command `fll`: it finds the tool you name |
| `examples/` | specs to start from: docking desk (with an [app](examples/docking-app/README.md)), room booking (with an [app in two languages](examples/rooms-app/README.md)), leave requests, [two services of a bank](examples/bank/README.md) (also [in C#](examples/bank/dotnet/README.md) and [in Java](examples/bank/java/README.md)), a pantry, parts of a screen, a story over two spec files |
| `loop/` | the story loop from spec to tested code, and its measurements |
| [`apptest/`](apptest/README.md) | plays the tests of a spec on an app in any language: which rules does the app keep? |
| [`patterns/`](patterns/README.md), [`quint/`](quint/README.md) | how each part of a spec is built well in code; promises in time ("answered within 5 days"), checked with Quint |
| `self/` | FLL written in FLL, and [the rules of this repository](self/repo.fll) |
| [`viz/`](viz/README.md) | the visualizer shows one spec with its proofs, the explorer draws any set of specs as one map; both open your `.fll` files in your browser. [`fll board`](viz/README.md#the-board-plan-and-follow-the-stories-of-a-product) makes a story map and a board for a product owner |
| `site/`, `docs/` | the source of [the website](https://pieter2406.github.io/fll-lang/), and the pages that `site/build.sh` makes from it |
| `kernel/`, [`promised/`](promised/README.md) | words and rule templates that every spec may use; old specs that must keep working |

## Change something

Issues and pull requests are welcome. Two rules, written in FLL in [self/repo.fll](self/repo.fll): this page is clean, and it is up to date with what the repository does. New syntax starts in [grammar/fll.grammar](grammar/fll.grammar); [checker/MAP.md](checker/MAP.md) says which files to open for which change. Before you send a pull request, run:

```sh
python3 checker/check_all.py --fast   # ends with ALL GOOD
```

## Licence

[Apache 2.0](LICENSE). Copyright 2026 the FLL authors. A spec you write in FLL is yours.
