---
id: same-thing
for: `a = b`, `a ≠ b` and `has same …` between things
match: \bactor\b|\bhas same\b
status: construct
---
# Compare two things

## What must hold
Two references are the same when they point to the same id. An empty one equals nothing, not even another empty one; `≠` is always the
exact opposite of `=`.

## Steps
1. One of the two is empty: not the same. 2. Compare the ids, never the two objects themselves.

## Checks
- two references with the same id are the same, also when they are different objects
- empty and empty are not the same; empty and something are not either

## JavaScript
```js
const same = (a, b) => a != null && b != null && a.ref === b.ref   // a === b compares objects, not ids
if (!same(todo.taker, { ref: world.actor })) reasons.push('not_yours')
```

## Python
```python
def same(a, b):
    return a is not None and b is not None and a["ref"] == b["ref"]

if not same(todo["taker"], {"ref": world.actor}):
    reasons.append("not_yours")
```

## Racket
```racket
(define (same? a b)
  (and (hash? a) (hash? b) (equal? (hash-ref a "ref") (hash-ref b "ref"))))
(unless (same? (hash-ref todo "taker") (hash "ref" (hash-ref world 'actor))) (refuse "not_yours"))
```

## Test
```js test
const go = (taker) => { const reasons = [], world = { actor: 'p' }, todo = { taker }
  CODE
  equal(same(null, null), false)
  return reasons.join() }
equal(go({ ref: 'p' }), ''); equal(go({ ref: 'q' }), 'not_yours'); equal(go(null), 'not_yours')
```
