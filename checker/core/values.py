"""One value in a formula: its kind, its Z3 term, and whether it is there."""
import z3


class V:
    """k: int bool text person rec enum period range. present: None when there always is a value, else the condition under
    which there is one (an optional field or input, and everything read from it or computed with it)."""
    def __init__(self, k, z, T=None, vals=None, sort=None, present=None):
        self.k, self.z, self.T, self.vals, self.sort, self.present = k, z, T, vals, sort, present


def given(*vs):
    """the conditions under which all these values are there"""
    return [v.present for v in vs if v.present is not None]


def joint(*vs):
    """presence of a value computed from these values"""
    g = given(*vs)
    return None if not g else g[0] if len(g) == 1 else z3.And(*g)


def holds(c, *vs):
    """a test on values that may be empty: it is false when one of them is empty (language section 4)"""
    g = given(*vs)
    return z3.And(*g, c) if g else c
