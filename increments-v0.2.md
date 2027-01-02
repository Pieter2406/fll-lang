# FLL increments v0.2

An **increment** is a function from an FLL spec to an FLL spec. A user story carries one increment; applying it
updates the spec. Every spec is the base spec plus a series of applied increments, so the history can always be
replayed back N increments.

The aim: **stories are functionally independent, and that independence can be checked formally.** Two increments
that are not independent mean the stories depend on each other. That is a sign the stories were cut badly, and it is
reported to the analyst and the agent so that the next stories are cut better.

## 1. What an increment looks like

Controlled English, read by fllc's own reader, kept in the story:

```text
increment ROOM-12 for story "Long meetings need a manager", based on 3f9a1c…
  depends on ROOM-11
  add rule to book: refuses slot.end - slot.start > 240 and actor is a Member as needs_manager  [R20 business]
  set R7.rank to integrity, was business
  set R11.when to "attendees > room.capacity + 2", was "attendees > room.capacity"
  retire R9
  add term Manager is a Person: someone who may approve long bookings.
```

Operations:

| Operation | Precondition (else the increment does not apply) | Inverse |
|---|---|---|
| `add <kind> <id> …`, `add rule to <command>: … [<id> <rank>]` | `<id>` does not exist | `retire <id>` |
| `set <id>.<field> to <new>, was <old>` | `<id>` exists, is not retired, and `<field>` holds `<old>` | `set <id>.<field> to <old>, was <new>` |
| `retire <id>` | `<id>` exists and is not retired | `unretire <id>` (internal, only used to switch a toggle off) |
| `add field to <Term>: <name> <type>` | the term exists and has no such field | `remove field from <Term>: <name> <type>` |
| `add value to <Term>.<field>: <value>` | the field is a list of values without this one | `remove value from <Term>.<field>: <value>` |
| `add meaning to <Term>: <x> is <word> means …` (or a function) | the term has no such meaning | `remove meaning from <Term>: …` |
| `add setting <name> <value>` | no such setting | `remove setting <name> <value>` |
| `add setting where <condition>` (how settings relate) | no such line | `remove setting where <condition>` |
| `add use of <Context>: <Word>`, `add use of <Context>` | this spec does not take that word from that context (or does not name the context on its own) | `remove use of …` |
| `add published <Term>(<field>, …)` | `<Term>` is a term of this glossary with those fields, and not published yet | `remove published <Term>(<field>, …)` |
| `add published field to <Term>: <field>` | `<Term>` is published, without this field of it | `remove published field from <Term>: <field>` |
| `set <query>.gives to "…", was "…"`, `set <query>.inputs to "…", was "…"` | the query says that | the same with old and new swapped |
| `set setting.<name> to <new>, was <old>` | the setting has that value | the same with old and new swapped |
| `add refusals <reason>, …`; `set refusals.order to "<all reasons>", was "<all reasons>"` | the spec has no order yet; it has that one | `retire refusals`; the same with old and new swapped |
| `add to refusals: <reason> before <other>`, or `after <other>` | the spec has an order, with the other one in it and not this one | `remove from refusals: <reason> before <other>` |
| `set <command>.inputs to "<all inputs>", was "<all inputs>"`, `set <command>.by to …, was …` | the line of the command says that (`""`: no inputs, or nobody named after `by`) | the same with old and new swapped |

The four with `field`, `value`, `meaning` and `setting` change a part of a term that is already there: most stories on a real product give an existing thing one
more field or one more state. `remove` names the part in full, so that it can be undone. The type of a field is one of the things
`set` changes: `set Booking.attendees to "optional count", was count`. Fields, values, meanings and settings have no order, so two
stories that each add another one to the same term are independent; a story that uses what another one adds *needs* that one (fllc then cannot read it alone).
The inputs of a command are one field with an order, so two stories that change them clash: link them.
`loop/rooms/stories/` has five stories written this way.

