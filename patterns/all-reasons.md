---
id: all-reasons
for: every command with `requires` or `refuses`
match: \brequires\b|\brefuses\b
status: construct
---
# Refuse with all reasons, then change

## What must hold
A refused command gives **every** reason that applies and changes nothing: no field, no event. A rule that needs a field of a thing that
is not there does not apply; all other rules still do.

## Steps
1. Start an empty list of reasons. 2. Check every rule by itself; never stop at the first. 3. Any reason: give the list back. 4. Only then
change things. 5. Work out what an event or a second change needs from before, before you change it.

## Checks
- two broken rules give two reasons
- after a refusal the stored things are exactly as before and no event was sent
- an unknown thing does not hide the reasons that have nothing to do with it

## JavaScript
```js
const reasons = []
if (!todo) reasons.push('unknown_todo')
if (todo && todo.status !== 'open') reasons.push('not_open')   // needs the todo
if (inputs.day < today) reasons.push('in_past')                // does not need it
if (reasons.length) return reasons
todo.day = inputs.day
return []
```

## Python
```python
reasons = []
if todo is None:
    reasons.append("unknown_todo")
if todo is not None and todo["status"] != "open":  # needs the todo
    reasons.append("not_open")
if inputs["day"] < today:                          # does not need it
    reasons.append("in_past")
if reasons:
    return reasons
todo["day"] = inputs["day"]
return []
```

## Racket
```racket
(define reasons '())
(define (refuse why) (set! reasons (cons why reasons)))
(unless todo (refuse "unknown_todo"))
(when (and todo (not (equal? (hash-ref todo "status") "open"))) (refuse "not_open")) ; needs the todo
(when (< (hash-ref inputs "day") today) (refuse "in_past"))                          ; does not need it
(when (null? reasons)
  (hash-set! todo "day" (hash-ref inputs "day")))
reasons
```

## Test
```js test
const go = (todo, day) => { const today = 5, inputs = { day }
  CODE }
equal(go(null, 1).join(), 'unknown_todo,in_past'); equal(go({ status: 'done' }, 1).join(), 'not_open,in_past')
const t = { status: 'open' }; equal(go(t, 6).length, 0); equal(t.day, 6)
```
