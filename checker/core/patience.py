"""Work that can take long says how far it is, and can be told when to stop.

On standard error, so that what a tool prints stays the same: nothing in the first seconds, then a line now and then, also while one
large piece is being worked on. `--minutes 5` sets an end (`within`): what is not looked at by then is told as not looked at, never as fine. And a reader that stops halfway (`fll gaps … | head`) is no fault."""
import multiprocessing, os, sys, time

FIRST, EVERY = 10, 20                                          # seconds: before the first line, between two lines
START, LAST, END = time.time(), [0.0], [None]


def _hook(kind, e, tb, then=sys.excepthook):
    if kind is BrokenPipeError:                                # `… | head`: who reads has seen enough
        os._exit(141)
    if kind.__name__ == 'SpecError':                           # what somebody wrote is wrong, not the tool
        print(f'ERROR {e}', file=sys.stderr)
        return
    then(kind, e, tb)


sys.excepthook = _hook


def within(minutes):
    """stop looking after so many minutes, counted from now (None: never)"""
    END[0] = None if minutes is None else time.time() + 60 * minutes


def over():
    """is the time up?"""
    return END[0] is not None and time.time() > END[0]


def taken(args):
    """takes `--minutes N` out of the words of a command line and sets the end. ValueError when N is no number above 0"""
    if '--minutes' in args:
        k = args.index('--minutes')
        n = float(args[k + 1]) if k + 1 < len(args) else 0
        if not 0 < n < float('inf'):
            raise ValueError('--minutes takes a number above 0')
        del args[k:k + 2]
        within(n)
    return args


def tell(what, done=None, of=None):
    """what the tool is at, when it is time to say so"""
    now = time.time()
    if now - START < FIRST or now - LAST[0] < EVERY:
        return
    LAST[0] = now
    far = f', {done} of {of}' if of else ''
    print(f'  … {(now - START) / 60:.1f} min: {what}{far}', file=sys.stderr, flush=True)


def _begin(end):
    """a worker: it knows the end, and leaves the telling to the one that waits for it"""
    END[0], LAST[0] = end, float('inf')


def spread(what, f, pieces, most=4, how=None):
    """[f(piece)] over `most` processes, in the order of the pieces. how: `fork` when f reads what this process already holds; where a
    system has no fork, or for one piece, it is done here, one after the other"""
    pieces = list(pieces)
    alone = multiprocessing.current_process().daemon or how and how not in multiprocessing.get_all_start_methods()        # (a worker may not have workers)
    if len(pieces) < 2 or alone:
        out = []
        for piece in pieces:
            tell(what, len(out), len(pieces))
            out.append(f(piece))
        return out
    # which worker gets which piece is fixed, for what a worker did before has a say in which of many right answers the solver gives
    n = min(most, len(pieces))
    pools = [multiprocessing.get_context(how).Pool(1, _begin, (END[0],)) for _ in range(n)]
    try:
        out, coming = [], [pool.imap(f, pieces[k::n], chunksize=1) for k, pool in enumerate(pools)]
        while len(out) < len(pieces):
            try:
                out.append(coming[len(out) % n].next(timeout=EVERY / 2))
            except multiprocessing.TimeoutError:
                pass
            tell(what, len(out), len(pieces))
        return out
    finally:
        for pool in pools:
            pool.terminate()