The three with `use` and `published` change what a spec file takes from another one and what it gives
(`uses House: Contact`, `publishes Contact(name)`; language-v0.4.md §4). They are what a story over two spec files needs
(section 4a). One word or one field per statement; the lists have no order, so two stories that take another word from the same
context are independent. A word comes on the line of its context, or on a line of its own when that line has a comment (a comment is
about the words it stands behind). When the last word of a line goes, the comment behind it stays, on a line of its own; so
taking a word away and undoing that gives the same spec with the comment one line lower, and another hash. The lists stay as
they are written, over one line or several, as far as the grammar reads them (`grammar/fll.grammar`: every word with all its
fields on one line). A list that it does not read is not changed: `` `publishes` cannot be read: … ``. A `uses` list where the
words of one context go on in a deeper line is refused when a word of that deeper line must go: write each context that gives
words on one line, with all its words. A `publishes` that names a word twice is refused too, and so is a field that is given twice.

**You need not type it.** Change a copy of the spec, as if the story was in it already, and let the tool write the story between the two:

```sh
cp app.fll app.next.fll                                          # and change app.next.fll, with the new lines in its `# Answers`
fll new ONE.fli app.fll "What somebody can do" --from app.next.fll
```

It says each change in its smallest form and adds the new answers. Applied on `app.fll` it gives that copy: the tool tries it, and writes nothing when a part cannot be said. A remark (`# …`)
in the copy is no part of a story, and is named. A story adds answers and takes none away, so an answer of before stays in the copy as it was. Throw the copy away then.

**The answers of a story stay in the story.** `fll increments apply` does not put them in the spec: the `.fli` file is where somebody finds later why. Number on from the last question of the spec.

- An edit changes **one field** of a parsed statement, term or command (`rank`, `reason`, a glossary definition, …).
  The fields of a rule follow its line: `requires` and `if` of a `requires … if … else` rule, `when` of a
  `refuses … as` rule (what it refuses), `then` of a `then` rule, and `unless`, `reason`, `rank`. A rule that has no
  such field says which one it has: `set R1.when` on a `requires` rule answers "write `set R1.requires to …`".
- A rule is added under its command (`add rule to book: …`, or `to open, shut` for a rule they share); a retired
  rule is taken from under it. A new command comes with its own rules under it.
- Every operation stores the old value, so **every increment can be reversed** (needed for toggles, section 5).
- An increment is a **partial** function: it applies only when all its preconditions hold.

## 2. When two increments are independent

Increments A and B (on base S) are **independent** when both hold:

