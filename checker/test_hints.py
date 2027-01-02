#!/usr/bin/env python3
"""A mistake is told with the way to mend it: the word that was probably meant, or how a line is written.
Run: python3 test_hints.py"""
import os, subprocess, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import fllc
import grammar
import increments as I
from core.hints import mend
from fll import cli

SPEC = cli.START.format(name='Rooms', file='rooms.fll').replace('\ncommands\n', '\nsettings\n  max_people 8\n\ncommands\n').replace(
    '    room Room fixed', '    b is long means b.slot.end - b.slot.start > 120\n    room Room fixed')


def said(old, new, spec=SPEC):
    """what the checker says of the spec with this mistake in it"""
    assert old in spec, old
    return ' | '.join(m for level, _, m in fllc.check_text(spec.replace(old, new, 1), light=True).findings if level == 'error')


class Words(unittest.TestCase):
    def test_no_mistake(self):
        self.assertEqual([f for f in fllc.check_text(SPEC, light=True).findings if f[0] == 'error'], [])

    def test_the_word_that_was_meant(self):
        for old, new, meant in (('room.seats else', 'room.seat else', 'seats'), ('people ≤ room.seats', 'people ≤ max_poeple', 'max_people'),
                                ('people ≤ room.seats', 'peple ≤ room.seats', 'people'), ('with room, slot, people, who', 'with room, slot, poeple = people, who', 'people'),
                                ('b.people ≤ b.room.seats', 'b.people ≤ b.rom.seats', 'room')):
            with self.subTest(new):
                self.assertIn(f'Did you mean "{meant}"?', said(old, new))

    def test_yes_and_no(self):
        spec = SPEC.replace('seats count', 'seats count, open yes/no')
        self.assertIn('write `open = no`', said('with name, seats', 'with name, seats, open no', spec))
        self.assertIn('Write `yes`', said('with name, seats', 'with name, seats, open = true', spec))

    def test_what_a_newcomer_writes(self):
        """(what is written, what the advice says, the spec with that advice): each advice is one that the checker then takes"""
        field, limit, guard = 'seats count', 'max_people 8', 'every Booking b: b.people ≤ b.room.seats'
        cases = [(field, f'{field}, note {a}', b, f'{field}, note {c}') for a, b, c in (
                    ('text optional', 'write `note optional text`', 'optional text'), ('text?', 'write `note optional text`', 'optional text'),
                    ('text or none', 'write `note optional text`', 'optional text'), ('open/paid', 'write `note open | paid`', 'open | paid'),
                    ('(open | paid)', 'without brackets: write `note open | paid`', 'open | paid'), ('amount', 'write `money`', 'money'), ('euro', 'write `money`', 'money'),
                    ('optional', 'write `note optional text`', 'optional text'))]
        cases += [(limit, f'max_people{a}', 'write `max_people 8`', limit) for a in (' = 8', ': 8', ' count 8')]
        cases += [(limit, 'max_people 8 weeks', 'write `max_people_weeks 8`', limit)]
        cases += [(guard, f'every Booking b: {a}', 'write `not (b.people > 1) or b.room.seats > 1`', 'every Booking b: not (b.people > 1) or b.room.seats > 1') for a in (
                    'if b.people > 1 then b.room.seats > 1', 'if b.people > 1, b.room.seats > 1', 'b.people > 1 implies b.room.seats > 1', 'b.people > 1 => b.room.seats > 1',
                    'b.people > 1 -> b.room.seats > 1', '(b.people > 1) ⇒ b.room.seats > 1')]
        cases += [('I2 functional every', 'I2 every', 'write `I2 functional every …`', 'I2 functional every')]
        for old, new, advice, right in cases:
            with self.subTest(new):
                self.assertIn(old, SPEC)
                text = SPEC.replace(old, new, 1)
                self.assertIn(advice, ' | '.join(say for *_, say in mend(grammar.check(text), text)))
                self.assertEqual(grammar.check(SPEC.replace(old, right, 1)), [])
        text = SPEC.replace(field, 'tags list of text', 1)
        self.assertIn('FLL has no lists', ' | '.join(say for *_, say in mend(grammar.check(text), text)))

    def test_if_then_is_only_turned_around_when_that_is_sure(self):
        """a condition with more around it gets the form and not a line, for that line could say something else"""
        guard, a, b = 'every Booking b: b.people ≤ b.room.seats', 'b.people > 1', 'b.room.seats > 1'
        say = lambda text: ' | '.join(s for *_, s in mend(grammar.check(text), text))
        for cond in (f'b.people > 0 and ({a} implies {b})', f'b.people > 0 and if {a} then {b}', f'(if {a} then {b}) and b.people > 0', f'if {a} then {b} else b.people > 3',
                     f'{a} implies {b} implies b.people > 3', f'if {a}, {b}, b.people > 2', f'some Room r: r.seats > 1 implies {b}', f'if {a} then if {b} then b.people > 2'):
            with self.subTest(cond):
                got = say(SPEC.replace(guard, f'every Booking b: {cond}'))
                self.assertIn('`not (A) or (B)`', got)
                self.assertNotIn('b.room', got)
        for cond, want in ((f'if {a} and b.people < 9 then {b} and b.people > 2', f'`not ({a} and b.people < 9) or ({b} and b.people > 2)`'), (f'({a}) implies ({b})', f'`not ({a}) or {b}`')):
            self.assertIn(want, say(SPEC.replace(guard, f'every Booking b: {cond}')))
            self.assertEqual(grammar.check(SPEC.replace(guard, f'every Booking b: {want[1:-1]}')), [])
        got = say(SPEC.replace('requires people ≤ room.seats else', 'requires if people > 1 then room.seats > 1 else'))
        self.assertIn('`not (people > 1) or room.seats > 1`', got)

    def test_other_advice_that_was_wrong(self):
        def say(old, new):
            text = SPEC.replace(old, new, 1)
            return ' | '.join(s for *_, s in mend(grammar.check(text), text))
        self.assertIn('write `note optional moment`', say('seats count', 'seats count, note optional moment or none'))
        self.assertIn('write `max_people 8`', say('max_people 8', 'max_people 8 people'))
        self.assertIn('write `I2 mandatory every …`', say('I2 functional every', 'I2 mandatory: every'))
        self.assertIn('technical, functional, business, integrity, mandatory', say('I2 functional every', 'I2 every'))

    def test_a_kind_or_none(self):
        """`moment | none` is a choice of two words, so a moment can never stand in it"""
        for kind in ('moment', 'text'):
            found = fllc.check_text(SPEC.replace('seats count', f'seats count, seen {kind} | none'), light=True).findings
            said = [m for level, _, m in found if level == 'warn' and 'optional' in m]
            self.assertEqual(said, [f'Room.seen is the word “{kind}” or the word “none”, and never a {kind} itself. Write `seen optional {kind}`'])
        found = fllc.check_text(SPEC.replace('seats count', 'seats count, seen text | image'), light=True).findings
        self.assertFalse([m for _, _, m in found if 'optional' in m])

    def test_a_thing_or_none(self):
        found = fllc.check_text(SPEC.replace('people count fixed', 'people count fixed, next Room | none'), light=True).findings
        self.assertIn('Booking.next is the word “Room” or the word “none”, and never a Room itself. Write `next optional Room`', [m for _, _, m in found])

    def test_nothing_like_it(self):
        got = said('room.seats else', 'room.colour else')
        self.assertNotIn('Did you mean', got)
        self.assertIn('it has: name, seats', got)                   # what there is

    def test_two_kinds_in_plain_words(self):
        got = said('people ≤ room.seats', 'people ≤ room.name')
        self.assertIn('a number with a text', got)
        self.assertNotIn(' int', got)
        self.assertIn('a yes/no', said('people ≤ room.seats', 'people ≤ yes'))
        self.assertIn('"<" on a text', said('people ≤ room.seats', 'room.name < room.name'))

    def story(self, line):
        with self.assertRaises(I.IncError) as e:
            I.apply(SPEC, I.Increment(f'increment T for story "t", based on 000000000000\n  {line}\n'))
        return str(e.exception)

    def test_in_a_story(self):
        self.assertIn('Did you mean "Room"?', self.story('add field to Rooom: checked yes/no'))
        self.assertIn('Did you mean "Booking"?', self.story('set Boking.people to number, was count'))
        self.assertIn('Did you mean "add_room"?', self.story('add rule to ad_room: refuses seats = 0 as empty_room [Z1]'))
        self.assertIn('Did you mean "people"?', self.story('remove field from Booking: peple count fixed'))

    def test_how_a_change_is_written(self):
        for line, way in (
                ('remove rule B2', 'write `retire B2`'), ('remove B2', 'write `retire B2`'), ('delete rule B2', 'write `retire B2`'), ('retire rule B2', 'write `retire B2`'),
                ('drop command book', 'write `retire book`'), ('retire command book', 'write `retire book`'), ('remove Room', 'write `retire Room`'),
                ('change B2 requires people ≤ 3 else too_small', '`set B2.requires to "…", was "…"`'), ('change B2: people ≤ 3', '`set B2.requires to "…", was "…"`'),
                ('set B2 to requires people ≤ 3 else too_small', '`set B2.requires to "…", was "…"`'), ('replace B2 with requires people ≤ 3', '`set B2.requires to "…", was "…"`'),
                ('set B2.requires to people ≤ 3', 'between quotes'), ('set B2.requires to "people ≤ 3"', 'say what it was: `…, was <the old value>`'),
                ('set max_people 30', 'write `set setting.max_people to 30, was …`'), ('set max_people to 30', 'write `set setting.max_people to 30, was …`'),
                ('set max_people = 30', 'write `set setting.max_people to 30, was …`'), ('set setting.max_people = 30, was 20', 'write `to`'),
                ('set setting.max_people to 30', 'say what it was'), ('change max_people to 30', 'write `set setting.max_people to 30, was …`'),
                ('add field Room.floor count', 'write `add field to Room: floor count`'), ('add field floor to Room count', '`add field to Room: floor …`'),
                ('add Room.floor count', 'write `add field to Room: floor count`'), ('remove Room.name', '`remove field from Room: name …`'),
                ('remove field Room.name', '`remove field from Room: name …`'), ('add value lost to Booking.status', 'write `add value to Booking.status: lost`'),
                ('add rule to book requires people > 0 else nobody [B9]', 'a colon behind the action'), ('add setting max_people = 30', 'write `add setting max_people 30`'),
                ('add max_people 30', 'write `add setting max_people 30`'), ('rename Room to Hall', 'no change of FLL: a new name is'), ('change Room.name to count', '`set Room.name to …, was …`'),
                ('change B12 requires people ≤ 3', '`set B12.requires to "…", was "…"`'), ('set admins to [ann, bob]', 'write `set setting.admins to [ann, bob], was …`'),
                ('add command close(known room) then room.name becomes "x" [C1]', 'on a line of its own')):
            with self.subTest(line):
                self.assertIn(way, self.story(line))
        for line in ('set B12.requires "people ≤ 3", was "x"', 'set B1.requires "people ≤ 3", was "x"'):          # it names the part: only `to` is missing
            self.assertIn('expected "to"', self.story(line))
            self.assertNotIn('name the part', self.story(line))
        self.assertNotIn('write', self.story('add'))                       # nothing fits: only what could stand there
        spec = [m for _, code, m in fllc.Spec(SPEC.replace('    requires people', '    remove people', 1)).findings if code == 'SY']
        self.assertNotIn('retire', spec[0])                                 # a spec is no story

    def test_a_command_of_fll(self):
        r = subprocess.run([sys.executable, '-m', 'fll', 'chek', 'a.fll'], capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': os.path.join(HERE, '..')})
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stderr, '✗ fll has no command "chek". Did you mean "fll check"?\n`fll` alone shows everything it can do\n')


