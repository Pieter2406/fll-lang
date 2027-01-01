"""How long the solver may work on one question. It is counted in work, so every computer gives up at the same place and gives the same answer (F25).

A clock stands far behind that, for a computer that is so slow that the work would take for ever. When it was the clock, that is counted in LATE, and told."""
import time
import z3

SECOND = 1_400_000     # what the solver does in about a second, as it counts it, or in less: a stop after so much work is the same one in every run
CLOCK = 12             # so many times longer than the work should take, and never under half a minute
LATE = [0]             # how many questions the clock stopped, in this process


class Solver(z3.Solver):
    """a Z3 solver that gives up after about so many milliseconds of work"""
    def __init__(self, limit, facts=()):
        super().__init__()
        self.within(limit)
        self.add(facts)

    def within(self, limit):
        self.clock = max(1, int(CLOCK * max(limit, 2500)))
        self.set(rlimit=limit * SECOND // 1000, timeout=self.clock)

    def check(self, *those):
        start = time.monotonic()
        got = super().check(*those)
        LATE[0] += got == z3.unknown and (time.monotonic() - start) * 1000 >= self.clock
        return got
