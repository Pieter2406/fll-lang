"""The examples that a person approved, kept beside a spec: do they still come out so? (`examples.py check`, `fll ci`)"""
import json, os, re
import z3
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
    odd = [e for e in exs if e['status'] not in SAID]
    return odd and f'{odd[0]["id"]} has the status "{odd[0]["status"]}"' + f', and {len(odd) - 1} more like it' * (len(odd) > 1) + f'. It is one of {", ".join(SAID)}, in small letters' or None


def there(src):
    """the examples in this file, or SpecError"""
    exs = stored(src)
    if odd := shape(exs):
        raise SpecError(f'{src}: {odd}')
    return exs


def waiting(path):
    """how many examples nobody said anything of"""
    exs = stored(re.sub(r'\.fll$', '.examples.json', path))
    return 0 if shape(exs) else sum(e['status'] == 'proposed' for e in exs)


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
        try:
            got = outcome(concrete(text, ex['situation']), ex['situation'])
        except (SpecError, z3.Z3Exception, KeyError, IndexError) as e:
            fails.append((ex['id'], f'cannot be replayed: {e}'))
            continue
        exp = ex['expect']
        if got.get('error'):
            fails.append((ex['id'], got['error']))
        elif got.get('undecided') and not exp.get('undecided'):       # an example that decides nothing checks nothing
            fails.append((ex['id'], f'no longer says enough to decide {", ".join(got["undecided"][:4])}: make it again'))
        elif exp['reasons'] != got['reasons'] and not got.get('undecided') and not exp.get('undecided'):
            fails.append((ex['id'], f'expected {exp["reasons"] or "accepted"}, now {got["reasons"] or "accepted"}'))
        elif 'after' in exp and 'after' in got and exp['after'] != got['after']:
            now = got['after'].items() if isinstance(got['after'], dict) else []
            had = {(T, fk) for T, recs in ex['situation']['state'].items() for fk in (recs[0] if recs else {})}
            # a field the example predates says nothing in it
            now = [(k, v) for k, v in now if (k.split('#')[0], k.split('.', 1)[1]) in had or k in exp['after']]
            if not any(re.search(r'#\d+$', v) for v in exp['after'].values()):    # made before an example said to which thing a field points
                now = [(k, v) for k, v in now if not re.search(r'#\d+$', v)]
            diff = sorted(set(exp['after'].items()) ^ set(now))
            if not diff:
                continue
            fails.append((ex['id'], f'after-state differs: {diff[:3]}'))
        if first_only and fails:
            break
    return n, fails
