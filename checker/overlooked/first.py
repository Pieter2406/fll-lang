"""Which questions of unsaid.py come first? Somebody who answers a few and stops should have answered those that bring most.

Each question is of a sort. ORDER puts the sorts by how often an answer told something that the story did not have, counted on four stories of
a real app. The first ones are one of each sort in turn, so that they are not five times the same, and of a sort the one that stands first in the
story. On two other stories that no tool had seen that gave 19 answers of 20 that told something; in the order of the story it was 14 of 20
(loop/analyst/worth.py counts it again). After the first five the gain is small, so it is five. `states`, `sorted` and `gone` were never
counted: somebody put them where they stand."""
ORDER = ('typed', 'yes', 'value', 'looks', 'back', 'action', 'states', 'sorted', 'gone', 'meant', 'takes', 'kept', 'sent', 'out', 'again')
FIRST = 5                                                      # so many come first
FEW = 15                                                       # and up to so many are asked in the order of the story


def in_turn(questions, sort):
    """the questions: the first one of each sort, then the second of each, and so on"""
    of = {s: [q for q in questions if sort(q) == s] for s in ORDER}
    return [q for n in range(max(map(len, of.values()), default=0)) for s in ORDER for q in of[s][n:n + 1]]
