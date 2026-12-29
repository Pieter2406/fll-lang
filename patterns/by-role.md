---
id: by-role
for: `by Role` after a command
match: ^  \w+\(.*\) by [A-Z]
status: construct
---
# Who may do this

## What must hold
Whoever has none of the roles is refused with `forbidden`, **together with** all other reasons. A role is a list of person ids in the
settings, or the opposite of one ("any other person").

## Steps
1. Work out each role of the actor from the lists. 2. None fits: add `forbidden`. 3. Go on with the other rules.

## Checks
- someone on the list may; someone who is not gets `forbidden`
- `forbidden` and another reason come back together
- `by A, B` where B is "everyone who is not A" refuses nobody

## JavaScript
```js
const isAdmin = world.lists.admins.includes(world.actor)
if (!isAdmin) reasons.push('forbidden')
```

## Python
```python
is_admin = world.actor in world.lists["admins"]
if not is_admin:
    reasons.append("forbidden")
```

## Racket
```racket
(define admin? (member (hash-ref world 'actor) (hash-ref (hash-ref world 'lists) "admins")))
(unless admin? (refuse "forbidden"))
```

## Test
```js test
const go = (actor) => { const reasons = [], world = { actor, lists: { admins: ['a'] } }
  CODE
  return reasons.join() }
equal(go('a'), ''); equal(go('b'), 'forbidden')
```
