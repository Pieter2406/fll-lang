# The checker and its tools

**Changing the code?** [`MAP.md`](MAP.md) says which files to open for which change, and which tests to run.

- **The `fll` command** (`pip install .` in the folder above) finds each of these: `fll check` is `plainly.py`, `fll view`, `fll map` and `fll board` are in `../viz/`, `fll play` and
  `fll pack` in `../apptest/`, and the others have the name of their file. `fll` lists them, `fll <command> --help` says more. Tests: `python3 test_cli.py`.
- **All there is to read, where FLL is installed**: `fll guide` shows the language, stories, building, testing an app and a whole example, and no tool sends anybody to a file
  that only the repository has. What it shows stands in `../fll/guide.py`; a file that is added there also goes in `../pyproject.toml`. Tests: `python3 test_guide.py`.
- **How a tool ends.** 0: it did its work and nothing is wrong. 1: there is something to mend or to decide in what it read. 2: it could not do its work, because of a file that it cannot
  read or write, a wrong command, or a fault of its own (then a line says where what is needed to mend that stands). So a pipeline may trust the number. Tests: `python3 test_ends.py`.
- **A whole repository in one command**: `python3 ci.py [folder]`, or `fll ci`. Every spec as `fll check` does it, with its approved examples and its Answers block. Every story that is not in its
  spec yet is tried in memory on the spec as it is now: does it fit next to what came since, with the stories it depends on and its parts in other spec files, and is the spec right after it?
  Which spec a story is about follows from its `based on`. It ends with the worst of them all, and with 2 when there is no spec. `--skip PATH` leaves something out, and that is said;
  `--strict` ends with 1 for what is not proved or not known, such as a judgment from before a change; `--json` is for another program. `fll setup` writes the check for a pipeline on GitHub or GitLab, held to one version,
  and a piece in `AGENTS.md` that tells an AI how to work with the specs; what others wrote there stays. Tests: `python3 test_setup.py`. To hold the app itself
  to its spec is another step: [`../apptest`](../apptest/README.md). Tests: `python3 test_ci.py`, `python3 test_seen.py`.
- **A file is written whole or not at all** (`core/whole.py`), also when the disk is full or the tool is stopped. Nor over what somebody made: a page has no
  place where a spec or story stands, and two changes at once wait for each other. Tests: `python3 test_kept.py`, `python3 test_over.py`.
- **The same answer everywhere.** The solver gives up on a question after so much work, not after so many seconds (`core/effort.py`). Only on a computer that is some ten times too slow a clock
  stops it, and then that is said. Tests: `python3 test_steady.py`.
  From 40 actions on, the proofs are made in four processes side by side (`core/proofs.py`, `side_by_side`): always four, and always the same split, whatever the computer has. Windows cannot do
  that, so there it takes as long as before; the same is found, but the case it shows for a mistake can be another one. Tests: `python3 test_apart.py`.
- **Tools that take long say so.** After 10 seconds, and then every 20, one line on the error output tells how far it is. `story.py` and `gaps.py` take
  `--minutes N`: they stop looking after that time and say what was not tried. Nothing that was not tried is ever called proved
  or tested. Tests: `python3 test_patience.py`.
- `python3 grammar.py spec.fll story.fli` says whether a file is written as FLL at all: every mistake with its line, its place and what could
  stand there. The syntax is one file, `../grammar/fll.grammar`, that this program follows; `../grammar/grammar.js` does the same in a browser.
  `--rule Condition "b.due < today"` tries one piece, `--tree` shows how a file is read, `--spec` gives a story the words of its spec. `fllc.py`,
  `story.py`, `gaps.py`, `unsaid.py`, `rules.py brief` and `increments.py` check this first. Tests: `python3 test_grammar.py`.
- `reader.py` turns the tree of the grammar into what the other tools work with: the sections of a spec, the conditions and effects of its
  rules, the changes of a story. `fllc.py` and `increments.py` read nothing themselves, so new syntax starts in `fll.grammar`, gets its
  meaning in `reader.py`, and is there for all of them. Three keep a reading of their own: `../viz/fll-parse.js` (the web page),
  `reference.py` (on purpose: a second opinion) and the part of `increments.py` that changes a line and leaves the rest as it was written.
- `python3 plainly.py ../examples/room-booking.fll` (`fll check`) says first whether there is something to mend, and then of each mistake: what is wrong, the lines it is
  about, a case in which it goes wrong, and what to do. A mistake that may only come from a rule that could not be read is told behind the others. `--all` gives every proof
  and note, as `fllc.py` does. `✓`: everything that it tries to prove is proved. `?`: no
  mistake, and something that it could not decide; `--strict` ends with 1 then too. Its words stand in this file alone (`DO`, `WORDS`); it proves nothing itself. Tests: `python3 test_plainly.py`.
- **The line that is missing.** A guarantee can be true and still fail its proof: the proof starts from any situation that the spec allows, also one that can never come about. `core/lacking.py`
  then looks for the one statement that rules it out, such as `every open Loan l: l.tool.state is out`, and gives it only when it is proved that every action keeps both. Of a kind of thing that no action makes it says nothing: nobody knows how those are. Is more wrong in the spec, then it says to mend that first. Then the
  advice is to add that line, not a rule that nobody needs. It tries short statements only (what one thing says in one state, two of a kind that share something). Measured on 29 guarantees of
  real specs that others lean on, each taken out in turn: for 15 it gave a line, and with that line each of these specs was right again. For the others it says that it does not know whether the
  case can come about. Tests: `python3 test_missing_line.py`.
- **The steps that lead to a mistake.** Can a guarantee that is not proved really go wrong? `lives.py` plays up to 1,500 lives of the app by plain calculation, each from the first day on and at most nine
  steps long (what is refused is no step), and shows the steps of the first one that breaks it, without those that do not matter. What no action makes (people, things of another spec) is there already, and it says how. So does what no rule fills in. The settings are as they stand in the spec. The same spec gives the same steps. Of 25 guarantees
  that failed when a rule was taken out of one of five specs it found the steps for 21; for the others nobody looked whether there are any. No steps is no proof, and it says so. Tests: `python3 test_lives.py`.
