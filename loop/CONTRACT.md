# How a product of the story loop is built

The code is build output: it is made from the spec, never changed by hand. One command is one file, so what a story touches is
simply a list of files.

- `commands/<command>.mjs` (Node 22, ES module, nothing imported) exports one function: `export default function (world, inputs)`.
- It gives back a list with **all** reasons for which the command is refused (every rule that applies, not only the first), or `[]`
  when it is accepted. When it is refused, nothing changes and no event is sent.
- `world.state` holds what is stored, by kind and id: `{Room: {room1: {name: "text1", capacity: 4}}}`. Accepted: change it in place.
- `world.now`: the moment, in minutes. A **date** is a whole number of days: `date(m)` is `m` divided by 1440, rounded down;
  `minute(m)` is the rest of that; `today` is `date(now)`; `weekday(m)` is 0 on Monday: `(date(m) + 3) mod 7`.
- `world.actor`: the id of the person who gives the command (a string).
- `world.settings`: numbers by name (a time of day is in minutes). Always read them there and never write the number from the
  spec's `settings` in the code: a test may give a limit a lower one (`max_open` 2 instead of 4), to reach it with a few things. A line
  `where minimum ≤ maximum` under `settings` always holds in `world.settings`; code that lets somebody change a setting must refuse one that breaks it.
- `world.lists`: list settings, each a list of person ids.
- `world.functions`: the functions that the glossary only names (`similar(a text, b text) gives yes/no`). The product has them, the
  spec does not say how they work: never write one yourself, call `world.functions.similar(a, b)` with the values as they are in the
  state and the inputs. What such a function gives for an empty value the language does not say, and no test tries it.
- `world.newId()`: a free id for something made with `new`. `world.emit(name, {argument: value})`: sends an event. An argument
  without a name in the spec is called as it is written there (`emits x(id, by = actor)` has `id` and `by`).
  Also here, `b` in `for every Booking b …: emits x(b)` is called after its kind: `booking`.
- A thing is pointed to with `{ref: id}`, in the state, the inputs and events alike: `{room: {ref: "room1"}}`. `actor` as a value is
  `{ref: world.actor}` too. A period is `{start, end}`, yes/no is `true`/`false`, an empty value is `null`.
- `new Room id` in the inputs: `inputs.id` is `{ref: id}` with the id the thing must get, and in an event it is `{ref: id}` as well. The id
  is the key in the state, not a field.
- An id is any text, also a word that JavaScript knows, such as `constructor`. Only what was really stored is there: look with
  `Object.hasOwn(things, id)`, not with `things[id]` alone.
- `title text trimmed` in the inputs: before anything else, drop the white space at the start and the end of what was sent
  (`inputs.title.trim()`). `cut at 80`: then keep its first 80 characters (`.slice(0, 80)`). In that order, and nothing else:
  spaces inside the text stay as they are. Every rule, every function and what is stored gets the text as it is after that; a
  text of white space only is the empty text. An input that is `null` stays `null`. An input without these words is taken as it
  was sent. (White space is what `trim()` drops and a character is what `length` counts: that is what the cases of
  `loop/cases.py` are played with.)
- `by Admin, Member` after a command: whoever is none of these is refused with `forbidden` (together with all other reasons).
- `new Room id`: refused with `duplicate_room` when it is already there. `known room`: refused with `unknown_room` when it is not:
  an id that is not in the state, or no value at all (`inputs.room` is `null`). Look before you read its `ref`.
- A kind of more than one word is one word in the state and in reasons: `Open item` is `world.state.OpenItem`, and a new one that is
  already there is refused with `duplicate_openitem`.
- An `unknown_` reason is called after the input, not after its kind: `known via Connection` gives `unknown_via`, `known item Open item`
  gives `unknown_item`. A `duplicate_` reason is called after the kind: `new Room id` gives `duplicate_room`.
- `apply Exists(x)` is the same as `known x`; `apply Unique(Room)` is the same as `new Room id`.
- The reason of a refusal is the word after the last `as` of the line: `refuses some Person p: p has same hash as offered` compares
  `p.hash` with the input `hash`, and refuses with `offered`.
- All rules of a command look at the state as it was before the command, also when an earlier line changes it: of
  `then when not room.strip, room.strip becomes yes` and `then when room.strip, room.lamps becomes no` never both happen at once.
- Periods `a` and `b` overlap when `a.start < b.end` and `b.start < a.end`, also when one of them is empty or backwards.
- A rule that needs something of a thing that is not there does not apply: a field of it (an unknown room has no capacity), its state,
  or what a word of the glossary says of it (`is_free(room)`). All other rules still do: an unknown booking and a slot off the grid
  give two reasons. To ask which thing is meant needs nothing of it: `some Booking b: b has same room` (or `b.room = room`) only
  compares the two, so `requires some Booking b: b has same room else nothing_booked` still applies to an unknown room. No
  booking has it, and `nothing_booked` is given beside `unknown_room`.
- Every thing in the state has all fields of the spec. What things that were stored before a story get for a new field is settled when
  the story ships, by moving the data; a command has no fallback for it. A field of a thing you make that no rule of the command
  sets is yours to choose: no test asks what it is.
- What the language means: `language-v0.4.md`, sections 2 to 4.
