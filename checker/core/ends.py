"""How a tool ends: 0 it did its work and nothing is wrong, 1 there is something to mend or to decide in what it read, 2 it could not do its work.

A tool that cannot go on calls `stop`, or lets the error pass: `_hook` tells it in one line as well. Nobody who uses a tool sees its inside; what the one
who mends it needs goes to a file."""
import atexit, difflib, os, shlex, sys, tempfile, traceback

CODE = [None]                                                  # what to end with after an error that nobody caught


def _leave():
    if CODE[0] is not None:
        for out in (sys.stdout, sys.stderr):
            try:
                out.flush()
            except OSError:
                pass
        os._exit(CODE[0])


atexit.register(_leave)                                        # registered first, so called last: Python itself would end with 1


def no_text():
    """which file that the command names is no text"""
    for path in sys.argv[1:]:
        try:
            with open(path, encoding='utf-8') as f:
                f.read()
        except UnicodeDecodeError:
            return path
        except (OSError, ValueError):
            pass
    return 'a file that goes with it'


def said(e):
    """an error in one line, for who uses the tool"""
    if isinstance(e, UnicodeDecodeError):
        return f'{no_text()}: it is no text (or not saved as UTF-8)'
    if isinstance(e, OSError):
        return f'{e.filename if e.filename is not None else "a file"}: {e.strerror or e}{other_way(e.filename)}'
    return str(e)


def other_way(path):
    """what somebody who named a folder, or a file that is not there, will have meant"""
    if not isinstance(path, str):
        return ''
    if os.path.isdir(path):
        read = path in sys.argv and sys.argv[sys.argv.index(path) - 1] != '-o'
        return f'. {path} is a folder, and this takes one file' + f'. To check all specs in it: fll ci {shlex.quote(path)}' * read
    folder, name = os.path.split(path)
    try:
        there = {n.lower(): n for n in sorted(os.listdir(folder or '.')) if n.endswith(('.fll', '.fli'))}
    except OSError:
        return ''
    same = [n for n in there if os.path.splitext(n)[0] == name.lower()]
    near = [] if os.path.lexists(path) else same or difflib.get_close_matches(name.lower(), there, n=1, cutoff=0.75)
    return f'. Did you mean {os.path.join(folder, there[near[0]])}?' if near else ''


def code_of(e):
    return 2 if isinstance(e, (OSError, UnicodeDecodeError)) else 1


def stop(e, text=None):
    """end here, for what is wrong with what the tool was given. text: how it is told, when `said` does not know that"""
    print(f'✗ {text or said(e)}', file=sys.stderr)
    sys.exit(code_of(e))


def done(wrong):
    """end here, with what is wrong, each on a line; nothing is a good end"""
    if wrong:
        print('\n'.join(wrong))
    sys.exit(1 if wrong else 0)


def cannot(text):
    """end here: the tool cannot do its work"""
    print(f'✗ {text}', file=sys.stderr)
    sys.exit(2)


def usage(doc):
    """end here: this is not how the tool is called. `fll` says how it is typed there (FLL_HELP); a tool on its own shows the top of its file"""
    print(os.environ.get('FLL_HELP') or doc, file=sys.stderr)
    sys.exit(2)


def fault(kind, e, tb):
    """write down what the one who mends it needs, and say where that stands"""
    import platform
    parts = [f'fll {version()}, Python {platform.python_version()} on {platform.platform()}, z3 {getattr(sys.modules.get("z3"), "get_version_string", lambda: "not loaded")()}',
             'typed: ' + ' '.join([os.path.basename(sys.argv[0]), *sys.argv[1:]]), '', *traceback.format_exception(kind, e, tb)]
    f = tempfile.NamedTemporaryFile('w', prefix='fll-fault-', suffix='.txt', delete=False, encoding='utf-8')
    with f:
        f.write('\n'.join(parts))
    return f.name


def version():
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for path in (os.path.join(here, '__init__.py'), os.path.join(here, 'fll', '__init__.py')):         # installed, or in the repository
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                return f.read().partition("__version__ = '")[2].partition("'")[0]
    return 'without a version'


class Killed(Exception):
    """a process that worked beside this one is gone"""


def _hook(kind, e, tb):
    if kind is BrokenPipeError:                                # `… | head`: who reads has seen enough
        os._exit(141)
    CODE[0] = 2
    if kind is KeyboardInterrupt:
        CODE[0] = 130
    elif kind.__name__ in ('SpecError', 'IncError'):           # what somebody wrote is wrong, not the tool
        CODE[0] = 1
        print(f'✗ {e}', file=sys.stderr)
    elif issubclass(kind, (OSError, UnicodeDecodeError)):
        print(f'✗ {said(e)}', file=sys.stderr)
    elif kind is RecursionError:
        print('✗ something in it is nested too deep to read: brackets in brackets, or one condition with hundreds of parts. Cut it up: give a part a word of its own in the glossary',
              file=sys.stderr)
    elif kind.__name__ == 'JSONDecodeError':
        print(f'✗ a .json file that goes with it is damaged: {e}', file=sys.stderr)
    elif kind in (MemoryError, Killed):
        print('✗ a part of the work was stopped by the system, mostly for want of memory. Nothing was decided. Try again with less beside it', file=sys.stderr)
    else:
        try:
            where = f'What the one who mends it needs stands in {fault(kind, e, tb)}'
        except OSError:
            where = f'{kind.__name__}: {e}'
        print(f'✗ This is a fault in FLL itself, not in what you wrote. Nothing was decided.\n  {where}', file=sys.stderr)


sys.excepthook = _hook
