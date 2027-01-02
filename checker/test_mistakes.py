#!/usr/bin/env python3
"""mistakes.py: the mistakes a builder can make in a command, and that story.py finds a test for those in a word of the glossary.
Those in a rule are tried in test_story.py (Mistakes). Run: python3 checker/test_mistakes.py"""
import os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, mistakes, story
from stories import making
from test_story import all_mistakes, no_answer, play


class Trips:
    """`take` and `count_up` of TRIP below, as a programmer could write them"""
    with_little = without_away = True                          # what `fits` and `is a Keeper` say; a class below forgets it
    late_at = 19
    both = True                                                # `is worn`: shut, and torn too

    def __init__(self, given, settings):
        self.lists, self.outings, self.settings, self.events = given['PackingList'], given['Outing'], settings, []

    def keeper(self, who):
        return who in self.test['lists']['keepers'] and not (self.without_away and who in self.test['lists']['away'])

    def worn(self, l):
        return l['state'] == 'shut' or self.both and l['state'] == 'torn'

    def late(self, o):
        return o['end'] > self.late_at or o['rain']

    def fits(self, l, o):
        return (not (self.with_little and l['when_little']) or o['little']) and self.late(o)

    def take(self, list, outing):
        l, o = self.lists.get(list['ref']), self.outings.get(outing['ref'])
        why = {r for r, x in (('unknown_list', l), ('unknown_outing', o)) if x is None}
        if not self.keeper(self.test['actor']):
            why.add('forbidden')
        if l and self.worn(l):
            why.add('worn')
        if l and o and not self.fits(l, o):
            why.add('no_fit')
        if not why:
            l['taken'] = True
            title = self.test['functions']['title']
            self.events.append({'event': 'taken', 'with': {'list': list, 'name': next((a for args, a in title['answers'] if args == [outing]), title['else'])}})
        return why

    def count_up(self, outing):
        o = self.outings.get(outing['ref'])
        if o is None:
            return {'unknown_outing'}
        if sum(self.worn(l) and self.fits(l, o) and not l['taken'] for l in self.lists.values()) >= self.settings['most'] and not o['little']:
            return {'enough'}
        o['rain'] = self.late(o) and o['little']
        return set()


