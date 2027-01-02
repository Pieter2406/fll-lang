"""The examples that a person approved, kept beside a spec: do they still come out so? (`examples.py check`, `fll ci`)"""
import collections, json, os, re
import z3
from core import ends
from core.texts import low, says
from core.whole import put
from examples import concrete, outcome
from fllc import SpecError, link, read_spec


SAID = ('proposed', 'approved', 'rejected')


def stored(src):
    """the examples in this file, or what is wrong with the file as a line"""
    try:
        with open(src, encoding='utf-8') as f:
            return json.load(f)
    except ValueError as e:
        return f'it is damaged: {e}'


def shape(exs):
    """what is wrong with the examples as they are stored: a word that is not read as `approved` would leave an example out, and nobody would know"""
    if isinstance(exs, str):
        return exs
    if not isinstance(exs, list) or not all(isinstance(e, dict) and {'id', 'status', 'expect', 'situation'} <= e.keys() for e in exs):
        return 'it is no list of examples as `fll examples gen` makes it'
    if twice := [n for n, k in collections.Counter(e['id'] for e in exs).items() if k > 1]:
        return f'two examples are called {twice[0]}. In the middle of a merge `fll merge` mends that; else give one of them another number'
    odd = [e for e in exs if e['status'] not in SAID]
    return odd and f'{odd[0]["id"]} has the status "{odd[0]["status"]}"' + f', and {len(odd) - 1} more like it' * (len(odd) > 1) + f'. It is one of {", ".join(SAID)}, in small letters' or None


def there(src):
    """the examples in this file, or SpecError"""
    exs = stored(src)
    if odd := shape(exs):
        raise SpecError(f'{src}: {odd}')
    return exs


def told(reasons):
    return f'refused: {says([f"“{low(r)}”" for r in reasons])}' if reasons else 'done'


def said(ex):
    """what this example is an example of, in one line"""
    end = told(ex['expect']['reasons'])
    at = re.match(r'edge of (\w+) ', ex['about'])
    if at:
        return f'{end}, just at the limit of {at[1]}'
    if ex['about'].startswith('only '):
        return f'{end}, and nothing else is wrong'
    return f'{end}, in the case of {ex["about"].split(" ")[-1]}' if ex['about'].startswith('accepted with ') else end


def decide(path, names, what):
    """the examples with these names, or all that wait for somebody. what: `approve` or `reject` writes that down for them"""
    src = re.sub(r'\.fll$', '.examples.json', path)
    if not os.path.exists(src):
        ends.cannot(f'{path} has no examples yet. First: fll examples gen {path}')
    with open(src, encoding='utf-8') as f:
        was = f.read()
    exs = there(src)
    if gone := [n for n in names if n not in [e['id'] for e in exs]]:
        ends.cannot(f'{src} has no example {gone[0]}, so nothing was done')
    mine = [e for e in exs if (e['id'] in names if names else e['status'] == 'proposed')]
    if what:
        for e in mine:
            e['status'] = {'approve': 'approved', 'reject': 'rejected'}[what]
        put({src: json.dumps(exs, indent=1)}, unless=(src, was))
    return mine


def refused(path, text=None):
    """the examples of which a person said no, and that the spec still makes come out so: [(name, what it is)]"""
    src = re.sub(r'\.fll$', '.examples.json', path)
    exs = stored(src) if os.path.exists(src) else []
    no = [] if shape(exs) else [e for e in exs if e['status'] == 'rejected']
    text = text or no and read_spec(path)
    return [(e['id'], f'somebody said that this is not what is wanted, and the spec still says it: {said(e)}. Change the spec, and then fll examples gen {path}') for e in no if not fault(text, e)]


def waiting(path):
    """how many examples nobody said anything of"""
    exs = stored(re.sub(r'\.fll$', '.examples.json', path))
    return 0 if shape(exs) else sum(e['status'] == 'proposed' for e in exs)


def difference(was, now):
    """`Booking#0.people` 2 and 3 -> `the people of booking 1 is 3, and was 2`"""
    out = []
    thing = lambda v: re.sub(r'^(\w+)#(\d+)$', lambda m: f'{low(m[1])} {int(m[2]) + 1}', str(v))
    for k in sorted({k for k, _ in set(was.items()) ^ set(now.items())}):
        what = f'the {low(k.split(".", 1)[1])} of {thing(k.split(".", 1)[0])}'
        out.append(f'{what} is {thing(now[k])}' + (f', and was {thing(was[k])}' if k in was else ', and was not told') if k in now else f'{what} is open, and was {thing(was[k])}')
    return out


def fault(text, ex):
    """how this example comes out otherwise by the spec as it is now, or None"""
    try:
        got = outcome(concrete(text, ex['situation']), ex['situation'])
    except (SpecError, z3.Z3Exception, KeyError, IndexError) as e:
        return f'cannot be replayed: {e}'
    exp = ex['expect']
    if got.get('error'):
        return got['error']
    if got.get('undecided') and not exp.get('undecided'):                # an example that decides nothing checks nothing
        return f'no longer says enough to decide {", ".join(got["undecided"][:4])}: make it again'
    if exp['reasons'] != got['reasons'] and not got.get('undecided') and not exp.get('undecided'):
        return f'was {ex["status"]} as {told(exp["reasons"])}, and is {told(got["reasons"])} now'
    if 'after' not in exp or 'after' not in got or exp['after'] == got['after']:
        return None
    now = got['after'].items() if isinstance(got['after'], dict) else []
    had = {(T, fk) for T, recs in ex['situation']['state'].items() for fk in (recs[0] if recs else {})}
    # a field the example predates says nothing in it
    now = [(k, v) for k, v in now if (k.split('#')[0], k.split('.', 1)[1]) in had or k in exp['after']]
    if not any(re.search(r'#\d+$', v) for v in exp['after'].values()):    # made before an example said to which thing a field points
        now = [(k, v) for k, v in now if not re.search(r'#\d+$', v)]
    diff = difference(exp['after'], dict(now))
    return f'what is there afterwards is not what it was: {"; ".join(diff[:3])}' if diff else None


def check(path, text=None, approved_only=True, first_only=False):
    """returns (n_checked, failures) for the examples next to path, checked against text (default: the file)"""
    src = re.sub(r'\.fll$', '.examples.json', path)
    text = link(text, path) if text is not None else read_spec(path)
    exs = stored(src)
    fails, n = [], 0
    if odd := shape(exs):
        return 0, [(os.path.basename(src), odd)]
    for ex in exs:
        if approved_only and ex['status'] != 'approved':
            continue
        n += 1
        if wrong := fault(text, ex):
            fails.append((ex['id'], wrong))
        if first_only and fails:
            break
    return n, fails
