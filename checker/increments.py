#!/usr/bin/env python3
"""FLL increments (increments-v0.2.md): spec diffs that user stories carry.

An increment is a partial, reversible function spec -> spec, written in controlled English:

  increment ROOM-12 for story "Long meetings need a manager", based on 3f9a1c2b4d5e
    depends on ROOM-11
    toggle beta
    add rule to book: refuses slot.end - slot.start > 240 and actor is a Member as needs_manager  [R20 business]
    add term Manager is a Person: someone who may approve long bookings.
      p is a Manager means p in managers
    set R7.rank to integrity, was business
    set R11.when to "attendees > room.capacity + 2", was "attendees > room.capacity"
    add to R11.when: attendees ≤ 50
    remove from R11.when: attendees > 0
    set setting.max_minutes to 300, was 240
    retire R9
    add field to Booking: note optional text          a part of a term; `remove … from` takes the same words
    add value to Booking.status: in_use
    add meaning to Booking: b is live means b.status is not cancelled
    add setting early_minutes 15
    set Booking.attendees to "optional count", was count
    add to refusals: too_late before closed           where a new reason stands in the order; `remove from` takes the same words
    add use of Household: Owner                       a word of another spec file; `remove use of` takes the same words
    add published Booking(room, slot)                 a word that other spec files may take, with the fields they may read
    add published field to Booking: status            one more field of a word that is published already

Commands:
  python3 increments.py hash      spec.fll                       spec hash (12 hex) for "based on"
  python3 increments.py pin       spec.fll                       pin the judge's verdicts (stored judgments)
  python3 increments.py repin     new.fll old.fll                after a rewording that same.py calls the same: judgments that
                                                                 were current for old.fll are pinned to the text of new.fll
  python3 increments.py apply     spec.fll inc.fli [-o out.fll] [--by NAME] [--commit SHA] [--owners a,b] [--anyway]
                                                                 apply once its code is shipped; history next to out
                                                                 what a mandatory rule says, and the words and settings it leans on,
                                                                 only an owner changes: --owners, or FLL_OWNERS, or the names in
                                                                 fll-owners.txt beside the spec or in a folder above it. --by is
                                                                 what somebody says of themselves: let your review check it
  python3 increments.py revert    spec.fll inc.fli [-o out.fll]  apply the inverse
  python3 increments.py commute   spec.fll a.fli b.fli           text-level check
  python3 increments.py independent spec.fll a.fli b.fli [--examples]
                                                                 commute + non-interference, with a grade
  python3 increments.py backlog   spec.fll inc1.fli inc2.fli …   dependency graph, linked groups, snowballs
  python3 increments.py toggles   spec.fll inc1.fli …            prove every combination of toggles
  python3 increments.py gate      spec.fll inc.fli applied1.fli … the apply gate (rebase check), exits 1 on fail
  … --others DIR   (commute, independent, backlog, toggles, gate) a story over several spec files: DIR holds the other
                   files as their part of the story leaves them; the words this spec takes are read there
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import argparse, json
from core import contexts, ends
from core.whole import alone, keeps, put
from diffs.lines import IncError, conjuncts, norm, relations, setting_parts, strip_comment
from diffs.terms import term_body, term_fields, term_model
from diffs.doc import Doc, canonical_hash, fields_of, item_text, says_undo, spec_hash
from diffs.increment import Increment, Op, load
from diffs.apply import _apply_op, _named, apply, apply_all, revert
from diffs.commuting import commute, read_errors
from diffs.judgments import fact_current, pin_verdicts, pins_for, repin, repin_file, spec_doc_of
from diffs.independence import check_text_raw, findings, independent, touched_ids
from diffs.toggles import Unguardable, behind_switches, check_closure, leaks, order, prove_all, short, told, toggled_spec, toggles, toggles_at_once
from diffs.owners import may_apply, owners_of, weakened
from diffs import standing
from diffs.history import backlog, gate, history_path, record, recorded, retired, since, stored


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def show_pair(r):
    mark = '✓' if r['independent'] else '✗'
    g = f', {r["grade"]}' if r.get('grade') else ''
    print(f'{mark} {r["pair"][0]} × {r["pair"][1]}: {"independent" if r["independent"] else "dependent"}{g}')
    for k, label in (('clashes', 'clash'), ('needs', 'needs'), ('interference', 'interferes')):
        for x in r.get(k, []):
            print(f'    {label}: {x}')
    if r.get('principles'):
        st = r.get('to_judge') or []
        print(f'    principles involved: {", ".join(r["principles"])}' +
              (f'; judge again: {", ".join(st)}' if st else '; stored judgments still hold'))
    if r.get('hidden'):
        print(f'    hidden calculations in: {", ".join(r["hidden"])}; examples: {r.get("examples")}')


def do_hash(a):
    print(spec_hash(a.text))
    return 0


def do_pin(a):
    for v in pin_verdicts(a.path):
        print(f'{v["axiom"]}: {v["answer"]}, pinned to {", ".join(v["pins"])}')
    return 0


def do_apply(a):
    inc, cur = a.incs[0], spec_hash(a.text)
    if inc.base and inc.base != cur:
        if standing.stands(a.text, inc, a.path):
            print(f'✗ {standing.already(inc, a.path)}')
            return 1
        came = since(a.path, inc.base, cur)
        ok, problems = gate(a.text, inc, came, a.path) if came else (False, [f'it was written on the version {inc.base}, and this one is {cur}. See whether it still says what you want. '
                                                                            f'Then write `based on {cur}` in it and apply it again'])
        if ok:
            print(f'{inc.name} was written on an earlier version, and gets along with what came since: {", ".join(i.name for i in came)}')
        elif a.itself and '--anyway' not in a.flags:
            print('\n'.join([f'✗ {inc.name} is not applied, and {a.path} is as it was', *(f'    {p}' for p in problems)]))
            return 1
        else:
            print(f'! {"; ".join(problems)}')
    return store(a, inc, inc, *apply(a.text, inc))


def do_revert(a):
    inc, hp = a.incs[0], history_path(a.path)
    return store(a, inc, _named(inc, 'revert ' + inc.name), *revert(a.text, inc, stored(hp) if os.path.exists(hp) else None))


def worse(old, new, path):
    """[a mistake that the new text has and the old one had not], each in short"""
    from stories.files import cut                              # it reads stories with this file, so not at the top
    wrong = lambda text: {cut(m) for level, _, m in findings(text, path)[1] if level == 'error'}
    now = wrong(new)
    return sorted(now - wrong(old)) if now else []


def store(a, inc, told, new, undo):
    """write the changed spec, and what happened in the history next to it"""
    ok, why = may_apply(a.text, inc, a.by, a.owners, a.path, new)
    if not ok:
        print(f'✗ {why} (give --by <owner>)')
        return 1
    dst = a.out or a.path
    if a.itself and '--anyway' not in a.flags and (wrong := worse(a.text, new, a.path)):
        print('\n'.join([f'✗ {told.name} is not done, and {a.path} is as it was: after it the spec has {len(wrong)} mistake{"s" * (len(wrong) > 1)} that it did not have', *(f'    {w}' for w in wrong[:5])])
              + f'\nTo see {"it" if len(wrong) == 1 else "them"} in plain words: the same command with `-o next.fll`, and then fll check next.fll')
        return 1
    put(dict([recorded(dst, told, a.text, new, undo, a.by, a.commit), (dst, new)]), unless=(a.path, a.text))        # the history first: it can do without the change, and not the other way round
    print(f'{a.mode} {inc.name}: {spec_hash(a.text)} -> {spec_hash(new)} ({dst})')
    return 0


def do_commute(a):
    ok, clashes, needs = commute(a.text, *a.incs[:2], a.path)
    print(('✓ commute' if ok else '✗ do not commute') + f': {a.incs[0].name} × {a.incs[1].name}')
    for c in clashes:
        print(f'    clash: {c}')
    for n in needs:
        print(f'    needs: {n}')
    return 0 if ok else 1


def do_independent(a):
    r = independent(a.text, *a.incs[:2], a.path, '--examples' in a.flags)
    show_pair(r)
    return 0 if r['independent'] else 1


def do_backlog(a):
    pairs, groups = backlog(a.text, a.incs, a.path)
    for r in pairs:
        show_pair(r)
    print('linked groups (each is applied as one increment):')
    for g, bad in groups:
        tag = '  ⚠ snowball' if len(g) >= 3 else ''
        if bad:
            tag += f'  ✗ no order makes {", ".join(bad)} right together: rewrite one of them'
        print(f'  {" + ".join(g)}{tag}')
    n = sum(1 for r in pairs if not r['independent'])
    print(f'= {len(pairs)} pairs, {n} dependent, {len(groups)} groups')
    return 0


def do_toggles(a):
    names, r = sorted({i.toggle for i in a.incs if i.toggle}), prove_all(a.text, a.incs, a.path)
    print(f'{"✗" if r.bad else "?" if r.open else "✓"} all {2 ** len(names)} combinations of {len(names)} toggles in ' +
          (f'{2 ** len(r.apart)} runs' if r.apart else 'one run') + f': {r.proved} proved')
    for n in sorted(r.apart):
        print(f'  ! {n}: {r.apart[n]} has no on/off form, so {n} is really applied in one run and left out in the other')
    for on, b in r.bad:
        print(f'    {told(on) + ": " if on is not None else ""}{short(b)}')
    for b in r.unsure:
        print(f'    ? not known: {b}')
    for t, to, what in r.first:
        print(f'  before {t} is switched {to}: {what}')
    if '--spec' in a.flags and r.text:
        print(r.text)
    return 1 if r.bad else 0


def do_gate(a):
    ok, problems = gate(a.text, a.incs[0], a.incs[1:], a.path)
    print(('✓ may be applied' if ok else '✗ may not be applied') + f': {a.incs[0].name}')
    for p in problems:
        print(f'    {p}')
    return 0 if ok else 1


MODES = {'hash': (do_hash, 0), 'pin': (do_pin, 0), 'apply': (do_apply, 1), 'revert': (do_revert, 1), 'commute': (do_commute, 2),       # and how many
         'independent': (do_independent, 2), 'backlog': (do_backlog, 0), 'toggles': (do_toggles, 0), 'gate': (do_gate, 1)}             # stories it takes


def options(argv):
    """(what the options say, the rest). An option may stand anywhere, also before the spec"""
    argv, got = list(argv), {}
    for name in ('-o', '--by', '--commit', '--others', '--owners'):
        got[name] = None
        if name in argv:
            i = argv.index(name)
            if i + 1 == len(argv) or not argv[i + 1]:
                raise IncError(f'{name} needs a value behind it')
            got[name] = argv[i + 1]
            del argv[i:i + 2]
            if name in argv:
                raise IncError(f'{name} is given twice')
    return got, argv


def main(argv):
    try:
        opt, argv = options(argv)
    except IncError as e:
        ends.cannot(e)
    if len(argv) < 3:
        ends.usage(__doc__)
    odd = [x for x in argv[3:] if x.startswith('-') and x not in ('--anyway', '--examples', '--spec')]
    if odd:
        ends.cannot(f'increments does not know {", ".join(odd)}, so nothing was done')
    if argv[1] in ('apply', 'revert', 'pin', 'repin'):
        with alone(argv[2], opt['-o']):
            return read_and_run(argv, opt)
    return read_and_run(argv, opt)


def read_and_run(argv, opt):
    others = opt['--others']                               # the other spec files as their part of the story leaves them
    a = argparse.Namespace(mode=argv[1], path=argv[2], text=read(argv[2]), out=opt['-o'], by=opt['--by'], commit=opt['--commit'],
                           owners=owners_of(argv[2], opt['--owners'] or os.environ.get('FLL_OWNERS')), flags=argv[3:])
    if a.out:
        keeps(a.out, ('.fll',)) if os.path.realpath(a.out) != os.path.realpath(a.path) else None
    a.itself = not a.out or os.path.realpath(a.out) == os.path.realpath(a.path)
    if others and not os.path.isdir(others):
        ends.cannot(f'--others {others}: no such folder')
    with contexts.beside(others):                          # a word this spec takes is read from a file of that folder first
        try:
            return run(a, [x for x in argv[3:] if not x.startswith('--')])
        except IncError as e:
            print(f'✗ {e}')
            return 1


def run(a, files):
    if a.mode == 'repin':
        if not files:
            ends.cannot('repin takes the old spec behind the new one')
        print(f'{repin_file(a.path, files[0])} judgments pinned to the new text')
        return 0
    do, need = MODES.get(a.mode, (None, 0))
    a.incs = [load(f, a.text) for f in files]
    if len(a.incs) < need:
        ends.cannot(f'{a.mode} takes {"two stories" if need == 2 else "a story"} behind the spec')
    if do:
        return do(a)
    ends.usage(__doc__)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
