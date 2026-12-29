---
id: days-and-minutes
for: `date()`, `minute()`, `weekday()`, `today`
match: \b(date|minute|weekday)\(|\btoday\b
status: construct
---
# Days, minutes and weekdays

## What must hold
A moment is a number of minutes. Its date is that divided by 1440, rounded **down**; its minute of the day is the rest. Monday is 0.
"More than n days ahead" compares dates, not minutes.

## Steps
1. date = moment ÷ 1440, rounded down. 2. minute = moment − date × 1440. 3. weekday = (date + 3) mod 7. 4. today = date(now).

## Checks
- 23:59 and 00:00 the next day have dates that differ by one
- date 4 is a Monday, date 9 a Saturday

## JavaScript
```js
const date = (m) => Math.floor(m / 1440)
const minute = (m) => m - date(m) * 1440
const weekday = (m) => (date(m) + 3) % 7   // 0 is Monday
const today = date(world.now)
if (date(inputs.at) - today > world.settings.max_days) reasons.push('too_far')
```

## Python
```python
def date(m):
    return m // 1440

def minute(m):
    return m % 1440

def weekday(m):  # 0 is Monday
    return (date(m) + 3) % 7

today = date(world.now)
if date(inputs["at"]) - today > world.settings["max_days"]:
    reasons.append("too_far")
```

## Racket
```racket
(define (date m) (quotient m 1440))
(define (minute m) (remainder m 1440))
(define (weekday m) (modulo (+ (date m) 3) 7)) ; 0 is Monday
(define today (date (hash-ref world 'now)))
(when (> (- (date (hash-ref inputs "at")) today) (hash-ref (hash-ref world 'settings) "max_days")) (refuse "too_far"))
```

## Test
```js test
const go = (now, at) => { const reasons = [], world = { now, settings: { max_days: 1 } }, inputs = { at }
  CODE
  equal(weekday(4 * 1440), 0); equal(weekday(9 * 1440), 5); equal(minute(1441), 1)
  return reasons.join() }
equal(go(1439, 2879), ''); equal(go(1439, 2880), 'too_far')
```