1. **They commute.** A(B(S)) and B(A(S)) are both defined and equal. With the operations above, this fails exactly when:
   - both add the same id;
   - both `set` the same field to different values;
   - one retires or edits something the other adds, edits or uses;
   - one only applies after the other (its precondition needs the other's change).
2. **They don't interfere.** Everything A brings still holds on S+A+B, and the same for B: the proofs (P1-P5) of
   the statements each one adds or edits, and their approved examples.

Commuting alone proves nothing. FLL statements have no order, so two increments that only add statements always
commute, even when B breaks A's rule (for example, A adds "a booking lasts at most 4 hours" and B adds "extend adds
2 hours"). Non-interference is what catches that.

## 3. Grades of independence

The checker can only prove what Z3 can prove, so each pair gets a grade. A story shows its weakest grade.

| Grade | When | How it is shown |
|---|---|---|
| **proved** | every statement the pair touches is in the decidable core | fllc proofs on S+A+B |
| **judged** | a principle (axiom) is involved | a current AI (or human) judgment on the combined spec. For principles this counts as proven |
| **tested** | a hidden calculation (count, sum, opaque function) is involved | both increments' approved examples are replayed on S+A+B |

**Stored judgments.** Once an AI or a person judges "X satisfies principle F", the
verdict is stored as a **judged fact** that the checker can assume, so the AI isn't asked again on every run:

- Since 0.9 it also stops counting when a statement is added or retired: a new command may break what was judged fine, and no pin sees that.
- The fact is pinned to the exact versions of what was judged (the principle, its subject, and the citations).
- It stays current until an increment edits or retires any of those. It is then out of date, as FLL already does
  for verdicts (R4), and must be judged again. "Temporary" therefore means "until its inputs change", not a clock.
- The independence check can then say "independent, assuming judgments J3 and J7". It only goes back to the AI judge
  when one of the two increments touches J3 or J7's inputs.
- A judged fact is **only bookkeeping** for now: Z3 never sees inside it. It only tells the independence check
  whether a judgment still holds. Using it *inside* proofs would need a formula for the principle, and a principle
  with a formula is really a rule. So the path for that is: the AI proposes a formal version of the principle, and a
  person approves it as a normal rule (FLL's "just enough" principle).
- Built: `judge.py` (`fll judge`) pins every verdict (`pins` in `<spec>.verdicts.json`: a hash of the axiom, its `about`
  words and every statement it cites). `increments.py pin spec.fll` pins verdicts recorded earlier.
- A principle counts as involved when the pair changes, or newly mentions, one of the pinned ids. It needs judging
  again only when a pinned text really changed.

## 4. Dependent stories

- Dependency is a **design smell**. The number of links, and any snowball (A needs B needs C …), is feedback for the
  analyst and the agent.
- When a dependency can't be avoided, the stories are **not merged**. They are **linked** (`depends on`), and the
  linked group counts as **one increment**: it is applied in dependency order, and the group as a whole must be
  independent of every other increment.

## 4a. A story over two spec files

A thing is made and changed only by the spec file that owns it; another file may read what the owner publishes
(language-v0.4.md §4). So a story in which the desk of a library lends to a member, and a blocked member borrows nothing, is
**one increment per file, with the same id**: the file that owns the members gives them, the file that owns the loans takes them
and gets the command. `examples/two-files/` has it:

```
CARD-1.members.fli   add published Member(name, blocked)
CARD-1.loans.fli     add use of Members: Member
                     add command lend_to(new Loan id, copy, known member) by Librarian
                       refuses member.blocked as blocked                                  [L5 business]
                       then create Loan id with copy, borrower = member.name, status out  [L6]
```

The part that gives comes first. The part that takes is read against the other file as the story leaves it, and the tools must be
told where that file stands (`--others <folder>`). Without it `story.py`, `gaps.py`, `unsaid.py` and `increments.py independent`
and `backlog` answer `Members does not publish Member`, with a hint that names the option. `fllc.py` (on the result) and
`increments.py toggles` give the same line as the error `[L2]`, without the hint. `increments.py gate` reads no other file as long
as the story is based on the spec as it is (`✓ may be applied`): it holds a story against the stories that came since its base,
and only then reads what they take.

```
python3 checker/increments.py apply examples/two-files/members.fll examples/two-files/CARD-1.members.fli -o after/members.fll
python3 checker/increments.py apply examples/two-files/loans.fll   examples/two-files/CARD-1.loans.fli   -o after/loans.fll
python3 checker/fllc.py   after/loans.fll                      # reads after/members.fll, which stands next to it
python3 checker/story.py  examples/two-files/loans.fll examples/two-files/CARD-1.loans.fli --others after -o out
python3 checker/gaps.py   examples/two-files/loans.fll examples/two-files/CARD-1.loans.fli --others after
python3 checker/unsaid.py examples/two-files/loans.fll examples/two-files/CARD-1.loans.fli --others after
```

`increments.py commute`, `independent`, `backlog`, `toggles` and `gate` take `--others` too. The folder is read and nothing
around it: a context that has a file in the folder is read from that file, and any other context from where the spec stands, as
always. What belongs to the spec itself (its history, its stored judgments, its approved examples) stays next to the spec. Before
the story, `story.py`, `gaps.py` and `unsaid.py` read a spec's words from the file next to it; only when an earlier story on the
same command line took a word that is not given there, they read the spec before from the folder too. And when the spec itself
already takes a word that nothing next to it gives (a later pair of stories on `after/loans.fll`, without the option),
`independent` and `backlog` give no verdict: `the spec before the stories: Members does not publish Member …`, with the hint.
They give none either when the spec before the stories is not well-formed, or when two files in the folder say the same context.
An option may stand anywhere on the command line, once.

What this does not give:
- **One action of the product that changes things of both files is two commands**, one in each file, and FLL has no statement that
  says they are one: a comment has to. No test plays the two together.
- What the owner proves about its things (an invariant: "no two members have one name") does not come along with the word, and
  the file that takes it may not say it again (`L5`). So its tests and cases can give a situation that the owner rules out.
- The tools look at one file at a time. Nothing warns the taker when a later story of the owner takes a published field away, until
  `fllc.py` reads the taker again (`rules.py uses` says who takes a word).
- `--others` names one folder: the other files as they are after the story. So `story.py spec.fll first.fli second.fli --others …`
  cannot read a second story that takes away again what the first one took (the spec before it needs the other file as it was in
  between): check such a story on its own, with the folder of that moment.
- A context that has no file in the folder, and none in the spec's own folder, is still looked for in the folders around the
  spec, as always: a copy that lies there is read without a word.

## 5. Spec toggles (feature toggles)

- A toggle is a **set of increments**, applied or not. It is not a set of statements on or off, because a toggle
  may edit or retire existing statements.
- A toggle is **dependency-closed**: every increment that depends on one inside the toggle is inside it too.
- Switching a toggle off = applying its increments' inverses (section 1). This is safe because the increments are
  independent of the rest.
- **All 2ⁿ combinations are proven in one Z3 query.** Each toggle gets a yes/no switch, and every statement it adds
  or changes is guarded by that switch. Pairs alone are not enough: A+B, A+C and B+C can each be fine while A+B+C
  breaks (for example, three toggles that each add a way to book under a "max 3 bookings" rule).
- Keep the number of toggles low. If it ever becomes slow, prune toggles that are known not to affect each other.

## 6. Life of an increment

```text
draft ──check──▶ checked ──approve──▶ approved ──apply (code shipped)──▶ applied
  ▲                                       │
  └────── base moved: rebase check ───────┘
```

- **The increment is what gets approved**, not each statement in it. A statement's status follows from the
  history: *draft* = in an increment not applied yet, *retired* = retired by an applied increment. Every statement
  an increment edits is proven again. An increment that touches rank 4 or 5 needs an owner, and
  so does one that changes a word or a setting that such a statement leans on (section 8). Replacing evidence after
  approval is a new increment, so it is approved again.
- **Pinned base**: the increment stores the hash of the spec it was written against. Applying it to a newer
  spec = the independence check (section 2) against every increment applied since. This is a rebase with a proof.
- **When the check runs**: continuously as **advice**, against every open story in the backlog, with a
  dependency graph and snowball flags. At apply time as a **hard gate**, against the real spec.
- *Applied* is set once the code is shipped.

## 7. What this changes in FLL itself

- About a third of fll.fll's commands become operations inside an increment (add statement, add word, retire,
  record evidence, approve statement). fll.fll gains `Increment`, `Story` and `Toggle` terms, and statement status
  becomes derived.
- This settles two questions: "evidence replaced after approval" (now a new increment) and "adding
  to a released area" (a released area changes only through approved increments).

## 8. The tool (`checker/increments.py`)

| Command | What it does |
|---|---|
| `hash spec.fll` | the spec's hash, for `based on`. `fll new STORY.fli spec.fll "title"` fills it in, in a small story to start from; with `--from copy.fll` the whole story is written from a changed copy |
| `apply spec.fll inc.fli [--by NAME --owners NAMES --commit SHA]` | applies it and records it in `<spec>.history.json` (who, which commit, the text of retired statements). Refuses a non-owner when the increment touches a rank invariant or mandatory statement, or a word or setting that one leans on (below). Into the spec itself it puts only a story that fits: written on this version, or independent of each story that came since (by the history), and with no mistake after it that was not there before. With `-o other.fll` the result is a file to look at; `--anyway` leaves those two checks out |
| `revert spec.fll inc.fli` | applies the inverse (a retired statement comes back from the history) |
| `commute spec.fll a.fli b.fli` | the text check: clashes (no order works) and needs (one order only) |
| `independent spec.fll a.fli b.fli [--examples]` | commute + non-interference, with the grade; `--examples` replays approved examples when a hidden calculation is involved |
| `backlog spec.fll *.fli` | every pair, the linked groups, snowballs (3 or more), and groups with a clash inside |
| `toggles spec.fll *.fli` | every combination of toggles in one run (see below). In plain words: `fll toggles spec.fll *.fli` |
| `gate spec.fll inc.fli applied…` | the hard gate: rebuilds the spec the story was written on, then checks it against every increment applied since |
| `pin spec.fll` | pins the recorded verdicts (stored judgments) |
| `… --others <folder>` | with `commute`, `independent`, `backlog`, `toggles` and `gate`: the story is over several spec files, and the folder holds the other files as their part of it leaves them (section 4a) |

**The words and settings of a mandatory rule.** `I1 mandatory every merged Change c: c is presentable` says as much as `c is presentable means c.clean and
c.current` does. So a story that leaves I1 alone but drops `and c.current` from that meaning needs an owner too:
`✗ X-2 changes "is presentable", which I1 leans on (invariant or mandatory): only an owner (olga) may apply it`. Who they are stands in
`fll-owners.txt` ([owners](checker/README.md#owners)).
- It counts for the meanings, functions and roles in the text of a rule, invariant or promise, also through another word. A function that only
  `gives` a value, and a word behind the last `about` of an axiom, are what their definition in the glossary says.
- The default of a setting counts in the same way, also the names in a list: `refuses minutes > max_minutes as too_long  [R7 mandatory]` says
  as much as `max_minutes 240` does. An input that is called like a setting is not that setting.
- Every change counts, also one that makes the rule stricter, just as with a change of the rule itself.
- A new word or setting is free, and so is one that only lower ranks use. Not covered: an axiom's words without `about`, and a word taken from another file, which is that file's own to guard.

Worked examples: `examples/increments/ROOM-11..19.fli` on room booking, and `examples/two-files/` for a story over two spec
files. Tests: `checker/test_increments.py` (about 30 s). What the room-booking backlog shows:

- ROOM-11 + ROOM-12 are linked: ROOM-12 uses the word Manager that ROOM-11 adds (a one-way need).
- ROOM-14 and ROOM-15 clash: both set R7's rank, to different values.
- ROOM-16 and ROOM-17 **commute but interfere**: ROOM-16 adds "a booking never exceeds max_minutes", and ROOM-17 lets
  admins book longer. Each one alone checks clean; together the checker finds a counterexample.
- ROOM-15 and ROOM-16 interfere by rank: ROOM-16's business invariant would rest on R7, which ROOM-15 lowers to
  functional (P4).
- ROOM-16 and ROOM-18 are *judged* independent without asking the AI: A1's pinned statements are unchanged.

How it is built, and where it differs from the design:
- Increments work on the spec's text, by item id and field, so untouched lines (and comments) stay as they were.
  A comment behind a one-line statement of an increment (`add field to Room: beamer yes/no   # asked by the school`, and the
  same for `add meaning to`, `add rule to`, `add published` and `add use of`) is the increment's own: it says why the story
  does this, and it is not written into the spec. A comment that belongs in the spec stands on the lines of a part that the
  increment gives on lines of its own, such as the rules under `add command`.
  Every spec in this repository reads and writes back unchanged.
- A finding is compared by what it is about, without counts ("12 reject rules") or details, so adding a rule doesn't
  count as losing a proof.
- **What the one run cannot see is looked for mix by mix** (`checker/diffs/mixes.py`). The one proof says that nothing goes wrong, whatever is on.
  So a rule that can never apply once a toggle is on, or an action that then never succeeds, passes it. The tool makes and reads each mix,
  and asks the solver for one case of every rule and every action in it. Toggles that have nothing to do with each other are not tried together, so
  twelve of them take seconds; more than ten that do hang together are refused in words. Wrong before anything is proved: a story outside a toggle that
  depends on one inside, two toggles that would share one switch, a switch that is a setting already, two toggles in one story, nothing behind a toggle,
  two stories with one name. A mix that goes wrong is named by the fewest toggles that make it so.
- **What to put right before a switch is thrown** (`checker/diffs/switching.py`). A guarantee that a toggle brings says nothing of the things that were made
  while it was off, and one that it takes away comes back over the things made without it. So `toggles` looks for data that is right before
  the switch and wrong after it, in both directions: `before beta is switched on: what is there may not keep to I60 (…)`. It says nothing when the guarantee
  held all along. A field that must be filled in and that comes with the toggle is told too: what was made before has none.
- **All toggle combinations in one run**. Each toggle becomes a switch setting (`toggle_<name> 0`), and every
  change it makes is guarded by it: an added rule gets `toggle_x = 1 and (…)`, an added invariant
  `toggle_x ≠ 1 or (…)`, a retired rule `toggle_x ≠ 1 and (…)`, a condition part `(toggle_x ≠ 1 or <part>)`, an
  added command a `toggled_off` refusal, and so has a retired one, the other way round. A changed effect, `requires`, reason, rank or guarantee stands there
  twice: `[R7]` for off and `[R7_x]` for on. A changed number gets a setting of its own (`max_minutes_x 120`), and each rule and
  guarantee that reads it stands there twice. fllc proves every rule for every setting value, so one run covers all 2ⁿ
  combinations. An error is told with the fewest toggles that make it.
  A change with no on/off form (another kind of field, other inputs, a word that goes, `undone by`, `where` between settings, a number that a word of the glossary reads) makes two runs of its
  toggle, one with it applied and one without; the other toggles stay behind their switch in both. More than 5 such toggles are refused in
  words. `toggles … --spec` prints the guarded spec. On a real spec of 480 lines one toggle takes about half as long again as `fllc` itself.
- Condition parts: `add to R7.when: …` and `remove from R7.when: …` edit one `and`-part of
  what a `refuses` rule refuses. Two stories that change different parts of one condition commute.

## 9. FLL itself, with increments (self/fll.fll)

New: term `Increment` (context, status draft | approved | applied); a statement may belong to one, may `replace`
another (an edit), and may be planned for retirement by one (`retire_by`). Commands `add_increment`,
`approve_increment`, `apply_increment`, `retire_in`; `change_word`; rules N1-N14, W1-W3, A6, S9-S11; invariants I12-I15.
- An increment is approved as a whole: every statement in it must have evidence (N3) and use only approved words
  (N5), and an owner must approve it when it adds or retires an invariant or mandatory statement (N4), or
  changes a word or setting that an approved one uses (N14).
- Approving it approves its new statements (N6), retires what it retires or replaces (N9), and makes the AI reviews
  of those out of date (N10).
- An edit is a new statement that `replaces` an approved one, inside an increment (S10, S11, I15).
- A statement inside an increment can't be approved on its own (A6). A released context changes only through
  increments (S7 + S9).
- fllc: **560 proved, 0 errors** (324 before increments). On the way it found a rank error (N7 was functional,
  but I13 relies on it) and a missing start value (a new statement's `retire_by`).
- Examples: the 67 approved ones still pass. 3 new ones are proposed (`retire_in-68`, `approve_increment-69`
  refused with owner_only, `apply_increment-70`), waiting for a person. `examples.py gen spec.fll cmd[:goal] …` now
  makes only the examples asked for (7 s instead of more than 45 minutes).

## 10. Still open

1. `retire_statement` still works directly outside an increment. Should it, once a context is released?
2. Another kind of field or other inputs behind a toggle still take a run of their own.

## 11. On the site

[The increments page](https://pieter2406.github.io/fll-lang/increments/) shows the room-booking increments as
a timeline (with the gate blocking ROOM-15 and ROOM-17), the backlog's dependency groups, and live switches for two
spec toggles (ROOM-19 big-rooms, ROOM-21 admin-long). Below that: what each of the five stories of `loop/rooms` builds
again, with the number of tests and the questions of `checker/story.py`. `site/increments_build.py` makes the page from the checker's
own output; `site/build.sh` runs it.
