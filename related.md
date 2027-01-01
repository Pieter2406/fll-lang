# FLL and its neighbours

Others work on the same question: how do you tell an AI what to build, so exactly that a machine can check it? This page holds FLL next to them (looked up on
29 December 2026), says what FLL took over, and what FLL found that may be of use to them.

**How far to trust this page.** It rests on abstracts, project pages and articles as a search engine shows them; the full papers were not read and none of the
tools was run. Numbers are those of their makers. Is something wrong about your project? Open an issue.

The frameworks that teams use to build from text specs (Spec Kit, OpenSpec, BMAD, Kiro) have [a page of their own](frameworks.md).

## In short

- Everybody finds the same bottleneck: not the code, not the proof, but **whether the spec says what people meant**.
- Nobody we found joins these four in one language that is made to be read: proofs about the spec, stories as changes to it, questions about what is missing, and tests that are
  played on the real app. Each part on its own exists elsewhere, sometimes better.
- FLL was behind on one point that is mended now: it called an action fine that can never happen (below).
- FLL is still behind on two: it does not check that two readers understand a story the same way, and nobody but its makers has tried it.

## Side by side

| | What people write | What a machine checks before there is code | How code is held to it |
|---|---|---|---|
| **FLL** | controlled English, drafted by an AI | contradictions, dead rules, guarantees that can break (Z3, with a case); what a story forgets | tests from the spec, played on any app; a release stops |
| [Allium](https://github.com/juxt/allium) | a language for behaviour, written by an AI in a talk | structure, data flow, reachability, deadlocks, conflicts, invariants | a list of test obligations; a step that looks for drift between spec and code |
| [Kiro](https://kiro.dev/blog/deep-spec-analysis/) (AWS) | requirements in plain sentences (EARS) | an AI translates them to logic, a solver looks for contradictions and gaps; several translations are compared | tests on properties |
| [Quint](https://github.com/informalsystems/quint) | an executable language for state machines | simulator and model checker, also over time | traces replayed on the code |
| [NASA FRET](https://github.com/NASA-SW-VnV/fret) | sentences with fixed fields | whether all requirements can be met together, whatever comes in | [monitors](https://loonwerks.com/publications/pdf/aurandt2026nfm.pdf) made from the requirements |
| [Event-B](https://arxiv.org/pdf/2605.17475) with an AI | mathematical models, step by step more exact | every step is proved | code made from the last step |
| [Cedar](https://github.com/cedar-policy/cedar) (AWS) | rules for who may do what | two versions compared, properties with a counterexample | the engine runs the rules themselves |
| [Spec Kit](https://github.com/cameronsjo/spec-compare), OpenSpec | documents in plain words | little: form, not meaning | the AI's own tests |
| [CodeSpeak](https://www.i-programmer.info/news/98-languages/18737-from-kotlin-to-codespeak.html) | specs in plain English that replace code | not found | the tests that were there |

Closest to FLL is Allium. Both describe behaviour only, both are written by an AI and read by people. The difference: FLL proves each guarantee for every situation and
every setting and tells the case in which it breaks, treats a story as a change that is checked against the others, and says which code must be built again. Allium has
tools FLL lacks: a language server, and a way to draw a first spec out of code that is there.

## What the research says

| Finding | From | What it means for FLL |
|---|---|---|
| Of specs that an AI wrote and a verifier accepted, only 35.6 % also reject most wrong outcomes | [Spec-Harness](https://arxiv.org/abs/2604.00280) | "Proved" says little about "complete". FLL's [own lesson](lessons.md#1-no-contradictions-is-not-the-same-as-complete), measured by others |
| Two translations of one sentence that a solver finds unequal mean that the sentence is ambiguous | [VERIMED](https://arxiv.org/abs/2605.13817), Kiro | A story can be tested for ambiguity. FLL has the solver part (`fll same`), not yet the method |
| Agreement counts for more between two different languages than between two answers in one: the specs accepted that way reject 98.6 % and 96.2 % of wrong programs, against 92.8 % and 78.3 % | [Contrapuntal languages](https://arxiv.org/abs/2610.30059) | One model repeats its own mistake. A second reader should not be a copy of the first |
| Let a reader who has not seen the wish retell the spec, and compare that with the wish | [claimcheck](https://arxiv.org/abs/2610.17358) | FLL keeps every question and answer in the spec, and does not check yet that the rule says what the answer meant |
| An AI's formal specs were a worse judge of code than its plain reasoning, because they did not say what was asked | [A study of faithfulness](https://arxiv.org/abs/2610.32053) | Do not let an AI write the spec from the code and then call the code right |
| Showing people concrete cases helps them judge code better, at less effort (15 programmers) | [TiCoder](https://arxiv.org/abs/2404.10100) | Supports approving examples instead of formulas, as `fll examples` and `fll gaps` do |
| From which rules does a proof really follow? | [Validity cores](https://arxiv.org/abs/1603.04276) | FLL does this: each proof names the rules it relies on |

## Taken over: an action that can never happen

Allium looks at reachability. FLL proved for each action "can be accepted", in some situation that the guarantees allow, and never asked whether the app can get there:

```text
  make(new Order id)      then create Order id with status draft
  approve(known order)    requires order.status is sent else not_sent          then order.status becomes approved
  reopen(known order)     requires order.status is approved else not_approved  then order.status becomes sent
```

Nothing ever sends a first order, so nothing is ever approved. FLL found no fault here. Now it starts where nothing exists and follows what can happen:

```text
! [P9] approve: can never happen: starting from nothing, Order.status is only ever draft
```

- **It is certain when it speaks.** In 500 made-up apps, played step by step without the solver, it named 2,389 actions that can never happen, and none that can.
- **It can stay silent.** It missed 28 in those same apps. No warning is not a proof that every action can happen.
- **It found a real one**: in one of our own specs, a page for administrators that no device could ever open, because no action makes a device an administrator's.
- How it works: [`checker/core/reached.py`](checker/core/reached.py). Tests: `checker/test_reached.py`.

## Next, in this order

1. **A second reader.** Two AIs, best of different makers since one model repeats its own mistake, write the same story in FLL, with only the names given. `fll same` shows a case in which they differ, and that case is the question to
   ask. It fits what research finds, and the solver part is there. Not tried yet.
2. **Retell and compare.** An AI that has not seen the questions tells what each rule says; that is held next to the answer the rule came from.

Left alone, on purpose: rules over time as in Quint and FRET (FLL hands [promises to Quint](quint/README.md)), and proofs about the code itself (FLL tests it, so that any language will do).

## What FLL gives back

- **"Can be accepted" is not "can happen".** Whoever proves guarantees step by step, from any situation that they allow, can have the same blind spot. The check above is small and free to copy (Apache 2.0).
- **Ask what is missing by looking at the spec, not at the story**: what is sent that no rule speaks of, what does a word depend on, what did an earlier action refuse. See `fll unsaid`.
- **One AI with the whole right file beats a chain of analysts**: [measured on 92 builds](lessons.md#2-give-one-ai-the-whole-right-spec-file).
- **Play each test with other things around it.** Tests with one or two things miss what goes wrong with the third. [Lesson 4](lessons.md#4-break-the-app-on-purpose-and-see-if-a-test-notices).
