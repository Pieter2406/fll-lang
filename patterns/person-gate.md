---
id: person-gate
for: `approved`, `confirmed`, a proposal
match: \bapproved\b|\bconfirmed\b|\bproposed\b
words: approv\w*|confirm\w*|propos\w*|\bsays yes\b|goedkeur\w*|voorstel\w*
status: proven
---
# A person says yes first

## What must hold
What cannot be taken back (money, a message outside, a delete, less security) waits for a yes from a person who may give it. The yes is for
exactly what was shown: a change afterwards asks again. An AI or a job never gives it.

## Steps
1. Store a proposal with everything that will happen. 2. Show that. 3. A yes stores who, when and a fingerprint of what was shown. 4. Before
doing it: refuse without a yes, or when the fingerprint differs. 5. Do it once.

## Checks
- without a yes nothing happens
- changed after the yes: refused until there is a new yes
- a yes from an agent does not count; one yes is used once

## Ask
- Who may say yes? Never the assistant or a job?
- Between the question and the yes the thing may change, pass its date or be gone. Which of these stop it when the yes comes?
- The yes comes twice, or after a no: what happens?

## JavaScript
```js
const print = (proposal) => JSON.stringify([proposal.kind, proposal.target, proposal.amount])   // everything that was shown
const approve = (proposal, person) => {
  if (person.agent) return ['agent_approver']
  proposal.yes = { by: person.id, for: print(proposal) }
  return []
}
const carryOut = (proposal, act) => {
  if (proposal.done) return ['done']
  if (!proposal.yes || proposal.yes.for !== print(proposal)) return ['needs_yes']
  proposal.done = true
  act(proposal)
  return []
}
```

## Test
```js test
CODE
let n = 0; const act = () => n++, x = { kind: 'pay', target: 'a', amount: 5 }
equal(carryOut(x, act)[0], 'needs_yes'); equal(approve(x, { agent: true })[0], 'agent_approver'); approve(x, { id: 'p' }); x.amount = 6
equal(carryOut(x, act)[0], 'needs_yes'); approve(x, { id: 'p' }); equal(carryOut(x, act).length, 0); equal(carryOut(x, act)[0], 'done'); equal(n, 1)
```
