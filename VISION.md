# FLL vision

Every change to FLL must serve this page. If a change serves none of it, it waits.

## In one sentence
FLL is a **programming language for product specs**: **agile software product teams** keep one formal, provable
spec of their growing product, every story carries an **FLL increment**, and **LLMs are the transpilers** that turn
the spec into code in any programming language.

## The problem
A product keeps growing. Project after project adds features, and the specs get harder to maintain and manage:
they contradict each other, get duplicated, go stale and drift away from the code. FLL keeps the spec as the
**single source of truth**, and an AI-driven, spec-driven development lifecycle **structures and maintains it
automatically**.

## For whom
- **Agile software product teams**: product owners, analysts and developers who work story by story.
- **Analysts never have to write FLL.** They talk in plain language, an AI drafts the increment, and they approve a
  plain-language view plus examples.

## How it works (the lifecycle)
1. **Story → increment.** A story in the team's tracker links to its FLL increment (a `.fli` file) in the repo, next
   to the spec. The repo is the source of truth, and CI checks it.
2. **Check.** The checker proves that the increment contradicts nothing, still keeps every earlier proof and example, and
   is independent of the other open stories (see [increments-v0.2.md](increments-v0.2.md)).
3. **Traced rebuild.** The LLM transpiler regenerates **only the code that the increment touches**. All other code stays
   byte-identical.
4. **Test.** Tests generated from the spec must pass.
5. **Automatic upkeep.** The AI may restructure the spec on its own (merge duplicates, split contexts, rename terms)
   **when the checker proves that behaviour stays the same**. The team gets a summary.

**Generated code is build output.** Nobody edits it by hand. Every change goes through an increment.

## Values, in order
When they clash, the earlier one wins:
**provable > regeneratable > maintainable > readable / user friendly**.
Formal syntax is used where it buys a proof. Plain-language views give readability without bending the source.
The core stays as open as possible, and just formal enough to prove correctness or find contradictions.

## How we measure it (the north star)
**Per-story first-try pass rate**: the share of stories whose traced rebuild passes all tests on the first try.
A story counts only when it is also **complete**: what was built behaves as the product is meant to, in cases that do not
come from the spec. The tests come from the spec, so without this a story that says too little still passes.
Second number, **spec health**: zero contradictions, and the spec grows more slowly than the feature count.

## Scope
- Any software with observable behaviour: business apps, integrations, devices, embedded.
- A spec says what that software does, and also the decided limits on how it is built or run: architecture decisions (ADRs) and
  quality requirements (NFRs). Every other choice in the build is free.
- The language is a **small core plus domain packs** (for example devices or timing). A pack is loaded only when a
  spec needs it, as `uses` does with the files in `kernel/`. Packs are versioned and must not contradict the core.

## Why
To make FLL an **open standard** that other teams adopt. More users means that AI models learn FLL, which raises the
pass rate. The core is open source. Paid services may come later.

## Next milestone
**The story loop on a real product**: story, increment, check, traced rebuild and tests, end to end, over about twenty stories.
It is reached when sixteen of the twenty are complete and pass all their tests the first time.

What is there: the check that two versions behave the same (`checker/same.py`), what one story changes and its tests
(`checker/story.py`), and two tools that ask what a story forgot, before anything is built (`checker/gaps.py`, `checker/unsaid.py`).
What is needed: a story that can say that one command is followed by another, queries and screens in the loop, and a public
sequence of stories as a benchmark, so that others can repeat the measurement.

## The change filter
Before you start any change, answer these:
1. Does it raise the per-story first-try pass rate, or keep it while making the spec smaller or clearer?
2. Does it keep the spec maintainable as the product grows (spec health)?
3. Does it serve the story loop: increment, check, traced rebuild, tests or automatic upkeep?
4. Does it belong in the core, or in a domain pack?

If the answers to 1 to 3 are all no, it waits.

## Tensions to watch
- Traced rebuilds depend on always being right about what may stay. A mistake there means stale code. That is why `story.py` says
  `keep` only when it is proved, and `rebuild` whenever it is not sure.
- Provable comes first, but the people who approve read a plain view. The examples are the safeguard.
- With "any software" in scope, timing and hardware rules push past what Z3 proves easily. They belong in packs.
