---
id: hidden-from-others
for: a rule with `sees(…)` or `private`
match: \bsees\(|\bprivate\b
words: \bprivate\b|\bprivé\b|\bsees\(|\bonly (its|the) owner\b|\bhidden\b
status: candidate
---
# Private is not there for others

## What must hold
For whoever may not see it, a private thing does not exist: the answer is the same as for an unknown id, in every list, count, search,
notification and error. One function decides who sees what, and everything that leaves the app goes through it.

## Steps
1. Write one function sees(person, thing). 2. Every lookup and list goes through it. 3. Refuse with the reason for "not there", never with
"private". 4. Count and search after filtering.

## Checks
- another person gets the same answer for a private id as for an id that never was
- counts and totals do not change when someone else adds a private thing

## Ask
- What does somebody else get who asks for it: the same answer as for a thing that never was?
- Something private is linked to something shared: who sees the link, and what happens when it becomes shared?

## JavaScript
```js
const sees = (person, thing) => !thing.private || thing.owner.ref === person
const visible = (person, things) => Object.entries(things).filter(([, t]) => sees(person, t))
const get = (person, things, id) => visible(person, things).find(([i]) => i === id)?.[1] ?? null   // null for both cases
```

## Test
```js test
CODE
const things = { a: { private: true, owner: { ref: 'p' } }, b: { private: false, owner: { ref: 'p' } } }
equal(get('q', things, 'a'), null); equal(get('q', things, 'zz'), null); equal(get('p', things, 'a').private, true); equal(visible('q', things).length, 1)
```
