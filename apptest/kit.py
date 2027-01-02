"""What the kits for a language have in common (dotnet.py, java.py): which specs go together, and how files are made anew without touching what is somebody's own."""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'checker')]
import contract, fllc
from core import ends
from core.whole import put


def pascal(s):
    out = ''.join(w[:1].upper() + w[1:] for w in re.split(r'\W+|_', s) if w)
    return '_' + out if out[:1].isdigit() else out


def snake(s):
    """as the adapter reads a name of C# or Java"""
    return re.sub(r'(?<=[a-z0-9])[A-Z]', lambda m: '_' + m[0], s).lower()


def take(args, option):
    """the value of an option, taken out of args"""
    return (args.pop(args.index(option) + 1), args.remove(option))[0] if option in args[:-1] else None


def asked(args, folder, doc):
    """(the specs, was --check asked) of what is left of args"""
    specs = [a for a in args if a != '--check']
    if not specs or not folder or any(a.startswith('-') for a in specs):
        ends.usage(doc)
    return specs, '--check' in args


def contracts(specs, in_a_round):
    try:
        out = [contract.Contract(p) for p in specs]
    except (OSError, UnicodeDecodeError, fllc.SpecError) as e:
        ends.stop(e)
    if wrong := whole(out, in_a_round):
        ends.cannot(wrong)
    return out


def whole(contracts, in_a_round):
    """what keeps these specs from becoming projects, or None"""
    all = {c.name: c for c in contracts}
    if len(all) < len(contracts):
        return 'two of these specs have the same context'
    for c in contracts:
        for T, (owner, _) in c.taken.items():
            if T not in c.people and owner not in all:
                return f'{c.path} reads {T} of {owner}, so the contract of {owner} is needed too: name that spec as well'
            if T not in c.people and T not in all[owner].published:
                return f'{c.path} reads {T} of {owner}, and {all[owner].path} publishes no {T}'
    def round_(c, on=()):
        return [*on, c] if c in on else next((r for u in sorted(all[c].uses & set(all)) if (r := round_(u, (*on, c)))), None)
    for c in all:
        if r := round_(c):
            return f'{" uses ".join(r)}: {in_a_round}. Let one of them act on an event of the other'


def read(path):
    try:
        with open(path, encoding='utf-8-sig', newline='') as f:
            return f.read().replace('\r\n', '\n')
    except FileNotFoundError:
        return None


def news(made, by):
    """{path: what was there} of what is no longer so. It stops at a file that was not made by this command"""
    was = {p: read(p) for p in made}
    if taken := [p for p, t in was.items() if t is not None and by not in t[:300]]:
        ends.cannot(f'{taken[0]} is there, and not made by this command, so it is not written over')
    return {p: t for p, t in was.items() if t != made[p]}


def check(made, again, by):
    new = news(made, by)
    for p, was in new.items():
        print(f'✗ {p} is {"not there" if was is None else "not what the specs say now"}')
    print(f'  Make them again: {again}' if new else f'✓ {len(made)} files say what the specs say')
    return 1 if new else 0


def write(made, own, by):
    """(what was made anew, what was started)"""
    new = news(made, by)
    start = {p: t for p, t in own.items() if not os.path.lexists(p)}
    todo = {**{p: made[p] for p in new}, **start}
    for p in todo:
        os.makedirs(os.path.dirname(p), exist_ok=True)
    put(todo)
    return new, start


def said(contracts, app, folder, new, start, own):
    left = len(own) - len(start)
    print(f'{app}: {len(contracts)} contexts in {folder}. {len(new)} files made from the specs, {len(start)} started for you' + f', {left} of yours left as they are' * bool(left) + '.')
