"""What was proved of a spec, kept on this computer for the next command (F36).

It lies under the spec as the checker reads it (its own words with those of the specs that it builds on), the words of these tools and the version of
the solver: another letter in one of them, and it is proved again. Only what looks at a story takes from here; `fll check` and `fll ci` prove
every time, and leave here what they found. Nothing here is ever needed: what cannot be read or written is proved again, without a word."""
import contextlib, functools, glob, hashlib, json, os, sys, tempfile
import z3

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOST = 50                                                      # so many are kept: the ones used last
LEVELS = {'ok', 'info', 'warn', 'error'}


def use():
    """a command that a person gave begins with this. (Who only reads these files as a library keeps nothing)"""
    os.environ['FLL_KEEPS'] = 'yes'


def folder():
    home = os.environ.get('XDG_CACHE_HOME') or (os.environ.get('LOCALAPPDATA') if os.name == 'nt' else None) or os.path.join(os.path.expanduser('~'), '.cache')
    return os.path.join(home, 'fll', 'proved')


@functools.cache
def tools():
    """these tools, by what stands in their files"""
    h = hashlib.sha256()
    for f in sorted(glob.glob(os.path.join(HERE, '**', '*.py'), recursive=True) + glob.glob(os.path.join(os.path.dirname(HERE), 'grammar', '*.grammar'))):
        if not os.path.basename(f).startswith('test_'):
            with open(f, 'rb') as h_:
                h.update(os.path.relpath(f, HERE).encode() + b'\0' + h_.read() + b'\0')
    return h.hexdigest()


def solver():
    return z3.get_full_version()


def place(spec, without=()):
    """the name of the file for this spec; `without`: the guarantees that are left out of it"""
    says = repr(sorted((k, repr(v)) for k, v in vars(spec).items() if k != 'findings'))
    return hashlib.sha256('\0'.join([tools(), solver(), sys.version, os.environ.get('FLL_CROSS', ''), repr(sorted(without)), says]).encode('utf-8', 'surrogatepass')).hexdigest() + '.json'


def get(name):
    """what the proofs found, or None"""
    if not os.environ.get('FLL_KEEPS'):
        return None
    path = os.path.join(folder(), name)
    try:
        with open(path, encoding='utf-8') as f:
            got = json.load(f)
        if not isinstance(got, list) or not all(isinstance(x, list) and len(x) == 3 and all(isinstance(t, str) for t in x) and x[0] in LEVELS for x in got) or not got:
            return None
        os.utime(path)                                         # used last
        return [tuple(x) for x in got]
    except (OSError, ValueError, RecursionError):
        return None


def put(name, found):
    """keeps what the proofs found. Not when this computer was too slow for an answer: another time it may be better (F25)"""
    if not os.environ.get('FLL_KEEPS') or any(c == 'C0' for _, c, _ in found):
        return
    with contextlib.suppress(OSError):
        os.makedirs(folder(), exist_ok=True)
        fd, new = tempfile.mkstemp(dir=folder())
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(found, f, ensure_ascii=False)
            os.replace(new, os.path.join(folder(), name))
        except BaseException:
            os.unlink(new)
            raise
        tidy(folder())


def tidy(where):
    """the ones that were not used for the longest time go"""
    files = []
    for f in glob.glob(os.path.join(where, '*')):
        with contextlib.suppress(OSError):
            files.append((os.stat(f).st_mtime, f))
    for _, f in sorted(files)[:-MOST]:
        with contextlib.suppress(OSError):
            os.unlink(f)
