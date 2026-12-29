---
id: match-or-ask
for: a payment with an invoice, a mail with a person, a doubt
match: \bdoubt\w*|\bmatch(ed|es)?\b|\bcertainty\b
words: \bmatch\w*|\bdoubt\w*|\brecogni[sz]\w*|\bbelongs to\b|\bherken\w*
status: candidate
---
# Match, or ask a person

## What must hold
Two records are matched only when exactly one candidate fits. With more than one, or none, nothing is guessed: a person is asked, with the
candidates shown. A right reference with another amount is a question too: it may be a part, or a mistake. A match that a person undid is
never made again by itself.

## Steps
1. Take the candidates that are still free and were not undone for this one. 2. Strong key first (a reference, a number): exactly one
and the amount is right: match; else ask. 3. No strong key fits: the weaker one (amount, window of days): exactly one: match. 4. Else ask.

## Checks
- two candidates that fit equally: ask
- a strong key beats a weaker one that also fits
- the right reference with another amount: ask, and show that invoice
- matched, undone, run again: not matched to the same one

## Ask
- Two fit, or none: does the app choose, or ask a person?
- A person took the match back: may the app make it again?

## JavaScript
```js
const match = (payment, invoices, undone) => {
  const free = invoices.filter((i) => !i.paid && !undone.has(`${payment.id}|${i.id}`))
  const named = free.filter((i) => i.reference && i.reference === payment.reference)
  const found = named.length ? named : free.filter((i) => i.cents === payment.cents && Math.abs(i.day - payment.day) <= 30)
  return found.length === 1 && found[0].cents === payment.cents ? { match: found[0].id } : { ask: found.map((i) => i.id) }
}
```

## Test
```js test
CODE
const inv = [{ id: 'a', reference: 'r', cents: 5, day: 1 }, { id: 'b', cents: 7, day: 1 }, { id: 'c', cents: 7, day: 2 }]
equal(match({ id: 'p', reference: 'r', cents: 5, day: 1 }, inv, new Set()).match, 'a'); equal(match({ id: 'p', reference: 'r', cents: 7, day: 1 }, inv, new Set()).ask.join(), 'a'); equal(match({ id: 'p', cents: 7, day: 1 }, inv, new Set()).ask.join(), 'b,c')
equal(match({ id: 'p', cents: 7, day: 1 }, inv, new Set(['p|b'])).match, 'c'); equal(match({ id: 'p', cents: 9, day: 1 }, inv, new Set()).ask.length, 0)
```
