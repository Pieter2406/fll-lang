# You have a service and no spec

FLL fits on software that is there already. You don't write a spec of everything, and nothing in the service has to be rebuilt: take one part, write down what it does **today**, connect it, and from
then on change that part by stories. The rest stays as it is, without a spec.

**Nothing there yet?** Then [a new service](new-service.md) is your page.

Two teams did this without help, on a small service in C# and a new one in Java. What held them up is why this page is here.

## 1. Take one part

The part that changes most, or where a mistake costs most: one area with 5 to 10 actions. An action changes something and can say no (`submit`, `approve`). What only shows something comes later, as a query.

```sh
fll new claims.fll        # a small spec to start from, beside the code: spec/claims.fll
fll setup                 # the check for your pipeline, and the way of working for your AI
```

Let an AI write it that has read `fll guide language`, with the code beside it. Somebody who knows the part answers its questions.

## 2. Write what it does today, also what looks wrong

For each action, in the order of the code: who may do it, every way in which it says no, what changes, what it sends.

- **Give a reason the name that your callers get.** `unknown_policy` in the spec and in the interface is one thing less to translate. `known policy` and `new Claim id` give `unknown_policy` and `duplicate_claim`. Your
  service says something else there? Then write that rule out yourself, or name the word in the adapter.
- **Say which refusal comes first** when your callers see only one: the section [`refusals`](../language-v0.4.md#4-meaning), in the order of the code. Without it every reason that holds is right.
- **Give each number a name** under `settings`, and let the app tell what it runs with (`settings` in [the adapter](README.md)). The tests use numbers of their own, so they do not see that the app has another one.
- **Write down what must always be true**: "a claim never pays more than its policy". Here the work pays off first: what the checker can break, your service can do too. Ask whether somebody meant that.
- **Each thing that surprises you** goes in the `# Answers` of the spec: the question, what the code does today, and `assumed:` when nobody could say that it is right. Don't mend it here. First the spec says what is;
  a change is a story, later.

```sh
fll check claims.fll      # right or wrong, and a case that shows it
fll read claims.fll       # in plain English: is this what the service does?
```

## 3. Connect the service

The adapter is a small program that puts a situation in your service, does one action, and tells what is there then. It is the only thing that you write for FLL.

- **Go in where your callers go in**, when you can: over HTTP with a server in the test itself, and a database that is empty for each test. Then the front door is tested too.
- **A situation must be put there without the actions that lead to it.** Often that needs one small opening in the code: a way to fill the store, and the clock and the numbers from outside.
- **Another language:** `fll adapter claims.fll -o adapter.py`, which reaches your service over HTTP. [What an adapter says](README.md).
- **.NET:** `fll dotnet claims.fll -o spec/dotnet --name Claims`. **Java:** `fll java claims.fll -o spec/java --name com.example.claims`. They lay out a small solution of its own, so put it in **a folder of its own** and not
  over yours. The empty project for your code (`src/Claims`) then holds nothing but a reference to your real project. Use its contract inside your service only when you want to.

```sh
fll play claims.fll -- <what starts the adapter>
```

A test that fails is a question: does the spec say it wrong, or does the service? For a service that runs for years it is mostly the spec. **The tests put down everything that your spec allows.** A situation
that cannot be there, such as days without a deputy, means that a guarantee is missing: write it, and it is proved as well.

## 4. Keep it

```sh
fll pack claims.fll tests/spec -- <what starts the adapter>      # a check that needs no FLL
```

Put that check in your pipeline, beside `fll ci`. `fll setup` writes only `fll ci`, which looks at the specs: it cannot know how your app is started. Break a rule in the code by hand once, and see that it stops you.

## 5. Change something

Every change of what this part does is now a story. The order matters, and it is another one with a contract:

| With `fll adapter` | With `fll dotnet` or `fll java` |
|---|---|
| 1. change a copy of the spec, `fll new ONE.fli claims.fll "…" --from claims.next.fll` writes the story of it; then `fll gaps`, `fll unsaid`, and a person says yes | 1. the same |
| 2. `fll story claims.fll ONE.fli -o out`: what to build, and its tests | 2. `fll increments apply claims.fll ONE.fli -o claims.fll`: the contract is made from the spec, so the story goes in first |
| 3. build, and `fll play claims.fll out/tests.json -- …` | 3. `fll dotnet …` or `fll java …` again. What does not compile now is what to build |
| 4. `fll increments apply claims.fll ONE.fli -o claims.fll` | 4. build, and `fll play claims.fll -- …` |
| 5. `fll pack` again, and commit it all together | 5. the same |

## What this does not show

- **What is only shown**: a query is text in FLL and is not played. An amount that matters goes in the state or in what is sent, or gets a test of your own.
- **The form of your interface**: paths, names in JSON, 404 or 409. That stays in your own tests.
- **Data from before a rule.** A new rule is proved for what happens from now on. Which old rows break it is a question for your database.
- **Speed, load and who can break in.**

Of the part without a spec nothing is said. Write the next part when it changes.
