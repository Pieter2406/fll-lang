# For a company that looks at FLL

What you want to know before you let it in: what it does on a computer, what it is built on, how it gets there without internet, and what you can count on.

## What the tools read, write and send

- **They send nothing.** No tool opens a connection: no account, no telemetry, no look for a newer version, no AI service. [`test_companies.py`](checker/test_companies.py) runs them on a machine without a network.
- **They call no AI.** `fll judge` and `fll law` write a question down for an AI that you choose, and read its answer from a file. Who works with FLL mostly does so with an AI that writes the specs: what that AI may see is
  between you and its maker.
- **They read** the files that you name; `fll ci`, `fll answers` and `fll rules` also the specs in the folders below. A few ask `git` for an older version of a spec (`--since`, `fll merge`, `fll history`, `fll live`). They never
  commit and never push.
- **They write** what you ask for with `-o`, or what the command is there for (`fll new`, `fll tidy`, `fll increments apply`, `fll setup`, `fll pack`, `fll dotnet`, `fll java`). Beside that:

| Where | What | Can it go? |
|---|---|---|
| `~/.cache/fll` (on Windows `%LOCALAPPDATA%\fll`) | what the checker found in a spec, so that the next command need not prove it again | always |
| the folder for temporary files | tests that `fll pack` made, and a file `fll-fault-….txt` when FLL itself has a fault | always |

- **They run** no code of yours, except what you put behind `--` in `fll play`, `fll pack` and `fll bug`: the program that connects your app to its tests.
- **A page that they make** (`fll page`, `fll view`, `fll map`, `fll board`) is one file that loads nothing from elsewhere. Your spec is in it, so it is as private as your spec.
- The website, with its game and explorer, is apart from all this. A spec that you open there stays in your browser.

## What it is built on

| For | You need | Licence |
|---|---|---|
| the command `fll` | Python 3.12 or newer, and [z3-solver](https://pypi.org/project/z3-solver/) 5.0 to 5.5, the prover of Microsoft Research. Nothing else | MIT |
| what `fll dotnet` makes | .NET 8 or newer; for its tests xunit and Microsoft.NET.Test.Sdk. No package of FLL | Apache 2.0, MIT |
| what `fll java` makes | Java 17 or newer; for its tests JUnit 6. No package of FLL | EPL 2.0 |
| [`quint/`](quint/README.md), only for promises in time | Node and Quint | Apache 2.0 |

FLL itself has the licence [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0). What it makes for you from your specs, the code of the contracts and the tests, is yours.

Your app never needs FLL to run, and the kept tests (`fll pack`) run without it. When you stop with FLL, your code, contracts and tests stay as they are, and a spec is a text that anybody can read.

## Without internet

On a computer that has internet, of the same kind:

```sh
pip wheel "fll-lang @ git+https://github.com/Pieter2406/fll-lang@main" -w wheels      # with a commit in place of `main` it is always the same version
```

Carry the folder `wheels` over, or put both files in your own package server. Then:

```sh
pip install --no-index --find-links wheels fll-lang
```

`fll guide` has the whole documentation in it, so nobody needs the website.

The tests that `fll dotnet` and `fll java` write run in your own test project, so they need what every test there needs: xunit from NuGet, or JUnit from Maven. FLL adds no other package.

## What you can count on

- **Old specs keep working** in every version 1.x: [what is promised](promised/README.md), and how each version is held to it.
- **What changed** in each version, and what it asks of you, stands in the [changelog](CHANGELOG.md).
- **Something is wrong:** [an issue on GitHub](https://github.com/Pieter2406/fll-lang/issues). One person makes FLL, and promises no deadline. A fault in security goes [another way](SECURITY.md), which only the owner can read.
- **What it cannot do** is said where it matters: at the end of `fll play`, in [the guide for an app](apptest/README.md) and in [the language, section 6](language-v0.4.md#6-still-open). In short: it proves the rules of a
  spec, and tries them on your code. It does not prove your code, and it knows nothing of speed, load or who can break in.

## Who changes what

A rule marked `mandatory` or `integrity` is changed [only by an owner](checker/README.md#owners), whom you name in `fll-owners.txt`. A name there and behind `--by` is what somebody typed: FLL knows no passwords. Let the
review of your repository hold people to it, such as `CODEOWNERS` on GitHub for the `.fll` files. Who approved an example, and when, stands in files beside the spec, so `git` keeps it for an auditor;
`fll history` tells what a rule said on a day, and `fll live` which specs were deployed then.
