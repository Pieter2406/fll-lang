---
id: valid-until
for: `expires`, `until`, a link, a session, a code
match: \bexpires?\w*|\bvalid_until\b
words: \bexpir\w*|\bvalid until\b|\bsign[- ]?in\b|\binvit\w*|\bsession\w*|verval\w*|\buitnodig\w*
status: proven
---
# Something that expires

## What must hold
At the moment of expiry it is no longer valid. The server's clock decides. What was used up or withdrawn is refused as well, and a code that
is wrong, used or expired tells the outside world nothing about which of the three.

## Steps
1. Store the moment it ends, not how long it lasts. 2. Valid: now < ends, not used, not withdrawn. 3. Mark it used in the same step as
checking it. 4. Log the exact reason; show one.

## Checks
- one minute before: valid; at the moment itself: not
- a one-time code works once, also when two requests come at the same time

## Ask
- Until when does it work, and does it still work at that very minute?
- What does a person see when it is wrong, used or expired: the same words for all three?

## JavaScript
```js
const use = (codes, code, now, log) => {
  const c = codes.get(code)
  const why = !c ? 'unknown' : c.used ? 'used' : now >= c.ends ? 'expired' : null
  if (why) { log(why); return ['not_valid'] }
  c.used = true   // with a database: UPDATE … WHERE used = 0, and look at how many rows changed
  return []
}
```

## Test
```js test
CODE
const said = [], codes = new Map([['a', { ends: 10 }], ['b', { ends: 10 }]]), go = (c, n) => use(codes, c, n, (w) => said.push(w)).join()
equal(go('a', 9), ''); equal(go('a', 9), 'not_valid'); equal(go('b', 10), 'not_valid'); equal(go('z', 1), 'not_valid'); equal(said.join(), 'used,expired,unknown')
```
