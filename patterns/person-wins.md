---
id: person-wins
for: `by_person`, `source is hand`, a correction
match: \bby_person\b|\bsource is hand\b|\bcorrected\b
words: \bmodel\b|\bassistant\b|\bguess\w*|\bai\b|\bclaude\b|\bautomatic\w*|\bimport\w*|\bassistent\b|\bvanzelf\b
status: candidate
---
# A person beats a machine

## What must hold
A value that a person set is never replaced by a rule, a model or an import. Every value that a machine may fill in remembers where it
came from.

## Steps
1. Store the source next to the value. 2. A person writes: always, source becomes person. 3. A machine writes: only when the source is not
person. That is no error; it is skipped.

## Checks
- machine, person, machine: the person's value stays
- a person may set the same value the machine had; from then on it stays

## Ask
- A person changed what the assistant or an import had filled in, and it runs again: who wins?
- Does the app remember who filled it in?

## JavaScript
```js
const fill = (thing, field, value, source) => {
  if (thing.source[field] === 'person' && source !== 'person') return false
  thing[field] = value
  thing.source[field] = source
  return true
}
```

## Test
```js test
CODE
const t = { source: {} }; fill(t, 'kind', 'a', 'model'); fill(t, 'kind', 'b', 'person'); equal(fill(t, 'kind', 'c', 'model'), false); equal(t.kind, 'b')
```