- **A rule in the words of another language.** `core/written.py` knows about sixty ways in which somebody writes what FLL says otherwise (`then delete loan`, `then loan.count += 1`,
  `if …, …`, `count(Loan l: …)`, `x between 1 and 5`), and the message then gives the rule, or the part that is wrong, as FLL writes it. Where that could mean something else than what was written it gives no advice. What it gives is read with the grammar first: what is no FLL itself is
  never told. Tests: `python3 test_hints.py`.
- `python3 english.py ../examples/room-booking.fll` (`fll read`) writes the whole spec out in plain English, for the person who approves it: words, settings, what each
  command needs, refuses and changes, what always holds. No AI writes it. Every rule stands in it with its id, and a test changes conditions in 1,000 small ways and wants
  another sentence each time. `-o app.md` writes a file; names of commands behind the spec give only those. Tests: `python3 test_english.py`.
  With a story behind the spec (`changes.py`) it tells what the story changes: it writes out both versions and shows every line that is not the same, as it was and as it is now.
  What the writer assumed in `# Answers` stands at the end. When the quick checks find the spec wrong, alone or with the story, that stands first. `--from old.fll new.fll` compares two specs. `fll read --since v1.2` (`since.py`) tells what every spec from this folder down says otherwise since a version, a branch or a commit, by which stories, and what was changed without one. Tests: `python3 test_since.py`, `python3 test_changes.py`.
- **A story from a changed copy:** `fll new ONE.fli spec.fll "…" --from copy.fll` (`telling.py`) writes the story between the two, each change in its smallest form, and tries it before it is written. Tests: `python3 test_telling.py`.
- `python3 tidy.py spec.fll` (`fll tidy`) lays a spec out in one way: depth, the ids of the rules under each other, `≤` for `<=`, empty lines, spaces for tabs. It writes only
  after it has read both texts and found that they say the same with the same remarks; `--look` changes nothing and ends with 1 when there is something to do. A story
  names the version it was `based on`, so after tidying a spec that story is told it was written on another version. Tests: `python3 test_tidy.py`.
- `python3 fllc.py ../examples/room-booking.fll` prints proofs, errors, warnings, notes, one on a line; exits 1 on errors. The stored `.report.txt` files are this.
- `python3 mutations.py` seeds 11 bugs into room booking and checks each one is caught.
- Needs the solver, `z3-solver>=5.0,<5.6`: 5.0, 5.3 and 5.5 give every spec of this repository the same report (5.1 too; the largest was not tried with it). Older ones can be two to three times slower. Let a newer one in after
  `check_all.py` ran with it.
- Reports: next to each spec, `<spec>.report.txt`; `mutations.report.txt`.
- What it proves: `../language-v0.4.md` §5; what is still open: §6.

- `python3 examples.py gen spec.fll` makes examples from the rules, for a person to approve; `show` tells them in plain words (`showing.py`), `approve` and `reject` write down what that person says of each; `check` plays the approved ones on the spec as it is now (`approved.py`).
- `python3 judge.py app.fll`, or `fll judge app.fll`, writes the question for the AI that judges the axioms, only about what nobody judged yet or what changed since;
  `judge.py app.fll answer.json --judge MODEL --author MODEL` checks its answer and keeps it in `app.verdicts.json`. The judge may not be the model that wrote the spec, its answer is about the
  spec as it is now, and it must name a rule as its ground. `--decide X1 yes "why" --by NAME` keeps what a person decides, and an AI does not go over that. Tests: `python3 test_judge.py`.
- `python3 scorecard.py` measures the example specs (size, proofs, planted bugs caught) and adds the table to `scorecard.md`.
- `python3 test_page.py` checks that the GitHub page is clean and up to date, the mandatory rule in `../self/repo.fll`.

- **Two branches that each changed a spec**: `python3 merging.py`, or `fll merge`, when git stopped in a merge, a rebase or a cherry-pick. It does not look at the lines that git put
  together: it applies the stories of the other branch on this one, and keeps that only when the other order gives the same and the checker finds no new mistake. `--with BRANCH` says beforehand
  whether two branches get along, and writes nothing. A spec that was changed without a story it leaves alone, and says so. What people
  approved or rejected on both sides goes together too; a yes and a no on the same example waits again. Tests: `python3 test_merging.py`, `test_voices.py`.
- `python3 increments.py backlog ../examples/room-booking.fll ../examples/increments/*.fli` checks story increments
  (spec diffs) for independence; see `../increments-v0.2.md`. Tests: `python3 test_increments.py`.
- **A story over two spec files** is one increment per file: the owner of a thing gives the word (`add published Member(name, blocked)`),
  the other file takes it (`add use of Members: Member`) and gets the command that reads it. `story.py`, `gaps.py`, `unsaid.py` and
  `increments.py` read the taking part against the other file as the story leaves it: `--others <folder>`. Example and its limits (one
  action of the product over both files is two commands, and only a comment says so): `../increments-v0.2.md` section 4a,
  `../examples/two-files/`. For a word that a story takes, `story.py` tells who builds `Member of Members is read here now
  (this spec does not keep it)`, and asks nothing about the things that are there: they are the other file's.
