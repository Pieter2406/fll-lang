#!/usr/bin/env python3
"""Tests for fll2qnt (needs quint on PATH). Run: python3 quint/test_fll2qnt.py"""
import os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
APPROVAL = open(os.path.join(HERE, 'examples', 'approval.fll')).read()


def run(spec_text=None, path=None, *extra):
    if spec_text is not None:
        d = tempfile.mkdtemp()
        path = os.path.join(d, 'spec.fll')
        open(path, 'w').write(spec_text)
    out = os.path.join(tempfile.mkdtemp(), 'model.qnt')
    p = subprocess.run([sys.executable, os.path.join(HERE, 'fll2qnt.py'), path, '--apalache', '0', '--runs', '1000',
                        '--out', out, *extra], capture_output=True, text=True, timeout=900)
    return p.returncode, p.stdout + p.stderr


def line(out, code, pid=''):
    return [l for l in out.splitlines() if re.match(rf'\w+\s+{code}\s+{pid}', l)]


CASES = []
def case(f):
    CASES.append(f); return f


@case
def promise_kept_by_deadline_rule():
    code, out = run(APPROVAL)
    assert code == 0, out
    assert line(out, 'Q1', 'P1')[0].startswith('ok'), out
    assert 'monitored' in line(out, 'Q1', 'P2')[0], out


@case
def promise_broken_when_deadline_rule_rejects_at_the_deadline():
    code, out = run(APPROVAL.replace('request.submitted < decide_days', 'request.submitted ≤ decide_days'))
    assert code == 1, out
    assert line(out, 'Q1', 'P1')[0].startswith('error'), out
    assert 'expire is rejected' in out


@case
def promise_without_enforcing_rule_is_an_error():
    code, out = run(APPROVAL.replace('within 5 days by expire', 'within 5 days'))
    assert code == 1 and 'nothing makes this promise true' in out, out


@case
def enforcing_command_must_change_the_status():
    code, out = run(APPROVAL.replace('then request.status becomes expired;', 'then request.status becomes submitted;'))
    assert code == 1 and 'never sets Request.status' in out, out


@case
def broken_invariant_is_found():
    code, out = run(APPROVAL.replace('I1 functional every Request r: r.submitted ≤ now',
                                     'I1 functional every Request r: r.status is submitted'))
    assert code == 1 and line(out, 'Q2')[0].startswith('error'), out


@case
def room_booking_compiles_and_holds():
    code, out = run(path=os.path.join(ROOT, 'examples', 'room-booking.fll'))
    assert line(out, 'QT')[0].startswith('ok') and line(out, 'Q2')[0].startswith('ok'), out


@case
def leave_compiles_and_holds():
    code, out = run(None, os.path.join(ROOT, 'examples', 'leave.fll'), '--opaque',
                    os.path.join(HERE, 'examples', 'leave.opaque.json'))
    assert line(out, 'QT')[0].startswith('ok') and line(out, 'Q2')[0].startswith('ok'), out


EMPTY = """context Empty.Rules

glossary
  Person: a person.
  Doc: a paper; it may have an owner.
    owner optional Person, done yes/no

commands
  add(id)
  take(doc)
  finish(doc)

  add
    apply Unique(Doc)
  take
    apply Exists(Doc)
  finish
    apply Exists(Doc)
  add
    then create Doc id with owner = none, done = no  [R1]
  take
    refuses doc.owner is not none as taken  [R2]
  take
    then doc.owner becomes actor  [R3]
  finish
    refuses doc.owner ≠ actor as not_yours  [R4]
  finish
    then doc.done becomes yes  [R5]

invariants
  I1 functional every Doc d: not d.done or d.owner is not none
"""


@case
def an_empty_value_equals_nothing():
    code, out = run(EMPTY)                                   # nobody's paper is not yours: R4 keeps I1
    assert line(out, 'QT')[0].startswith('ok') and line(out, 'Q2')[0].startswith('ok'), out
    code, out = run(EMPTY.replace('doc.owner ≠ actor', 'doc.owner = actor'))
    assert code == 1 and line(out, 'Q2')[0].startswith('error'), out


if __name__ == '__main__':
    failed = 0
    for c in CASES:
        try:
            c(); print('ok  ', c.__name__)
        except AssertionError as e:
            failed += 1; print('FAIL', c.__name__, '\n', str(e)[-2000:])
    print(f'{len(CASES) - failed} of {len(CASES)} passed')
    sys.exit(1 if failed else 0)
