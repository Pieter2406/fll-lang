#!/usr/bin/env python3
"""Stories behind a toggle: does every mix of on and off hold, and what is to put right before one is switched? This is `fll toggles`.

Usage: python3 toggles.py app.fll ONE.fli TWO.fli … [-o app.switched.fll] [--others DIR]

A story stands behind a toggle with a line `toggle beta` under its first line; stories with the same toggle go on and off together, and a
story without one is always there. First the outcome, then each thing to mend with the toggles that are on, then what to do with the
things that are there before you switch. -o writes one spec that holds all of them, each behind a setting `toggle_beta 0`: the tests of an app
that has the switches are made from it (`fll play`). --others: the other files of a story over several spec files.
Ends with 1 when there is something to mend. How it is proved: diffs/toggles.py; the same in one line per finding: increments.py toggles.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, reader
from core import contexts, ends
from core.whole import keeps
from diffs.apply import apply_all
from diffs.increment import load
from diffs.lines import IncError
from diffs.mixes import names_of, order, switch
from diffs.toggles import prove_all
from core.texts import sentence
from english import English
from plainly import DO, Places, case_of, fold


def lit(on):
    """`With big-rooms and admin-long on`"""
    on = sorted(on)
    return 'With every toggle off' if not on else f'With {" and ".join([", ".join(on[:-1])] * (len(on) > 1) + on[-1:])} on'


def behind(on, incs, says):
    """the stories that a mistake can come from: of the toggles that are on, and first those whose change it names"""
    mine = [i for i in incs if i.toggle and i.toggle in (on or ())]
    named = [i for i in mine if any(re.search(rf'(?<!\w){re.escape(o.target)}(?!\w)', says) for o in i.changes)]
    return mine if len(mine) < 4 else named or mine


def mistake(number, on, says, text, incs, path):
    m = re.match(r'\[(\w+)\] (.*)', says, re.S)
    code, msg = m.groups() if m else ('', says)
    said = []
    try:
        mix = apply_all(text, order([i for i in incs if not i.toggle or i.toggle in (on or ())]))
        spec = fllc.Spec(mix, path)
        head, case = case_of(msg, spec)
        said = Places(mix, spec).named(head) if code else []
    except (IncError, fllc.SpecError, KeyError):
        head, case = msg, []
    head = re.sub(r'^does not apply: ', 'the stories cannot be applied together: ' if len(on or ()) > 1 else 'the story cannot be applied: ', head)
    case = [(w, re.sub(r'(, )?toggle_\w+ \d+', '', what).strip(', ')) for w, what in case]
    yield fold((f'{lit(on)}: ' if on is not None else '') + head + (f'  ({code})' if code else ''), number, ' ' * len(number))
    for _, line in said:
        yield fold(line, '     ', ' ' * 7)
    for i in behind(on, incs, says):
        yield fold(f'{i.name} {i.story or ""}'.strip(), f'     behind {i.toggle}: ', ' ' * 7)
    if any(what for _, what in case):
        yield '   For example'
        yield from (fold(what, f'     {w + ":":10}', ' ' * 15) for w, what in case if what)
    if code in DO:
        cmd = next((c for c in re.findall(r'\w+', head)[::-1] if c in spec.commands), 'the command')
        yield fold(DO[code].format(cmd=cmd, inv=head.split(' ')[0]), '   What to do: ', '     ')


def unknown(u):
    u = re.sub(r'it depends on an opaque function or an abstracted sum/count \(.*?\)', 'it leans on something whose working is not in the spec, so let a test of the app watch it', u)
    return re.sub(r'^\[(\w+)\] (.*)$', r'\2 (\1)', u, flags=re.S)


def first_do(what, spec):
    """what to put right, with the guarantee in plain English; when it was changed too: as it is on the side that one switches to"""
    m = re.match(r'what is there may not keep to (\w+) \((.*)\), because', what, re.S)
    if not m:
        return what
    try:
        says = sentence(English(spec, {}).cond(reader.cond(m.group(2))))
    except Exception:                                      # a form that `fll read` leaves as it is
        says = m.group(2)
    return f'look for what does not keep to {m.group(1)}, and change or remove it first. {m.group(1)} says: {says.rstrip(".")}. Nothing asked for that until then'


def lines(path, text, incs, r, files):
    names, n = names_of(incs), len(r.bad)
    many = lambda k, word: f'{k} {word}{"s" * (k != 1)}'
    if not names:
        yield '✗ no story here stands behind a toggle: write a line like `toggle beta` under the first line of a story'
        return
    what = f'{many(len(names), "toggle")}, {2 ** len(names)} mixes of on and off'
    count = lambda k: 'one thing' if k == 1 else f'{k} things'
    if n:
        yield f'✗ {what}: {count(n)} to mend'
    elif r.open:
        yield f'? {what}: no mistake found, but {count(r.open)} could not be proved, see "Not known here"'
    else:
        yield f'✓ {what}: each of them holds'
    for i, (on, says) in enumerate(r.bad, 1):
        yield ''
        yield from mistake(f'{i}. ' if n > 1 else '', on, says, text, incs, path)
    if r.first:
        yield ''
        yield 'Before you switch:'
        spec = fllc.Spec(r.text or text, path)
        yield from (fold(f'{t} {to}: {first_do(what, spec)}', '  - ', '    ') for t, to, what in r.first)
    if r.unsure:
        yield ''
        yield 'Not known here:'
        yield from (fold(unknown(u), '  - ', '    ') for u in r.unsure)
    if not n:
        yield ''
        yield 'The toggles:'
        for t in names:
            yield fold(f'{t} (setting {switch(t)}): ' + '; '.join(f'{i.name} {i.story or ""}'.strip() for i in incs if i.toggle == t), '  - ', '    ')
        yield ''
        yield 'One spec with these switches: ' + ('not possible, see above' if r.apart else f'fll toggles {path} {" ".join(files)} -o {path[:-4]}.switched.fll')
        yield 'A toggle that stays:          fll increments apply, with its stories. One that goes: leave its stories out'


def main(argv):
    argv, opt = list(argv), {}
    for name in ('-o', '--others'):
        if name in argv:
            i = argv.index(name)
            if i + 1 == len(argv):
                ends.cannot(f'{name} needs a name behind it')
            opt[name] = argv[i + 1]
            del argv[i:i + 2]
    if len(argv) < 2 or any(a.startswith('-') for a in argv):
        ends.usage(__doc__)
    path, files = argv[0], argv[1:]
    for own, what in [(path, 'the spec itself'), *((f, 'one of the stories') for f in files)]:
        if '-o' in opt and os.path.realpath(opt['-o']) == os.path.realpath(own):
            ends.cannot(f'{opt["-o"]} is {what}: give the spec with switches a name of its own')
    if '-o' in opt:
        keeps(opt['-o'], ('.fll',))
    try:
        with contexts.beside(opt.get('--others')):
            text = fllc.read_spec(path)
            incs = [load(f, text) for f in files]
            r = prove_all(text, incs, path)
            print('\n'.join(lines(path, text, incs, r, files)))
    except (OSError, UnicodeDecodeError) as e:
        ends.stop(e)
    except (IncError, fllc.SpecError) as e:
        ends.stop(e)
    if '-o' in opt and names_of(incs) and not r.bad:
        if r.apart:
            print(f'\n✗ {opt["-o"]} was not written. ' + '; '.join(f'{t}: “{what}” cannot be there and not be there in one spec' for t, what in sorted(r.apart.items()))
                  + '. Every mix was still tried, with that story really applied and left out')
            return 1
        try:
            f = open(opt['-o'], 'w', encoding='utf-8')
        except OSError as e:
            ends.stop(e, f'{opt["-o"]} was not written: {e.strerror}')
        with f:
            f.write(f'# Made by `fll toggles` from {os.path.basename(path)} with {", ".join(i.name for i in incs)}. Do not change it: change those, and make it again.\n'
                    f'# A setting toggle_… is 1 when that toggle is on, and 0 when it is off.\n'
                    f'# New fields, words and queries are in it with every toggle off too: nothing uses them then.\n' + r.text)
        print(f'\n{opt["-o"]} is there')
    return 1 if r.bad or not names_of(incs) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
