"""optimize.py finds an implied invariant (O1) and a guard wider than its proofs need (O2) in room booking."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import optimize  # noqa: E402

here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, '..', 'examples', 'room-booking.fll')).read()


def run(text):
    with tempfile.NamedTemporaryFile('w', suffix='.fll', delete=False) as f:
        f.write(text)
    try:
        return optimize.analyse(f.name)[0]
    finally:
        os.unlink(f.name)


base = run(src)
assert base['errors'] == 0, base
assert base['O1'] == [], base['O1']
implied = src.replace('\naxioms', '\n  I3 functional every active Booking b: b.attendees ≥ 1\n\naxioms', 1)
res = run(implied)
assert [o['id'] for o in res['O1']] == ['I3'], res['O1']


def told(*names):
    import re, subprocess
    r = subprocess.run([sys.executable, os.path.join(here, 'optimize.py'), *(os.path.join(here, '..', 'examples', n) for n in names)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return re.sub(r'\s+', ' ', r.stdout)


# what is found is told in plain words (F7), and a rule that is written once for two commands is not told to stand there twice
out = told('docking.fll', 'leave.fll')
for words in ('docking.fll: 5 things that could be shorter or that you may want to look at. Nothing of it is a mistake',
              '- land: “no time” (R5). For example this, which would break nothing: before: Dock 1, Ship 1 asked: id Stay 1, dock Dock 1, ship Ship 1, slot 0 to 0 then:',
              '- V3 of move and L1 of depart: the given stay’s status is docked', '- cancel: “forbidden” (C1), “invalid state” (C2) and “already started” (C3)'):
    assert words in out, (words, out)
for words in ('refuses more than any invariant', '<ref>', 'functional)', 'A1 of approve and A1 of reject', '=Stay', 'no_time'):
    assert words not in out, (words, out)
print('test_optimize: ok')
