---
id: overlap
for: `overlaps` between periods
match: \boverlaps\b
status: construct
---
# Two periods overlap

## What must hold
A period includes its start and not its end, so one that ends at 10:00 and one that starts at 10:00 do not overlap. A thing that moves
is not compared with itself.

## Steps
1. a.start < b.end **and** b.start < a.end. 2. Leave out the things that no longer count (cancelled). 3. Leave out the thing itself.

## Checks
- touching periods do not overlap; one inside the other does; equal ones do
- moving a visit a little within its own time is no conflict with itself

## JavaScript
```js
const overlaps = (a, b) => a.start < b.end && b.start < a.end
const clash = Object.entries(world.state.Visit ?? {}).some(([id, v]) =>
  id !== inputs.visit.ref && v.status !== 'cancelled' && overlaps(v.when, inputs.when))
if (clash) reasons.push('conflict')
```

## Python
```python
def overlaps(a, b):
    return a["start"] < b["end"] and b["start"] < a["end"]

if any(i != inputs["visit"]["ref"] and v["status"] != "cancelled" and overlaps(v["when"], inputs["when"])
       for i, v in world.state.get("Visit", {}).items()):
    reasons.append("conflict")
```

## Racket
```racket
(define (overlaps? a b)
  (and (< (hash-ref a "start") (hash-ref b "end")) (< (hash-ref b "start") (hash-ref a "end"))))
(when (for/or ([(id v) (hash-ref (hash-ref world 'state) "Visit" (hash))])
        (and (not (equal? id (hash-ref (hash-ref inputs "visit") "ref")))
             (not (equal? (hash-ref v "status") "cancelled"))
             (overlaps? (hash-ref v "when") (hash-ref inputs "when"))))
  (refuse "conflict"))
```

## Test
```js test
const go = (start, end) => { const reasons = [], inputs = { visit: { ref: 'v1' }, when: { start, end } }
  const world = { state: { Visit: { v1: { when: { start: 0, end: 9 } }, v2: { when: { start: 10, end: 20 } }, v3: { status: 'cancelled', when: { start: 0, end: 99 } } } } }
  CODE
  return reasons.join() }
equal(go(1, 10), ''); equal(go(20, 30), ''); equal(go(12, 13), 'conflict'); equal(go(5, 11), 'conflict')
```
