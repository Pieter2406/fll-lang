# Very many specs

For a company with more specs than a person or an AI can read: rules of the whole company, of a domain and of one app, in one folder in git.
Every command here works on a folder of `.fll` files. What nobody can read from the rules themselves stands in small data files next to the specs,
in the same repository, so a pull request shows a change to them as well. `fll ci` checks them with the rest.

## Which files is a story about?

```sh
fll rules index specs -o rules.db          # once per change of the specs, in the pipeline
fll rules pick rules.db story.md -o pick.md    # an AI answers with names of files
fll rules build specs story.md shop.fll -o build.md   # what the builder reads
```

While the index of all files is short enough to read, `pick` shows all of it. When it is not (over about 50,000 tokens), a script ranks the files by the words of the
story, once over their names and once over their whole text, and shows the best ten, every file of those apps and every file with a related rule. It
says that there are more, and the AI answers `MISSING` when what it looks for is not there. Tried on 20 stories of which we knew the files, among 2,558
files (100 of ours, the others made from descriptions of public interfaces): all files were there in 20 of 20, in about 30,000 tokens. The number ten was chosen on those same stories.

## Relations between rules

The checker sees which rule uses which word. That a command of one app is the answer to an event of another, it cannot see. Write that in `shop.meta.json` beside `shop.fll`:

```json
{"relations": [
  {"from": "put", "kind": "reacts to", "to": "Till.pay", "why": "a paid box goes on the shelf"}
]}
```

`from` is a name in this spec, `to` is `Context.name`. The kinds are `reacts to`, `exception to`, `carries out` and `replaces`. `fll rules relations specs` fails when one of the
two ends is gone. `--missing` lists what looks like a relation and is not written down: a remark that names another spec, an event of another app. `fll rules uses` shows
relations from both sides, and the brief of a builder holds the related rules with their text.

## Rules for the whole company: when, and who

An obligation that other specs take over binds them all, and goes along with every story. Two labels beside the spec that it stands in change that:

```json
{"shared": {"KEEP": {"when": ["keeps personal data"], "by": "release check"}}}
```

`when` are facts that must all be so (`not …` too). `by` is `builder`, `platform` or `release check`: only the first kind goes to who builds. Each app states its facts in the file beside its
spec, or beside its folder for all specs in it: `{"app": {"keeps personal data": true}}`. Nothing is lost by forgetting: without a label a rule goes along, and when an app does not state a
fact, the rule goes along and says so. `fll rules shared specs Shop` shows who handles what.

## Services that act on each other's events

`fll check` proves one spec. Two that are each right can go wrong together: one service takes money from an account, the other account is closed before the money arrives, and it is gone.

```sh
fll flow --start Payments.request accounts.fll payments.fll -o pay.flow.json   # the start of a flow, to finish
fll flow pay.flow.json                                                         # which steps lead to something that may not be?
```

A flow says who acts on which event, and what must be so once nothing is under way any more. `fll flow` tries every order, with other people's actions and repeated messages in between, and shows
the shortest steps to a mistake. It tries and does not prove. [A small bank](../examples/bank/README.md) shows it, with every part of the file.

## What did a rule say on a day?

```sh
fll history specs Shop.B1                      # every version: the text, from when until when, which change
fll history specs Shop.B1 --on 2026-12-24
fll history specs --find label dutch           # also in what is gone
fll history specs -o history.db                # for a large repository; run it again and it reads only what is new
```

It is made from git and can be made again at any time. A version counts from the moment it came in the branch that you are on.

## Which spec was live?

The deployment itself writes a line, and git keeps it:

```sh
fll live record specs shop                     # refuses specs that are not committed
fll live at specs shop 2026-12-24 B1           # what was live then, and what B1 said in it
fll live check specs                           # does every line match git, and is none gone or changed?
```

The fingerprint is over every spec of the app and every spec it builds on, as `sha256sum` counts, so anybody can work it out. The limits: nothing is signed or kept outside, so it
does not convince somebody who does not trust who may write in the repository; and it says which spec was live, not that the code did what the spec says. The tests of the app show that ([`fll pack`](../apptest/README.md)).

## Is a law carried out?

Put the articles in the folder as data, `CODE.law.json`: `{"title": …, "version": …, "source": …, "for": ["shop"], "articles": {"3.1": {"text": …}}}`. Then:

```sh
fll law ask specs CODE shop -o ask.md          # an AI says which rules carry out which article, and what no rule says
fll law propose specs CODE shop answer.txt --ai MODEL
fll law approve specs CODE shop 3.1 --by ann   # only what a person approved counts
fll law show specs CODE
```

| Level of an article | What it means |
|---|---|
| not looked at | nobody approved anything for it |
| not in the spec | a person saw that no rule says it |
| does not apply | with the reason |
| in the spec | a rule says it, and nothing proves or tests that rule |
| proved or tested | the checker proves it of every action, or an approved example shows it |
| live | and the spec that was deployed last says the same |

An article is as far as the weakest rule that carries it out, and `partly` when something is open. When the article, the rule or a limit in it changes, the approval is void and it says `look again`.
It is no legal advice. Give the AI all specs of the app: on our first trial it called seven points open that stood in another spec of the same app.

## Not there

Log lines of an app do not say which rule decided them. An index (`rules.db`) is made anew each time, about 7 seconds for 100 specs.