class Writing(unittest.TestCase):
    """a line that is no FLL: how it is written"""
    def test_the_way_to_write_it(self):
        for old, new, advice in (
                ('people ≤ room.seats', 'people == room.seats', 'write `=` or `is`'),
                ('people ≤ room.seats', 'people ≤ room.seats && people > 0', 'write `and`'),
                ('people ≤ room.seats', 'people ≤ room.seats || people > 0', 'write `or`'),
                ('people ≤ room.seats', '!(people > room.seats)', 'write `not (…)`'),
                ('seats count', 'seats integer', 'write `count`'),
                ('seats count', 'seats int', 'write `count`'),
                ('name text', 'name string', 'write `text`'),
                ('seats count', 'open boolean', 'write `yes/no`'),
                ('seats count', 'seats timestamp', 'write `moment`'),
                ('requires people', 'require people', 'write `requires`'),
                ('refuses some', 'reject some', 'write `refuses`'),
                ('then create', 'then add', 'write `then create'),
                ('then create', 'create', 'begins with `then`'),
                ('no two Booking a, b', 'no two booking a, b', 'write `Booking`'),
                ('every Booking b', 'every booking b', 'write `Booking`'),
                (' else too_small', '', '`else too_small`'),
                ('      as taken    ', '                  ', '`as already_taken`'),
                ('else too_small', 'else "too small"', 'one word'),
                ('else too_small', 'else too small', 'one word'),
                ('\ninvariants', '\ninvariant', 'write `invariants`'),
                ('\ncommands', '\ncommand', 'write `commands`'),
                ('[B2]', 'B2', 'between square brackets'),
                ('[B2]', '', 'an id at its end'),
                ('Booking: a Room', 'Booking a Room', 'a colon behind the word'),
                ('people can book.', 'people can book', 'a full stop'),
                ('new Booking id', 'a Booking id', '`new Booking id`'),
                ('new Booking id', 'new booking id', 'write `new Booking id`'),
                ('known room', 'existing room', '`known room`'),
                ('who = actor', 'who is actor', 'write `who = actor`'),
                ('with name, seats', 'with name, seats 3', 'write `seats = 3`'),
                ('with name, seats', 'with name = name seats = seats', 'a comma between two fields'),
                ('else too_small', 'else too-small', 'write `too_small`'),
                ('else too_small', 'else too_small.', 'write `too_small`'),
                ('else too_small', 'else error "too small"', 'write `too_small`'),
                ('[B2]', '(B2)', 'write `[B2]`'),
                ('\ncommands', '\nactions', 'write `commands`'),
                ('\ncommands', '\ncommands:', 'without a colon'),
                ('\ncommands', '\nsomething', 'the name of a section'),
                ('\nglossary', '\nterms', 'write `glossary`'),
                ('name text', 'name: text', 'write `name text`'),
                ('seats count', 'seats count, state open', '`open | closed`'),
                ('people ≤ room.seats else', 'people is less than room.seats else', 'write `<`'),
                ('people ≤ room.seats else', 'people is at most room.seats else', 'write `≤`'),
                ('refuses some Booking', 'refuses any Booking', 'write `some Booking'),
                ('refuses some Booking', 'refuses exists Booking', 'write `some Booking'),
                ('every Booking b', 'all Booking b', 'write `every Booking'),
                ('every Booking b', 'for every Booking b', 'write `every Booking'),
                ('requires people ≤ room.seats else', 'if people > room.seats then', 'a rule begins with')):
            with self.subTest(new):
                errors = [m for level, code, m in fllc.Spec(SPEC.replace(old, new, 1)).findings if code == 'SY']
                self.assertTrue(errors)
                self.assertIn(advice, errors[0])

    def test_a_line_that_fits_no_advice(self):
        got = [m for _, code, m in fllc.Spec(SPEC.replace('people ≤ room.seats', 'people ≤ ≤', 1)).findings if code == 'SY']
        self.assertEqual(len(got), 1)
        self.assertNotIn('write', got[0])

    def test_a_tab_is_told_once(self):
        got = [m for _, code, m in fllc.Spec(SPEC.replace('    requires people', '\trequires people', 1)).findings if code == 'SY']
        self.assertEqual(len(got), 1, got)
        self.assertIn('indent with spaces', got[0])

    def test_in_a_story_and_in_the_checker_itself(self):
        with self.assertRaises(I.IncError) as e:
            I.Increment('increment T for story "t", based on 000000000000\n  add field to Room: open boolean\n')
        self.assertIn('write `yes/no`', str(e.exception))
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'a.fll')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(SPEC.replace('seats count', 'seats integer', 1))
            r = subprocess.run([sys.executable, os.path.join(HERE, 'fllc.py'), path], capture_output=True, text=True)
        self.assertIn('write `count`', r.stdout)
        self.assertIn('= 1 syntax error; nothing was proved', r.stdout)


