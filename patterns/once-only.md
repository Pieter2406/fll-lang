---
id: once-only
for: a rule with "applied once", an outbox, a retry
match: \boutbox\b|\bapplied once\b|\bretr(y|ies)\b
words: \boffline\b|\bqueue\w*|\bretr(y|ies)\b|\boutbox\b|\btwice\b|\bsync\w*
status: candidate
---
# Apply a message once

## What must hold
A message that arrives twice has the effect of one, and gets the same answer the second time. Messages of one sender are applied in the
order in which they were made.

## Steps
1. The sender gives each message its own id before the first try and keeps it for every retry. 2. The receiver looks the id up; known:
give the stored answer and do nothing. 3. Else apply it and store id and answer **in the same transaction**.

## Checks
- the same message twice: one effect, the same answer
- two messages with the same content and different ids: two effects
- a crash between applying and storing leaves neither

## Ask
- The same message comes twice: how do we know it is the same one?

## JavaScript
```js
const receive = (store, message, apply) => {
  if (store.answers.has(message.id)) return store.answers.get(message.id)
  const answer = apply(message)
  store.answers.set(message.id, answer)   // with a database: in the same transaction as what apply() changed
  return answer
}
```

## Test
```js test
CODE
let n = 0; const store = { answers: new Map() }, add = () => ++n
equal(receive(store, { id: 'a' }, add), 1); equal(receive(store, { id: 'a' }, add), 1); equal(receive(store, { id: 'b' }, add), 2); equal(n, 2)
```
