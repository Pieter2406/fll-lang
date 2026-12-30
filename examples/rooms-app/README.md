# One app in two languages, one check

A small server for the meeting rooms of an office, written twice: in Go (`go/main.go`) and in PHP (`php/index.php`). It keeps everything in one JSON file and uses
words of its own. The rules stand in [room-booking.fll](../room-booking.fll). Do the servers keep them?

**The check is the same for both, to the last line.** Its adapter is a Python program that calls no code of the app: it writes the situation in the file of the
server, asks over HTTP what a person would ask, and reads the file again. A server in any other language that keeps to the agreement below is checked the same way.

```sh
cd examples/rooms-app
(cd go && go build -o /tmp/roomdesk .)
python3 tests/spec/gate.py -- python3 tests/spec/adapter.py /tmp/roomdesk                                   # the one in Go
python3 tests/spec/gate.py -- python3 tests/spec/adapter.py php -S 127.0.0.1:{port} php/index.php           # the one in PHP
```

## What it showed (30 Dec 2026)

- **Both keep every rule**: 404 tests, none otherwise, in about a second. 8 cannot be played: they send a booking number that is taken, and these servers give the number themselves.
- **It found a real fault.** The first version in PHP crashed at the very first booking there ever was: `max(0, ...[])` has one argument left, and then PHP
  wants a list. The one in Go passed at once.
- **Broken on purpose**, one mistake at a time: 38 of 39 mistakes in Go and 39 of 40 in PHP stop the release. The two that do not:
  a mail that says the booker called it off when a keeper did (what is *sent* is compared in fewer tests than what is *kept*), and a room with a negative
  number of seats (FLL says a count is never negative, so no test sends one).
- **Because it asks as a logged-in person does, it also shows who may do what.** Only a keeper may add a room, and a test sends somebody else.

What a server needs for this: a file or database that the test may write, and a clock that the test may set. Here that is `TEST_CLOCK=1`, never on in the real thing.
Not tested: two people who ask at the same moment, and screens.

## The agreement

The settings are `PORT`, `ROOMS_FILE` and, for a test, `TEST_CLOCK=1`: then the header `X-Clock` says what time it is. `X-User` says who asks; the login in front of the server puts it there.

| Ask | With | Answer |
|---|---|---|
| `POST /rooms` | `code`, `name`, `seats` | the room |
| `POST /bookings` | `room`, `from`, `to`, `people` | the booking, with its `nr` |
| `POST /bookings/{nr}/cancel` | | the booking |
| `GET /rooms/{code}/{day}` | | what is booked that day |

A moment is `2027-03-01T09:00`, on the clock of Brussels. A refusal is `{"error": "the room is taken"}`: one reason, in words.
The file holds `rules`, `rooms`, `bookings` and `mails`, the mails that still have to go out.

| File | What it is |
|---|---|
| `go/main.go`, `php/index.php` | the app, twice. Neither knows of FLL |
| [`tests/spec/adapter.py`](tests/spec/adapter.py) | the only part you write yourself |
| [`tests/spec/`](tests/spec/README.md) | the rest is made by `fll pack`: the tests, and the check that stops a release |

## Now break it

Make one of these mistakes, build again, and run the check. It stops, and names the rule. `python3 checker/test_apptest.py` makes each of them.

| In `go/main.go` | becomes |
|---|---|
| `case !o.isKeeper(who):` | `case false:` |
| `\|\| from.Weekday() == time.Sunday` | (taken out) |
| `to.Sub(from) > time.Duration(o.Rules.Longest)` | `to.Sub(from) >= time.Duration(o.Rules.Longest)` |
| `at(x.From).Before(to)` | `!at(x.From).After(to)` |
| `x.By == who && at(x.To).After(now)` | `x.By == who` |
| `case b.Cancelled:` | `case false:` |
| `mine >= o.Rules.PerPerson` | `mine > o.Rules.PerPerson` |

| In `php/index.php` | becomes |
|---|---|
| `max([0, ...array_column($this->data['bookings'], 'nr')])` | `max(0, ...array_column($this->data['bookings'], 'nr'))` |
| `format('N') > 5` | `format('N') > 6` |
| `->modify('midnight')` | (taken out) |
| `$b['room'] === $room['code'] && at` | `at` |
| `$sent['people'] > $room['seats']` | `$sent['people'] >= $room['seats']` |
| `if ($i === false)` | `if (!$i)` |
| `<= $this->data['rules']['lateMinutes']` | `< $this->data['rules']['lateMinutes']` |
