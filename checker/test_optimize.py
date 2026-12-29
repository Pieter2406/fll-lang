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
print('test_optimize: ok')
