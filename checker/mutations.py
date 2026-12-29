#!/usr/bin/env python3
"""Seeded bugs in room-booking.fll: does fllc catch each one? Usage: python3 mutations.py"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from fllc import check_text, SpecError

BASE = open(os.path.join(os.path.dirname(__file__), '../examples/room-booking.fll')).read()
R12 = "    refuses some active Booking b: b has same room and b.slot overlaps slot as conflict  [R12 integrity]\n"
M = [
  ('M1 forget the conflict rule', lambda t: t.replace(R12, ''), 'P3', 'I1 can be broken by book'),
  ('M2 conflict rule ranked too low', lambda t: t.replace('[R12 integrity]', '[R12 business]'), 'P4', 'lower-ranked'),
  ('M3 two effects clash', lambda t: t.replace('\ninvariants\n', '    then booking.status becomes active  [R19]\n\ninvariants\n'), 'P1', 'contradict'),
  ('M4 impossible condition', lambda t: t.replace('refuses attendees < 1', 'refuses attendees < 0'), 'P2', 'R10'),
  ('M5 attendee check removed', lambda t: '\n'.join(l for l in t.split('\n') if '[R10]' not in l), 'P3', 'I2 can be broken'),
  ('M6 word not in glossary', lambda t: t.replace('room.capacity', 'room.size'), 'T3', 'no field "size"'),
  ('M7 exception from another command', lambda t: t.replace("refuses attendees > room.capacity", "refuses attendees > room.capacity unless R1"), 'U', 'other command'),
  ('M11 exception of lower rank', lambda t: t.replace("refuses attendees > room.capacity", "refuses attendees > room.capacity unless R10"), 'U3', 'same or a higher rank'),
  ('M8 overlap written wrongly (≤ end)', lambda t: t.replace('b.slot overlaps slot', 'b.slot.start = slot.start'), 'P3', 'I1 can be broken'),
  ('M9 reject rule everything', lambda t: t.replace('refuses slot.start < now', 'refuses slot.start < now or slot.start ≥ now'), 'P1', 'never be accepted'),
  ('M10 unknown setting', lambda t: t.replace('> max_minutes', '> max_length'), 'T3', 'unknown word "max_length"'),
]
caught = 0
for name, mut, code, frag in M:
    t0 = time.time()
    txt = mut(BASE)
    assert txt != BASE, name
    try:
        spec = check_text(txt)
        hits = [f for f in spec.findings if f[0] in ('error', 'warn') and f[1].startswith(code) and frag in f[2]]
    except SpecError as e:
        hits = [('error', 'X', str(e))] if frag in str(e) else []
    ok = bool(hits)
    caught += ok
    print(f'{"caught" if ok else "MISSED"}  {name:38s} {time.time()-t0:5.1f}s  {hits[0][2][:110] if hits else ""}')
clean = check_text(BASE)
errs = [f for f in clean.findings if f[0] == 'error']
print(f'\n{caught}/{len(M)} seeded bugs caught; clean spec errors: {len(errs)}')