class Stranger(unittest.TestCase):
    """what somebody writes who knows other languages, and never read this one"""
    def say(self, old, new, spec=SPEC):
        self.assertIn(old, spec)
        text = spec.replace(old, new, 1)
        return ' | '.join(s for *_, s in mend(grammar.check(text), text))

    def test_the_advice_is_taken(self):
        """(what is written, the advice, the line with that advice)"""
        guard = '  I2 functional every Booking b: b.people ≤ b.room.seats'
        for old, new, advice, right in (
                (guard, '  every Booking b: b.people ≤ b.room.seats [I2]', 'write `I2 functional every Booking b: b.people ≤ b.room.seats`', guard),
                (guard, '  every Booking b: b.people ≤ b.room.seats [I2 integrity]', 'write `I2 integrity every Booking b: b.people ≤ b.room.seats`', guard),
                ('seats count', 'seats count, state "open" | "closed"', 'without quotes: write `state open | closed`', 'seats count, state open | closed'),
                ('\ncommands\n', '\ncommands\n  // what people can do\n', 'a remark begins with `#`', '\ncommands\n  # what people can do\n'),
                ('\ncommands\n', '\ncommands\n  -- what people can do\n', 'a remark begins with `#`', '\ncommands\n  # what people can do\n'),
                ('requires people ≤ room.seats', 'requires sum of people of every Booking ≤ 9', 'write `sum of b.people over (Booking b: …)`', 'requires sum of b.people over (Booking b: b.room = room) ≤ 9')):
            with self.subTest(new):
                self.assertIn(advice, self.say(old, new))
                self.assertEqual(grammar.check(SPEC.replace(old, right, 1)), [])

    def test_one_more(self):
        for sign in '+-':
            for first in ('', 'room.name becomes "x"; '):
                text = SPEC.replace('\ninvariants', f'\n  grow(known room)\n    then {first}room.seats {sign}= 2   [G1]\n\ninvariants')
                self.assertIn(f'room.seats becomes room.seats {sign} 2`', ' | '.join(s for *_, s in mend(grammar.check(text), text)))
                self.assertEqual(grammar.check(text.replace(f'room.seats {sign}= 2', f'room.seats becomes room.seats {sign} 2')), [])

    def test_a_sentence_is_an_axiom(self):
        guard = '  I2 functional every Booking b: b.people ≤ b.room.seats'
        for line in ('I2 business A member never has more rooms than allowed.', 'a member never has more rooms than allowed [I2]'):
            self.assertIn('stands under `axioms`', self.say(guard, '  ' + line), line)
        self.assertNotIn('axioms', self.say(guard, '  I2 functional every Booking b: b.people ≤ b.room.seats seats'))

    def test_what_is_asked_has_no_value_of_its_own(self):
        self.assertIn('no value of its own: write `people`', self.say('slot, people)', 'slot, people = 1)'))

    def test_followed_to_the_letter(self):
        """the independent review found these: each advice was wrong, or turned what somebody said around"""
        guard = '  I2 functional every Booking b: b.people ≤ b.room.seats'
        for text in ('No booking may ever be longer than two hours.', 'Nobody books twice on the same day.', 'Every member pays within a week.', 'Each member gets one key at most.'):
            for id in ('I2 ', 'I2 business '):
                with self.subTest(id + text):
                    got = self.say(guard, f'  {id}{text}')
                    self.assertIn(f'write `I2 business {text}` there', got)
        for old, new, advice, right in (
                (guard, '  Every Booking b: b.people ≤ b.room.seats [I2]', 'write `I2 functional every Booking b: b.people ≤ b.room.seats`', guard),
                ('slot, people)', 'slot, people, new Room other = 3)', 'write `new Room other`', 'slot, people, new Room other)'),
                ('seats count', 'seats count, state "Open" | "Closed"', 'without quotes: write `state Open | Closed`', 'seats count, state Open | Closed')):
            with self.subTest(new):
                self.assertIn(advice, self.say(old, new))
                self.assertEqual(grammar.check(SPEC.replace(old, right, 1)), [])
        self.assertIn('a word that starts with a letter', self.say('seats count', 'seats count, state "1" | "2"'))
        self.assertIn('with your own thing and field', self.say('requires people ≤ room.seats', 'requires sum of room.seats ≤ 9'))
        self.assertIn('`no two Room a, b: a.name = b.name`', said('b.people ≤ b.room.seats\n', 'b.room.name is unique\n'))
        self.assertIn('`person Person fixed`', said('requires people ≤', 'refuses some Booking b: b.who.active as not_active [A9]\n    requires people ≤'))

    def test_who_asks_a_query(self):
        text = SPEC + '\nqueries\n  mine() by Person gives every Booking\n'
        self.assertIn('write `mine() gives …`', ' | '.join(s for *_, s in mend(grammar.check(text), text)))

    def test_people(self):
        """a person has no fields, and that is no word of the glossary"""
        adds = 'add_room(new Room id, name, seats)'
        self.assertIn('leave `by Person` out', said(adds, adds + ' by Person'))
        role = SPEC.replace('\nglossary\n', '\nglossary\n  Member is a Person: who may book.\n    blocked yes/no\n\n').replace('slot, people)', 'slot, people) by Member')
        self.assertIn('`person Person fixed`', said('requires people ≤ room.seats else', 'requires actor.blocked is no else', role))

    def test_a_sum(self):
        self.assertIn('Write `sum of b.people over (Booking b: …)`', said('requires people ≤', 'requires sum(people) ≤'))

    def test_unique(self):
        adds = 'add_room(new Room id, name, seats)'
        self.assertIn('`refuses some Room r: r.name = name as already_there`', said(adds, adds + '\n    requires name is unique else twice   [A2]'))


