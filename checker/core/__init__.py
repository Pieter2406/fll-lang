"""The proving core of the checker, one concern per file. Each file only uses the ones above it.

  written          how a rule is written that says it in the words of another language: `delete loan`, `loan.count += 1`
  hints            the way to mend a mistake: "Did you mean …?"
  texts            pieces of a text of FLL: split it, search it; a text that is sent with a command (`trimmed`, `cut at 80`)
  plain            what is said in plain words, which nothing proves; "as today" in a sentence
  ends             how a tool ends: what it says when it cannot go on, and with what number (0, 1 or 2)
  repo             what a tool asks of git: the files of another version, what changed since
  effort           how long the solver may work on one question: counted in work, so that every computer gives the same answer
  whole            a file is written again whole or not at all
  patience         work that takes long: how far it is, when to stop, and four processes at once
  contexts         words of other contexts (`uses Household: Owner`), found and written out
  spec             the model: what a file says, with its words looked up
  order            which refusal comes first when several hold: what a story changes in it, and the situations that show it
  words            which words of the glossary a rule or statement leans on
  values           one value in a formula
  expr             a condition or expression as a Z3 formula
  world            the state before and after, the settings, counts and sums
  proved           what was proved of a spec, kept for the next command
  then the checker itself, in layers, each a class on top of the one before:
  commands         the inputs of a command, who may give it, when a rule refuses it
  effects          what an accepted command changes, and that all else stays
  facts            what a proof may lean on; the search for a case in a small world
  counterexample   a case told in the words of the spec
  proofs           P0 to P7
  undone           P8: an undo puts everything back (`undone by …`), one command after the other
  reached          P9: a command that can never happen, starting from nothing
  checker          the checks on names, and the order of it all
  lacking          behind the proofs: the one statement with which a guarantee that failed is proved

New syntax does not start here: grammar/fll.grammar says what may be written, ../reader.py what it means.
"""
