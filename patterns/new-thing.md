---
id: new-thing
for: `new X id` in the inputs, and `create X id with …`
match: \bnew [A-Z]\w* \w+|\bcreate [A-Z]\w*
status: construct
---
# Make a new thing

## What must hold
An id that is taken is refused with `duplicate_x`; what is stored under it stays as it is. A new thing has **every** field of its
kind, also the ones that start empty.

## Steps
1. Look the id up as in "Look a thing up"; found: add `duplicate_x`. 2. After all rules pass, store the thing under its id with all its
fields. An empty field is stored as empty, not left out. The id is the key, not a field.

## Checks
- a taken id is refused and the old thing is unchanged
- the new thing has all fields of its kind, no more and no less
- it also works when nothing of that kind was stored before

## JavaScript
```js
if (Object.hasOwn(world.state.Todo ?? {}, inputs.id.ref)) reasons.push('duplicate_todo')
if (reasons.length) return reasons
;(world.state.Todo ??= {})[inputs.id.ref] = { title: inputs.title, owner: { ref: world.actor }, taker: null, status: 'open' }
return []
```

## Python
```python
todos = world.state.setdefault("Todo", {})
if inputs["id"]["ref"] in todos:
    reasons.append("duplicate_todo")
if reasons:
    return reasons
todos[inputs["id"]["ref"]] = {"title": inputs["title"], "owner": {"ref": world.actor}, "taker": None, "status": "open"}
return []
```

## Racket
```racket
(define todos (hash-ref! (hash-ref world 'state) "Todo" make-hash))
(define id (hash-ref (hash-ref inputs "id") "ref"))
(when (hash-has-key? todos id) (refuse "duplicate_todo"))
(when (null? reasons)
  (hash-set! todos id (make-hash (list (cons "title" (hash-ref inputs "title"))
                                       (cons "owner" (hash "ref" (hash-ref world 'actor)))
                                       (cons "taker" 'null) (cons "status" "open")))))
```

## Test
```js test
const go = (state, id) => { const world = { state, actor: 'p' }, inputs = { id: { ref: id }, title: 'a' }, reasons = []
  CODE }
const s = {}; equal(go(s, 't1').length, 0); equal(Object.keys(s.Todo.t1).length, 4); equal(s.Todo.t1.taker, null)
equal(go(s, 't1').join(), 'duplicate_todo')
```
