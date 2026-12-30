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
    add use of Household: Owner                       a word of another spec file; `remove use of` takes the same words
    add published Booking(room, slot)                 a word that other spec files may take, with the fields they may read
    add published field to Booking: status            one more field of a word that is published already

Commands:
  python3 increments.py hash      spec.fll                       spec hash (12 hex) for "based on"
  python3 increments.py pin       spec.fll                       pin the judge's verdicts (stored judgments)
  python3 increments.py repin     new.fll old.fll                after a rewording that same.py calls the same: judgments that
                                                                 were current for old.fll are pinned to the text of new.fll
  python3 increments.py apply     spec.fll inc.fli [-o out.fll] [--by NAME] [--commit SHA] [--owners a,b]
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
from core import contexts
from diffs.lines import IncError, conjuncts, norm, relations, setting_parts, strip_comment
from diffs.terms import term_body, term_fields, term_model
from diffs.doc import Doc, canonical_hash, fields_of, item_text, says_undo, spec_hash
from diffs.increment import Increment, Op, load
from diffs.apply import _apply_op, _named, apply, apply_all, revert
from diffs.commuting import commute, read_errors
from diffs.judgments import fact_current, pin_verdicts, pins_for, repin, repin_file, spec_doc_of
from diffs.independence import check_text_raw, findings, independent, touched_ids
from diffs.toggles import Unguardable, check_closure, leaks, order, toggled_spec, toggles, toggles_at_once
from diffs.owners import may_apply, owners_of, weakened
from diffs.history import backlog, gate, history_path, record, retired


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
    inc = a.incs[0]
    if inc.base and inc.base != spec_hash(a.text):
        print(f'! based on {inc.base}, this spec is {spec_hash(a.text)}: run `gate` first')
    return store(a, inc, inc, *apply(a.text, inc))


def do_revert(a):
    inc, hp = a.incs[0], history_path(a.path)
    return store(a, inc, _named(inc, 'revert ' + inc.name), *revert(a.text, inc, json.load(open(hp)) if os.path.exists(hp) else None))


def store(a, inc, told, new, undo):
    """write the changed spec, and what happened in the history next to it"""
    ok, why = may_apply(a.text, inc, a.by, a.owners, a.path, new)
    if not ok:
        print(f'✗ {why} (give --by <owner>)')
        return 1
    dst = a.out or a.path
    open(dst, 'w').write(new)
    record(dst, told, a.text, new, undo, a.by, a.commit)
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
    names = sorted({i.toggle for i in a.incs if i.toggle})
    try:
        t, n, bad = toggles_at_once(a.text, a.incs, a.path)
        print(f'{"✓" if not bad else "✗"} all {2 ** len(names)} combinations of {len(names)} toggles in one run: '
              f'{n} proved' + ''.join(f'\n    {b}' for b in bad))
        if '--spec' in a.flags:
            print(t)
        if not bad or len(names) > 6:
            return 1 if bad else 0
        print('which combinations break it:')
    except Unguardable as e:
        print(f'! {e} has no on/off form: checking combination by combination')
    names, errs, results = toggles(a.text, a.incs, a.path)
    for e in errs:
        print(f'✗ {e}')
    for on, n, bad in results:
        label = ', '.join(sorted(on)) or 'all off'
        print(f'{"✓" if not bad else "✗"} {label}: ' + (f'{n} proved' if n is not None else '') + ''.join(f'\n    {b}' for b in bad))
    print(f'= {len(names)} toggles, {len(results)} combinations, {sum(1 for r in results if r[2])} with errors')
    return 1 if errs or any(r[2] for r in results) else 0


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
        print(f'✗ {e}')
        return 1
    if len(argv) < 3:
        print(__doc__)
        return 2
    others = opt['--others']                               # the other spec files as their part of the story leaves them
    a = argparse.Namespace(mode=argv[1], path=argv[2], text=open(argv[2]).read(), out=opt['-o'], by=opt['--by'], commit=opt['--commit'],
                           owners=owners_of(argv[2], opt['--owners'] or os.environ.get('FLL_OWNERS')), flags=argv[3:])
    if others and not os.path.isdir(others):
        print(f'✗ --others {others}: no such folder')
        return 1
    with contexts.beside(others):                          # a word this spec takes is read from a file of that folder first
        try:
            return run(a, [x for x in argv[3:] if not x.startswith('--')])
        except IncError as e:
            print(f'✗ {e}')
            return 1


def run(a, files):
    if a.mode == 'repin':
        if not files:
            print('✗ repin takes the old spec behind the new one')
            return 1
        print(f'{repin_file(a.path, files[0])} judgments pinned to the new text')
        return 0
    do, need = MODES.get(a.mode, (None, 0))
    a.incs = [load(f, a.text) for f in files]
    if len(a.incs) < need:
        print(f'✗ {a.mode} takes {"two stories" if need == 2 else "a story"} behind the spec')
        return 1
    if do:
        return do(a)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