class Words(unittest.TestCase):
    """a mistake in a word of the glossary, for each command that leans on it. A build that left "with the little one" out of `fits`
    in nine commands passed all 764 tests of its story: only what stands in a rule was tried"""
    TRIP = """context Trip
glossary
  Person: someone, a person.
  Keeper is a Person: someone who keeps the lists.
    p is a Keeper means p in keepers and not p in away
  Packing list: a list of things.
    when_little yes/no, state open | shut | torn | lost, taken yes/no
    l is worn means l.state is shut or torn
    l is lost means l.taken                      # `lost Packing list` is the value of state, not this word
  Outing: a day out.
    end count, little yes/no, rain yes/no
    late(o Outing) means o.end > 19 or o.rain
    fits(l Packing list, o Outing) means (not l.when_little or o.little) and
      late(o)                                    # over two lines
    lists(o Outing) means count of (worn Packing list l: fits(l, o) and not l.taken)
    title(o Outing) gives text
settings
  keepers [ann, bob], away [bob], most 3
commands
  take(known list Packing list, known outing) by Keeper
    refuses list is worn as worn  [T1]
    requires fits(list, outing) else no_fit  [T2]
    then list.taken becomes yes; emits taken(list, name = title(outing))  [T3]
  count_up(known outing)
    requires lists(outing) < most or outing.little else enough  [C1]
    then outing.rain becomes (late(outing) and outing.little)  [C2]
  lose(known list Packing list)
    then when some lost Packing list l: l ≠ list and l.taken, list.taken becomes no  [L1]
"""

    def test_a_sentence_misread(self):
        """by the parts that the grammar finds: `and` binds before `or`, `some … :` goes on to its end, brackets and quotes hold together"""
        said = lambda text, *rules, names=(): mistakes.misread(text, names, {}, *rules or ['Condition'])
        self.assertEqual(said('a.x < 3'), [('with ≤ for <', 'a.x ≤ 3')])
        self.assertEqual(said('a.n >= 3 and a.n > b.n'), [('with > for >=', 'a.n > 3 and a.n > b.n'), ('with ≥ for >', 'a.n >= 3 and a.n ≥ b.n'),
                                                          ('without "a.n >= 3"', 'a.n > b.n'), ('without "a.n > b.n"', 'a.n >= 3')])
        self.assertEqual(said('a.p and a.q or a.r'), [('without "a.p and a.q"', 'a.r'), ('without "a.r"', 'a.p and a.q'),
                                                      ('without "a.p"', 'a.q or a.r'), ('without "a.q"', 'a.p or a.r')])
        self.assertEqual(said('(a.p or not a.q) and a.r = "x < y or z"'), [
            ('without "(a.p or not a.q)"', 'a.r = "x < y or z"'), ('without "a.r = "x < y or z""', '(a.p or not a.q)'),
            ('without "a.p"', '(not a.q) and a.r = "x < y or z"'), ('without "not a.q"', '(a.p) and a.r = "x < y or z"')])
        self.assertEqual(said('a.p and some Open item i: i.a = a or i.b', names=['Open item']), [
            ('without "a.p"', 'some Open item i: i.a = a or i.b'), ('without "some Open item i: i.a = a or i.b"', 'a.p'),
            ('without "i.a = a"', 'a.p and some Open item i: i.b'), ('without "i.b"', 'a.p and some Open item i: i.a = a')])
        self.assertEqual(said('some Open item list i: i.a = "Open item · x" or i.b < 1', names=['Open item', 'Open item list']), [
            ('with ≤ for <', 'some Open item list i: i.a = "Open item · x" or i.b ≤ 1'), ('without "i.a = "Open item · x""', 'some Open item list i: i.b < 1'),
            ('without "i.b < 1"', 'some Open item list i: i.a = "Open item · x"')])
        self.assertEqual([wrong for _, wrong in said('a.n <= 1 or a.n >= 2 or a.n ≤ 3 or a.n ≥ 4 or a.n > 5')[:5]], [
            f'a.n {a} 1 or a.n {b} 2 or a.n {c} 3 or a.n {d} 4 or a.n {e} 5' for a, b, c, d, e in (
                ('<', '>=', '≤', '≥', '>'), ('<=', '>', '≤', '≥', '>'), ('<=', '>=', '<', '≥', '>'), ('<=', '>=', '≤', '>', '>'), ('<=', '>=', '≤', '≥', '≥'))])
        self.assertEqual(said('a.p and a.s is not shut or lost'), [('without "a.p"', 'a.s is not shut or lost'), ('without "a.s is not shut or lost"', 'a.p'),
                                                                   ('without "shut"', 'a.p and a.s is not lost'), ('without "lost"', 'a.p and a.s is not shut')])
        self.assertEqual(said('count of (Item i: i.a and i.b) + 1', 'Condition', 'Expression'), [
            ('without "i.a"', 'count of (Item i: i.b) + 1'), ('without "i.b"', 'count of (Item i: i.a) + 1')])
        self.assertEqual(said('then when a.p and a.q, a.n becomes (a.r or a.p); for every Item i with i.a and i.b: i.a becomes no [R1]', 'Rule'), [
            ('without "when a.p and a.q,"', 'then a.n becomes (a.r or a.p); for every Item i with i.a and i.b: i.a becomes no [R1]'),
            ('without "a.p"', 'then when a.q, a.n becomes (a.r or a.p); for every Item i with i.a and i.b: i.a becomes no [R1]'),
            ('without "a.q"', 'then when a.p, a.n becomes (a.r or a.p); for every Item i with i.a and i.b: i.a becomes no [R1]'),
            ('without "a.r"', 'then when a.p and a.q, a.n becomes (a.p); for every Item i with i.a and i.b: i.a becomes no [R1]'),
            ('without "a.p"', 'then when a.p and a.q, a.n becomes (a.r); for every Item i with i.a and i.b: i.a becomes no [R1]'),
            ('without "with i.a and i.b"', 'then when a.p and a.q, a.n becomes (a.r or a.p); for every Item i: i.a becomes no [R1]'),
            ('without "i.a"', 'then when a.p and a.q, a.n becomes (a.r or a.p); for every Item i with i.b: i.a becomes no [R1]'),
            ('without "i.b"', 'then when a.p and a.q, a.n becomes (a.r or a.p); for every Item i with i.a: i.a becomes no [R1]')])

    def test_who_may_do_it(self):
        """one of two roles forgotten, or that not everybody may"""
        two = self.TRIP.replace('by Keeper', 'by Keeper, Head packer').replace('  Packing list: a list', '  Head packer is a Person: someone who packs.\n    p is a Head packer means p in heads\n  Packing list: a list')
        two = two.replace('take(known list Packing list, known outing)', 'take(known list Packing list,\n      known outing)').replace('away [bob]', 'away [bob], heads [cat]')
        self.assertEqual([f for f in fllc.check_text(two, light=True).findings if f[0] == 'error'], [])
        got = mistakes.in_roles(story.alone(two, 'take'), 'take')['by']
        self.assertEqual([(what, next(l for l in bent.split('\n') if 'take(' in l)) for what, bent in got], [
            ('by without "Keeper"', '  take(known list Packing list, known outing) by Head packer'), ('by without "Head packer"', '  take(known list Packing list, known outing) by Keeper'),
            ('by forgotten', '  take(known list Packing list, known outing)')])
        self.assertEqual([what for what, _ in mistakes.in_roles(self.TRIP, 'take')['by']], ['by forgotten'])
        self.assertEqual(mistakes.in_roles(self.TRIP, 'count_up'), {})
        self.assertEqual(len({str(making._refusals(fllc.Spec(bent))) for _, bent in got} | {str(making._refusals(fllc.Spec(story.alone(two, 'take'))))}), 4)
        anyone = story.alone(self.TRIP.replace('by Keeper', 'by Keeper, Person'), 'take')            # a kind of thing: no word says who that is
        self.assertEqual([making._refusals(fllc.Spec(bent)) == making._refusals(fllc.Spec(anyone)) for _, bent in mistakes.in_roles(anyone, 'take')['by']], [False] * 3)
        _, tests, slip = story.tests_of((two, None, 'take'))
        self.assertEqual(slip, [])
        head = lambda p, who: who in p.test['lists']['heads']
        for who, fails in ((lambda p, who: Trips.keeper(p, who) or head(p, who), False), (Trips.keeper, True), (head, True), (lambda p, who: True, True)):
            self.assertEqual(any(play(type('Other', (Trips,), {'keeper': who}), t) for t in tests), fails)

    def test_quotes_in_a_rule(self):
        """a comma, a bracket and two spaces between quotes are no part of the rule"""
        shop = self.TRIP.replace('then list.taken becomes yes; emits taken(list, name = title(outing))', 'then when title(outing) = "a,  (b" and outing.end > 3, list.taken becomes yes; emits taken(list)')
        got = [next(l.strip() for l in bent.split('\n') if '[T3]' in l) for what, bent in mistakes.in_rules(shop, 'take')['T3'] if what != 'T3 forgotten']
        self.assertEqual(got, [f'then {x} [T3]' for x in (
            'when title(outing) = "a,  (b" and outing.end ≥ 3, list.taken becomes yes; emits taken(list)', 'list.taken becomes yes; emits taken(list)',
            'when outing.end > 3, list.taken becomes yes; emits taken(list)', 'when title(outing) = "a,  (b", list.taken becomes yes; emits taken(list)',
            'when title(outing) = "a,  (b" and outing.end > 3, emits taken(list)', 'when title(outing) = "a,  (b" and outing.end > 3, list.taken becomes yes')])

    def test_a_rule_that_others_give_way_to(self):
        shop = self.TRIP.replace('as worn  [T1]', 'unless T3 as worn  [T1]\n    refuses outing.end = 7 unless T30 as seven  [T4]\n    then when outing.end > 90, emits long(outing)  [T30]')
        gone = dict(mistakes.in_rules(shop, 'take')['T3'])['T3 forgotten']
        self.assertIn('refuses list is worn as worn', gone)
        self.assertIn('refuses outing.end = 7 unless T30 as seven', gone)

    def test_one_side_of_a_number(self):
        """`balance ≠ 0` read as `balance < 0`: a mistake of numbers, and none of people"""
        self.assertEqual(mistakes.other_side('refuses a.n ≠ 0 as bad [R1]', (), 'Rule'), [('with < for ≠', 'refuses a.n < 0 as bad [R1]'), ('with > for ≠', 'refuses a.n > 0 as bad [R1]')])
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'examples', 'bank', 'accounts.fll')
        with open(path, encoding='utf-8') as f:
            text = f.read()
        one_sided = lambda cmd: [what for its in mistakes.of(text, cmd).values() for what, _ in its if re.search('for [≠=]', what)]
        self.assertEqual(one_sided('close'), ['R7 with < for ≠', 'R7 with > for ≠'])
        self.assertEqual(one_sided('transfer'), [], 'source = target: of two accounts none is less')

    def test_what_is_forgotten_as_a_whole(self):
        """`if …`, `when …,`, `with …` and the word before a kind: they stand next to no `and` or `or`"""
        said = lambda text, rule='Rule': [wrong for _, wrong in mistakes.misread(text, (), {}, rule)]
        self.assertEqual(said('requires a.p if b.given unless R2 else late [R1]'), ['requires a.p unless R2 else late [R1]'])
        self.assertEqual(said('requires a.p else late [R1]'), [])
        self.assertEqual(said('then when a.p, a.q becomes no [R1]'), ['then a.q becomes no [R1]'])
        self.assertEqual(said('then for every Item i with i.p: create Tag new with item = i [R1]'), ['then for every Item i: create Tag new with item = i [R1]'])
        self.assertEqual(said('refuses some open Item i: i.p as used [R1]'), ['refuses some Item i: i.p as used [R1]'])
        self.assertEqual(said('no two open Item i, j: i.n = j.n', 'Condition'), ['no two Item i, j: i.n = j.n'])
        self.assertEqual(said('count of (open Item i: i.p)', 'Expression'), ['count of (Item i: i.p)'])

    def test_a_condition_after_a_value(self):
        """`a.s is shut or quick`, and `quick` is an input: for the checker that is no value of a.s but a condition of its own"""
        said = lambda text: mistakes.misread(text, (), {'quick': {'quick', 'slow'}, 'late': set()}, 'Condition')
        self.assertEqual(said('a.p and a.s is shut or quick'), [('without "a.p and a.s is shut"', '(quick)'), ('without "(quick)"', 'a.p and a.s is shut'),
                                                                ('without "a.p"', 'a.s is shut or (quick)'), ('without "a.s is shut"', 'a.p or (quick)')])
        self.assertEqual(said('a.s is shut or lost or late or quick and a.p')[0], ('without "a.s is shut or lost"', '(late) or (quick) and a.p'))
        self.assertEqual(said('a.s is slow or quick'), [('without "slow"', 'a.s is quick'), ('without "quick"', 'a.s is slow')])            # of what can be slow
        self.assertEqual(said('a.s is quick or lost'), [('without "quick"', 'a.s is lost'), ('without "lost"', 'a.s is quick')])      # the first is a value
        self.assertEqual(said('a.s is late or lost'), [('without "late"', 'a.s is lost'), ('without "lost"', 'a.s is late')])          # also when it is an input
        self.assertEqual(mistakes.inputs(fllc.Spec(self.TRIP), ['torn', 'quick']), {'torn': {'open', 'shut', 'torn', 'lost'}, 'quick': set()})
        rooms = self.TRIP.replace('known list Packing list, known outing) by', 'known list Packing list, known outing, quick yes/no) by')
        rooms = rooms.replace('refuses list is worn as worn', 'refuses list.when_little and list.state is torn or quick as worn')
        for what, spec in all_mistakes(story.alone(rooms, 'take'), 'take'):
            self.assertEqual([f for f in fllc.check_text(spec, light=True).findings if f[0] == 'error'], [], what)
        _, tests, slip = story.tests_of((rooms, None, 'take'))
        self.assertEqual(slip, [])
        self.assertIn('shows T1 without "list.when_little"', [t['about'] for t in tests])
        held = rooms.replace('or quick as worn', 'or held(list, quick) as worn').replace('    l is lost means', '    held(l Packing list, wet yes/no) means l.taken and l.state is shut or wet\n    l is lost means')
        self.assertEqual([what for what, _ in mistakes.in_words(held, 'take')['held(…)']], [f'held(…) without "{w}"' for w in (
            'l.taken and l.state is shut', '(wet)', 'l.taken', 'l.state is shut')])

    def test_a_mistake_that_the_checker_cannot_read(self):
        """is not counted as shown: the checker leaves the rule out that it cannot read, and then everything is another answer"""
        own = story.alone(self.TRIP, 'take')
        _, _, have, _ = making._made(((self.TRIP, None, 'take'), False))
        bent = own.replace('refuses list is worn', 'refuses list.state is outing')
        self.assertEqual([f[1] for f in fllc.check_text(bent, light=True).findings if f[0] == 'error'], ['T3'])
        self.assertFalse(making._shows(bent, have))
        self.assertTrue(making._shows(own.replace('refuses list is worn', 'refuses list.state is open'), have))
        bent = own.replace('list.taken becomes yes', 'list.taken becomes 3')
        self.assertEqual([f[1] for f in fllc.check_text(bent, light=True).findings if f[0] == 'error'], ['T4'])
        self.assertFalse(making._shows(bent, have))

    def lean(self, text, cmd):
        spec = fllc.check_text(text, light=True)
        self.assertEqual([f for f in spec.findings if f[0] == 'error'], [])
        return {rule: {mistakes.word_of(spec.says[n]) for n in ns} for rule, ns in mistakes.leans(spec, cmd).items()}

    def test_the_words_a_rule_leans_on(self):
        """also through another word, in a value, in what an event is sent with, in what a `for every` goes through, and in `by`"""
        self.assertEqual(self.lean(self.TRIP, 'take'), {'Exists(list)@take': set(), 'Exists(Outing)@take': set(), 'T1': {'"is worn"'},
                                                        'T2': {'fits(…)', 'late(…)'}, 'T3': {'title(…)'}, 'by': {'"is a Keeper"'}})
        self.assertEqual(self.lean(self.TRIP, 'count_up'), {'Exists(Outing)@count_up': set(), 'C1': {'lists(…)', '"is worn"', 'fits(…)', 'late(…)'},
                                                            'C2': {'late(…)'}, 'by': set()})
        self.assertEqual(self.lean(self.TRIP, 'lose')['L1'], set())       # `lost Packing list`: the value `lost`, not the word
        more = self.TRIP.replace('taken yes/no\n', 'taken yes/no, on Outing, part optional Packing list tree\n').replace('    l is lost means', """    l is open means l.when_little
    l is On the road means l.taken
    l is inside today means l.taken
    first(o Outing) gives Outing
    pack(o Outing) gives Packing list
    o is soon means o.end < 9
    l is lost means""").replace('lose(known list Packing list)', 'lose(known list Packing list, count Outing, soon yes/no)')
        for asks, words in {'some worn Packing list l: l.state is shut or lost': {'"is worn"'}, 'list.on is soon': {'"is soon"'}, 'count.end > 3': set(),
                            'count of (Packing list l: l.taken) > 2 and late(count)': {'late(…)'}, 'list is worn or soon': {'"is worn"'},
                            'list is on the road': {'"is On the road"'}, 'list is inside pack(list.on)': {'pack(…)'}, 'list is inside today': {'"is inside today"'},
                            'sum of end_of(list.on) over (worn Packing list l: l is open) > 1': {'end_of(…)', '"is worn"', '"is open"'},
                            'not (late(first(list.on))) and actor in keepers': {'late(…)', 'first(…)'}}.items():
            text = more.replace('    first(o', '    end_of(o Outing) means o.end + 1\n    first(o').replace('some lost Packing list l: l ≠ list and l.taken', asks)
            self.assertEqual(self.lean(text, 'lose')['L1'], words, asks)
        for does, words in {'list.taken becomes (list is worn)': {'"is worn"'}, 'emits told(late(list.on))': {'late(…)'}, 'emits told(count = title(list.on))': {'title(…)'},
                            'create Outing new with end = 3, little = (list is open), rain = no': {'"is open"'},
                            'for every Packing list l with l is worn: l.taken becomes (l is open)': {'"is worn"', '"is open"'}}.items():
            self.assertEqual(self.lean(more.replace('when some lost Packing list l: l ≠ list and l.taken, list.taken becomes no', does), 'lose')['L1'], words, does)
        for name, phrase in (('Keeper', 'a Keeper'), ('Owner', 'an Owner'), ('Owner', 'Owner')):
            text = self.TRIP.replace('p is a Keeper', f'p is {phrase}').replace('Keeper', name)
            self.assertEqual(self.lean(text, 'take')['by'], {f'"is {phrase}"'})
            both = text.replace('  Packing list: a list', '    p is Keeper means p in away\n    p is Owner means p in away\n  Packing list: a list', phrase != 'Owner')
            self.assertEqual(self.lean(both, 'take')['by'], {f'"is {phrase}"'})
        usher = both.replace('Owner', 'Usher')
        self.assertEqual(self.lean(usher.replace('p is Usher means p in keepers', 'p is an Usher means p in keepers'), 'take')['by'], {'"is an Usher"'})
        account = self.TRIP.replace('by Keeper', 'by Clerk').replace('  Keeper is a Person', '  Clerk: an account of someone at the desk.\n    who Person, gone yes/no\n    p is Clerk means some Clerk c: c.who = p and not c.gone\n  Keeper is a Person')
        self.assertEqual(self.lean(account, 'take')['by'], {'"is Clerk"'})       # what has fields and is no person is no `actor is a Clerk`
        helper = self.TRIP.replace('by Keeper', 'by Helper').replace('  Keeper is a Person', '  Helper is a Person: someone who helps.\n    since count\n    p is Helper means p in away\n  Keeper is a Person')
        self.assertEqual(self.lean(helper, 'take')['by'], set())         # `actor is a Helper`: a kind of person, and no word

    def test_the_kind_a_word_belongs_to(self):
        """`order.delivery is late` asks the word, though `late` is also what the delivery of a parcel can be"""
        shop = """context Shop
glossary
  Delivery: a delivery.
    due count, done yes/no
    d is late means d.due < 5 and not d.done
  Order: an order.
    delivery Delivery
  Parcel: a parcel.
    delivery fast | late
commands
  stop(known order)
    refuses order.delivery is late as late  [S1]
    then create Parcel new with delivery fast  [S2]
"""
        self.assertEqual(self.lean(shop, 'stop')['S1'], {'"is late"'})
        shop = shop.replace('refuses order.delivery is late', 'refuses some late Delivery d: d = order.delivery')
        self.assertEqual(self.lean(shop, 'stop')['S1'], {'"is late"'})

    def test_every_mistake_in_a_word(self):
        """of each word that the command leans on; the sentence is written anew in its place, and nothing else"""
        got = {c: [w for w, _ in all_mistakes(story.alone(self.TRIP, c), c) if not re.match(r'[TCL]\d', w)] for c in ('take', 'count_up', 'lose')}
        late, fits = [f'late(…) {w}' for w in ('with ≥ for >', 'without "o.end > 19"', 'without "o.rain"')], [
            f'fits(…) without "{w}"' for w in ('(not l.when_little or o.little)', 'late(o)', 'not l.when_little', 'o.little')]
        worn = ['"is worn" without "shut"', '"is worn" without "torn"']
        self.assertEqual(got, {'take': ['by forgotten', '"is a Keeper" without "p in keepers"', '"is a Keeper" without "not p in away"'] + worn + late + fits,
                               'count_up': worn + late + fits + ['lists(…) without "worn"', 'lists(…) without "fits(l, o)"', 'lists(…) without "not l.taken"'], 'lose': []})
        self.assertEqual({w: [bent.count(line) for line in self.TRIP.split('\n') if bent.count(line) != 1 and self.TRIP.count(line) == 1]
                          for w, bent in mistakes.in_words(self.TRIP, 'take')['fits(…)']}, {w: [0, 0] for w in fits})
        bent = dict(mistakes.in_words(self.TRIP, 'take')['fits(…)'])['fits(…) without "o.little"']
        self.assertIn('    fits(l Packing list, o Outing) means (not l.when_little) and late(o)\n    lists(o Outing) means', bent)
        twice = self.TRIP.replace('o.end > 19 or o.rain', 'o.end > 19 or o.end > 24 or o.end > 24')
        self.assertEqual([w for w, _ in mistakes.in_words(twice, 'take')['late(…)']], [f'late(…) {w}' for w in (
            'with ≥ for >', 'with ≥ for > (2)', 'with ≥ for > (3)', 'without "o.end > 19"', 'without "o.end > 24"', 'without "o.end > 24" (2)')])
        for c in ('take', 'count_up'):
            for w, bent in all_mistakes(self.TRIP, c):
                self.assertEqual([f for f in fllc.check_text(bent, light=True).findings if f[0] == 'error'], [], w)

    def test_where_a_sentence_stands(self):
        """under a definition of two lines, after one whose name starts alike, in a second `glossary`; and quotes keep their spaces"""
        shop = self.TRIP.replace('  Outing: a day out.\n', """  Outing: a day out,
      with or without the little one.
""").replace('    late(o Outing) means', """    late_and_dry(o Outing) means o.end > 21 and not o.rain
    late_and_wet(o Outing) means o.end > 21 and o.rain
    late(o Outing) means""")
        shop += """glossary
  Note: a note.
    text text, old yes/no
    n is odd means n.text = "a  ·  b" and n.old
"""
        shop = shop.replace('  count_up(known outing)\n', '  count_up(known outing, known note)\n    refuses late_and_wet(outing) and note is odd as odd  [C0]\n')
        self.assertEqual([f for f in fllc.check_text(shop, light=True).findings if f[0] == 'error'], [])
        got = {w: [next(l.strip() for l in bent.split('\n') if l not in shop.split('\n')) for _, bent in its] for w, its in mistakes.in_words(shop, 'count_up').items()}
        self.assertEqual(got['late_and_wet(…)'], [f'late_and_wet(o Outing) means {x}' for x in ('o.end ≥ 21 and o.rain', 'o.rain', 'o.end > 21')])
        self.assertEqual(got['late(…)'][0], 'late(o Outing) means o.end ≥ 19 or o.rain')
        self.assertEqual(got['"is odd"'], ['n is odd means n.old', 'n is odd means n.text = "a  ·  b"'])

    def test_a_template_is_no_rule_of_the_command(self):
        shop = self.TRIP.replace('  count_up(known outing)\n', '  count_up(outing)\n    apply Exists(outing)\n')
        self.assertEqual([f for f in fllc.check_text(shop, light=True).findings if f[0] == 'error'], [])
        self.assertEqual(list(mistakes.in_rules(shop, 'count_up')), ['C1', 'C2'])

    def test_a_word_of_another_file_is_not_tried(self):
        shop = self.TRIP.replace('  Outing: a day out.\n', '  Outing: a day out.\n    published by House\n')
        self.assertEqual(list(mistakes.in_words(self.TRIP, 'take')), ['"is a Keeper"', '"is worn"', 'late(…)', 'fits(…)'])
        self.assertEqual(list(mistakes.in_words(shop, 'take')), ['"is a Keeper"', '"is worn"'])

    def test_a_mistake_in_a_word_fails_a_test(self):
        """and is told of when nothing can show it: `count_up` lets every outing with the little one through anyway"""
        found = {c: (tests, slip) for c, tests, slip in story.tests_for([(self.TRIP, None, c) for c in ('take', 'count_up')])}
        self.assertEqual({c: slip for c, (_, slip) in found.items()}, {'take': [], 'count_up': ['fits(…) without "o.little"']})
        failing = lambda c, **less: [t['id'] for t in found[c][0] if play(type('Less', (Trips,), less), t)]
        for c in found:
            self.assertEqual(failing(c), [])
            for less in ({'with_little': False}, {'late_at': 20}, {'late_at': 18}, {'both': False}):
                self.assertTrue(failing(c, **less), (c, less))
        self.assertTrue(failing('take', without_away=False))

    def test_the_examples_about_a_word(self):
        """an example that is at hand is tried first when it is about a rule that leans on the word"""
        _, own, have, by = making._made(((self.TRIP, None, 'count_up'), False))
        word = 'fits(…) without "o.little"'
        its = [x for x in by['fits(…)'] if x[0] == word]
        self.assertEqual(making._search((own, 'count_up', 'fits(…)', its, have)), [('slip', word)])           # the solver is sure
        with no_answer():
            (kind, what, _, _, about, *_), = making._search((own, 'count_up', 'fits(…)', its, have))
        self.assertEqual((kind, what, about), ('late', word, r'\b(C1|enough)\b'))
        own = story.alone(self.TRIP, 'take')
        with no_answer():
            (*_, about, _), = making._search((own, 'take', '"is a Keeper"', [('nothing', own)], []))
        self.assertEqual(about, r'\b(by|forbidden)\b')

    def test_a_word_that_refuses_and_one_that_does_not(self):
        """a mistake that leaves what is refused as it is, is tried only on what is accepted. A word may change what is refused though every
        rule reads as before: a word that a refusal leans on, also through another word, through the rule it gives way to, or in `by`"""
        shop = self.TRIP.replace('else no_fit', 'unless T4 else no_fit').replace('  count_up(', '    then when tight(outing), outing.end becomes 0  [T4]\n  count_up(') \
            .replace('    title(o Outing)', '    tight(o Outing) means o.end > 90 and o.rain\n    loose(o Outing) means o.end > 80 and o.rain\n    title(o Outing)') \
            .replace('name = title(outing)', 'name = title(outing), loose = loose(outing)')
        own = story.alone(shop, 'take')
        self.assertEqual([f for f in fllc.check_text(own, light=True).findings if f[0] == 'error'], [])
        as_before = lambda bent: making._refusals(fllc.Spec(bent)) == making._refusals(fllc.Spec(own))
        self.assertEqual({w: {as_before(bent) for _, bent in its} for w, its in mistakes.in_words(own, 'take').items()},
                         {'"is a Keeper"': {False}, '"is worn"': {False}, 'late(…)': {False}, 'fits(…)': {False}, 'tight(…)': {False}, 'loose(…)': {True}})


if __name__ == '__main__':
    unittest.main()
