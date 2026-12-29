# What we learned

Four lessons from using FLL to write, build and test real apps, and what to do with each. The measurements are small and made by the authors of
FLL; the apps of lessons 1 to 3 are private, so nobody else can check those numbers. The example of lesson 4 you can run yourself.

## 1. No contradictions is not the same as complete

The checker proves that a spec does not contradict itself. It cannot know what you forgot. We once called a large spec finished, with every
proof green, and then held it next to the app it had to replace: most areas still had something that nobody had decided.

**Do this**
- Ask what is missing, on purpose, before you build. `fll gaps` shows what a story does in the cases that are easily forgotten, and asks "is this what you
  want?". `fll unsaid` asks what the story does not speak of at all.
- Is there an old app, or a document? List its areas, and tick each one off against the spec. A tool does not make that list for you.
- Beware of "as today". It is one short sentence and can hide a month of work. Write out what today is.
- Draw the screens before you cut the work into stories. A drawing raises choices that no rule speaks of.
- Mark what you filled in yourself as *assumed*, apart from what somebody answered. Assumptions pile up, and this way you can still find them.
- Not every sentence can be proved ("the tone is friendly"). It may stay plain text, but count it as not tested.

## 2. Give one AI the whole right spec file

It is tempting to copy a company: one AI as business analyst, one as functional analyst, one as technical analyst, and each hands a summary to the next.
We tried that with 12 stories and 92 builds by AIs that did not see the tests:

| What the builder got | Commands right, of 133 |
|---|---|
| the one spec file that the story is about, whole | 124 |
| the spec of the whole app | 115 |
| the rules that an analyst picked | 107 |
| the summary of two analysts, one after the other | 95 |

A summary loses definitions. In one, "a member is on the list" had become two different names, and six commands broke on it. The chain also cost the most.

**Do this**
- One AI picks the spec files, from a list of names and what each is about. One AI reads those files whole, and builds.
- Let the checker and the tests judge, not another AI's opinion.
- Does every AI make the same mistake? Then look at the test or the instructions first. That is where the fault was when it happened to us.

How: [from a story to code](checker/README.md#from-a-story-to-code).

## 3. A proof about the spec says nothing about the app

A spec can be proved right while the app does something else. So play the tests of the spec on the app itself: `fll play`. The first time we did that on
an app that had tests of its own and was in use, app and spec turned out to differ in several places. About half of those were mistakes in the *spec*.

**Do this**
- Look at each difference before you mend anything. The app can be right.
- Put the check in front of every release (`fll pack`), so that a rule that is kept today is still kept next month.
- Protect the rules that must never go. A rule marked `mandatory` or `integrity` is changed only by an owner, and so are the words and the settings it leans on:
  who may redefine "full" can empty a rule about full rooms without touching it. The owners stand in [`fll-owners.txt`](checker/README.md#owners).

## 4. Break the app on purpose, and see if a test notices

Green tests only say something when they would have been red. So make a small mistake in the code (`<` for `<=`, a line taken out), run the check, and put it back.
What slips through shows what your tests do not look at. That is how we found that tests with one or two things of a kind miss a mistake that only shows with
the third, and that is why `fll play` now plays each test in several places.

**Try it** on the small app in [examples/docking-app](examples/docking-app/README.md), which has eleven such mistakes ready to make.
