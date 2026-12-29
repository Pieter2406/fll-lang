---
id: one-alert
for: `alert.raised`, a watchdog, a reminder
match: \balert\.|\bwatchdog\b|\breminder\b
words: \balert\w*|\bwarn\w*|\bremind\w*|\bnotif\w*|\bwatchdog\b|\bmelding\w*|\bherinner\w*
status: candidate
---
# Warn once until it is over

## What must hold
One problem gives one alert, however often it is checked. It can come back only after it was over. "Not now" keeps it quiet for a while, also
when it is checked again.

## Steps
1. Give the alert a key: kind and thing. 2. True and no open alert with that key: raise it. 3. True and open: nothing. 4. Not true and open:
close it. 5. Put off: quiet until that moment.

## Checks
- true ten times: one alert
- true, over, true: two alerts
- put off for a day: nothing for a day, then once

## Ask
- It is still so at the next check: one message, or again?
- After "later" or after it was over: when may it come again?

## JavaScript
```js
const check = (alerts, key, wrong, now, raise) => {
  const a = alerts.get(key)
  if (!wrong) { alerts.delete(key); return }
  if (a && (a.raised && !a.quietUntil || now < a.quietUntil)) return
  alerts.set(key, { raised: true, quietUntil: null })
  raise(key)
}
const putOff = (alerts, key, until) => { alerts.get(key).quietUntil = until }
```

## Test
```js test
CODE
let n = 0; const m = new Map(), go = (w, now) => check(m, 'disk', w, now, () => n++)
go(true, 1); go(true, 2); equal(n, 1); go(false, 3); go(true, 4); equal(n, 2); putOff(m, 'disk', 10); go(true, 9); equal(n, 2); go(true, 10); go(true, 11); equal(n, 3)
```
