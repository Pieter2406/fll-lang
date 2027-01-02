# The bank in Java: one package for each spec

[Accounts](../accounts.fll) and [Payments](../payments.fll) as one Java project, in the way of domain-driven design: each spec is a bounded context, with a package and a contract of its own.
`fll java` made the contracts and the start of the tests from the specs. The code of the two contexts, about 300 lines, was written against them.

```sh
fll java accounts.fll payments.fll -o java --name bank     # in the folder of the specs; the name is a package, such as com.example.bank
```

| Folder | What is in it | Whose |
|---|---|---|
| `src/main/java/bank/accounts/contract/` | [one file](src/main/java/bank/accounts/contract/Accounts.java): the actions, the events, every reason to refuse with the rule behind it, a type for each id and each choice, and what another context may read | made from the spec |
| `src/main/java/bank/accounts/` | the code: [the aggregate](src/main/java/bank/accounts/Account.java) and [its front door](src/main/java/bank/accounts/AccountsModule.java) | yours |
| `src/main/java/bank/kernel/` | the few types that all contexts share | made |
| `src/test/java/bank/spec/` | connects the code to the tests of its spec, such as [AccountsSpec.java](src/test/java/bank/spec/AccountsSpec.java); and `RulesTest.java`, which `mvn test` runs | the files that end in `Spec.java` are yours to fill in; the rest is made |
| `src/test/packs/` | the tests of each context | made by `fll pack` |

**The contract holds names and types, never behaviour.** So the compiler sees when code and spec no longer fit: rename an action in the spec, run `fll java` again, and the build stops at each line
that used the old one. A new action stops it too: the actions and the events are sealed, so a `switch` over them without a `default` must know them all. What you wrote is never written over. What the
contract cannot say, the tests do.

## Does the code keep the rules?

```sh
cd java
mvn test                                                                             # says how to start the two lines below; all that the code needs is in target/spec.args
fll play ../accounts.fll -- java @target/spec.args Accounts                          # every rule, tried on the code
fll pack ../accounts.fll src/test/packs/Accounts -- java @target/spec.args Accounts  # keep these tests in the repository
```

From then on `mvn test` fails when a context breaks a rule, when its contract and its tests were made from two versions of the spec, and when a context looks inside another one: it may only use the
contracts of the contexts that its spec names under `uses`. It needs nothing but Java, and every test of the spec has its own line in your editor. What may be otherwise than the spec stands in
`known.json` of a pack, with why.

`fll play` and `fll pack` are for who changes the spec or connects a new action, and they need Python. What counts as right is written twice for that, in Python and in
[Java](src/test/java/bank/spec/Judge.java); the tests of FLL hold the two to the same words on thousands of right and wrong answers. The `gate.py` and `play.py` in a pack are the Python one.
`mvn test` does not use them.

With one small mistake at a time in the code of the two contexts (a rule forgotten, `<` for `<=`, an event not sent), these tests noticed 72 of 72. It is a small app. The same tests hold
[the bank in C#](../dotnet/README.md) to the same rules.

In a pipeline, `fll java … --check` says whether the contracts are still what the specs say.

Whether the two go right together is another question: [`fll flow`](../README.md).

## In your own app

- **Code that is there already:** let `-o` be a folder of its own, and give the empty project of a context a reference to yours ([you have a service and no spec](../../../apptest/existing.md)).
- **A story goes in the spec first,** because the contract is made from it: `fll increments apply`, this command again, and then build what no longer compiles.
- All that is below the package of a context belongs to it, in one module or in several, as long as the tests have them all on their classpath. Code beside the contexts, such as the one that starts
  the app, may use them all.
- Your own way to refuse stays: override `reason` in the spec class and say which exception is which reason. An app that answers with a result throws `Refused` there.
- **Numbers.** The contract has the settings of the spec with their numbers: `Accounts.Settings.OF_THE_SPEC`. Let the app start with those, and it can never have another one. Does it read them from a file of
  its own, then say in `runsWith` of the spec class what it reads: a test gives the app other numbers, so nothing else shows that one is wrong.
- What the app does not keep goes in `notKept`. It then counts as not shown, not as right.
- Give the store an empty database for each test, or a map, as here.
- Money is a `BigDecimal`, a moment a `LocalDateTime`, a day a `LocalDate`, and a number a `long`: a spec does not say how large it gets. What may be empty is an `Optional`.
- Events carry what the spec says. How they travel (a broker, an outbox, Spring's own events) is yours.
- **Gradle** finds the same folders; the `pom.xml` is only a start. There, `spec.args` stands in `build/classes/java/`.
- **Spring Modulith** takes this layout for its modules. Two kinds of `package-info.java`, which are yours, tell it the same: `@NamedInterface("contract")` on each package `contract`, and
  `@ApplicationModule(type = OPEN)` on `kernel`. Tried with version 2.2.

## What these tests do not see

- **Which refusal comes first** when a spec has no section `refusals` ([the language](../../../language-v0.4.md)). [Accounts](../accounts.fll) has one.
- **The numbers of your app**, until the spec class tells them (above).
- **What is only shown**: queries are not played.
- **The form of your interface**: paths, names in JSON, 404 or 409. Let the spec class go in over HTTP and the front door is tested as well, but not how it looks: start your service
  once on a free port, give each test an empty store of its own, and send each action with the `HttpClient` of Java.
- **What your app can do beside the spec**, until `doors` of the spec class tells it: every route of your router, or every public method of the front door as in
  [AccountsSpec.java](src/test/java/bank/spec/AccountsSpec.java), each with the action or query that it is. `mvn test` then fails on one that no rule speaks of.

The tests put down everything that a spec allows. One with a situation that your code cannot hold, such as days without a deputy, means that the spec lacks a guarantee.

Made for Java 21; `--release 17` for an older one. This example itself needs 21, for its `switch`.
