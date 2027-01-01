# FLL next to the frameworks for spec-driven development

Spec Kit, OpenSpec, BMAD, Kiro and others also let an AI build from a spec. This page says how they work at the end of 2026, what FLL took over, and what it left.
Tools that prove things, and research papers, are in [related.md](related.md).

**How far to trust this page.** Looked up on 31 December 2026. Of Spec Kit 1.5.1, OpenSpec 2.5.0, BMAD 6.12.4 and cc-sdd 3.1.0 the released package itself was read: its commands, templates and
checks. (BMAD 7.3.0 is newer, but its package only installs; the method is no longer in it.) Kiro, Tessl and the studies were read through a search engine. None of the tools was run on a project.

## In short

- They all have the same steps: say what you want, have the AI write a spec, a plan and tasks, let it build, compare. The spec is **plain text, and an AI judges it**.
- FLL differs in one thing: a machine **proves** what the spec says, and makes the tests from it. None of the four packages does that. Kiro comes closest.
- They were ahead of FLL in what surrounds the spec: **few questions, a way for bugs, and a way to start in an app that is already there**.
- Taken over now: a story asks its [five most useful questions first](#taken-over-few-questions-first), there is [a way for bugs](#taken-over-a-way-for-bugs),
  and a story can say [what the product will not do](#taken-over-what-it-will-not-do).
  An app is also asked [what it can do that no spec speaks of](#taken-over-code-that-nobody-asked-for).

## Side by side

| | What the spec is | What is checked before code | How code is held to it | After delivery |
|---|---|---|---|---|
| **FLL** | controlled English with rules, one spec per app; a story is a change to it | proofs, with a case where one breaks; what a story forgets | tests made from the spec, on any app | the spec is the source, code is build output |
| [Spec Kit](https://github.com/github/spec-kit) (GitHub) | text per feature: spec, plan, tasks, above them a "constitution" | an AI looks for gaps and contradictions (`clarify`, `analyze`) | an AI compares code with the spec and adds tasks for what is missing (`converge`) | the team chooses what to keep |
| [OpenSpec](https://github.com/Fission-AI/OpenSpec) | one text spec per part of the app; a change says what is added, modified, removed | a script checks the form: each requirement has MUST or SHALL and an example, a change drops no example unseen | an AI compares, and says what it could not check (`verify`) | the change is merged into the spec |
| [BMAD](https://github.com/bmad-code-org/BMAD-METHOD) | a short spec with a goal, capabilities, limits and what it will *not* do, made again from a log of all decisions | AI roles review it, each with one view | reviewers that walk every path and list only what is not handled | the log stays |
| [Kiro](https://kiro.dev/docs/specs/analyze-requirements/) (AWS) | requirements, design and tasks, in fixed sentences (EARS) | an AI turns sentences into logic, a solver looks for contradictions and gaps | tests on properties | the spec stands beside the code |
| [cc-sdd](https://www.npmjs.com/package/cc-sdd) | as Kiro, for other AI tools | fixed sentences, and at most two rounds of repair before it asks a person | a second AI reviews each task | "code remains the source of truth" |

**Tessl** wanted what FLL wants, a spec as the only thing people edit. It is now a registry for skills of AI agents, and [one source](https://www.ai.engineer/orgs/tessl) says that its spec framework was paused in 2025.
We found nobody who has shown that this works at scale, and FLL has not either.

## What studies say about working this way

| Finding | What it means for FLL |
|---|---|
| In 88,052 pull requests of 119 projects, those with a spec did [not have fewer defects](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ESEM.2026.84). "Spec" was mostly a ticket there, and no project had files of these tools | Text alone is not enough. It does not say whether checked specs help |
| 21 people who work this way say that agents became more reliable, but [the work moved to planning](https://arxiv.org/abs/2608.25202): specs cost much to write, go stale, and are hard to trace to code | Tracing and staleness is what FLL is made for. The cost of answering is where FLL was weak |
| Reviewing piles of generated text [can be more tedious than reviewing code](https://github.com/ianhxu/agentic-engineering-field-study/blob/main/04-spec-driven-development.md) (one field report) | A person must see little, and the most useful part first |

## Taken over: few questions first

Spec Kit asks **five questions at most**, those that matter most, from different fields. `fll unsaid` asked everything it found, in the order of the story: 219 questions in one round on a large story.

FLL could do better than let an AI guess which matter, because 848 of its questions were answered in earlier measurements. An answer that said more than "nothing more" or "the same" counts as telling something:

| Kind of question | Told something, of all answers |
|---|---|
| Is a typed text changed before it is judged? What is this word worked out from? | 90 of 90 |
| Does the app look at anything else to decide? | 65 of 82 |
| Can it be taken back? | 56 of 77 |
| Is anything else sent, or kept? | 143 of 281 |
| Does what stopped an earlier action stop this one too? | 9 of 48 |

With more than fifteen questions, five now come first: one of each kind in turn, the kinds that told most in front. On the page that a person approves (`fll page`) the others are folded, one tap away. Nothing is dropped.

- **Does it help?** The order was made from four stories and tried on two others, in four rounds. Of the first five questions **19 of 20 told something; in the old order 14 of 20**.
- **What it does not show.** Twenty questions are few, and that five come first was chosen after seeing these numbers. "Told something" is not "changed the story". And after the first five the gain is small: of the first twenty, 48 of 80 both ways.
- The others stay, because the kind that told least (9 of 48) once brought in the last fact that a story missed.

## Taken over: a way for bugs

Spec Kit and Kiro treat a bug otherwise than a feature. Kiro writes down what goes wrong, what should happen, and [what must stay as it is](https://kiro.dev/docs/specs/bugfix-specs/); an AI then looks for the cause.

FLL can work out one thing that a text cannot: with a case in hand, [`fll bug`](apptest/README.md#something-went-wrong) says whether the **app** breaks a rule, the **spec** says something else than was wanted, or
**nobody ever said it**. Only the last two need a story. It names the rules, and whether a person decided them or the writer assumed them.

- **Does it work?** In about 200 cases of two small apps, each with one mistake put in the spec, it never blamed the app; with each of eleven mistakes in the code it did.
- **Afterwards**: the case stays with the release check of the app, so a mended bug cannot come back unseen.
- **What it does not do**: write the case. A person or an AI does, from what somebody tells.

## Taken over: what it will not do

BMAD asks in every spec what the product will *not* do. FLL called everything unsaid "free for the builder", so "we chose not to" and "we forgot" looked the same.

A story now says it in one line: `add axiom N1 business Not: a Hold never ends by itself. about Hold`. It stays in the spec until a story takes it away by name. Who writes a later story about
a Hold gets to see it, and so does who sorts out a bug that no rule speaks of.

- **What it does not do**: prove anything. What must never happen is better said as a rule, and then it is proved and tested.
- **Not measured yet**: whether later stories go wrong less often with it.

## Taken over: code that nobody asked for

Spec Kit's `converge` lets an AI name what is built and stands in no spec. FLL's tests only went from the spec to the app, so a route that no rule speaks of stayed unseen.

The adapter of an app can now tell its [doors](apptest/README.md#can-the-app-do-more-than-the-spec-says): all that somebody can do with the app, read from its own routes or functions. One that is no
command or query of the spec stops the release, until there is a story for it or a reason to stand apart.

- **Against an AI that looks**: this is the same every time, and it sees a door that was added yesterday. An AI also reads what happens behind a door that is known; this does not.
- It needs an app that can list its own doors. An adapter that does not tell them gets "not known", never "fine".

## Left alone, on purpose

- **A plan and a task list for each story.** FLL's own measurement: one AI with the whole right spec file [did better than a chain of roles](lessons.md#2-give-one-ai-the-whole-right-spec-file).
- **An AI as the judge of code against spec.** FLL plays tests that come from the spec. For what cannot be proved it uses an AI judge too, and says so.
- **Extensions and presets.** Spec Kit's catalog lists 214 extensions. FLL is too young for that: the notation can still change.

## Where FLL was ahead already

- **A change says what it was.** OpenSpec checks that a modified requirement does not lose an example unseen. FLL's stories name the old text (`was …`) and stop when the spec moved on.
- **Stories that clash.** OpenSpec looks whether two changes touch the same part, and lets an AI sort it out. FLL proves whether two stories influence each other.
- **"Not checked" is not "fine".** OpenSpec's `verify` now names each check that it could not do. FLL does the same (`?` beside `✓` and `✗`).