class Plurals(unittest.TestCase):
    def test_more_than_one(self):
        from core.texts import many
        self.assertEqual([many(w) for w in ('Box', 'Entry', 'Day', 'Stay', 'Dish', 'Class', 'Booking', 'Open item')],
                         ['Boxes', 'Entries', 'Days', 'Stays', 'Dishes', 'Classes', 'Bookings', 'Open items'])

    def test_in_what_a_story_asks(self):
        import story
        old = SPEC.replace('Room', 'Box').replace('room', 'box')
        got = story.story(old, old.replace('seats count', 'seats count, colour text').replace('with name, seats', 'with name, seats, colour = name'), tests=False)
        self.assertEqual(got['ask'], ['Box.colour is new and every Box must have one: what do the Boxes that are there already get?'])


LEND = '''context Lend

glossary
  Member is a Person: somebody.
  Tool: a thing.
    name text, value count, state in | out | broken
  Loan: a Tool.
    tool Tool fixed, member optional Member, due date, status open | closed, renewals count

settings
  most_loans 3

commands
  lend(known loan, known tool, known member, name text)
    RULE
'''


class Rules(unittest.TestCase):
    """a rule in the words of another language gets the whole rule as it is written, and what is given is FLL"""
    def told(self, line):
        text = LEND.replace('RULE', line)
        wrong = grammar.check(text)
        self.assertTrue(wrong, f'this is FLL already: {line}')
        return mend(wrong, text)[0][3]

    def right(self, line, want):
        got = self.told(line)
        self.assertIn(f'`{want}`', got)
        self.assertEqual(grammar.check(LEND.replace('RULE', want + ' [Q1]' if want.startswith('then') else f'requires {want} else bad [Q1]')), [])

    def test_what_changes(self):
        closed = 'then loan.status becomes closed'
        for line, want in (
                ('loan.status = closed', closed), ('loan.status := closed', closed), ('loan.status is closed', closed), ('loan.status is set to closed', closed),
                ('set loan.status to closed', closed), ('update loan with status = closed', closed),
                ('loan.renewals += 1', 'then loan.renewals becomes loan.renewals + 1'), ('loan.renewals becomes +1', 'then loan.renewals becomes loan.renewals + 1'),
                ('loan.renewals increases by 1', 'then loan.renewals becomes loan.renewals + 1'), ('decrease loan.renewals by 1', 'then loan.renewals becomes loan.renewals - 1'),
                ('loan.status becomes closed and loan.renewals becomes 0', closed + '; loan.renewals becomes 0'),
                ('loan.status becomes closed, loan.renewals becomes 0', closed + '; loan.renewals becomes 0'),
                ('emit loan.done(loan)', 'then emits loan.done(loan)'), ('send done(loan)', 'then emits done(loan)'),
                ('create a new Loan x with tool', 'then create Loan x with tool'), ('create Loan with tool', 'then create Loan id with tool')):
            with self.subTest(line):
                self.right(f'then {line} [L2]', want)

    def test_what_changes_only_sometimes(self):
        when = 'then when tool.value > 3, loan.status becomes closed'
        for line in ('if tool.value > 3, loan.status becomes closed', 'if tool.value > 3 then loan.status becomes closed', 'when tool.value > 3: loan.status becomes closed',
                     'loan.status becomes closed if tool.value > 3', 'loan.status becomes closed when tool.value > 3'):
            with self.subTest(line):
                self.right(f'then {line} [L2]', when)
        self.right('then loan.status becomes closed unless tool.value > 3 [L2]', 'then when not (tool.value > 3), loan.status becomes closed')

    def test_many_at_once(self):
        some = 'then for every Loan l with l.status is open: l.status becomes closed'
        for line in ('every open Loan l becomes closed', 'for each open Loan l: l.status becomes closed', 'for every open Loan l: l.status becomes closed',
                     'for all Loan l where l.status is open: l.status becomes closed', 'every Loan l with l.status is open, l.status becomes closed'):
            with self.subTest(line):
                self.right(f'then {line} [L2]', some)
        self.right('then for every open Loan l with l.tool = tool: l.status becomes closed [L2]', 'then for every Loan l with l.status is open and l.tool = tool: l.status becomes closed')

    def test_the_advice_means_what_was_written(self):
        """FLL that means something else is worse than no advice"""
        for line, want in (
                ('then loan.renewals -= tool.value + 1', 'then loan.renewals becomes loan.renewals - (tool.value + 1)'),
                ('then decrease loan.renewals by tool.value - 1', 'then loan.renewals becomes loan.renewals - (tool.value - 1)'),
                ('then for each open Loan l with l.renewals > 3 or l.renewals < 1: l.status becomes closed',
                 'then for every Loan l with l.status is open and (l.renewals > 3 or l.renewals < 1): l.status becomes closed'),
                ('requires tool.value > 2 or loan.renewals between 1 and 5 else bad', '(loan.renewals ≥ 1 and loan.renewals ≤ 5)'),
                ('requires loan.due < now + 2 days else bad', 'now + 2 * 1440'), ('requires loan.due < now + 2 minutes else bad', 'now + 2')):
            with self.subTest(line):
                self.assertIn(f'`{want}`', self.told(f'{line} [L2]'))
        for line in ('requires not loan.renewals between 1 and 5 else bad', 'requires not (loan.status in [open, closed]) else bad', 'requires tool.value + loan.renewals between 1 and 5 else bad'):
            with self.subTest(line):
                self.assertNotRegex(self.told(f'{line} [L2]'), 'write `[^`]*(≥|status is)')

    def test_a_choice_is_asked_with_is(self):
        rule = lambda cond: fllc.check_text(LEND.replace('RULE', f'refuses {cond} as not_open [Q1]'))
        said = lambda cond: ' '.join(m for level, _, m in getattr(rule(cond), 'findings', rule(cond)) if level == 'error')
        self.assertIn('write `loan.status is closed`', said('loan.status = closed'))
        self.assertIn('write `loan.status is not closed`', said('loan.status ≠ closed'))
        self.assertIn('It can be open, closed, and there is no "lost"', said('loan.status = lost'))
        self.assertNotIn('is a choice', said('loan.status is closed'))

    def test_what_is_taken_out(self):
        for line in ('delete loan', 'remove the loan', 'loan is deleted'):
            self.assertIn('nothing is taken out', self.told(f'then {line} [L2]'))

    def test_conditions(self):
        for line, want in (
                ('tool.state in [in, broken]', 'tool.state is in or broken'), ('tool.state not in (in, broken)', 'tool.state is not in and tool.state is not broken'),
                ('tool.value between 1 and 5', 'tool.value ≥ 1 and tool.value ≤ 5'), ('loan.renewals in 1..5', 'loan.renewals ≥ 1 and loan.renewals ≤ 5'),
                ('no Loan l with l.tool = tool', 'no Loan l: l.tool = tool'), ('some open Loan l where l.tool = tool', 'some open Loan l: l.tool = tool'),
                ('if tool.value > 3 then loan.renewals < 2', 'not (tool.value > 3) or loan.renewals < 2'),
                ('tool.value > 3 implies loan.renewals < 2', 'not (tool.value > 3) or loan.renewals < 2'), ('not empty name', 'name is not empty')):
            with self.subTest(line):
                self.right(f'requires {line} else bad [L1]', want)
        for line, part in (('count(open Loan l: l.member = member) < 3', '`count of (…)`'), ('number of open Loans < 3', '`count of (Loan l: …)`'),
                           ('no open Loan of tool', '`no open Loan x: …`'), ('loan.due + 3 days > today', '`loan.due + 3`'), ('sum(Loan l: l.renewals) < 3', '`sum of ')):
            with self.subTest(line):
                self.assertIn(part, self.told(f'requires {line} else bad [L1]'))

    def test_in_a_story_too(self):
        text = 'increment T for story "t", based on 000000000000\n  add rule to lend: then delete loan [L9]\n'
        self.assertIn('nothing is taken out', mend(grammar.check(text), text)[0][3])


if __name__ == '__main__':
    unittest.main()
