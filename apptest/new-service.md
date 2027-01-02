# You begin a new service

From an empty folder to the second change. Two teams that had never seen FLL began like this without help, and what they looked for longest stands here. **You have a service already?** Then read
[that page](existing.md).

## 1. What to read, and what not

| Read | For |
|---|---|
| [the language](../language-v0.4.md), sections 1 to 3 | how a rule is written |
| [an example](../examples/docking.fll) | a whole spec |
| [.NET](../examples/bank/dotnet/README.md) or [Java](../examples/bank/java/README.md) | what is made for you, and what you write |

The rest is for when you need it. `fll guide` lists all of it, and prints it without a network. Does an AI write for you? Give it these three, and `fll setup` tells it the way of working.

## 2. The first version of the spec

```sh
fll new purchasing.fll         # a small spec that is right: change it into yours
fll check purchasing.fll       # right or wrong, a case that shows it, and often the line that is missing
fll read purchasing.fll        # in plain English, for who decides what the service does
```

Write the words first (`glossary`), then one action, and check. Then the next. An error is easier to find in one action than in ten.

- **Your callers get codes of your own?** The short forms have fixed ones: `by Finance` gives `forbidden`, `new Department id` gives `duplicate_department`, `known department` gives `unknown_department`. Do you want others,
  then leave the short form out and write the rule:

  ```
  glossary
    Finance is a Person: who decides about the money.
      since date
    Department: a part of the company that buys.
      budget money

  commands
    open_department(id Department, budget)
      requires actor is a Finance else not_allowed        [A1]
      refuses id is known as department_exists            [A2]
      then create Department id with budget               [A3]
  ```
- **Two reasons can hold at once, and callers see one?** Say which comes first, in a section [`refusals`](../language-v0.4.md#4-meaning).
- **Write down what must always be true** under `invariants`: "what is ordered never goes over the budget". This is where the checker finds what you did not think of.
- **What nobody decided yet** goes in `# Answers`, with `assumed:` before what you chose. `fll answers purchasing.fll` says whether each answer stands in a rule.

Is there a first version, then ask what you forgot: `fll unsaid --from start.fll purchasing.fll`, where `start.fll` holds only the words (`context`, `uses`, `glossary`). It asks the same few things about each action; skip what does not matter.

## 3. The project

| | |
|---|---|
| **.NET** | `fll dotnet purchasing.fll -o . --name Company` |
| **Java** | `fll java purchasing.fll -o . --name com.company` |
| **Another language** | `fll adapter purchasing.fll -o tests/adapter.py`, and your own project around it |

**The name is that of the whole, and the name in the spec comes behind it**: `--name Company` and `context Purchasing` make `Company.Purchasing`. A second spec later comes beside it in the same project.

It builds at once. You write two things:

1. **The code**, in the folder that the command names. The actions, the refusals and the events are there as types, so the compiler says what is not done yet.
2. **The class that connects it to the tests**: put a situation there, do one action, tell what is there then. Make your code so that the store, the clock and the numbers come from outside; then this class is short.

```sh
fll play purchasing.fll -- <the adapter>                 # which rules does the code keep? The README of your language has this line in full
fll pack purchasing.fll <folder> -- <the adapter>        # keep the tests beside the code. From then on dotnet test or mvn test plays them, without FLL
```

**A test fails: is it the code or the spec?** The tests put down everything that the spec allows. A situation that cannot be there, such as a department without a head, means that a guarantee is missing in the spec.

Break a rule in the code by hand once, and see that a test fails.

Paths and answers of your web interface are not in the spec. Test those yourself, or let the connecting class go in over HTTP: [an example in .NET](../examples/bank/dotnet/README.md#in-over-http).

## 4. The second change, and every one after it

What it does now is the spec. From here on a change is a **story**: a small file that says only what becomes different, so somebody can say yes to it.

```sh
cp purchasing.fll purchasing.next.fll                    # change this copy
fll new PART-1.fli purchasing.fll "goods can come in parts" --from purchasing.next.fll      # writes the story of it
fll gaps purchasing.fll PART-1.fli                       # what happens in the cases that are easily forgotten?
fll unsaid purchasing.fll PART-1.fli                     # what does it not speak of?
fll page purchasing.fll PART-1.fli -o PART-1.html        # one page for who says yes
fll increments apply purchasing.fll PART-1.fli -o purchasing.fll
```

Then make the contracts again (the command of step 3; what is yours stays), build what no longer compiles, play, and pack. Commit spec, story, code and tests together, and delete the copy.

- **The answers of a story stay in the story**, and their numbers go on from those of the spec: the spec ends with Q13, the story begins with Q14.
- **A guarantee that the change breaks on purpose** is changed in the same story. The checker names it, so nobody forgets it quietly.
- **`--by NAME` is asked for** when a rule of an owner changes: the name of who said yes, and one that stands in the file `fll-owners.txt`. FLL writes it down and cannot know whether it is true.

## 5. In your pipeline

`fll setup` writes the check of the specs (`fll ci`). Put the tests of the code beside it: `dotnet test`, `mvn test`, or the check that `fll pack` made.

## What it costs, and when not to

A team needed some minutes for what an AI reads, and then about as long for a story as for its code. It pays off where many rules say who may do what and when, and where amounts must add up. A service that mostly shows or passes on
data gets little from it.
