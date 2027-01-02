# What changed

The version is that of the tools. The notation is [v0.4](language-v0.4.md). Versions 0.7 to 1.0 ask for no change in your specs; 0.6 asked for one, its first point.

## 1.0.0

The first version with a promise: a spec that is right now stays right in every version 1.x. Four teams of AI developers that had never seen FLL put it to work with only these pages, on a service that was
there already and on a new one, in C# and in Java. What held them up is mended here.

- **Change a copy of the spec, and the story is written for you.** `fll new ONE.fli app.fll "…" --from app.next.fll` writes the story between the two, each change in its smallest form. Until now a change of
  one word in a long line had to be typed as the whole old line and the whole new one. A story may also change a rule that makes a thing with a name of several words (`create Library card id …`).
- **A path that no rule speaks of, on .NET and Java too.** The class that connects your app to its spec can tell all that the app can do (`Doors`, `doors`), from its routes. `dotnet test` and `mvn test` then
  fail on a new path until a story speaks of it, or you say why it stands apart. [How to go in over HTTP](examples/bank/dotnet/README.md#in-over-http). Run `fll dotnet` or `fll java` again to get it.
- **`fll guide new`**: [a new service](apptest/new-service.md), from an empty folder to its second change, on .NET, Java or another language.
- **Messages that name the cause.** A new thing that does not get a field: `fll check` says to fill it in, and no longer to refuse the action. An app that cannot hold what a test puts there: `fll play` and
  `fll pack` say what can be behind it, the app first and then a guarantee that the spec lacks, once and with a day written as a day. An adapter that stops: both ends of what it wrote, for .NET says it first and Python last. A wrong name in
  `# Answers`: what was meant.
- **Which refusal comes first.** A new section `refusals` in a spec lists the reasons in the order in which they are told when more than one holds. The tests of `fll play` and `fll pack` then hold an app
  that gives one reason to that order. Until now an app could tell callers another reason than before, and every test still passed.
  A test shows every two reasons of an action that can hold at once. A story that changes the order says so in `fll read`, `fll gaps`, `fll story` and `fll same`.
  A story that adds a reason gives it its place, `add to refusals: too_late before closed`, so two such stories go together in `fll merge`.
- **A wrong number in the app is seen.** A test gives the app numbers of its own, so an app that still had 5000 where the spec says 2500 passed them all. An adapter can tell the numbers that the app starts
  with (`settings`), and a contract of `fll dotnet` or `fll java` has the numbers of the spec in it. What is not told is said to be unknown.
  The tests that `fll story` writes hold the app to the numbers of the story.
- **A story can change a query:** `set board.gives to "…", was "…"`. `fll increments gate` no longer says yes to a story that cannot be applied. A change of a text over more lines keeps the comments
  below it, such as the Answers block.
- **`fll gaps` shows the rare cases too.** "At most 10 % more than was approved" or "60 days late" came up in none of its samples, so the one thing that a story was about was not shown. The solver looks for
  such a case now: how each new action is let through, with and without each `when`, how each new refusal comes about, and where an action does something else than before.
- **You have a service and no spec:** [how to begin](apptest/existing.md), also as `fll guide existing`, with the order of work after that. The guides for .NET and Java say what their tests do not see.
- **For a company:** [what the tools read, write and send](companies.md) (they send nothing), what they are built on, and how to install them without internet. [How to report a fault in security](SECURITY.md).
- **Old specs keep working.** From 1.0 on a spec that is right stays right in every later 1.x. [The promise](promised/README.md) is tried on specs of 0.12 before every version.
- **A page of `fll view` and `fll map` loads nothing any more.** They took their letters from Google, which told Google who opened one. They have the letters of your own computer now.
- **Both sides of "must be 0".** For a rule such as `refuses account.balance ≠ 0` the tests try less and more. An app that only looked for less was not always noticed. Run `fll pack --all` to get them.
- **The kits fit beside an app's own names.** A class `Refused` of your own no longer breaks the C# that `fll dotnet` makes. A remark or an answer in a spec no longer makes its contract and its tests
  outdated. Both kits begin with a `.gitignore`, and a kept check leaves no `__pycache__`. Run `fll dotnet` or `fll java`, and then `fll pack`, once after this update.
- **The whole message is shown** when the program behind `--` does not start. `# Answers` may have something behind it and may point to a word or a function of the glossary. `r counts means …` and
  `known` in a query get a hint that says how it is written.
- **A rule that is tested is called tested.** `fll play` and `fll pack` said "no test" of a rule when a list of people was named by another rule only, when it says what is taken if nothing is sent, and
  when no other rule tells what kind of thing an input is. For such an action they made no fuller tests either: run `fll pack` again to get them. And they begin with a spec without mistakes now.
- **A story no longer takes your answers away.** A story that retired the last item of a spec also removed the comment below it, such as the whole `# Answers` block, and nothing said so. A comment that
  stands below an item and not further in now stays, also in the middle of a spec. What a story adds comes above that block.
- **Specs as a .NET solution: `fll dotnet`.** Each spec becomes a contract in C#: actions, events, reasons to refuse, a type for every id. Code that no longer fits the spec does not compile, and
  `dotnet test` tells when a service breaks a rule or looks inside another one. [The bank in C#](examples/bank/dotnet/README.md) is a whole example.
- **`dotnet test` needs no Python any more, and `mvn test` needs none either.** What `fll dotnet` and `fll java` make judges the kept tests in C# and in Java, and each of them has its own line in your
  editor. Run `fll dotnet` again to get it. The tests of FLL hold both judges to the one in Python.
- **Specs as a Java project: `fll java`.** What `fll dotnet` does for .NET: each spec becomes a contract in Java, an action that the spec gets does not compile until the code knows it, and `mvn test` tells
  when a service breaks a rule or looks inside another one. [The bank in Java](examples/bank/java/README.md) is a whole example. It works with Gradle and beside Spring Modulith, too.
- **More tests for an action that makes something on its own,** such as the second line of a transfer. `fll play` and `fll pack` made no fuller situations for it, so an app that let money go out of a
  blocked account was not noticed. Run `fll pack` again to get them.

## 0.12.0

For who never saw FLL before, and for people who approve together. No command ends with another number than before, except a release check
that can play nothing, and `fll merge` when approvals do not go together.

- **A release check that can play nothing stops the release.** `fll pack` made one for an app whose adapter was not filled in yet, and it said at every release that all was well. Now nothing is
  written then, and a check of before stops. Run `fll pack` again to get the newer one.
- **Two people approve examples on two branches, and `fll merge` keeps what both said.** What the other side approved had to be approved again. Now every yes and every no stays; a yes and a no on the
  same example waits again and is named, and what was approved is tried on the spec of both together, also when only one side said something and the other one changed the spec.
- **Do several services go right together? `fll flow`.** Each spec is right by itself, and one acts on what another one sends. It tries every order, with other people's actions and repeated messages in
  between, and shows the steps that lose something. [A small bank](examples/bank/README.md) loses 40 euro that way, and a second version does not. It tries and does not prove.
- Who knows other languages gets a way out for eleven more mistakes: `//`, `+=`, `is unique`, `sum(…)`, quotes around a choice, a statement with its id behind it or as a sentence, a person with fields, …
- `fll guide language | head` ends quietly, and on Windows what `fll` prints to a file or a pipe is always UTF-8.
- `fll check .` points to `fll ci .`, and a file name that is almost right gets the name that is there.
- After an update of FLL, `fll setup` raises the version in the pipeline that it wrote itself. Whatever else you changed in that file stays.

## 0.11.0

For a large app, and for a company with more specs than anybody can read. No command ends with another number than
before, except that `fll ci` and `fll answers` call fewer things a mistake, as told below.

For very many specs. All of it is explained in [Very many specs](checker/scale.md). What you have today works as before, but an index that `fll rules index` made is to be made again.

- **The files of a story among thousands.** `fll rules pick` shows the best files when the index of all is too long to read, with the rest of those apps and the files that are related.
- **Relations between rules of different specs,** in a small file beside the spec. `fll rules relations` and `fll ci` fail when one of the two ends is gone, and a builder sees the related rules.
- **Shared rules say when they apply and who handles them.** Only what is for the builder goes along with a story.
- **What did a rule say on that day? `fll history`.** Every version of every rule, from git, with the change that brought it. Search works in what is gone, too.
- **Which specs were live then? `fll live`.** A deployment writes down the fingerprint of its specs; later you ask for a day, and see what a rule said in what was live.
- **Is a law carried out? `fll law`.** Article by article: an AI proposes which rules do, a person approves, and another text of the article or the rule asks to look again.

Tried on a real app with a large spec:

- **A story on a large spec is looked through three to four times faster.** On a real spec with 118 actions, `fll gaps` took 14 minutes for a story of one field and one action, and takes 4 now, with the
  same answer to the letter. What stands there in the same words before and after the story is no longer asked of the solver, and a limit is only looked at again when its things changed.
- **What is proved once is not proved again by the next command.** `fll gaps`, `unsaid`, `page`, `story` and `same` take what an earlier command proved of the same spec, as long as not a letter of it, of
  the specs it builds on and of the tools is another one. It lies in `~/.cache/fll` (`XDG_CACHE_HOME`), 50 specs at most, and may be thrown away at any time. `fll check` and `fll ci` prove every time.
- Questions in `# Answers` may be numbered on from one spec or story into the next. `fll ci` and `fll answers` called every number that stands in another file missing; now only one that stands nowhere,
  once, and in short: `Q171 to Q179`.
- An answer that led to a rule which a later story took away is no mistake any more. `fll answers` says which story took it away, also when it went with its action
  or when that story was taken back.
- A story that is in the spec already is told as such, by `fll gaps`, `unsaid`, `page`, `story`, `read` and `fll increments apply`. They said to write a newer number in it. Without a
  history beside the spec, the words tell it, also in `fll ci`, when all that the story brings stands there word for word. When some of it has other words, `fll ci` says that it is not sure, and what
  the two reasons can be.
- `fll ci` says once what holds for many stories, with their number, and what to do about it. On the same app that is 30 lines instead of 520.
- `fll gaps` shows the new action first, and names an action that is only built again in one line (`--all` shows its cases).

## 0.10.0

For a team that works on the same specs at the same time: bring two branches together, connect your own app to the tests, follow what changed, and approve examples, each with one command and in
plain words. One number to end with changed: `fll play` ends with 1 when it could play nothing.

- **Two people, one spec: `fll merge`.** When two branches each brought a story into a spec, git always stopped on its history, and nothing proved the two together. Now one command applies the
  stories of both, and keeps the result only when their order makes no difference and the checker finds no new mistake. A spec that builds on another one is checked with that one as the merge makes it, and remarks stay. `fll merge --with main` says it before you merge.
- **Connect your app to its tests: `fll adapter`.** The program between your app and the tests of its spec had to be written from nothing, and the guide named examples that are not in the install.
  Now `fll adapter app.fll -o adapter.py` (or `.mjs`) writes it as far as the spec tells it, and you fill in what is yours, one function after the other.
- `fll play` ended with 0 when not one test could be played. Now it says so and ends with 1.
- **What changed since: `fll read --since v1.2`.** In plain English, what every spec of a repository now says otherwise than in an older version, branch or commit: for release notes, and for who was
  away. It names the stories that brought it, and says when something was changed without a story.
- **Examples to approve in plain words.** An example was 80 lines of data, and approving one was editing that file. `fll examples show` tells what is there, what is asked and what comes out;
  `fll examples approve app.fll book-3` and `reject` say what you think of it. `fll examples approve` without a name no longer approves what you rejected,
  and as long as the spec still says what you rejected, `fll ci` tells it.
- `fll play` broke on a spec in which people have something of their own (`Employee is a Person` with fields). Now it makes its situations of them too.
- `fll optimize` tells in plain words what could be shorter, with an example that can be read, and no longer says that a rule written once for two actions stands there twice.
- The cases of a story (`fll gaps`, `fll page`) say "7 days" and no longer "10080 minutes", and call an input `b Booking` the booking.
- A judgment (`fll judge`) is asked again when a rule that another spec hands down was changed there. Until now it stayed.

## 0.9.0

For a team that starts with FLL today: what is installed tells all there is to know, one command sets up the repository, and what nothing can prove gets a judge. Nothing that you run today
works otherwise, but for `judge.py prompt` and `judge.py record`, which became `fll judge`.

- **All there is to read comes with the install: `fll guide`.** The language, stories, how an app is built and tested, and a whole example, of your version and without a network. Give
  `fll guide language` to the AI that writes your specs. Until now the tools named files that only the repository has, and `fll rules build` did not work at all after `pip install`.
- **`fll check` finds the steps to a mistake more often**: for 21 of 25 guarantees that failed when a rule was taken out, where it was 13. It also shows them with times close together, and no
  longer says that "no rule says" a period that a rule does fill in. The example on the front page was one that it did not find; now a test holds that page to what the tool says.
- **A large spec is checked in a third of the time.** From 40 actions on the proofs are made in four processes side by side: 118 actions take 43 seconds instead of 117 on a computer with four
  processors. The verdicts are the same (which rules a proof names beside its own may differ), and smaller specs are checked as they were.
- **Set up in one command: `fll setup`.** It writes a check for your pipeline (GitHub or GitLab), held to the version that you have, and a piece in `AGENTS.md` that tells the AI that works in
  your repository how to keep to the specs. What you wrote there stays, and a second time only its own piece is renewed. `fll setup --look` shows it first.
- **The rules in plain words get a judge: `fll judge`.** It writes the question for an AI that did not write the spec, checks the answer and keeps it: only what is new or changed is asked, each
  judgment names a rule as its ground, and an answer about an older text is not taken. When a rule, word or action comes or goes, each
  judgment is asked again: a new action may break what was fine. `fll judge app.fll --decide X1 yes "why" --by ann` keeps what a person decides.
  `judge.py prompt` and `judge.py record` are gone.
- `fll story -o`, `fll toggles -o`, `fll play` and `fll pack` no longer leave half a file when they are stopped halfway: what was there stays until all of the new is ready.
- **What a newcomer writes wrong gets the line as it must be**: `limit = 14`, `note text optional`, `open/paid`, `price amount`, `if … then …` in a guarantee, a guarantee without its rank.
  `moment | none` was taken without a word, as a choice of two words; now `fll check` says to write `optional moment`.

## 0.8.0

Ready for the daily work and the release pipeline of a team: one command for a whole repository, numbers to end with that a pipeline may trust, nothing that you wrote gets lost, and
"not sure" is said before "fine". Look at your pipeline once: the number that some commands end with changed, as told below. And run `fll pack` once.

- **One command for a whole repository: `fll ci`.** It checks every spec from a folder down, with the examples that a person approved and its answers, and tries each story that is not in its
  spec yet: does it still fit, and is the spec right after it? It ends once, for a pipeline, and a folder without a spec is no good end. `--json` gives the same as data. ([more](checker/README.md))
- **No tick for something old or unread.** What an AI judged of a sentence counts only while that sentence, and what it cites, is the same text: after a change `fll check` says "judge it again".
  Examples with `Approved` in place of `approved` were left out without a word; now that is a mistake, and so is a damaged file of examples, history or judgments.
- **Only versions of the solver that were tried.** `pip install` also took older ones, which can be two to three times slower. Now it takes 5.0 up to 5.5, which were all found to give the same answers.
- **`fll page` keeps what you typed, also when the page is loaded again at once.** One time in six the last words were gone then, and now and then a new tab showed an empty page. What you say is now
  kept in three places, and the newest counts.
- **A command never writes over your own work.** `fll read app.fll -o app.fll` put the page in the place of the spec, and `-o ONE.fli` took a story away. Now a page or text never goes where a spec, a
  story or what stands beside a spec is, nor over a file that the command reads. `fll increments apply … --dry-run` applied the story all the same: now a word that it does not know stops it. And when
  two stories are applied to one spec at the same time, both are in it.
- **Nothing that you wrote gets lost.** A full disk, or a stop halfway, left half a spec, half a history or half the approved examples. Now a file is written again whole or not at all.
- **`fll examples gen` keeps what a person said.** Run again, it threw away every example that was approved or rejected. Now only the ones that nobody looked at are made again.
- **`fll increments apply` writes in the spec only what fits.** A story on an older version of the spec goes in when it gets along with each story that came since, which the history tells;
  before, there was a warning and it went in all the same. And a story after which the spec is wrong is refused. With `-o next.fll` you can still look at the result, and `--anyway` does it regardless.
- **The same spec gives the same answer on a slow and a fast computer.** The checker used to give up on a hard question after some seconds, so a busy pipeline could fail to prove what a laptop
  proved. Now it gives up after an amount of work that it counts. A clock stands far behind that, and when it was the clock, `fll check` says that this computer was too slow.
- **What was not proved is said first.** When `fll check` finds no mistake and cannot decide something either, its first line begins with `?` and says how many things that are. Before, there was
  a tick above them and they stood under "Worth a look, not wrong". With `--strict` it ends with 1 then, for a pipeline that wants everything proved.
- **No command breaks down on you.** A file that is not there, a folder, a file that is no text, a place that cannot be written, a wrong command: each gets one line that says what is wrong.
  Before, nine commands answered with a page of Python. A fault in FLL itself is called that, says that nothing was decided, and puts what is needed to mend it in a file.
- **The number that a command ends with means the same everywhere**: 0 nothing wrong, 1 something to mend or to decide in what you wrote, 2 the command could not do its work. Before, 1 was
  all of that, so a pipeline could not tell a wrong spec from a wrong path. Changed by this: a missing file ends with 2, not 1; `fll same` ends with 1, not 2, when a person must read words;
  `fll examples check` and `fll optimize` now end with 1 when something is wrong. Mistakes of this sort are told on standard error. Run `fll pack` once to get the new `gate.py` and `play.py`.
- **`fll check` names the line that is missing.** When a guarantee is not proved only because nothing in the spec says that the case can never come about, it gives that statement, ready to
  paste, and says which rules must weigh more with it. Before, it always advised a new refusal. When it finds no such line it says that both can be. ([more](checker/README.md))
- **A thing can belong to the person who makes it.** `create Hold id with member = actor` in an action `by Member` failed with "raise their rank" on something that has no rank. Who may do an
  action now weighs as much as `new` and `known`, so every guarantee may lean on it.
- **A rule in the words of another language gets the whole rule back.** `then delete loan`, `then loan.count += 1`, `if …, …`, `count(Loan l: …)`, `status = open`: the message now says how
  that, or the part of it that is wrong, is written in FLL. Before, it only said which signs could have stood there. ([more](checker/README.md))
- **A story can say what the product does not do, on purpose**: `add axiom N1 business Not: a Hold never ends by itself. about Hold`. `fll read` gives these a chapter of their own, `fll unsaid`
  and `fll page` name the ones a new story touches, and `fll bug` shows them when nobody ever said what must happen. So "we chose not to" no longer looks like "we forgot".
- **What an app can do and no spec speaks of.** The adapter of an app can now tell its `doors`: every route or function that somebody can use. `fll play` names those that no rule speaks of,
  and `fll pack` and the release check stop at one. Without `doors` nothing changes, but `fll play` then says that this is not known. Run `fll pack` once to get the new `gate.py` and `play.py`.
  ([more](apptest/README.md#can-the-app-do-more-than-the-spec-says))
- **`fll read` says first when a spec or a story is not right yet.** It wrote out a rule with an unknown word as if nothing was wrong. And when a spec was wrong before the story already, `fll gaps`,
  `fll story` and `fll unsaid` now say so in one line, with the command that explains it.
- **`fll check` shows the steps that lead to a mistake.** The case that a proof gives can be one that never comes about. The checker now also plays the app from its first day on, and when that goes wrong
  it lists what somebody does, step by step. When it finds no such steps it says so, and that this proves nothing. ([more](checker/README.md))
- **`fll bug app.fll bug.json` sorts out what went wrong in an app**: the app breaks the spec, the spec says something else than was wanted, nobody ever said it, or it went wrong
  before this. It names the rules that decide the case and whether a person ever decided them, asks the app itself when you give its adapter, and keeps the case as a test.
  `--start ACTION` writes a case to fill in. ([more](apptest/README.md#something-went-wrong))
- **A mended bug stays mended**: with `fll bug … -o tests/spec/bugs/one.json` the case stands beside the tests of `fll pack`, and the release check plays it too. Nothing in `known.json`
  lets it come back, and `fll pack` stops when a new story turns such a case round. Run `fll pack` once to get the new `gate.py`.
- **`fll unsaid` and `fll page` start with the five questions that matter most** when a story has more than fifteen. On earlier stories such questions told something missing 19 times of 20,
  in the old order 14 of 20. The others are still there. With `--json` each question now also says of which `sort` it is.
- **FLL next to Spec Kit, OpenSpec, BMAD and Kiro**: how they work, what FLL took over and what comes next. ([frameworks.md](frameworks.md))
- **`fll board app.fll *.fli -o board.html`**: a board and a story map for who plans a product. It says in plain words what each story changes, which stories need each other or clash,
  what is ready to build and what is built. You approve, drag and cut slices on the page, export the plan as one file, and give it back with `--plan` when there are new stories.
- `fll toggles -o` never writes over the spec or a story, and says so when the folder is not there. A guarantee to look at before a switch is told in plain English.
- **Taking away a part of a condition with an `or` in it keeps the rule as it was while the toggle is off**, and a story with `undone by` behind a toggle no longer makes the tool run for ever.
- **What `fll toggles` could not prove it says so**: its first line then starts with `?` and not with `✓`. Before, a guarantee that the solver cannot decide was called right. What was
  not proved without the stories either is one line, and so is a story that was written on another version of the spec.
- **Toggles are tested with whole lives of an app** (`checker/test_toggle_life.py`): random stories behind toggles, random actions and switches thrown at random moments, next to an app
  to which the stories are really applied. Mended with it: a story that changes one line twice, and an exception to a rule that another toggle changes, made the tool stop with an error.
- **A number that a story changes only changes while its toggle is on** (`set setting.max_active to 1, was 2`). The spec with switches gets a setting of its own for it, and each
  rule and guarantee that reads the number stands there twice. Before, the new number counted with the toggle off too.
- **`fll play` and `fll pack` switch the toggles of an app too**: with the spec that `fll toggles -o` writes, each rule behind a switch is tested on and off, and every action with each toggle
  the other way. Before, every test had all of them off, so a switch that the app forgot was not seen.
- **`fll toggles app.fll ONE.fli TWO.fli`** says in plain words whether every mix of on and off holds: with which toggles on it goes wrong, from which story that comes, a case, what to do,
  and what to put right before you switch. `-o app.switched.fll` writes one spec with a switch for each toggle, to make the tests of the app from.
- **Any change can stand behind a toggle, in one proof**: also what an action does, what must hold, a reason, a rank, the words of a guarantee and an action that goes. The line then
  stands in the spec twice, once for off and once for on. What has no such form, like another kind of field, is really applied in one run and left out in another, and only for that toggle.
- **`increments.py toggles` says what to put right before you switch**: which guarantee the things that are there may break once a toggle goes on, or goes off again, and which
  field they lack. It says nothing when they keep to it already.
- **`increments.py toggles` calls no mix of toggles proved that does not hold**: a rule that can never apply once a toggle is on, an action that then never succeeds, stories that
  cannot be applied together, two toggles with one switch and a story outside a toggle that depends on one inside are all told, with the toggles that are on. They passed before.

## 0.7.0

For everybody who writes, checks or approves a spec without knowing FLL by heart. New: `fll read`, `fll page` and `fll tidy`. And `fll check`,
`fll story`, `fll gaps` and `fll unsaid` now speak in plain words.

- A story after which the spec is wrong is told in one line, with the command that shows the mistake in plain words with a case, instead of a case in the words of the solver.
- **`fll gaps` also shows what a changed setting does**: an action whose code stays and that answers otherwise now, and a case that was let through before and is refused now. An action
  that is only built again, with no case that differs, is no longer called "changed".
- **The site shows FLL next to its plain English** (`read/`): the four example specs and a story as `fll read` writes them, part by part, and the page to approve that story.
- **A change in a story that is no FLL is told how to write it**: `remove rule B2`, `change B2: …`, `set max_people 30`, `add field Room.floor count`, `rename …`, and a `set` that
  does not say what it was. Before, you got a list of words that can stand there. And `fll tidy` takes away the invisible mark (a BOM) that some
  editors put before the first word.
- **`fll page app.fll ONE.fli` makes one web page for who approves a story**: what changes in plain English, every case to mark right or not right, and room for an answer under every
  question, also under what the writer assumed or left open and what is to decide first, and for a remark. A button gives back what that person said, as one text for the writer. The page is a file: it needs no network and sends nothing.
- `fll gaps` says so when no action does anything else after a story, instead of asking whether nothing is what you want.
- **`fll unsaid` asks in plain words**: actions, fields, reasons, rules and meanings as a person says them, instead of `refuses as too_small` and `no two Booking a, b: …`. The last line
  says where an answer goes. `--json` gives the same data as before.
- **`fll story` says in plain words what to build**: what is new, what to build again and because of what, what can stay, what to decide first, and how to get the tests. A rule
  that no longer holds is told by what it said, not only by its id. `-o DIR` writes the same data as before.
- **`fll gaps` shows its cases in plain words**, so who approves the story can say of each: right, or not. What is there before, what is asked, what happens then, and what
  happened until now stand under each other. The last line says what to do next.
- **`fll read app.fll ONE.fli` tells in plain English what a story changes**: what is new, what it was and is now, what is gone, and what the writer assumed without asking.
- `fll tidy` leaves a tab inside a quoted text alone.
- **`fll read` leaves nothing out**: who stands in a list such as `admins`, what kind of thing each input is, what an undo puts back, what other specs may use, what a sentence is
  about, and how heavy each rule weighs. A value that is called like an input is told as the value.
- **`fll check` never calls something proved that it could not read.** After a typo in a rule it says what is not known yet, shows that very line, and names the rules that together
  refuse everything. And 20 more writing mistakes come with the way to write it (`is less than`, `all Booking b`, `name: text`, `if … then`, `actions` for `commands`).
- **`fll <command> --help` is short**: what it is for, what to type, and what comes next. How the tool works is behind `--help --all`. And a report says "Boxes" now, not "Boxs".
- `fll unsaid` asks a question that counts for more than one action once, with the actions behind it. On a story with 13 actions that makes 51 questions of 81.
- **`fll tidy app.fll` lays a spec out neatly**: depth, ids under each other, `≤` for `<=`, spaces for tabs. It says the same afterwards, with every remark, and the tool checks that before it writes.
- **`fll read app.fll` writes a spec out in plain English**, for the person who approves it and does not read FLL: every word, setting, rule and statement, without signs. No AI
  writes it, so the same spec gives the same text, and what says something else reads otherwise.
- **`fll check` speaks plainly.** First the outcome: no mistakes found, or how many things to mend. Then of each: what is wrong, on which line, a case laid out as before, asked
  and then, and what to do about it. What may only follow from another mistake comes behind it. The full list of proofs is still there: `fll check --all`.

- **"Did you mean …?"** A misspelt field, word, setting, command or term is told with the one that you probably meant, in a spec, in a story and behind `fll`. Nothing
  looks like it: then you see what there is. And two kinds that don't go together are told in plain words: "comparing a number with a text".
- **A line that is no FLL is told how to write it**: `==`, `&&`, `string`, `require`, a rule without a reason or an id, a thing without its capital. Before, you only heard
  what the grammar expected there. A tab is told once, not twice.
- A test that `fll story` makes with an empty text now expects the refusal of `… is empty`. It did not when `""` stood in another rule of the spec.
  And a text such as `"fixed"` is no longer taken for one that may be empty.
- `fll gaps` shows cases for a spec with a text between quotes in its rules, such as `label is "heavy"`. Before, it said of each action there: could not be worked out.
- **The same file gives the same answer**, and a story gets the same tests in every run. Before, each run asked the solver in another order, and `fll story` wrote other tests
  each time. Left: a question that the solver gives up on after so many seconds can still get an answer on a faster machine.
- The tests of a story try both sides of "right after each other": one that starts when the other ends, and one that ends when the other starts. One of the two came by chance.
- **`fll unsaid` asks what a new state changes elsewhere.** A story lets a booking be called off: which rules and lists still count every booking? Each one that does is named.
  With a value more in a choice it also names the rules that look at that choice: on which side does the new value fall?
- A story can change a definition that goes on over more lines. Before, only its first line was read, and `set … was …` was refused.
- `fll story` names what always holds but was not proved. It leans on nothing of that, so a command that it calls `rebuild` may do the same as before.
- **A first story without help.** `fll new ONE.fli app.fll "What somebody can do"` writes a small story on your spec that works as it is. And a story that was written on another
  version of the spec is still read, but now that is said.
- `fll check` can prove a limit on a count that it called "could not decide (timeout)": after no answer to its first question it now asks the second one too.

## 0.6.0

- **Say outright who is a person: `Manager is a Person: someone who approves leave.`** Before, a definition that began with "a person" did it, and that went wrong without
  a word: `Badge: a person can open a door with it.` was a person too. *Your specs:* write `is a Person` behind every word that gives a command. `fll check` names
  each one it finds.
- **Say how settings relate**: `where minimum ≤ maximum`, on a line under `settings`. The proofs then no longer try a minimum above the maximum.
- `fll check` names the inputs that may be left out only because a field of that name is optional.
- `fll play` no longer takes forever on an action that makes many things with names of the app's own: 9 took 11 seconds and 12 would take hours, now a hundred take less than a second.
- **What does your new spec leave out?** `fll missing new.fll old.fll` holds every rule of the app you replace against the new spec, and keeps each one open until you
  decide: said, kept, or left out. ([guide](checker/README.md))
- `fll check` says what "0 errors" does not cover: statements in plain words, sentences that only say "as today", and answers that were assumed.
- `fll check` warns about an action that can never happen, because nothing in the spec ever leads there (P9). Before, it said of such an action "can be accepted".
- **FLL and its neighbours**: FLL next to other tools and research, what it took over and what it found. ([related.md](related.md))
- `fll pack` keeps the tests it made when it stops, so after you mended what it named the next run takes a minute, not the whole time again.
- The fuller tests of `fll pack` and `fuller.py` try every choice an input has, such as each kind of condition. By chance alone some never came.
  They also let somebody else ask, on a list of people or not, and try every day of the week when a rule names one. Where only the day
  makes the difference, each day gets a test of its own.
- **The same check for any language.** A new example app is a server, written once in Go and once in PHP. One adapter that only talks HTTP checks both.
  ([examples/rooms-app](examples/rooms-app/README.md))

## 0.5.0

**New**
- **Does your app keep its spec?** `fll play` plays the tests of a spec on a real app, in any language, and says for every rule whether a test would notice it broken.
  You write one small adapter. ([guide](apptest/README.md))
- **A release check.** `fll pack` puts those tests in your app. They need Python and nothing else, take seconds, and stop a release that breaks a rule.
- **Protected words.** A `mandatory` or `integrity` rule could already be changed only by an owner. Now that also holds for every word and setting it leans on.
  The owners stand in a file `fll-owners.txt`. ([owners](checker/README.md#owners))
- **An example app** to try it on, with a database and names of its own, and eleven mistakes to make in it. ([examples/docking-app](examples/docking-app/README.md))
- **One command.** `pip install`, and `fll` finds every tool. `fll new` gives you a small spec to start from.
- **What we learned**, in four lessons. ([lessons.md](lessons.md))

**Better**
- Tools that take long say how far they are, and `fll story` and `fll gaps` take `--minutes N`: they end with what there is by then. Before, some were silent for up to an hour.
- The tests notice more: a test is also played with other things before and behind its own, and on another day.
- `story.py` also tries the mistake "right after each other" counted as "at the same time".

**Mended**
- `gaps.py` and `examples.py` crashed when a story changed the kind of a field that was there, such as a number that becomes a text.
- An input with a list of choices of its own, for a field that has one too, ended in an error of the solver. Now the message says what to write.
- A mistake in a spec, a file that is not there and a story given as a spec are told in one line.

**To change when you come from an earlier version**
- `increments.py` had an owner built in. Now nobody is an owner until `fll-owners.txt` or `--owners` names one.

**Known limits**
- FLL is still a research prototype, tried by its authors and not yet by other teams.
- Not played on an app yet: queries, what must always hold, sentences in plain words, and the screens.

## 0.4 and before

There was no version of the tools yet, only of the notation.
