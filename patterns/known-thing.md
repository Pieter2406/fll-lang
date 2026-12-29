---
id: known-thing
for: `known x` in the inputs
match: \bknown \w+
status: construct
---
# Look a thing up

## What must hold
Only a thing that was really stored counts, never something the programming language adds by itself. An empty reference finds
nothing. When nothing is found the reason is `unknown_x`, and every rule that needs a field of `x` is skipped.

## Steps
1. Take the things of that kind. 2. Find the one with this id among what was stored. 3. Not there: add `unknown_x` and go on with the
rules that do not need it.

## Checks
- a stored id is found; another id is not; an empty reference is not
- an id that is also a name inside the language (`constructor`, `toString`) is not found
- a kind of which nothing is stored finds nothing

## JavaScript
```js
const find = (world, kind, ref) => {
  const things = world.state[kind] ?? {}
  return ref && Object.hasOwn(things, ref.ref) ? things[ref.ref] : null   // things[ref.ref] alone also finds "constructor"
}
const todo = find(world, 'Todo', inputs.todo)
if (!todo) reasons.push('unknown_todo')
if (todo && todo.status !== 'open') reasons.push('not_open')
```

## Python
```python
def find(world, kind, ref):
    return world.state.get(kind, {}).get(ref["ref"]) if ref else None

todo = find(world, "Todo", inputs["todo"])
if todo is None:
    reasons.append("unknown_todo")
if todo is not None and todo["status"] != "open":
    reasons.append("not_open")
```

## Racket
```racket
(define (find world kind ref)
  (and (hash? ref) (hash-ref (hash-ref (hash-ref world 'state) kind (hash)) (hash-ref ref "ref") #f)))
(define todo (find world "Todo" (hash-ref inputs "todo")))
(unless todo (refuse "unknown_todo"))
(when (and todo (not (equal? (hash-ref todo "status") "open"))) (refuse "not_open"))
```

## Test
```js test
const go = (ref) => { const reasons = [], world = { state: { Todo: { t1: { status: 'open' } } } }, inputs = { todo: ref }
  CODE
  return reasons.join() }
equal(go({ ref: 't1' }), ''); equal(go({ ref: 'x' }), 'unknown_todo'); equal(go(null), 'unknown_todo')
equal(go({ ref: 'constructor' }), 'unknown_todo')
```
