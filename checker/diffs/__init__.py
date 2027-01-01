"""What increments.py is made of: a spec changed by the stories (.fli) on it. Each file only uses the ones above it.

  lines          the code of a few lines, split at its commas and changed in place: comments and layout stay
  terms          a term of the glossary taken apart and written back
  doc            a spec as sections with items (Doc), the fields of an item, the hash of a spec
  increment      a story as the operations it asks for (Op, Increment, load)
  shared         the sections `uses` and `publishes`
  inside         one part of a term, or one setting, added or taken away
  apply          an increment applied, and taken back
  commuting      do two increments commute?
  judgments      stored judgments, pinned to the text of what was judged
  independence   commuting, no proof lost, and a grade
  owners         who may apply: a mandatory rule, or a word or setting that one leans on, needs an owner
  history        the backlog, the gate, what happened to a spec
  standing       does a story stand in the spec already? By its history, or by its words
  mixes          every mix of toggles made and read: can it be, and can each rule and action still happen in it?
  guarding       one spec in which each change of a toggled story only counts while its switch is on
  switching      what is there when a toggle is switched, and was made for the other side of it
  toggles        increments behind a toggle, proved for every combination

A name that starts with _ is for the files of this folder only.
"""
