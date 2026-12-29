---
id: money
for: type `money`, VAT, shares of an amount
match: : money\b|\bvat\b|\bcents?\b|\bamounts?\b
words: \bmoney\b|\bprice\w*|\bamounts?\b|\bcents?\b|\bvat\b|\beuros?\b|€|\bpay\w*|\bbedrag\w*|\bprijs\w*|\bbtw\b|\bbetal\w*
status: proven
---
# Money in cents

## What must hold
Money is a whole number of cents. Rounding happens once, at a place the spec names. Parts of an amount always add up to the amount.

## Steps
1. Read text into cents without going through a fraction. 2. Calculate in cents. 3. Round half away from zero. 4. To divide: give every part
the rounded-down share, then hand out the cents that are left, one each, in a fixed order.

## Checks
- 1.10 and 2.20 are 330 cents; 10.00 in three is 334, 333, 333
- the parts add up for every amount and every number of parts
- −0.5 cent becomes −1, as 0.5 becomes 1

## Ask
- Where is it rounded, and which way is half a cent?
- When an amount is divided, who gets the cent that is left?
- Can it be zero, or below zero (a refund)?

## JavaScript
```js
const round = (x) => Math.sign(x) * Math.round(Math.abs(x))
const vat = (cents, percent) => round(cents * percent / 100)
const divide = (cents, parts) => {
  const share = Math.floor(cents / parts), left = cents - share * parts
  return Array.from({ length: parts }, (_, i) => share + (i < left ? 1 : 0))
}
```

## Test
```js test
CODE
equal(divide(1000, 3).join(), '334,333,333'); equal(vat(50, 21), 11); equal(round(-0.5), -1)
for (let c = -20; c < 50; c++) for (let p = 1; p < 8; p++) equal(divide(c, p).reduce((a, b) => a + b), c)
```
