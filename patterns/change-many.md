---
id: change-many
for: `for every X x with …: …`
match: \bfor every [A-Z]\w* \w+ with\b.*:
status: construct
---
# Change many things at once

## What must hold
Which things change is decided on how things were **before** the command. Each one that fits changes once and sends its own event.

## Steps
1. Collect the things that fit, with their ids. 2. Go through that list: change each and send its event. 3. A condition that needs a field
that this command changes is worked out before the change.

## Checks
- only the things that fit change; none that fits is fine
- one event per changed thing, with that thing's own id
- a change to one thing does not make another one fit

## JavaScript
```js
const open = Object.entries(world.state.Todo ?? {}).filter(([, t]) => t.status === 'open' && t.list.ref === inputs.list.ref)
for (const [id, todo] of open) {
  todo.status = 'removed'
  world.emit('todo.removed', { todo: { ref: id }, by: { ref: world.actor } })
}
```

## Python
```python
open_todos = [(i, t) for i, t in world.state.get("Todo", {}).items()
              if t["status"] == "open" and t["list"]["ref"] == inputs["list"]["ref"]]
for i, todo in open_todos:
    todo["status"] = "removed"
    world.emit("todo.removed", {"todo": {"ref": i}, "by": {"ref": world.actor}})
```

## Racket
```racket
(define open-todos
  (for/list ([(id t) (hash-ref (hash-ref world 'state) "Todo" (hash))]
             #:when (and (equal? (hash-ref t "status") "open")
                         (equal? (hash-ref t "list") (hash-ref inputs "list"))))
    (cons id t)))
(for ([p open-todos])
  (hash-set! (cdr p) "status" "removed")
  ((hash-ref world 'emit) "todo.removed" (hash "todo" (hash "ref" (car p)) "by" (hash "ref" (hash-ref world 'actor)))))
```

## Test
```js test
const sent = [], world = { actor: 'p', emit: (n, d) => sent.push(d.todo.ref), state: { Todo: {
  a: { status: 'open', list: { ref: 'l' } }, b: { status: 'done', list: { ref: 'l' } }, c: { status: 'open', list: { ref: 'm' } } } } }
const inputs = { list: { ref: 'l' } }
CODE
equal(sent.join(), 'a'); equal(world.state.Todo.c.status, 'open')
```
