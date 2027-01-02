# Where to change what

For who changes the checker, person or AI: find the line, open those files, run those tests. What the tools do and how to call them is in
[`README.md`](README.md). A tool is one file here; when it is large, its parts stand in a folder, and the `__init__.py` of that folder says
what each part does. No file is over 600 lines and no function over 80: `test_size.py` keeps it so, and keeps this map complete.

| You change | Open | Run |
|---|---|---|
| what may be written in FLL | `../grammar/fll.grammar` first, then `reader.py` (what it means); `grammar.py` only follows the grammar | `test_grammar.py`, `test_notation.py`, `../viz/test_parse.py` |
| the way to mend a mistake: "Did you mean …?", how a line is written | `core/hints.py`; `core/written.py` for a rule in the words of another language | `test_hints.py` |
| what `fll check` says of all that, in plain words | `plainly.py` | `test_plainly.py` |
| the check of a whole repository (`fll ci`) | `ci.py` (`beside_them`: what stands beside the specs) | `test_ci.py`, `test_seen.py` |
| the plain English of a spec (`fll read`) | `english.py` | `test_english.py` |
| what changed in the specs since a version (`fll read --since`) | `since.py` | `test_since.py` |
| the plain English of a story (`fll read app.fll ONE.fli`) | `changes.py` | `test_changes.py` |
| the statement that a guarantee needs before it can be proved | `core/lacking.py` (`lacks` in `plainly.py` tells it) | `test_missing_line.py` |
| the steps from an empty start to a broken guarantee | `lives.py` (`steps` in `plainly.py` tells them) | `test_lives.py` |
| the layout of a spec (`fll tidy`) | `tidy.py` | `test_tidy.py` |
| the second reading, by plain calculation | `reference.py` (on its own on purpose: take nothing from `core/`) | `test_reference.py`, `test_cross.py` |
| what is proved of a spec, and how a finding is told | `core/`; the command itself is `fllc.py` | `test_case.py`, `test_sound.py`, `test_empty.py`, `test_totals.py`, `test_tree.py`, `test_robust.py`, `mutations.py` |
| the order of the questions to the solver, how long it may work on one | `core/expr.py`, `core/world.py`, `core/effort.py`; side by side from 40 actions on: `core/proofs.py` | `test_steady.py`, `test_apart.py` |
| what an undo puts back (`undone by …`) | `core/undone.py` | `test_undone.py` (with a second reading of its own) |
| what can never happen, starting from nothing | `core/reached.py` | `test_reached.py` (with a second reading of its own) |
| which refusal comes first (`refusals`) | `_order` and `first` in `core/spec.py`, `refused` in `stories/situation.py`, `order` in `../apptest/shown.py` | `test_order.py` |
| which rules the tests show of an app, and a rule that is called untested although it is not | `../apptest/shown.py`, `worked_out` in `reference.py` | `test_proof.py`, `test_apptest.py` |
| what a new team ran into | the kits, `core/hints.py`, `answers.py` | `test_kit.py` |
| old specs keep working | `../promised/` | `test_promise.py` |
| nothing is sent, a page loads nothing | `../companies.md` | `test_companies.py` |
| does the app run with the numbers of the spec | `other_numbers` in `../apptest/play.py` | `test_numbers.py` |
| what is said when an app cannot hold what a test puts there | `unheld` in `../apptest/shown.py` | `test_unheld.py` |
| what a spec says outright: who is a person, how settings relate, what may be left out | `core/spec.py`, `check_relations` and `may_be_left_out` in `core/checker.py` | `test_outright.py` |
| words from another spec file, rule templates | `core/contexts.py`, `core/spec.py` | `test_words.py`, `test_templates.py` |
| how a story changes a spec: applying, undoing, independence | `diffs/`, `increments.py` (the command) | `test_increments.py`, `test_standing.py` (in the spec already?) |
| two branches put together (`fll merge`) | `merging.py`, `voices.py` (what people said of the examples), `core/repo.py` (git) | `test_merging.py`, `test_voices.py` |
| a story written from a changed copy of the spec (`fll new … --from`) | `telling.py` | `test_telling.py` |
| toggles: every mix of stories that are on or off (`fll toggles`) | `toggles.py`, `diffs/toggles.py`, `diffs/guarding.py`, `diffs/mixes.py`, `diffs/switching.py` | `test_toggles.py`, `test_toggle_life.py` (lives of an app at random) |
| whether two versions behave the same | `same.py` | `test_same.py` |
| what a story rebuilds | `stories/compare.py`, `story.py` | `test_story.py` |
| the tests of a story, the mistakes they catch | `stories/making.py`, `stories/texts.py`, `mistakes.py` | `test_story.py`, `test_mistakes.py`, `test_loop.py` |
| the examples of a spec, a limit in them with a lower number | `examples.py`, `approved.py` (do the approved ones still hold?), `limits.py` | `test_limits.py`, `test_story.py`, `examples.py check` |
| the cases a story forgets | `overlooked/`, `gaps.py` | `test_gaps.py` |
| the page for who approves a story (`fll page`) | `storypage.py`, `storypage.html` | `test_storypage.py` |
| which questions about a story come first | `overlooked/first.py`, `unsaid.py` | `test_unsaid.py` |
| the plain words of a report on a story | `overlooked/wording.py`, `spoken.py` (the names of a spec in a line) | `test_wording.py` |
| the questions about what a story does not say | `unsaid.py` | `test_unsaid.py` |
| an example in plain words, and what a person says of it (`fll examples`) | `showing.py`, `approved.py` | `test_examples.py` |
| hints for a shorter or safer spec | `optimize.py` | `test_optimize.py` |
| what a builder gets to read, the rules of many specs | `rulebook/`, `rules.py`; one command only: `slice.py` | `test_rules.py`, `test_slice.py` |
| what stands beside a spec: relations, facts of an app, who handles a shared rule; the files among very many that fit a story | `rulebook/beside.py`, `rulebook/relations.py`, `rulebook/shortlist.py` | `test_beside.py` |
| what a rule said on a day (`fll history`) | `history.py` | `test_history.py` |
| which specs were live when, the fingerprint (`fll live`) | `live.py` | `test_live.py` |
| whether a law is carried out (`fll law`) | `law.py`, `rulebook/laws.py` | `test_law.py` |
| limits and words that several apps share | `drift.py` | `test_drift.py` |
| questions and answers kept in a spec | `answers.py` | `test_answers.py` |
| what a new spec leaves out of the old app | `missing.py` | `test_missing.py` |
| what a spec says that the product does not do, on purpose (`Not:`) | `left_out` in `core/plain.py`; told by `english.py`, `unsaid.py`, `storypage.py`, `../apptest/bug.py` | `test_on_purpose.py` |
| the line about what is not proved, "as today" in a sentence | `core/plain.py`, `said_only` in `fllc.py` | `test_missing.py` |
| judging the axioms | `judge.py` | `test_judge.py`, `test_increments.py` (stored judgments) |
| playing tests on built code, planted code mistakes (`../loop/`) | `../loop/loop.py`, `../loop/cases.py`, `../loop/breaks.py` | `test_loop.py`, `test_loop_cases.py`, `test_breaks.py` |
| playing tests on an app in any language, which rules that shows (`../apptest/`) | `../apptest/play.py`, `../apptest/shown.py`, `../apptest/fuller.py`, `../apptest/places.py`, `../apptest/pack.py`, `../apptest/gate.py` | `test_apptest.py`, `test_doors.py` (what an app can do and no spec speaks of), `test_switches.py` (an app with toggles) |
| the start of an adapter, made from a spec (`fll adapter`) | `../apptest/starter.py` | `test_starter.py` |
| specs as a .NET solution (`fll dotnet`) | `../apptest/contract.py` (the names and types that a spec gives to other programs), `../apptest/dotnet.py` (them in C#), `../apptest/dotnet/` (the C# that is the same for every app; `Judge.cs` and `Pack.cs` say in C# what `../apptest/play.py` and `../apptest/gate.py` say) | `test_dotnet.py`, `judged.py` (answers to hold a judge in another language to ours) |
| specs as a Java project (`fll java`) | `../apptest/contract.py`, `../apptest/java.py` (the names and types in Java), `../apptest/java/` (the Java that is the same for every app; `Judge.java` and `Pack.java` there judge the kept tests, as in C#); `../apptest/kit.py` is what both languages share | `test_java.py`, `judged.py` |
| what is behind a bug: the app, the spec, or nobody ever said it (`fll bug`) | `../apptest/cause.py` (what comes out, which rules decide it), `../apptest/bug.py` (how it is told) | `test_bug.py` |
| several specs that act on what the others send, played together (`fll flow`) | `../apptest/joined.py` (reads a flow, tries every order), `../apptest/flow.py` (how it is told, the start of a file) | `test_flow.py` |
| what a tool says when it cannot go on, and the number it ends with (0, 1 or 2) | `core/ends.py` | `test_ends.py` |
| how a file is written again, what goes into a spec only when it fits | `core/whole.py`, `store` in `increments.py` | `test_kept.py`, `test_over.py` |
| how a tool that takes long tells how far it is, `--minutes`; a field that becomes another kind | `core/patience.py` | `test_patience.py` |
| what was proved of a spec, kept for the next command | `core/proved.py` | `test_proved.py` |
| measuring, what the checker understands of a spec | `scorecard.py`, `snapshot.py`, `mutations.py` | themselves |
| the `fll` command that is installed, the version (`../fll/`, `../pyproject.toml`) | `../fll/cli.py`, `../fll/help.py` (what `--help` says), `../fll/guide.py` (`fll guide`), `../fll/setting_up.py` (`fll setup`), `../fll/__init__.py` | `test_cli.py`, `test_guide.py`, `test_setup.py` |
| every check at once, the GitHub page | `check_all.py`, `test_page.py` | `test_everything.py`, `check_all.py --fast` |

Who uses whom, from the bottom up: `grammar.py`, `reader.py`, `core/` with `fllc.py`, then `diffs/` and `same.py`, `limits.py`, `examples.py` and
`mistakes.py`, then `stories/`, and on top `overlooked/`, `unsaid.py`, `rulebook/` and `slice.py`. `core/` takes nothing from above it.
