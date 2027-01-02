"""Writes a file again so that the old one or the whole new one is there, whatever happens halfway (F26)."""
import contextlib, errno, os, sys
try:
    import fcntl
except ImportError:                                            # Windows: there only `unless` in `put` is left
    fcntl = None

OURS = ('.fll', '.fli', '.history.json', '.examples.json', '.verdicts.json', '.meta.json', '.law.json', '.flow.json', 'live.jsonl')       # what people write and decide


def keeps(path, but=()):
    """an error when a tool may not write here, for this is somebody's work (F28). but: the endings that this one may write"""
    real = os.path.realpath(path)
    if os.path.isfile(real) and sum(os.path.realpath(a) == real for a in sys.argv[1:]) > 1:
        raise OSError(errno.EEXIST, 'this command reads that file, so nothing is written over it. Give the result another name', path)
    if path.endswith(tuple(o for o in OURS if o not in but)):
        raise OSError(errno.EEXIST, 'a spec, a story, or what stands beside a spec is never the place for this. Give the result another name', path)


def page(path, text):
    """writes what a tool made of somebody's work: a page, a text, data"""
    keeps(path)
    put({path: text})


@contextlib.contextmanager
def alone(*paths):
    """with alone(spec): …   nobody else changes the specs in these folders until it is done; the second one waits"""
    places = sorted({os.path.dirname(os.path.realpath(p)) for p in paths if p and os.path.exists(p)}) if fcntl else []       # in one order, so two never wait for each other
    held = []
    try:
        for folder in places:
            held.append(os.open(folder, os.O_RDONLY))
            with contextlib.suppress(OSError):                 # a disk that knows no locks
                fcntl.flock(held[-1], fcntl.LOCK_EX)
        yield
    finally:
        for h in held:
            os.close(h)


def put(files, unless=None):
    """{path: text, or bytes}: first all of them beside the old ones, then each in its place, in this order. So a full disk leaves every one as it was.
    unless: (path, text) that this was worked out from; when it is no longer that, somebody changed it and nothing is written"""
    ready = []
    try:
        for path, text in files.items():
            real = os.path.realpath(path)                      # a link stays a link
            if os.path.exists(path) and not os.path.isfile(path) and not os.path.isdir(path):     # a pipe, a device
                ready.append((None, real, path, text))
                continue
            try:
                new = _beside(real, text)
            except PermissionError:                            # the file may be written and its folder not
                new = None
            except OSError as e:
                raise OSError(e.errno, e.strerror, path) from None
            ready.append((new, real, path, text))
        if unless:
            with open(unless[0], encoding='utf-8') as f:
                if f.read() != unless[1]:
                    raise OSError(errno.EBUSY, 'somebody changed it in the meantime, so nothing was written. Try again', unless[0])
        for new, real, path, text in ready:
            try:
                if new is None:
                    raise PermissionError
                os.replace(new, real)
            except OSError as e:
                if new is not None and e.errno not in (errno.EBUSY, errno.EXDEV):      # (one file that is mounted on its own cannot be replaced)
                    raise OSError(e.errno, e.strerror, path) from None
                with opened(path, text) as f:
                    f.write(text)
    finally:
        for new, *_ in ready:
            if new and os.path.exists(new):
                os.remove(new)


def opened(path, text):
    return open(path, 'wb') if isinstance(text, bytes) else open(path, 'w', encoding='utf-8', newline='' if '\r\n' in text else None)


def _beside(real, text):
    new = f'{real}.{os.getpid()}.new'
    try:
        with opened(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666), text) as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if os.path.isdir(real):
            raise IsADirectoryError(errno.EISDIR, os.strerror(errno.EISDIR), real)
        if os.path.exists(real):
            os.chmod(new, os.stat(real).st_mode & 0o7777)
    except BaseException as e:
        if not isinstance(e, FileExistsError) and os.path.exists(new):
            os.remove(new)
        raise
    return new
