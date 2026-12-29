---
id: inside-tree
for: `x is inside y`, a field with `tree`
match: \bis inside\b|\btree\b
status: construct
---
# Is it inside

## What must hold
x is inside y when y is reached from x by going up one or more times. A thing is never inside itself. The walk always ends, also when what
is stored has a circle by mistake.

## Steps
1. Start at the parent of x. 2. Is it y: yes. 3. Is it empty, not stored or seen before: no. 4. Go to its parent and repeat.

## Checks
- a child and a grandchild are inside; the thing itself and its parent are not
- with a circle in what is stored it still gives an answer

## JavaScript
```js
const inside = (world, x, y) => {
  const things = world.state.Part ?? {}, seen = new Set()
  let at = Object.hasOwn(things, x.ref) ? things[x.ref].parent : null
  while (at && Object.hasOwn(things, at.ref) && !seen.has(at.ref)) {
    if (at.ref === y.ref) return true
    seen.add(at.ref)
    at = things[at.ref].parent
  }
  return false
}
if (inputs.to.ref === inputs.part.ref || inside(world, inputs.to, inputs.part)) reasons.push('circle')
```

## Python
```python
def inside(world, x, y):
    parts, seen = world.state.get("Part", {}), set()
    at = parts[x["ref"]]["parent"] if x["ref"] in parts else None
    while at and at["ref"] in parts and at["ref"] not in seen:
        if at["ref"] == y["ref"]:
            return True
        seen.add(at["ref"])
        at = parts[at["ref"]]["parent"]
    return False

if inputs["to"]["ref"] == inputs["part"]["ref"] or inside(world, inputs["to"], inputs["part"]):
    reasons.append("circle")
```

## Racket
```racket
(define (inside? world x y)
  (define parts (hash-ref (hash-ref world 'state) "Part" (hash)))
  (let loop ([at (hash-ref (hash-ref parts (hash-ref x "ref") (hash)) "parent" 'null)] [seen '()])
    (cond [(not (hash? at)) #f]
          [(or (member (hash-ref at "ref") seen) (not (hash-has-key? parts (hash-ref at "ref")))) #f]
          [(equal? (hash-ref at "ref") (hash-ref y "ref")) #t]
          [else (loop (hash-ref (hash-ref parts (hash-ref at "ref")) "parent") (cons (hash-ref at "ref") seen))])))
```

## Test
```js test
const go = (part, to) => { const reasons = [], inputs = { part: { ref: part }, to: { ref: to } }
  const world = { state: { Part: { a: { parent: null }, b: { parent: { ref: 'a' } }, c: { parent: { ref: 'b' } }, x: { parent: { ref: 'y' } }, y: { parent: { ref: 'x' } } } } }
  CODE
  return reasons.join() }
equal(go('a', 'c'), 'circle'); equal(go('c', 'a'), ''); equal(go('a', 'a'), 'circle'); equal(go('a', 'x'), '')
```
