---
id: take-back
for: a rule with `undone`, "undo" or "Ongedaan maken"
match: \bundone\b|\bundo\w*\(
words: \bundo\w*|\bundone\b|\btak\w+ back\b|\bput\w* back\b|\bbr(ing|ought)\w* back\b|\bongedaan\b
status: proven
---
# Take back what was done

## What must hold
An undo puts back exactly what was there, once. It never overwrites something that a person changed afterwards; then it is refused. What
the command did is kept, with the values from before.

## Steps
1. When a command changes something, store an Edit: which thing, which fields, the values before and after. 2. Undo: refuse when it was
undone already, or when a field no longer has the value from after. 3. Put the values from before back and mark the Edit undone. A spec says which command takes another one back in a line `undone by …`, and
the checker proves that everything comes back.

## Checks
- do, then undo: every field as before, also the empty ones
- undo twice is refused
- do, change by hand, undo: refused, the change by hand stays

## Ask
- What exactly comes back, also the fields that were empty before?
- Somebody changed or removed the thing in between: what does the undo do?
- Which actions have no undo, and until when does an undo work?

## JavaScript
```js
const change = (thing, values) => {
  const edit = { before: {}, after: { ...values }, undone: false }
  for (const field of Object.keys(values)) edit.before[field] = thing[field]
  Object.assign(thing, values)
  return edit
}
const undo = (thing, edit) => {
  if (edit.undone) return ['undone']
  if (Object.keys(edit.after).some((f) => thing[f] !== edit.after[f])) return ['changed_since']
  Object.assign(thing, edit.before)
  edit.undone = true
  return []
}
```

## Test
```js test
CODE
const t = { a: 1, b: null }, e = change(t, { a: 2, b: 3 }); equal(undo(t, e).length, 0); equal(t.a, 1); equal(t.b, null); equal(undo(t, e)[0], 'undone')
const f = change(t, { a: 5 }); t.a = 6; equal(undo(t, f)[0], 'changed_since'); equal(t.a, 6)
```
