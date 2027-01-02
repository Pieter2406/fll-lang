# A small bank: two specs that must go right together

[accounts.fll](accounts.fll) says what may happen to an account. [payments.fll](payments.fll) says who may pay what. `fll check` proves both of them: no account below its limit, no large payment
without a second pair of eyes. They only meet through events: Payments sends `payment.approved`, and Accounts moves the money. Each rule holds, and money can still get lost.

## Money that disappears

In [two-steps.json](two-steps.json) Accounts takes the money from one account, and then puts it on the other one: two actions, as two services would do it.

```sh
fll flow two-steps.json
```

```
✗ two-steps.json: each spec keeps its own rules, and together it goes wrong.

  1. eve does “request” in Payments (id p1, source A, target B, amount 4000).
  2. On Payments.payment.approved: “debit” in Accounts (id p1 out, account A, amount 4000).
  3. Meanwhile clerk does “close” in Accounts (account B).
  4. On Accounts.account.debited: “credit” in Accounts (id p1 in, account B, amount 4000).
     Accounts refuses it: is closed. The flow does not say what happens then.
```

Giving the money back when that is refused looks like the answer, and with one thing in between it is. With two it is not: somebody closes the first account too.
In [pay.flow.json](pay.flow.json) one action of Accounts, `transfer`, does both steps. What one action does is done whole or not at all, and no order goes wrong any more.

Both specs are built [in C#](dotnet/README.md) and [in Java](java/README.md) as well, with a contract made from each.

## The file of a flow

```json
{"specs": ["accounts.fll", "payments.fll"],
 "given": {"Accounts": {"Account": {"A": {"holder": "eve", "balance": 4000, "overdraft": 0, "status": "open"}}}},
 "start": {"do": "Payments.request", "by": "eve", "with": {"id": "p1", "source": "A", "target": "B", "amount": 4000}},
 "reacts": [{"on": "Payments.payment.approved", "do": "Accounts.transfer",
             "with": {"id": "new move", "source": "event.source", "target": "event.target", "amount": "event.amount"},
             "if refused": {"duplicate_entry": "done", "else": {"do": "Payments.fail", "with": {"payment": "start.id", "why": "reason"}}}}],
 "at the end": [{"same": {"Accounts": "Account.balance"}}, {"Payments": "no Payment p: p.status is approved"}]}
```

| Part | What it says |
|---|---|
| `specs` | the files, seen from this one |
| `given` | what is there before. The rules of each spec must hold in it |
| `start` | what sets it off. A list for several at once, such as two payments from one account |
| `reacts` | who does what `on` an event. `on` may be an action too, for a spec that calls another one and goes on with the answer |
| `with` | `event.amount` is what the event carries, `start.source` what the start was sent, `reason` why it was refused, `new move` a name that belongs to this start. Anything else is the value itself |
| `if refused` | another action, `"again"` (tried later) or `"done"` (nothing more is needed). One for all reasons, or one for each, with `else` for the rest |
| `at the end` | what must be so when nothing is under way any more: sentences as under `invariants`, which may call a thing by its name (`p1.status is settled`). `same`: together as much as before, over as many specs as you name |
| `others` | what other people may do meanwhile. Without it, every action that is not one of the flow itself |
| `settings`, `lists`, `functions`, `now`, `flow` | `{"Payments.large_from": 1000}` and so on, where the value of the spec is not the one you want; a moment; a name for the flow |

`fll flow --start Payments.request accounts.fll payments.fll -o pay.flow.json` writes the start of such a file. The reactions come from the relations beside the specs
([accounts.meta.json](accounts.meta.json)). When the name ends in `.flow.json`, `fll ci` plays it with the rest.

## What it tries, and what it does not see

It plays the rules of the specs, in every order that the messages can come in. First with nothing in between, then with one thing, then with two: what somebody else does, or a message that is
delivered a second time. `--between 3` goes further. So the first thing that it finds is a short one.

**It is no proof.** It knows the few things in the file, and tries a few values for what other people do. Time stands still. No message is lost for good, and each spec sees the newest of what it
reads in another one, where a real service may still hold an older copy.
