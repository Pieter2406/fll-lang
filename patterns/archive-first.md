---
id: archive-first
for: `archived`, `removed`, "the bin", a purge
match: \barchived\b|\bpurge\w*|\bbin_days\b
words: \barchiv\w*|\bremov\w*|\bdelet\w*|\baway\b|\bbin\b|\bverwijder\w*|\bprullenbak\b
status: candidate
---
# Throw away in two steps

## What must hold
Throwing away only marks a thing, with the day. It can be brought back until it is purged. Only a job purges, only things that have been
away long enough, and what points to the thing keeps working or is cleaned up in the same step.

## Steps
1. Remove: refuse when it is away already; mark it with today. 2. Bring back: refuse when it is not away; clear the mark. 3. Lists leave out
what is away. 4. Purge: only what is away for more than n days.

## Checks
- remove, bring back: as before
- a thing removed today survives tonight's purge
- something that was never removed is never purged

## Ask
- Something is removed or put away. Which other actions still work on it, and can it still be added to something else?
- What happens to what hangs on it?
- Can it come back, and is it ever gone for good?

## JavaScript
```js
const purge = (things, today, days) => {
  for (const [id, t] of Object.entries(things)) {
    if (t.removed_on !== null && today - t.removed_on > days) delete things[id]   // 0 is a day too: compare with null
  }
}
```

## Test
```js test
CODE
const t = { a: { removed_on: null }, b: { removed_on: 0 }, c: { removed_on: 90 } }; purge(t, 100, 30)
equal(Object.keys(t).join(), 'a,c')
```