- Rule templates (`new Stay id` and `known dock` in a command's inputs, or a line `apply Exists(todo)`) come from `../kernel/templates.fll`. Tests: `python3 test_templates.py`.
- Words of another context (`uses` … `Household: Owner`, `publishes Contact(name)`): `../language-v0.4.md` §4. `fllc.link` writes the
  taken words out in the spec's own glossary, `fllc.read_spec(path)` gives that text, and every tool works on it; a tool that
  writes a spec back (`increments.py apply`) works on the file as it is. Tests: `python3 test_words.py`.
- `python3 drift.py ../examples` lists the limits and words that several apps of one suite have, and where they differ. `say` keeps what
  somebody found out about one (`ask`, `share` or `meant`, with why); an answer is pinned to the values and definitions it was
  about, so a change makes it new again. It reads settings and glossaries only: a number written inside a rule is not seen, and
  what looks like the same idea is a guess from names, fields and definitions. Tests: `python3 test_drift.py`.
- `python3 rules.py pick` and `rules.py build` are the way from a story in words to code: see "From a story to code" below.
- `python3 rules.py brief ../examples/two-files Loans` writes what an AI gets before it builds: the obligations of every
  context it uses, the whole spec, after the story when you name one (with the words it takes written out), the commands the story touches and the ids to
  satisfy; `--with Members` adds what a neighbour shows. Fixed steps choose the rules, never a search or the AI. Which
  neighbours a task talks to is not in a spec, so somebody has to name them; it only prints a hint.
  `rules.py uses ../examples/two-files Member` says who speaks of a rule, word, limit or command, also through a meaning or a function;
  `rule` shows one and where it stands; `find` searches words. `index FOLDER -o rules.db` keeps it all in one SQLite file: a copy to ask, made again from the specs, never edited and not in git. Text in axioms and obligations is linked
  only by the names it mentions. Tests: `python3 test_rules.py`; over all example specs, no word or limit that the checker sees a
  command look at is missing from the index, and no id is missing from a brief.
- `python3 rules.py pin ../examples/two-files Loans -o pinned.json` writes the rules one app follows into one file for
  its own repo: per id the rank, the commands, the text, and what that text leaves unsaid (the value of a limit, a meaning, a
  function), so a rule counts as changed when only its limit did. The app's own tests check that each rule has a passing test,
  without this repo or the network. `behind ../examples/two-files pinned.json` says what changed
  since and exits 1 when something did. That a new field of a word makes a rule mean something else is not seen.
- Very many specs: relations between rules, labels on shared rules, `history.py`, `live.py` and `law.py` are explained in [scale.md](scale.md).
- `python3 slice.py SPEC.fll COMMAND … --prove -o part.fll` writes only what these commands need of a spec: their rules, the words,
  meanings and settings those name, the invariants about what they change. `--prove` lets the prover of `story.py` compare each command
  in the part with the same command in the whole spec, adds the invariants it asks for, and exits 1 when one is not proved the same.
  Tried in 130 blind builds: 23 % fewer tokens than the whole spec, not better, a small loss of quality not ruled out. So give the builder
  the path of the whole spec too. Queries, promises and commands that are not named are left out. Tests: `python3 test_slice.py`.
  This is the exception, for a spec file that is too large to read whole; the way every story starts is "From a story to code" below.
- Trees (`parent optional Part tree`, `p is inside q`): `../language-v0.4.md` §4. Empty values (an empty value equals nothing): §4 too, tests `python3 test_empty.py`. Tree tests: `python3 test_tree.py` (about 1.5 minutes);
  they compare the proof's "inside" with following the field step by step, in every forest of 4 things.
- `python3 optimize.py <file.fll> …` looks for rules a spec can do without and rules that ask more than its proofs
  need (O1 implied invariant, O2 guard wider than its proofs need, O3 guard no proof relies on, O4 repeated guard,
  O5 one reason in two contexts, O6 a limit of the command that makes a thing that another command can break: `move` puts a booking
  where `book` refuses it). Test: `python3 test_optimize.py`.
- **Tidying up a spec:** `python3 same.py old.fll new.fll` (or `same.py spec.fll --since main`) proves that two versions
  behave the same: every command refuses the same cases with the same reasons, changes the same things and sends the same
  events, and no guarantee is lost. Ids, order, how rules are split and which glossary words they use may differ. It ends with
  0 (the same, proved) or 1 (different, with a case; not proved; or the same, but a definition, axiom, promise or query
  reads differently: then a person looks, and the last line says so). After the change, `python3 increments.py repin new.fll old.fll` pins the stored judgments to the new text. Tests:
  `python3 test_same.py` (20 seconds); `python3 test_same.py spec.fll` bends every rule of a spec and lists what goes unnoticed.
- **What one story changes:** `python3 story.py spec.fll story.fli -o DIR` (or `--from old.fll new.fll`) says for every command and
  query whether its code is `new`, `gone`, must be `rebuild` (with the reason) or can stay: `keep`, proved. It writes the tests
  of the story too: see "The tests of a story" below. It prints this in plain words (`spoken.py`), and the data in
  `DIR/story.json` keeps the names. What always holds but was not proved it names under "Good to know", and
  does not lean on: `rebuild` can then be too much, `keep` never. Tests: `python3 test_story.py` (about three minutes); `python3 test_story.py
  spec.fll` bends every rule of a spec and looks for a command that was kept and yet answers otherwise.
- **Is every question of an interview in the spec?** `python3 answers.py spec.fll` (or `spec.fll story.fli`) reads the comment block
  `# Answers`: one line per question, `Q1 the question | the answer | the names of what says it`. It ends with 1 when a question is
  open, has no place in the spec or points to something that is not there, and it names what the spec says while no question led to
  it. Whether a statement says what the answer meant it does not see: `gaps.py` shows that in cases, for a new app too
  (`gaps.py --from start.fll spec.fll`, where `start.fll` has only the context, `uses` and a glossary). Tests: `python3 test_answers.py`.
- **What does a new spec leave out of the app it replaces?** `python3 missing.py new.fll old/` holds every rule of the old app's specs against the new
  one and names the subjects that it never speaks of, with their words. `--list Shop.Shelf.B` shows the rules one by one. It compares words, not meaning:
  "not mentioned" is nearly always right, "look" is only a place to look. Each rule stays open until somebody decided, in `<new>.old.txt`: `said`
  by these statements, `kept` as it is, `left out`, or `open` with the question. `--pin` ties a decision to the text it was about, so a change opens it
  again. A sentence such as "as today" counts as saying nothing. It ends with 1 while something is open: a spec that replaces an app is not finished
  before that. Tests: `python3 test_missing.py`.
- **What "0 errors" does not cover.** Above its last line `fllc.py` says what is not proved: how many statements are plain words, which of them lean on an old
  app ("as today"), and how many answers in the `# Answers` block are assumed or open. It is no error, and it has no line when there is nothing to say.
- **Is a story complete?** `python3 gaps.py spec.fll story.fli` (or `--from old.fll new.fll`) shows, before anything is built, what the
  story does in the cases that are easily overlooked: see "What a story may have forgotten" below. The cases read as plain English
  (`overlooked/wording.py`; `--json` keeps a short form for tools, tests: `python3 test_wording.py`). Tests: `python3 test_gaps.py` (a
  minute); `python3 test_gaps.py spec.fll` leaves out every rule once and says whether that shows.
- **Does an undo put everything back?** A line `undone by put_back(shelf)` under a command says so, and `fllc.py` proves it or tells the case in
  which it does not (P8, `core/undone.py`, `../language-v0.4.md` section 2). It reads the two commands one after the other, in three states:
  before, after, and after the undo. "Neither a proof nor a small case" is said when Z3 cannot tell, and when the questions about one line
  took more than 90 seconds: then it is not known, so test that undo yourself. (`story.py` makes no test of its own from an `undone` line,
  proved or not; the tests of the two commands hold the build to what each of them does.) Tests:
  `python3 test_undone.py`, which also plays both commands by plain calculation in made-up worlds, on a library spec and on copies with a
  mistake in it (`python3 test_undone.py 40`: more copies).
- **Can every command really happen?** `fllc.py` starts where nothing exists, follows what the commands make and set, and warns about a command whose turn never
  comes (P9, `core/reached.py`). It looks at which things there can be and at each choice, yes/no field and optional field apart, so it is certain when it
  speaks and can stay silent. Tests: `python3 test_reached.py`, which also plays made-up apps step by step without the solver (`python3 test_reached.py 500`: more).
- Soundness tests: `python3 test_sound.py` (the start P0, counts N0, one meaning per effect P7, nothing skipped).
- A second reading of FLL: `reference.py` works out by plain calculation which reject rules apply in one concrete situation, and the state
  after an accepted command;
  `python3 test_reference.py` compares it with fllc's formulas on every example, as it is and with optional values emptied
  at random (about 5 minutes; `--make spec.fll` first makes fresh situations for any spec).
- Counts and sums in proofs: `python3 test_totals.py` (a guarded limit is proved, a missing guard is an error with a
  real case, one number per thing, nothing exists so nothing counts).
- A proof never lies: `python3 test_cross.py` (with `FLL_CROSS=1` every proof is tried against worlds of 2 and 3 things in
  which all is added up for real, and so is what the checker believes a command does to a count; X0 = a fault in the
  checker, X1 = how much was tried).
- Counterexamples in the spec's words: `python3 test_case.py` (the case is told, and what it tells is true).
- Robustness: `python3 test_robust.py` damages real specs at random; the checker must answer with findings or one clear
  error, never a crash (half a minute).

## What a story may have forgotten

The tests of a story come from the spec, so they cannot see a story that says too little. `gaps.py` plays the commands of the story in small
made-up worlds (by plain calculation, `reference.py`) and shows what comes out. Nothing in it is an error: who knows what is wanted says
of each case "right" or "not". For every command that is new or behaves differently:

- up to three examples, first the ones in which it did something else **before this story** (and what); fields that only change in other cases are named;
- for a command that was there already, an example of every refusal that is new; for a new command the list of its refusals;
- what it **lets through, in some case**, and a rule could have stopped: a second time, someone who is not the owner, a day in the past, the number 0
  or 10000, any status; and what stays as it was although one might expect a change. Each was let through at least once, not always; `--json` has the case;
- `however many Note there are already: no rule counts them`, for a command that makes one more thing of a kind while nothing counts
  them. Two things can count them. What the command looks at before anything happens (what it refuses on, a `when`, a `for every … with`)
  has a `count of` or `sum of` over that kind, also through a word of the glossary. Or the command keeps a number, a mark or the name
  of a thing on a thing that is there, and that stops it further on. That second one is tried, not read from the rule: the case is
  played again with the number further along the way the command moved it (a mark or a name: as the command leaves it), and the line
  stays away when one more is then refused or not made, at once or the time after (`refuses shelf.notes ≥ most`, `refuses shelf.left = 0`,
  a `when`, `refuses shelf.top is not none`, a most on the notes' own numbers that are taken from the kept one), as it does for a number
  that is held under a `min(…)`. A number that only has to agree with another one stops nothing (`requires n = shelf.notes else stale`,
  `requires change.base = document.live else old_base`): the trial is also played with one number that was sent moved as far, and
  with all of those and every other number of the case that had its value moved along, and one more has to be stopped in each. A trial that cannot be worked out counts as stopped: in doubt the line stays away. A mark or a name that another command
  sets to something else is a state of the thing and counts nothing (`requires unit.phase is failed`, then `unit.phase becomes running`). A number that the command only sets,
  that only has a floor, that is on another thing or is the new thing's own, counts nothing, and neither does a `count of` that
  only numbers the new thing.
  `also with the same shelf` is added when a case with a second one on the same shelf was let through; two things that point to
  nothing (`re optional Note`) are not of the same thing. The small worlds hold two things of a kind, so no play could show a limit
  of 60: the line asks whether there is one;
- with a step, what the story **works out** for a thing from what is stored: a glossary word with one thing between brackets that `means`
  a number, a yes or no or a status, and whose value no command stores as it is (`on_shelf(s Shelf) means count of (Note n: n.shelf = s)`).
  It is told when the step changes something that the word reads, also on another thing (`room(n Note) means n.shelf.count + 1`):
  `on_shelf(Shelf A) 1 → 2`, `stays 1` for a thing the step is about, `is 0` for a thing the step makes, `none` when it works out nothing.
  One example of the command is a case in which such a value changes, and `Before:` names the things it is worked out from. The inputs
  of the command have no say in the value, also when one has the name of a setting.

And cases with more commands, at most eight (`--all` for the rest):

| Kind | What it shows |
|---|---|
| `along` | commands that change a field and leave another one that the story sets together with it |
| `alone` | a new field that only the command that uses it sets |
| `refused` | a command that is refused because of the one before it; `again` when that is the same command on the same things (only with `--all`) |
| `value` | a command that changes what another one just set |
| `back` | a command that undoes another one, and no longer does when a third came in between |

What it cannot show: a limit on a value it does not try (opening hours, a minimum), what a story works out for two things or for none (a total of
everything), a command that is never let through in its small worlds or cannot be worked out by plain calculation (it says which), and anything that is in no
command at all: a command that is missing. A worked-out value that cannot be worked out in a case (a division by nothing) is left out
of it, also when the step makes it a number. A word whose value some command stores is told with no command: the field shows it.
And the question about how many is a trial in small worlds with a handful of numbers, not a proof: a rule of a shape it has not
met can come out either way. Where it can tell it errs to the quiet side: any `count of` over the kind in what the command looks at
keeps it away, also one that limits nothing (`refuses on_it(shelf) = 0`). One note per shelf keeps it away when a mark on the shelf
says so, and not when a rule looks for a note of that shelf: then it asks about all notes, without "the same shelf". A mark that
only this command sets and that takes the right to do it again from who did it (a row handed to somebody else, who can hand it on)
reads as a limit too: the trial is played by the same person.

## Stories behind a toggle

A story with a line `toggle beta` can be switched on and off in the app that runs. `python3 toggles.py spec.fll ONE.fli TWO.fli` (`fll toggles`) says whether every mix of
on and off holds, and names what does not with the toggles that are on, the story that it comes from, a case and what to do. Then what to put right before
you switch, because the things that are there were made for the other side: `big on: look for what does not keep to I60, and change or remove it first`.
`-o app.switched.fll` writes one spec with a setting `toggle_beta 0` for each toggle, which every tool reads like any other spec, and from which the [tests of the app](../apptest/README.md#an-app-with-toggles-in-it) are made. It never writes over the spec or a story.
- **`✓`, `?` or `✗`.** `✓`: every mix is proved. `?`: no mistake was found, but something could not be proved; it stands under "Not known here", and a test of the app has to
  watch it. `✗`: there is something to mend, and only then the command ends with 1.
- **Life of a toggle.** As long as it can go either way its stories stay out of the spec: run `fll toggles` with all of them when one changes, or when the spec does.
  It stays: `fll increments apply` with its stories, and take the switch out of the code. It goes: leave the stories out.
- **On and off at the same time**: a toggle has one value for everybody. Who gets it is no matter of the switch: write that as a rule about the person.
- How it is proved, and its limits: [increments-v0.2.md](../increments-v0.2.md#5-spec-toggles-feature-toggles). Tests: `python3 test_toggles.py`, and `python3 test_toggle_life.py` for lives of an app
  in which people do things and somebody throws the switches, next to one with the stories really applied (`test_toggle_life.py 100 400` plays 300 more).

## One page for who approves a story

`python3 storypage.py spec.fll story.fli` (`fll page`) writes `ID.html`: the plain reading of `changes.py`, every case of `gaps.py` with "right" and "not right", and every
question of `unsaid.py` with room for an answer. Its last button puts all that was said in one text for the writer of the story. It is one file that works
without a network. What was said stays in that browser until the story changes. A tick approves nothing by itself. Tests: `python3 test_storypage.py`.

## What a story has no place for

`gaps.py` plays what a story says, so it shows where a story says something wrong and not what it does not speak of. `unsaid.py`
asks that, of the person who knows what is wanted (or, in a measurement, of the product):

```
python3 unsaid.py ../examples/docking.fll ../examples/docking.DOCK-7.fli     # or: --from old.fll new.fll; --json for data
```
```
Asked of more than one action. Say it for each of them.
  1. Is anything sent with it that the story does not take (a number, a text, a choice)? What does that change?
     land and move
  2. Does it change or keep anything that the story has no place for?
     land and move

Land
  3. In the story its rules read dock (length), ship (length, cargo), stay (dock, slot, status) and settings (open
     from). Does the product look at anything else to decide what happens: more of one of these (another field, a kind
     of it or a state it can be in that the story has no word for), or another thing?
  4. slot is a period. What happens with what is no period (a start without an end)?
  5. The story lets it take dock, ship and slot. Is each of these sent with it in the product? For one that is not:
     where does the product get it from, or does it not have it at all?
  6. It makes a stay. Can that be taken back right after? If so: with which action, what is sent with it, for how long
     can it be done, and what is then not as it was before?

Move
  7. In the story its rules read dock (length), ship (length) and stay (dock, ship, slot, status). Does the product
     look at anything else to decide what happens: more of one of these (another field, a kind of it or a state it can
     be in that the story has no word for), or another thing?
  8. It changes a stay. land, which makes one, refuses as “explosives” and “closed” on what it reads of ship. That can
     have changed since, and this action does not refuse on it under those names. For each: when it would be refused
     now, does the product refuse here too? If not, what happens?
  9. The story lets it take stay and dock. Is each of these sent with it in the product? For one that is not: where
     does the product get it from, or does it not have it at all?
 10. It changes stay (dock). Can that be taken back right after? If so: with which action, what is sent with it, for
     how long can it be done, and what is then not as it was before?

The story
 11. Is there an action in this change that none of these stands for?
```
(A question is one line; the long ones are folded here.)

- **Not, on purpose.** Is the answer "it does not do that, and we chose so", then the story says it: `add axiom N1 business Not: a Stay is never moved by itself. about Stay`. It stands in the
  spec from then on, in a chapter of its own (`fll read`). A later story that touches a Stay is told of it, and takes it away with `retire N1` when it changes that. `fll bug` shows it when
  the spec never spoke of a case. Nothing proves such a sentence: the judge of the axioms can. A thing that must never happen is better said as a rule or an invariant.
- Are there more than fifteen questions, then **five come first**: one of each sort in turn, the sorts that on earlier stories most often told something missing in front
  (`overlooked/first.py`). The others follow, and on the page of `storypage.py` they are folded. [How that order was made and tried](../frameworks.md#taken-over-few-questions-first).
- Every command that the story adds, or whose own lines it changes, gets the first three questions. Its own lines are its
  inputs and their kinds (also a kind that an input takes from a field, so a story that makes `pages` a number asks about every
  command that takes pages), who may do it, and what its rules say. Another id, rank or spacing of a rule is no change.
- The first two are the same words every time. The third names what the rules of the command read: of each kind of stored thing
  the fields (`none of its fields` when they only ask which things are there), the words whose value the story leaves open, the
  settings, the time, who does it. So who answers can say what else the product looks at: a thing can be of a kind, or in a
  state, that the story has no word for, and no case can show that. Read is what a refusal asks, what says who may do it (a list
  of people, or a field that makes someone a keeper), the `when` of a rule, which things a `for every … with` goes through, the
  values it sets and what it sends an event with. Not named: what a command only writes, and that a thing it makes was not there
  before.
- A command whose own lines stay as they are gets the third question alone when its rules read something else than before: the
  story gave a word of the glossary another meaning. The same things in another order are the same things.
- A command that changes a thing another command made gets one more: what the maker refused on then can have changed since,
  so does the product refuse here too? A command changes a thing when it sets a field of one that was there already: one that
  is sent, one that such a thing points at (`key.booking.status becomes gone`), every one of a `for every`. A thing it only
  reads, or makes itself, does not count. Named are the maker's refusals whose rules read, of another kind of stored thing,
  something that can be otherwise later, or the time. That is a field that is not `fixed`, where a thing hangs in its tree,
  and which things there are, when the rule can refuse while the thing is there (nothing is taken away, so "it must be
  there" holds for good, and "it may not be there" does not). When the command lets the thing point at another one (a stay
  moves to another dock), what the maker read of that kind counts with its fixed fields too.
  - Not named: what the maker reads of the kind itself (how many there are, a field of another one), its `by` line, and a
    refusal that the command has itself. It has one when a refusal of its own, under the same name, reads some of the same
    kinds.
  - So the list can name a refusal that the command has under another name. A field that no command sets counts as one that
    can change, unless it is `fixed`: something outside the spec may set it. A rule that reads only a word whose value the
    story leaves open is never named, nor is a value that the command itself changes and the maker held against something
    fixed (the seats of a booking against the size of its room).
  - A command whose own lines stay as they are is asked this only about a refusal that the story adds to the maker, or lets
    read something more.
  - The list can be long: a command that puts things back (an undo) changes what several commands make and refuses little
    itself. A name says little without the spec beside it.
- An input gets a question when its kind leaves out something that can still be sent: a count below 0 or not whole, a day that is
  no date, a word that is none of a choice. No rule can speak of such a value, because the input cannot hold it. A story that must
  say it takes the input as a text and says what it does with it. Inputs of one kind share a question; a text, a yes or no and a
  thing get none.
- A command that the story adds or changes is asked what it takes from outside, in two questions that come last. The one
  names its inputs (not the id of a thing it makes): is each of these sent with it in the product? An analyst gives a command
  an input for what the plan calls a choice, and the product may work it out or not have it at all; then every rule on that
  input is a rule on nothing. The other names the text inputs that the story takes as they are typed: does the product change
  such a text before it judges or stores it (drop the spaces around it, cut it at a length), and what happens with one of
  spaces only? The answer goes on the input (`title text trimmed cut at 80`, below), and an input that has such words is not
  asked about again. FLL has these two words only: what a product does more (a run of spaces inside the text made one, a tab
  made a space) is a comment for now.
- Such a command that makes or changes something is asked whether that can be taken back right after, and what is then not as it was.
  The answer is a line under the command (`undone by drop(book = new Book), leaving Book b with b.gone`), which `fllc.py` proves, and a
  command that has one is not asked again. When every such line has a `when`, and the command can also be done when none of them
  holds, it is asked for the rest. An undo is a command too, so it is asked whether it can be taken back itself. FLL has no line that
  says "there is no way back": such a command is asked again at the next story that changes it.
- A word of the glossary that the story adds, or gives another meaning, gets a question of its own, under `The words of the
  glossary`: rules lean on it, and a question about a command does not reach it. Of a word that leaves its answer open
  (`overdue(l Loan) gives yes/no`) it asks what the product looks at, and names the words and the commands that ask it: is it
  enough there by itself? A list that only counts for a member is not found by asking what overdue is. Of a word that
  `means` something it shows the meaning: is it the same in the product? A phrase is named with the term it stands under
  (`Loan: l is a worry means …`). Not asked: a new word that says only who is on a list (`p in people`), and a word that is taken
  from another file, which is asked there. A word in another order, under another term or with other spacing is the same word;
  one whose variable has another name is asked again.
- A new state of a thing that is there gets a question too, under `What a thing can be from now on`. A story lets a booking be called
  off: `Booking.status is new (open or off). These look at every Booking, whatever its status: book (refuses as taken); I1 (no two
  Booking a, b: …). Is it so in the product, each of them, or is there one that does not count?` Without it a booking that was called
  off keeps its room taken, and no line of the story shows it. A state is a choice, a yes/no, or a value more in a choice. Named are the
  refusals and effects of every command, also of those that the story leaves alone, the invariants over more than one thing, and the
  lists. A rule that already looks at the new field is not named. A field that can be empty (a date on which it was called off) is asked
  about in the same way. A value more in a choice (`active | cancelled | no_show`) gets a second question: which rules do look at that choice, and
  does the new value count there? `status is active` leaves out a no-show without a word.
- The story as a whole gets one: is there an action that none of its commands stands for? A story that only writes a sentence
  is asked that too. And a command that the story takes away is named: is that gone from the product too?
- Under `Said in a sentence only` it lists the sentences (axioms) that the story adds or rewrites. No case plays a sentence and no
  test holds a build to it: what the product refuses, changes or keeps in an order is better said in a rule.

It reads the lines of the story and proves nothing; it does not read what a sentence says. A command that only behaves otherwise
through a word of the glossary or a setting, and reads the same things, is not asked about (the word is): `gaps.py` shows that one. A spec that has errors, before the
story or after it, is refused (the quick checks of `fllc.py`, no proofs): a command it cannot read would be left out without a
word. The questions are open, so who answers
them tells all there is to tell of one action. That
brings in what a story leaves out, and it has a price: the story grows to what the product does, and a part of that FLL cannot say yet.
`test_unsaid.py` holds it (half a minute): what it prints for one story to the letter, and 110 deliberate breaks of
its lines each fail a test, as do 88 of the third question's (7 more change nothing that a spec can show: the two ends of a
period are one field, and whether a value is there is read from the field of the value) and 107 of the fourth's (2 more
change nothing: a command is no maker for itself anyway). 78 breaks of what asks about the words, of a word that the glossary
says twice (`fllc.py`) and of the name for a thing that a step makes (`../loop/cases.py`) each fail a test as well.

## The tests of a story

To play them on an app in any language: [`apptest/`](../apptest/README.md); `fll adapter app.fll -o adapter.py` starts the program that connects that app.

`story.py … -o DIR` writes `DIR/story.json` (what to build again, and why) and `DIR/tests.json`: situations as plain data, so
a test in any programming language can play them. One test:

```json
{"id": "land-1", "about": "accepted, was refused",
 "given": {"Dock": {"dock2": {"length": 5}}, "Ship": {"ship2": {"length": 9, "cargo": "food"}}, "Stay": {}},
 "now": 28800000, "actor": "person1", "settings": {"open_from": 360},
 "when": {"command": "land", "inputs": {"id": {"ref": "stay2"}, "dock": {"ref": "dock2"}, "ship": {"ref": "ship2"},
                                        "slot": {"start": 360, "end": 361}}},
 "then": {"accepted": true, "after": {"Stay": {"stay2": {"dock": {"ref": "dock2"}, "ship": {"ref": "ship2"},
                                                        "slot": {"start": 360, "end": 361}, "status": "docked"}}}, "events": []},
 "was": {"rejected": ["too_long"]}}
```

- `given`: all things that are there, by a name that only means something inside the test. `{"ref": …}` points to a thing, `null` is
  an empty value. A moment is in minutes, a date in days. `text1` stands for some text; a text between quotes in the spec is itself,
  and `""` is the empty text.
- `settings`: every setting with its number. A limit on how many there may be (`count of … ≥ max_open`) can have a lower one than
  the spec gives it, and then `about` ends with it: "only too_many (R3), with max_open 2". The rules hold for every number that a
  setting can have, a situation holds three things of a kind at most, and so the limit is reached. Code that has the number 4 written
  in it, and does not read it from the settings, fails such a test. A number that is written in the rule itself (`count of … ≥ 4`)
  cannot be lower, so no test reaches it: give a limit a name in `settings`.
- `when.inputs`: what is sent, as it is sent. For a text that the command trims or cuts (`title text trimmed cut at 80`) that is
  the text before that, and `then` speaks of the text after it. `unread`: the text as it was sent, in a test that sends one
  with white space around it, as white space only or too long, and that has `functions`: code that asks a function about it has
  not trimmed or cut it first.
- `lists` (who is in a list setting) and `functions` (what a glossary function that only `gives` a value answers) are there when
  the spec has them: the test must set or fake these.
- `then.rejected`: the reasons it must be refused with, and nothing may change. `or_also`: reasons it may give as well (they
  hang on a thing that is not there: an id that nobody knows, or a `known x` that is not sent at all, which can be when the
  input took `optional` from a field of that name). A product that reports one reason at a time: one of these.
- `then.after`: every field of every thing that is made, and every field that changes; all else stays as it was. `then.open`: fields the
  spec says nothing certain about (the product may choose), also a field of a new thing that no rule of the command sets (the
  warning G4), each as `Box box1.shelf`. `then.events`: exactly these are sent, in any order.
- `then.new`: things made with `new`. Their names are the product's own, so `note2` stands for whatever name it gives them.
- `new_situation`: it could not come up before the story (it holds a new field or value), so there is no `was`.
- `was`: what happened before the story, where that differs. The old code fails these tests, and they are the ones to show a person.

`test_story.py` plays the tests of a story on a small product (`play`, 40 lines): the code from before the story fails
exactly the tests with `was`, and code that does what the new spec says passes all. When no test was found that the old code fails,
`story.py` says so (`unshown` in the data): then a person has to look.

The tests are also made to catch who builds. `mistakes.py` writes down the mistakes that a builder of a command may make, each as a
spec:

- in every rule of the command: the rule forgotten, or its `unless`; one part of an `and` or an `or`, one of `late or lost`, a whole
  `when …`, `if …` or `with …`, a status word before a kind (`docked` of `some docked Stay`), one effect; `<` for `≤`;
- in every word of the glossary that those rules lean on, also through another word, or that says who may do it: the same;
- in who may do it: one of the roles forgotten, or all.

A word counts for each command by itself: code that forgets a part of `fits(l List, a Appointment) means …` in one command fails a
test of that command. For each mistake `story.py` looks for a situation in which it gives another answer (`about`: "shows R12
without …", "shows fits(…) without …", "shows by forgotten"). A mistake that no test of the command shows, also not one that was
made for another mistake, stands in `uncaught`. With nothing behind it, it makes no difference with three things of a kind: another
rule says the same, or it never matters. Else one of these stands behind it, and then a person looks at it:

- "it then says two things at once": wherever the spec with the mistake answers otherwise it says two things at once (`done` becomes
  yes and no), so it does not say what code with that mistake does;
- "not tried": the checker refuses the spec that is left, such as a command that does nothing any more;
- "perhaps it makes a difference": the solver gave up, or the situation that it found does not show it.

What is no mistake here: a wrong value or thing, two mistakes at once, one in a word that is taken from another file (it is built
there), and what stands in words behind a function that only `gives` something.

The work is cut into pieces that do not need each other (a command, a rule or word of it, a mistake that is left over) and goes to
four processes: a command with a few rules takes seconds, a story of 28 commands with 2,000 mistakes to try about a quarter of an
hour. `test_mistakes.py` holds what is a mistake and that one in a word fails a test, `test_limits.py` that a limit is reached,
`test_story.py` the rest.

How much do the tests of a story hold? `python3 ../loop/breaks.py PRODUCT DIR/tests.json` makes every small mistake in the code of
a product, one at a time (one side of an `&&` or `||` forgotten, `<` for `<=`), and counts for how many a test fails. It works on the
text of the code, so it does not lean on what `mistakes.py` takes for a mistake. Tests: `python3 test_breaks.py`.

For every text input that says `trimmed` or `cut at N`, tests of the command come back with the text sent otherwise (`about`: "…, and
`title` is sent with white space around it", "… as white space only", "… with more than 80 characters"): one for each answer
that the tests of the command have, so code that trims or cuts before it stores and not before it compares fails too. What must
come out is what the spec says of the text as it is read.
- White space is a space and a tab in front and a line end and a space behind. A made-up text also gets two spaces inside it,
  which must stay: code that tidies more than the input says fails (without them where they would make it longer than a cut, its
  own or that of another input that is sent the same text). A longer text of an input that is trimmed too has the white space
  around it, so code that cuts first and trims then fails.
- A longer text is a made-up one. Where the tests of an answer only send a text that the spec writes itself (`"Hi"` a second
  time), the test is told again with a made-up text in its place; when the answer hangs on that very text (`refuses text =
  "Stop"`), there is no longer one.
- A text that may be left out and that no test gives is given once (`about`: "…, and `note` is given"), and that test gets its
  own tests with the text sent otherwise.
- A made-up text in the other tests of the command is never longer than the cut, and no test sends a text of the spec that the
  input can never be read as. When one text is sent for two inputs, it is only sent longer where the other still reads it whole.
- A story that changes these words gets `was` on every test in which the code from before read another text than is read now,
  also a plain test (a text of five letters, where it was cut at 3). Where that other text is one the test has already, the test
  says `new_situation`: what the old code did is not told. A test with `unread` can fail the old code without a `was`: it gave the
  right answer, and asked a function about the text as it was typed.
- What these tests do not show stands with the mistakes that no test shows: "`title` not cut at 80 (no test sends a longer text)",
  a cut above 10,000 characters (no test sends a text that long), a test that had to be left out. Not tried: a text with other
  white space than these four signs, and signs that JavaScript counts as two characters.
- A text input without these words gets no test that it is taken as it was typed, and one that is only `cut at N` none that the
  white space around it stays: code that trims such a text passes. `unsaid.py` asks about a text without any of the words only.

For every `known x` and `new X id` one test comes back with `constructor` as the id that is not there yet (`about`: "…, and the id of `x` is
"constructor""). In JavaScript every object has something of that name, so a careless lookup finds a thing that nobody stored. Half of the builds in one
experiment did that, and passed all other tests.

`ask` in `story.json` holds questions that the spec does not answer: what do things that are stored already get for a new field, or for one
with another type? Can a command now break a limit that the command that makes such things keeps (`optimize.py`, O6)? A person decides before the story ships. Two AIs that built one story each guessed something else here.

The loop itself (a brief for who builds, a player for the tests in JavaScript, a first measurement) is in `../loop`; `python3
test_loop.py` plays the tests on code that an AI wrote from the spec alone.

Limits: only one file at a time (a spec that `uses` this one is not looked at); the tests cover commands, not queries; a query is
compared as text, so it is built again when anything its words speak of changed; promises and axioms are for a person; and `keep`
is about what can come up under the new spec: data stored before the story that breaks a new guarantee must be brought in line first.

## Owners

A story may change everything, except what a rule of rank `mandatory` or `integrity` (or an invariant of those) says: the rule itself, the words it leans on, and the
settings it reads. For that `increments.py apply` and `revert` ask who does it (`--by`), and that must be an owner:

```
✗ X-2 changes "is presentable", which I1 leans on (invariant or mandatory): only an owner (olga) may apply it
```

The owners stand in a file `fll-owners.txt`, one name on a line, in the folder of the spec or one above it, up to the top of the repository. Without that file
nobody is an owner, and such a change waits. `--owners anna,bo` names them for one run. The tool believes the name that it is given, so let the
place where you keep the code guard that file and the specs (on GitHub: a `CODEOWNERS` file and a protected branch).

## Everything in one command

`python3 checker/check_all.py` runs every check of this repository and ends with `ALL GOOD` or the list of what failed:
the checker on every spec against its stored report, the approved examples, every test file, the seeded bugs, the Quint
tests (when `quint` is installed). About 10 minutes on 4 cores; `--fast` leaves out the two slowest test files and names them. Run that
before every pull request.

`judged.py` makes right and wrong answers to the tests of a spec, by chance. `test_dotnet.py` gives them to the judge in C#, `test_java.py` to the
one in Java, and each must say the same as `apptest/play.py` in the same words.

`python3 checker/snapshot.py spec.fll` prints what the checker understands of a spec as data: every command with its
inputs and roles, every rule with its command, rank, reason, condition, exception and effects. Two ways to write
one spec give the same data: `--store DIR` keeps it for every spec here, and `--compare DIR` says what differs later.

## From a story to code

The default for every new story:

1. **Pick the files.** `python3 rules.py pick my-app/specs story.md -o pick.md`. Give `pick.md` to an AI. It holds the story and an index of
   the app (things and commands, no rules). Keep its answer, the names of the spec files, in `files.txt`. An app with one spec file skips this.
2. **Build.** `python3 rules.py build my-app/specs story.md files.txt -o build.md`. Give `build.md` to **one** AI, also when the story is
   about two files. It holds the story, the contract, the obligations and the picked files whole. A name that is no spec file is an error,
   never passed over. `--contract FILE` replaces `../loop/CONTRACT.md` for an app that is built in another way.
3. **Check.** The checker and the tests judge, not another AI. Write the story as a change to the spec; `../loop/loop.py brief` makes the tests from it. Who
   builds must not see them.

Do not give the builder a summary of the rules made by another AI, or one builder per file: both did worse. That was
measured in 92 and 64 blind runs, on stories written for the test.

- For an app with few or small files step 1 saves nothing; name the files yourself, or give them all.
- The index of a large app is long. A shorter one is not tried yet.
- Not tried: a story where one part must react to another. The obligations in `build.md` were not in the tried brief either.
