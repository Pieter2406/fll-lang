# FLL visualizer

One self-contained page that shows FLL specs and fllc's evidence for them: `viz/fll-visualizer.html`, which `fllviz.py` makes
(open it in any browser, also on a phone; no server, no network needed).

```sh
pip install -r requirements.txt
python3 viz/fllviz.py                      # every spec in examples/ and self/fll.fll
python3 viz/fllviz.py examples/leave.fll -o /tmp/leave.html      # your own file, installed: fll view app.fll -o app.html
```

`fllviz.py` runs `checker/fllc.py` unchanged (proofs, findings), merges the judge's verdicts
(`<spec>.verdicts.json`, as fllc's report does) and takes the fields of `<spec>.examples.json` the page needs. The page
reads each spec itself with `fll-parse.js`, a JavaScript port of fllc's reader (also usable in node:
`require('./viz/fll-parse.js').model({path, source})`). Rebuild the page after a spec changes.

## Open your own file
**+ Open a file** reads a `.fll` file in the browser (choose, drop or paste); nothing is uploaded, and opened files are
kept in that browser only. Without fllc you get the structure and the checks that need no solver (unknown commands
and roles, ids used twice, `unless` to a missing or lower rule, inputs without a type). For proofs, open the spec
together with `python3 checker/fllc.py spec.fll > spec.report.txt`, and optionally `spec.verdicts.json` and
`spec.examples.json`.

## Views (per spec, linkable as `#<context>-<view>`, e.g. `#leave-rules`)
| View | Shows |
|---|---|
| Overview | proved / tested / judged / warnings / errors, sizes, what needs a look, and a map of which context uses which |
| Glossary | every term with its fields, predicates and functions (opaque ones marked), settings, and a map of references |
| Model | an information model (class-diagram style): every term as a box with its fields, defined words and functions; every reference field as an arrow with its name and cardinality (* → 1, or 0..1 when optional); fit to screen or full size |
| Rules | one metro line per command: what it requires and refuses, then its effects (each rule as written, v0.4), coloured by rank, with `unless` links, "a proof relies on it" and example counts. Or grouped by rank, with invariants, promises and axioms |
| States | per choice field a rule sets: which command moves a thing from which value to which |
| Evidence | invariants × commands (proved / not proved / broken), judge verdicts, inherited obligations, promises, queries, all findings |
| Source | the spec with line numbers and highlighting |
| Edit | a syntax-highlighted editor: re-reads the spec as you type, lists problems by line, copy, download, or show the edited spec in the other views |
| How to read | what each part of a spec means |

Tap any rule or statement id for its text, the checker's findings about it, its examples and its source line.

## The explorer: many files as one map
[The explorer](https://pieter2406.github.io/fll-lang/explore/) shows a whole app at once: files, the things in them, the
commands under the thing they change, and the rules under their command. Zoom in until you read a rule; tap a place to see what it
touches and what touches it. It opens files, a folder or a `.zip`, and shares them with the visualizer.

```sh
python3 viz/explorer.py examples/*.fll -o /tmp/map.html      # a page of its own, with these specs in it
python3 viz/test_explorer.py                                 # every statement of every spec stands on the map, and the page works
```

| File | Does |
|---|---|
| `structure.js` | finds the hierarchy; its first lines say by which rules |
| `explorer.js`, `explorer.html` | lay it out, draw it, and the panel beside it |
| `explorer.py` | puts them into one page |

Inside a rule it shows the steps too: `unless M1` puts M1 under the rule it overrules, `if` and `when` become "only when", and `or` the ways
there are to pass. The hierarchy is read from the text and proves nothing. A command that changes two things stands under one of them and is linked to
the other; a rule in words that names no thing stands in the group "In words". What the explorer must do: [self/explorer.fll](../self/explorer.fll).

## The board: plan and follow the stories of a product
One page for a product owner and an analyst, in the way of Jira and Trello. They never have to read FLL: a story says in plain words what it changes.

```sh
fll board app.fll stories/*.fli -o board.html                                   # or python3 viz/storymap/board.py …
fll board app.fll stories/*.fli --plan app.storymap.json -o board.html          # new stories, on the plan that was made on the page
fll board app.storymap.json                                                     # what is approved and ready to build, in order
```

| View | Shows |
|---|---|
| Board | four lists: to approve, waiting for another story, ready to build, built. Drag a card or open it to approve |
| Map | what people do with the product across the top, slices (what is released together) from top to bottom, and how far each slice is. Rows and columns are made and changed there. A story brings along what it needs |
| Rules | what the product does today, with search; each rule names the story that brought or last changed it |

- **Built** means: it stands in the spec. `app.history.json` says so (`fll increments` keeps it), or the story can be taken back from the spec. `--built ONE,TWO` names more.
- **A clash** (two stories that change the same thing) is found by their words, not by a proof: `fll increments` proves whether two stories go together. A story that no longer fits
  the spec says so and cannot be approved. When the text of an approved story changes, it asks for a new yes.
- **The plan** stays in the browser until you export it. That file holds everything, so it opens again as it was, also on another computer. There is no server and no sign-in.
- It switches no toggle in a running app, and it starts no build.

Its tests: `python3 viz/test_storymap.py`.

## Limits
- The state diagrams are read from rule text: a start value comes from a reject rule whose whole condition is
  `x.f is not a or b` (or `x.f is a or b`); other conditions on the field show as "and more conditions".
- The page is a snapshot: it shows the specs as they were when `fllviz.py` ran.

## The website
`sh site/build.sh` makes the pages in `docs/` from `site/`: what FLL is, the game, the grammar, the increments, and the visualizer and
the explorer with the example specs. GitHub Pages serves that folder. Never edit `docs/` by hand.
