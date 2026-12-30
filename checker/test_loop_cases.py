#!/usr/bin/env python3
"""loop/cases.py: a case of the product, played on a spec, comes out the same or otherwise. Run: python3 test_loop_cases.py"""
import os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
LOOP = os.path.join(HERE, '..', 'loop')
sys.path[:0] = [HERE, LOOP]
import cases

with open(os.path.join(HERE, '..', 'examples', 'pantry.fll'), encoding='utf-8') as f:
    PANTRY = f.read()
NOTES = """context Test.Notes
uses Kernel.Person

glossary
  Member is a Person: someone listed in setting people.
    p is a Member means p in people
  Writer is a Person: someone who writes notes, with a pen.
    pen text
  Note: a note; an urgent one is not written twice.
    kind plain | urgent, title optional text, writer optional Writer
    similar(a text, b text) gives yes/no
  Mark: a mark on a note: add_note makes one by itself, mark makes one with a name.
    note Note fixed

settings
  people [ann]

commands
  add_note(new Note id, kind, title) by Member
    refuses kind is urgent and some Note n: similar(n.title, title) as seen  [N1]
    then create Note id with kind, title; create Mark new with note = id    [N2]

  mark(new Mark id, known note) by Member
    then create Mark id with note  [N3]
"""
SHELF = """context Test.Shelf
uses Kernel.Person

glossary
  Member is a Person: someone listed in setting people.
    p is a Member means p in people
  Box: a box on the shelf, open or not, with how often it was labelled.
    open yes/no, n count, tag text, free period, day optional date, kind plain | fancy
    labels(b Box) means count of (Label l: l.box = b)
    busy(b Box) means b.n > 2
    near(a Box, b Box) means a.n = b.n
    left(b Box) means most - b.n
    days(b Box) means b.day - today
    twice(n count) means n + n
    rank(b Box) gives count
    sort(b Box) means b.kind
  Spare Label: a label that nobody uses yet.
    n count
  Label: a label on a box: label_open makes one for every open box, add_label makes one with a name.
    box Box fixed, was count, who Person
    old(l Label) means l.was > 3

settings
  people [ann], most 9

commands
  fill(known box, most count) by Member
    then box.n becomes most  [S10]

  label_open(extra count) by Member
    then for every Box b with b.open: b.n becomes b.n + 1;
      for every Box b with b.open: create Label new with box = b, was = b.n + extra, who = actor  [S1]

  add_label(new Label id, known box) by Member
    then create Label id with box, was = box.n, who = actor  [S2]

  tag_box(known box, tag) by Member
    refuses tag = "none" as no_word                          [S3]
    refuses box.tag = "fixed" as fixed                       [S4]
    refuses tag = "Spare Label" as spare                     [S7]
    then when tag is empty, box.tag becomes "plain"          [S5]
    then when not tag is empty, box.tag becomes tag          [S6]

  set_free(known box, free) by Member
    refuses free.end < free.start as backwards               [S9]
    then box.free becomes free                               [S8]
"""
DAY = 1440
NOW = 20000 * DAY + 600
ANN = {'actor': 'ann', 'lists': {'people': ['ann']}}
ref = lambda name: {'ref': name}


def play(case, text=PANTRY):
    return cases.play_all(text, [{'name': 'case', **ANN, **case}])[0][1]


DESK = """context Test.Desk
uses Kernel.Person

glossary
  Member is a Person: someone who may borrow.
    name text
  Guest is a Person: someone who only looks.
    from_who text
  Clerk is a Person: someone listed in setting people.
    p is a Clerk means p in people
  Book: a book.
    n count
  Loan: a book that somebody has.
    book Book, fee count
  Slip: a slip.
    nr count
  Card: a card of somebody.
    of Person

settings
  people [ann]

commands
  lend(new Loan id, known book)
    then create Loan id with book, fee = 0                     [L1]
    then create Loan new with book, fee = 1                    [L2]

  lend_back(new Loan id, known book)
    then create Loan new with book, fee = 1                    [B1]
    then create Loan id with book, fee = 0                     [B2]

  pack(known book, like optional Loan)
    then create Slip new with nr = 1; create Loan new with book, fee = 3    [P1]
    then create Slip new with nr = 2                           [P2]
    then create Loan new with book, fee = 4                    [P3]

  stamp(new Slip id)
    then create Slip id with nr = 9                            [S1]

  enrol(name)
    then create Member new with name                           [E1]

  join(new Member id, name)
    then create Member id with name                            [J1]

  pair(who Person, name)
    refuses some Member m: m = who as member_already           [A1]
    then create Member who with name                           [A2]
    then create Member new with name = "pair"                  [A3]

  me(name)
    refuses some Member m: m = actor as member_already         [M1]
    then create Member actor with name                         [M2]
    then create Member new with name = "pair"                  [M3]

  look(who Person)
    then create Slip new with nr = 5                           [K1]

  visit(name text)
    then create Guest new with from_who = name                 [V1]

  close()
    refuses some Member m: some Guest g: g = m as same_person  [C1]
    then create Slip new with nr = 7                           [C2]

  sign() by Clerk
    then create Slip new with nr = 0                           [G1]
"""


class Cases(unittest.TestCase):
    def test_a_case_the_spec_agrees_with(self):
        self.assertIsNone(play({'given': {'Recipe': {'soup': {'people': 4}}}, 'steps': [
            {'command': 'put_away', 'inputs': {'recipe': ref('soup')}, 'then': {'after': {'Recipe': {'soup': {'away': True, 'people': 4}}}}},
            {'command': 'put_away', 'inputs': {'recipe': ref('soup')}, 'then': {'rejected': ['away']}},
            {'command': 'bring_back', 'inputs': {'recipe': ref('soup')}, 'then': {'after': {'Recipe': {'soup': {'away': False}}}}}]}))

    def test_the_spec_lets_through_what_the_product_refuses(self):
        self.assertIn('is let through, the product refuses it as gone', play({'given': {'Product': {'milk': {'count': 2}}}, 'steps': [
            {'command': 'tick_product', 'inputs': {'product': ref('milk')}, 'then': {'rejected': ['gone']}}]}))

    def test_the_spec_refuses_for_another_reason(self):
        self.assertIn('is refused as none, the product says empty', play({'given': {'Product': {'milk': {'count': 0}}}, 'steps': [
            {'command': 'untick_product', 'inputs': {'product': ref('milk')}, 'then': {'rejected': ['empty']}}]}))

    def test_the_spec_refuses_what_the_product_lets_through(self):
        got = play({'given': {'Product': {'milk': {'count': 0}}}, 'steps': [{'command': 'untick_product', 'inputs': {'product': ref('milk')}}]})
        self.assertIn('step 1 (untick_product) is refused as none, the product lets it through', got)

    def test_a_step_without_then_must_be_let_through_and_changes_the_state(self):
        steps = [{'command': 'tick_product', 'inputs': {'product': ref('milk')}},
                 {'command': 'tick_product', 'inputs': {'product': ref('milk')}, 'then': {'after': {'Product': {'milk': {'count': 4}}}}}]
        self.assertIsNone(play({'given': {'Product': {'milk': {'count': 2}}}, 'steps': steps}))
        self.assertIn('milk.count is 3, the product has 4', play({'given': {'Product': {'milk': {'count': 1}}}, 'steps': steps}))

    def test_a_refused_step_changes_nothing(self):
        self.assertIsNone(play({'given': {'Product': {'milk': {'count': 0}}}, 'steps': [
            {'command': 'untick_product', 'inputs': {'product': ref('milk')}, 'then': {'rejected': ['none']}},
            {'command': 'tick_product', 'inputs': {'product': ref('milk')}, 'then': {'after': {'Product': {'milk': {'count': 1}}}}}]}))

    def test_who_is_not_on_the_list_is_refused(self):
        case = {'given': {'Product': {'milk': {'count': 2}}}, 'steps': [
            {'command': 'tick_product', 'inputs': {'product': ref('milk')}, 'actor': 'bob', 'then': {'rejected': ['forbidden']}},
            {'command': 'tick_product', 'inputs': {'product': ref('milk')}, 'then': {'after': {'Product': {'milk': {'count': 3}}}}}]}
        self.assertIsNone(play(case))
        self.assertIn('is let through', play({**case, 'lists': {'people': ['ann', 'bob']}}))

    def test_settings_have_the_values_of_the_spec(self):
        add = lambda n: {'steps': [{'command': 'add_recipe', 'inputs': {'id': ref('new'), 'people': n}, 'then': {'rejected': ['silly_people']}}]}
        self.assertIsNone(play(add(41)))
        self.assertIn('is let through', play(add(40)))

    def test_a_thing_that_a_step_makes(self):
        made = {'steps': [{'command': 'add_recipe', 'inputs': {'id': ref('new'), 'people': 6},
                           'then': {'after': {'Recipe': {'new': {'people': 6, 'away': False}, '*': {'people': 6}}}, 'count': {'Recipe': 1}}}]}
        self.assertIsNone(play(made))
        made['steps'][0]['then'] = {'after': {'Recipe': {'*': {'people': 7}}}}
        self.assertIn('makes no Recipe with {"people": 7}', play(made))
        made['steps'][0]['then'] = {'count': {'Recipe': 2}}
        self.assertIn('there are 1 Recipe, the product has 2', play(made))

    def test_a_thing_points_to_another_and_a_second_one_is_refused(self):
        given = {'Recipe': {'soup': {'people': 4}}, 'Menu': {'feast': {'quarters': 8}}}
        dish = lambda name: {'command': 'add_dish', 'inputs': {'id': ref(name), 'menu': ref('feast'), 'recipe': ref('soup')}}
        self.assertIsNone(play({'given': given, 'steps': [
            {**dish('d1'), 'then': {'after': {'Dish': {'d1': {'menu': ref('feast'), 'recipe': ref('soup')}}, 'Menu': {'feast': {'dishes': 1}}}}},
            {**dish('d2'), 'then': {'rejected': ['twice']}}]}))
        self.assertIn('d1.recipe is {"ref": "soup"}', play({'given': {**given, 'Recipe': {'soup': {'people': 4}, 'stew': {'people': 2}}}, 'steps': [
            {**dish('d1'), 'then': {'after': {'Dish': {'d1': {'recipe': ref('stew')}}}}}]}))

    def test_days_a_choice_and_a_text(self):
        today = NOW // DAY
        read = lambda day, then: {'given': {'Inbox': {'box': {'waiting': 0}}}, 'now': NOW, 'steps': [
            {'command': 'read_ticket', 'inputs': {'id': ref('t'), 'key': 'shop-1', 'day': day, 'inbox': ref('box')}, 'then': then}]}
        self.assertIsNone(play(read(today - 3, {'after': {'Ticket': {'t': {'status': 'waiting', 'key': 'shop-1'}}, 'Inbox': {'box': {'waiting': 1}}}})))
        self.assertIsNone(play(read(today - 15, {'after': {'Ticket': {'t': {'status': 'history'}}, 'Inbox': {'box': {'waiting': 0}}}})))
        self.assertIn('t.status is "history", the product has "waiting"', play(read(today - 15, {'after': {'Ticket': {'t': {'status': 'waiting'}}}})))
        seen = {'given': {'Inbox': {'box': {'waiting': 1}}, 'Ticket': {'old': {'key': 'shop-1', 'status': 'waiting', 'day': today}}}, 'now': NOW, 'steps': [
            {'command': 'read_ticket', 'inputs': {'id': ref('t'), 'key': 'shop-1', 'day': today, 'inbox': ref('box')}, 'then': {'rejected': ['seen']}},
            {'command': 'read_ticket', 'inputs': {'id': ref('t'), 'key': 'shop-2', 'day': today, 'inbox': ref('box')}, 'then': {'count': {'Ticket': 2}}}]}
        self.assertIsNone(play(seen))

    def test_a_step_at_its_own_moment(self):
        today = NOW // DAY
        price = lambda day, then: {'command': 'receipt_price', 'inputs': {'product': ref('milk'), 'price': 120, 'day': day}, 'then': then}
        self.assertIsNone(play({'given': {'Product': {'milk': {'price': 100, 'price_day': today}}}, 'steps': [
            price(today - 1, {'rejected': ['older']}), price(today + 1, {'after': {'Product': {'milk': {'price': 120, 'price_day': today + 1}}}})]}))

    def test_what_the_spec_cannot_say_counts_as_otherwise(self):
        got = cases.play_all(PANTRY, [{'name': 'a', 'missing': 'no command that throws a product away'}])
        self.assertEqual(got, [('a', 'no command or field for it: no command that throws a product away')])

    def test_an_outcome_that_can_be_told_in_two_ways(self):
        given = {'Recipe': {'soup': {'people': 4}}, 'Menu': {'feast': {'quarters': 8}}, 'Dish': {'d1': {'menu': ref('feast'), 'recipe': ref('soup')}}}
        dish = {'command': 'add_dish', 'inputs': {'id': ref('d2'), 'menu': ref('feast'), 'recipe': ref('soup')}}
        refused = {'given': given, **ANN, 'steps': [{**dish, 'then': {'rejected': ['twice']}}]}
        nothing = {'given': given, **ANN, 'steps': [{**dish, 'then': {'count': {'Dish': 1}}}]}
        wrong = {'given': given, **ANN, 'steps': [{**dish, 'then': {'rejected': ['full']}}]}
        play = lambda *cs: cases.play_all(PANTRY, [{'name': 'a', 'either': list(cs)}])[0][1]
        self.assertIsNone(play(nothing, refused))
        self.assertIsNone(play(refused, wrong))
        got = play(nothing, wrong)
        self.assertIn('is refused as twice, the product lets it through', got)
        self.assertIn(' / or: ', got)
        self.assertIn('the product says full', got)

    def test_a_thing_made_without_a_name_leaves_the_place_of_a_later_name_free(self):
        self.assertIsNone(play({'steps': [
            {'command': 'add_note', 'inputs': {'id': ref('n1'), 'kind': 'plain', 'title': 'milk'}, 'then': {'count': {'Mark': 1}}},
            {'command': 'mark', 'inputs': {'id': ref('m1'), 'note': ref('n1')}, 'then': {'after': {'Mark': {'m1': {'note': ref('n1')}}}, 'count': {'Mark': 2}}},
            {'command': 'add_note', 'inputs': {'id': ref('n2'), 'kind': 'plain', 'title': 'eggs'},
             'then': {'after': {'Mark': {'*': {'note': ref('n2')}, 'm1': {'note': ref('n1')}}}, 'count': {'Mark': 3}}}]}, NOTES))

    def test_a_named_function_of_an_empty_value_that_cannot_matter(self):
        given = {'Note': {'old': {'kind': 'plain', 'title': 'milk'}}}
        add = lambda kind, title, then=None: {'given': given, 'functions': {'similar': True}, 'steps': [
            {'command': 'add_note', 'inputs': {'id': ref('n1'), 'kind': kind, **({'title': title} if title else {})}, **({'then': then} if then else {})}]}
        self.assertIsNone(play(add('urgent', 'milk', {'rejected': ['seen']}), NOTES))
        self.assertIsNone(play(add('plain', 'milk', {'after': {'Note': {'n1': {'title': 'milk'}}}}), NOTES))
        self.assertIsNone(play(add('plain', None, {'after': {'Note': {'n1': {'title': None, 'kind': 'plain'}}}}), NOTES))   # not urgent: whatever similar says
        self.assertIn('cannot be played: Skip a function of an empty value', play(add('urgent', None), NOTES))        # here it does matter

    def test_a_word_that_the_tool_does_not_know_is_a_mistake(self):
        step = {'command': 'tick_product', 'inputs': {'product': ref('milk')}}
        for case, word in (({'steps': [{**step, 'then': {'gone': {'Product': ['milk']}}}]}, 'a then has no gone'),
                           ({'steps': [{**step, 'than': {'rejected': ['none']}}]}, 'a step has no than'),
                           ({'steps': [step], 'givn': {}}, 'a case has no givn'),
                           ({'steps': [{**step, 'then': {'rejected': ['none'], 'count': {'Product': 1}}}]}, 'give `rejected` alone')):
            got = play({'given': {'Product': {'milk': {'count': 1}}}, **case})
            self.assertIn('cannot be played', got or '', case)
            self.assertIn(word, got, case)
        self.assertIsNone(play({'given': {'Product': {'milk': {'count': 1}}}, 'note': 'for the reader', 'steps': [{**step, 'note': 'so is this'}]}))

    def test_a_case_that_is_written_wrongly_says_so(self):
        tick = {'command': 'tick_product', 'inputs': {'product': ref('milk')}}
        for case, word in (({'steps': [{'command': 'throw_away', 'inputs': {}}]}, 'no command throw_away'),
                           ({'steps': [{'command': 'tick_product', 'inputs': {'thing': ref('milk')}}]}, 'no input thing'),
                           ({'steps': [{'command': 'tick_product', 'inputs': {}}]}, 'needs product'),
                           ({'given': {'Fridge': {}}, 'steps': [tick]}, 'no Fridge'),
                           ({'given': {'Product': {'milk': {'colour': 1}}}, 'steps': [tick]}, 'no field colour'),
                           ({'given': {'Ticket': {'t': {'status': 'lost'}}}, 'steps': [tick]}, 'lost is not one of'),
                           ({'lists': {'cooks': ['ann']}, 'steps': [tick]}, 'no list cooks'),
                           ({'steps': []}, 'a case needs a step'),
                           ({'steps': [{**tick, 'then': {'rejected': []}}]}, 'refused for which reason'),
                           ({'given': {'Dish': {'d': {'menu': ref('feast'), 'recipe': ref('soup')}}, 'Recipe': {'soup': {}}}, 'steps': [tick]},
                            'd.menu points to feast, and there is no Menu of that name'),
                           ({'steps': [{'command': 'tick_product', 'inputs': {'product': ref('milk')}, 'then': {'count': {'Fridge': 1}}}],
                             'given': {'Product': {'milk': {}}}}, 'no Fridge')):
            self.assertIn('cannot be played', play(case) or '', case)
            self.assertIn(word, play(case), case)

    def test_a_case_without_an_actor_is_played_by_somebody_on_no_list(self):
        case = {'name': 'a', 'given': {'Product': {'milk': {'count': 1}}}, 'lists': {'people': ['ann']},
                'steps': [{'command': 'tick_product', 'inputs': {'product': ref('milk')}, 'then': {'rejected': ['forbidden']}}]}
        self.assertIsNone(cases.play_all(PANTRY, [case])[0][1])
        self.assertIn('is let through', cases.play_all(PANTRY, [{**case, 'actor': 'ann'}])[0][1])
        self.assertIsNone(cases.play_all(PANTRY, [{**case, 'actor': 'ann', 'lists': {}}])[0][1])            # nobody is on a list that is left out

    def test_a_name_for_a_thing_that_a_step_makes_without_one(self):
        """from that step on the case calls it by that name: a later step sends it, and its fields can be asked for"""
        add = lambda n, **then: {'command': 'add_note', 'inputs': {'id': ref(n), 'kind': 'plain', 'title': n}, **({'then': then} if then else {})}
        notes = lambda *steps, **more: play({'functions': {'similar': False}, **more, 'steps': list(steps)}, NOTES)
        self.assertIsNone(notes(add('a', made={'Mark': ['m']}, after={'Mark': {'m': {'note': ref('a')}}}),
                                add('b', made={'Mark': ['k']}, after={'Mark': {'k': {'note': ref('b')}, 'm': {'note': ref('a')}}}, count={'Mark': 2})))
        self.assertIn('m.note is {"ref": "a"}, the product has {"ref": "b"}', notes(add('a', made={'Mark': ['m']}), add('b', after={'Mark': {'m': {'note': ref('b')}}})))
        self.assertIsNone(notes(add('a'), add('b', made={'Mark': ['m']}, after={'Mark': {'m': {'note': ref('b')}}}), given={'Note': {'z': {}}, 'Mark': {'y': {'note': ref('z')}}}))
        shelf = lambda then, *steps, given=None: play({'given': {'Box': given or {'a': {'open': True, 'n': 1}, 'b': {}, 'c': {'open': True, 'n': 5}}}, 'functions': {}, 'steps': [
            {'command': 'label_open', 'inputs': {'extra': 2}, 'then': then}, *steps]}, SHELF)
        both = {'made': {'Label': ['first', 'second']}, 'after': {'Label': {'first': {'box': ref('a'), 'was': 3}, 'second': {'box': ref('c'), 'was': 7}}}}
        self.assertIsNone(shelf(both))                                                                      # in the order in which they are made
        self.assertIsNone(shelf(both, {'command': 'add_label', 'inputs': {'id': ref('first'), 'box': ref('b')}, 'then': {'rejected': ['duplicate_label']}}))   # it is there now
        self.assertIsNone(shelf(both, {'command': 'add_label', 'inputs': {'id': ref('third'), 'box': ref('b')}, 'then': {'after': {'Label': {'third': {'box': ref('b')}}}}},
                                {'command': 'label_open', 'inputs': {'extra': 0}, 'then': {'made': {'Label': ['x', 'y']}, 'after': {'Label': {'x': {'was': 2}, 'y': {'was': 6}, 'first': {'was': 3}}}}}))
        self.assertEqual(shelf({'made': {'Label': ['one']}}), 'step 1 (label_open) makes 2 Label without a name of its own, the case calls 1 by name')
        self.assertEqual(shelf({'made': {'Label': ['one', 'two', 'three']}}), 'step 1 (label_open) makes 2 Label without a name of its own, the case calls 3 by name')
        self.assertEqual(shelf({'made': {'Label': ['one']}}, given={'b': {}}), 'step 1 (label_open) makes no Label without a name of its own, the case calls 1 by name')
        self.assertEqual(notes(add('a', made={'Note': ['n']})), 'step 1 (add_note) makes no Note without a name of its own, the case calls 1 by name')   # it has the name that is sent
        for made in ({'Label': ['a', 'a']}, {'Box': ['a']}):                                   # a name that is taken
            self.assertIn('a is the name of another thing of this case: what a step makes gets a name of its own', shelf({'made': made}))
        self.assertIn('one is the name of another thing of this case: what', shelf({'made': {'Label': ['one', 'two']}}, {'command': 'label_open', 'inputs': {'extra': 0}, 'then': {'made': {'Label': ['one', 'two']}}}))
        for made in ({}, {'Label': []}, {'Label': 'one'}, {'Label': [ref('one')]}, ['one'], {'Label': {'one': {}}}, None):
            self.assertEqual(shelf({'made': made}), 'cannot be played: ValueError `made` holds a kind and what the new things of it are called: {"Loan": ["first"]}', made)
        self.assertIn('the spec has no Sticker', shelf({'made': {'Sticker': ['one']}}))
        self.assertIn('give `rejected` alone', shelf({'made': {'Label': ['one']}, 'rejected': ['x']}))

    def test_what_a_step_makes_with_and_without_a_name(self):
        """one under the id that is sent and others without a name, also of two kinds: only the last are called, in any alphabet"""
        self.assertEqual([f for f in cases.fllc.check_text(DESK, light=True).findings if f[0] in ('error', 'warn')], [])
        lend = lambda **then: {'command': 'lend', 'inputs': {'id': ref('l'), 'book': ref('b')}, 'then': then}
        played = lambda *steps, **more: play({'given': {'Book': {'b': {'n': 1}}}, 'functions': {}, **more, 'steps': list(steps)}, DESK)
        self.assertIsNone(played(lend(made={'Loan': ['x']}, after={'Loan': {'x': {'fee': 1}, 'l': {'fee': 0}}}, count={'Loan': 2})))
        self.assertIsNone(played({**lend(made={'Loan': ['x']}, after={'Loan': {'x': {'fee': 1}, 'l': {'fee': 0}}}), 'command': 'lend_back'}))          # the other one first
        self.assertEqual(played(lend(made={'Loan': ['x', 'y']})), 'step 1 (lend) makes 1 Loan without a name of its own, the case calls 2 by name')
        taken = 'cannot be played: ValueError l is the name of another thing of this case: what a step makes gets a name of its own'
        self.assertIsNone(played(lend(made={'Loan': ['b']}, after={'Loan': {'b': {'fee': 1, 'book': ref('b')}}})))           # a book of that name is another thing
        self.assertEqual(played(lend(made={'Loan': ['l']})), taken)                                          # that is the one that is sent
        self.assertEqual(played(lend(), {**lend(made={'Loan': ['l']}), 'inputs': {'id': ref('k'), 'book': ref('b')}}), taken)
        both = {'command': 'pack', 'inputs': {'book': ref('b')}}
        self.assertIsNone(played({**both, 'then': {'made': {'Slip': ['z', 'c'], 'Loan': ['y', 'a']}, 'after': {'Slip': {'z': {'nr': 1}, 'c': {'nr': 2}}, 'Loan': {'y': {'fee': 3}, 'a': {'fee': 4}}}}},
                                 {**both, 'then': {'made': {'Slip': ['b', 'a']}, 'after': {'Slip': {'b': {'nr': 1}, 'a': {'nr': 2}, 'z': {'nr': 1}}}, 'count': {'Loan': 4}}}))
        self.assertEqual(played({**both, 'then': {'made': {'Slip': ['z', 'c'], 'Loan': ['y']}}}), 'step 1 (pack) makes 2 Loan without a name of its own, the case calls 1 by name')
        self.assertEqual(played({**both, 'then': {'made': {'Slip': ['z'], 'Loan': ['y', 'a']}}}), 'step 1 (pack) makes 2 Slip without a name of its own, the case calls 1 by name')
        kept = {**both, 'then': {'made': {'Loan': ['y', 'a']}, 'after': {'Slip': {'*': {'nr': 2}}}}}                    # a slip without a name does not take a later one's place
        self.assertIsNone(played(kept, {'command': 'stamp', 'inputs': {'id': ref('s')}, 'then': {'after': {'Slip': {'s': {'nr': 9}}}}}))

    def test_a_person_that_a_step_makes(self):
        """nobody that the case knows by name, unless it is called so; and it can act in a later step"""
        enrol = lambda name, **then: {'command': 'enrol', 'inputs': {'name': name}, **({'then': then} if then else {})}
        played = lambda *steps, **more: play({'functions': {}, **more, 'steps': list(steps)}, DESK)
        for more in ({}, {'actor': 'ann'}, {'given': {'Member': {'bob': {'name': 'b'}}}}, {'actor': 'ann', 'lists': {'people': ['ann', 'm']}}):
            self.assertIsNone(played(enrol('x', made={'Member': ['m']}, after={'Member': {'m': {'name': 'x'}}}), **more), more)
            self.assertIsNone(played(enrol('x', made={'Member': ['m']}), enrol('y', made={'Member': ['k']}, after={'Member': {'k': {'name': 'y'}, 'm': {'name': 'x'}}}), **more), more)
        self.assertIn('there is no Member ann', played(enrol('x', after={'Member': {'ann': {'name': 'x'}}}), actor='ann'))
        self.assertIsNone(played(enrol('x', made={'Member': ['m']}), {'command': 'sign', 'inputs': {}, 'actor': 'm', 'then': {'count': {'Slip': 1}}}, actor='ann', lists={'people': ['m']}))
        self.assertIsNone(played(enrol('x', made={'Member': ['m']}), {'command': 'sign', 'inputs': {}, 'actor': 'm', 'then': {'rejected': ['forbidden']}}, actor='ann', lists={'people': ['ann']}))
        for more in ({'given': {'Member': {'bob': {}}}}, {'given': {'Guest': {'bob': {'from_who': ''}}}}):
            self.assertIn('bob is the name of another thing of this case', played(enrol('x', made={'Member': ['bob']}), **more))
        self.assertIn('m is the name of another thing', played(enrol('x', made={'Member': ['m']}), enrol('x', made={'Member': ['m']})))
        join = lambda who, **then: {'command': 'join', 'inputs': {'id': ref(who), 'name': 'j'}, 'then': then}
        self.assertIn('m is the name of another thing', played(join('m'), enrol('x', made={'Member': ['m']})))
        for steps, more in (([{**enrol('x', made={'Member': ['zoe']}), 'actor': 'zoe'}], {}), ([enrol('x', made={'Member': ['zoe']})], {'actor': 'zoe'}),      # who acts,
                            ([{'command': 'look', 'inputs': {'who': ref('zoe')}}, enrol('x', made={'Member': ['zoe']})], {}),                               # who is sent,
                            ([enrol('x', made={'Member': ['zoe']})], {'given': {'Card': {'c': {'of': ref('zoe')}}}})):                                      # whom a thing points to
            self.assertEqual(played(*steps, **more), 'cannot be played: ValueError zoe is the name of another thing of this case: what a step makes gets a name of its own')
        self.assertIsNone(played(enrol('x', made={'Member': ['m']}), {'command': 'look', 'inputs': {'who': ref('m')}}))                                     # afterwards it is
        self.assertIsNone(played(join('m'), enrol('x', made={'Member': ['k']}, after={'Member': {'k': {'name': 'x'}, 'm': {'name': 'j'}}})))

    def test_a_person_that_a_step_makes_from_one_that_is_sent(self):
        """`create Member who`: that one has its name, the other one that the step makes has none"""
        pair = lambda **then: {'command': 'pair', 'inputs': {'who': ref('zoe'), 'name': 'a'}, 'then': then}
        played = lambda *steps: play({'functions': {}, 'steps': list(steps)}, DESK)
        self.assertIsNone(played(pair(made={'Member': ['m']}, after={'Member': {'zoe': {'name': 'a'}, 'm': {'name': 'pair'}}}, count={'Member': 2})))
        self.assertEqual(played(pair(made={'Member': ['m', 'k']})), 'step 1 (pair) makes 1 Member without a name of its own, the case calls 2 by name')
        me = lambda **then: {'command': 'me', 'inputs': {'name': 'a'}, 'actor': 'ann', 'then': then}                       # `create Member actor`
        self.assertIsNone(played(me(made={'Member': ['b']}, after={'Member': {'ann': {'name': 'a'}, 'b': {'name': 'pair'}}})))
        self.assertEqual(played(me(made={'Member': ['b', 'c']})), 'step 1 (me) makes 1 Member without a name of its own, the case calls 2 by name')
        none = {'command': 'pack', 'inputs': {'book': ref('b'), 'like': None}, 'then': {'made': {'Loan': ['b', 'c']}}}           # a book b is no loan b
        self.assertIsNone(play({'given': {'Book': {'b': {'n': 1}}}, 'functions': {}, 'steps': [none]}, DESK))

    def test_two_persons_of_two_kinds_are_two(self):
        """whom a step makes without a name is nobody who is there, also not as a person of another kind"""
        for first, then in (('enrol', 'visit'), ('visit', 'enrol')):
            self.assertIsNone(play({'functions': {}, 'steps': [{'command': c, 'inputs': {'name': 'x'}} for c in (first, then)] + [
                {'command': 'close', 'inputs': {}, 'then': {'count': {'Member': 1, 'Guest': 1}}}]}, DESK))
        self.assertIsNone(play({'functions': {}, 'given': {'Guest': {'ann': {'from_who': 'a'}}}, 'steps': [{'command': 'pair', 'inputs': {'who': ref('ann'), 'name': 'a'}},
                                {'command': 'close', 'inputs': {}, 'then': {'rejected': ['same_person']}}]}, DESK))             # one who is sent can be both

    def test_a_function_knows_a_thing_that_a_step_makes_later(self):
        """what a function answers for it is said by its name, before it is there"""
        spec = NOTES.replace('  add_note(new', """  star(known mark) by Member
    refuses not bright(mark) as dim  [N4]
    then mark.note.title becomes "star"  [N5]

  add_note(new""").replace('    note Note fixed', '    note Note fixed\n    bright(m Mark) gives yes/no')
        case = lambda bright: play({'functions': {'similar': False, 'bright': bright}, 'steps': [
            {'command': 'add_note', 'inputs': {'id': ref('a'), 'kind': 'plain', 'title': 'a'}, 'then': {'made': {'Mark': ['m']}}},
            {'command': 'star', 'inputs': {'mark': ref('m')}, 'then': {'after': {'Note': {'a': {'title': 'star'}}}}}]}, spec)
        self.assertIsNone(case({'answers': [[[ref('m')], True]], 'else': False}))
        self.assertIn('is refused as dim', case({'answers': [[[ref('m')], False]], 'else': True}))

    def test_either_needs_cases_and_each_of_them_a_step(self):
        play = lambda *cs: cases.play_all(PANTRY, [{'name': 'a', 'either': list(cs)}])[0][1]
        self.assertIn('cannot be played', play())
        self.assertIn('a case needs a step', play({**ANN, 'steps': []}))
        tick = {**ANN, 'given': {'Product': {'milk': {'count': 1}}}, 'steps': [{'command': 'tick_product', 'inputs': {'product': ref('milk')}}]}
        self.assertIsNone(play(tick))
        for odd in ({'name': 'a', 'either': [tick], 'steps': [{'command': 'tick_product', 'inputs': {}, 'then': {'rejected': ['none']}}]},
                    {'name': 'a', 'either': tick}):
            self.assertIn('`either` is a list of cases to choose from, with nothing beside it', cases.play_all(PANTRY, [odd])[0][1])

    def test_yes_is_not_one(self):
        put = lambda then: {'given': {'Recipe': {'soup': {'people': 1}}}, 'steps': [{'command': 'put_away', 'inputs': {'recipe': ref('soup')}, 'then': then}]}
        self.assertIsNone(play(put({'after': {'Recipe': {'soup': {'away': True, 'people': 1}}}, 'count': {'Recipe': 1}})))
        self.assertIn('soup.away is true, the product has 1', play(put({'after': {'Recipe': {'soup': {'away': 1}}}})))
        self.assertIn('soup.people is 1, the product has true', play(put({'after': {'Recipe': {'soup': {'people': True}}}})))
        self.assertIn('there are 1 Recipe, the product has true', play(put({'count': {'Recipe': True}})))

    def test_a_thing_that_a_later_step_makes_may_be_pointed_to(self):
        given = {'Recipe': {'soup': {'people': 4}}, 'Dish': {'d0': {'menu': ref('feast'), 'recipe': ref('soup')}}}
        menu = {'command': 'add_menu', 'inputs': {'id': ref('feast'), 'day': 20000, 'quarters': 8}}
        self.assertIsNone(play({'given': given, 'steps': [{**menu, 'then': {'after': {'Menu': {'feast': {'quarters': 8}}}, 'count': {'Menu': 1, 'Dish': 1}}}]}))
        got = play({'given': given, 'steps': [{**menu, 'inputs': {**menu['inputs'], 'id': ref('lunch')}}]})
        self.assertIn('d0.menu points to feast, and there is no Menu of that name', got)

    def test_a_thing_must_say_what_it_points_to(self):
        tick = {'command': 'tick_product', 'inputs': {'product': ref('milk')}}
        got = play({'given': {'Product': {'milk': {}}, 'Recipe': {'soup': {}}, 'Dish': {'d': {'recipe': ref('soup')}}}, 'steps': [tick]})
        self.assertIn('cannot be played: ValueError a Dish needs its menu: which Menu?', got)
        add = {'command': 'add_note', 'inputs': {'id': ref('n1'), 'kind': 'plain'}}
        self.assertIsNone(play({'given': {'Note': {'old': {}}}, 'steps': [add]}, NOTES))                        # a writer may be left out
        self.assertIsNone(play({'given': {'Writer': {'wim': {'pen': 'blue'}}, 'Note': {'old': {'writer': ref('wim')}}}, 'steps': [add]}, NOTES))
        self.assertIn('old.writer points to wim, and there is no Writer of that name', play({'given': {'Note': {'old': {'writer': ref('wim')}}}, 'steps': [add]}, NOTES))

    def test_a_value_of_another_kind_than_the_spec_asks_is_a_mistake(self):
        put = {'command': 'put_away', 'inputs': {'recipe': ref('soup')}}
        for given, steps, word in (({'Recipe': {'soup': {'away': 'no'}}}, [put], '"no" is not true or false'),
                                   ({'Recipe': {'soup': {'away': 0}}}, [put], '0 is not true or false'),
                                   ({'Recipe': {'soup': {'people': '9'}}}, [put], '"9" is not a whole number'),
                                   ({'Recipe': {'soup': {'people': 4.7}}}, [put], '4.7 is not a whole number'),
                                   ({'Recipe': {'soup': {'people': True}}}, [put], 'true is not a whole number'),
                                   ({'Recipe': {'soup': {}}, 'Product': {'milk': {'barcode': 5}}}, [put], '5 is not a text between quotes'),
                                   ({'Recipe': {'soup': {}}}, [{**put, 'inputs': {'recipe': 'soup'}}], '"soup" is not a thing: {"ref": name}'),
                                   ({'Recipe': {'soup': {}}}, [{**put, 'then': {'rejected': 'away'}}], '`rejected` is a list'),
                                   ({'Recipe': {'soup': {}}}, [{**put, 'then': {'rejected': {}}}], '`rejected` is a list'),
                                   ({'Recipe': {'soup': {}}}, [{**put, 'then': {'rejected': ''}}], '`rejected` is a list'),
                                   (None, [put], 'cannot be played')):
            got = play({'given': given, 'steps': steps})
            self.assertIn('cannot be played', got or '', (given, steps))
            self.assertIn(word, got, (given, steps))
        got = play({'given': {'Note': {'old': {'kind': 'urgent', 'title': 'milk'}}}, 'functions': {'similar': 'no'},
                    'steps': [{'command': 'add_note', 'inputs': {'id': ref('n1'), 'kind': 'urgent', 'title': 'milk'}, 'then': {'rejected': ['seen']}}]}, NOTES)
        self.assertIn('"no" is not true or false', got)

    def test_a_new_thing_for_every_thing_of_a_kind(self):
        given = {'Box': {'a': {'open': True, 'n': 2}, 'b': {'open': True, 'n': 5}, 'c': {'open': False, 'n': 7}}}
        boxes = {'a': {'n': 3}, 'b': {'n': 6}, 'c': {'n': 7}}                                               # the count goes up in the same rule,
        go = lambda label, n=2: play({'given': given, 'steps': [{'command': 'label_open', 'inputs': {'extra': 10},
                                                                 'then': {'count': {'Label': n}, 'after': {'Label': {'*': label}, 'Box': boxes}}}]}, SHELF)
        self.assertIsNone(go({'box': ref('a'), 'was': 12, 'who': ref('ann')}))                              # and the label has the count of before
        self.assertIsNone(go({'box': ref('b'), 'was': 15}))
        self.assertIn('makes no Label with {"box": {"ref": "c"}}', go({'box': ref('c')}))                   # none for the box that is closed
        self.assertIn('makes no Label with {"box": {"ref": "a"}, "was": 13}', go({'box': ref('a'), 'was': 13}))
        self.assertIn('there are 2 Label, the product has 3', go({'box': ref('a')}, 3))

    def test_what_the_spec_works_out_for_a_thing(self):
        given = {'Box': {'a': {'open': True, 'n': 2}, 'b': {'open': False, 'n': 5}}, 'Label': {'l': {'box': ref('b'), 'was': 1, 'who': ref('ann')}}}
        go = lambda out: play({'given': given, 'steps': [{'command': 'label_open', 'inputs': {'extra': 0}, 'then': {'works_out': out}}]}, SHELF)
        self.assertIsNone(go({'labels': {'a': 1, 'b': 1}, 'busy': {'a': True, 'b': True}}))                 # a got a label and its count went to 3
        self.assertIn('labels(a) is 1, the product has 0', go({'labels': {'a': 0}}))
        self.assertIn('busy(a) is true, the product has false', go({'busy': {'a': False}}))
        self.assertIn('there is no Box z', go({'labels': {'z': 1}}))
        self.assertIn('labels(b) is 1, the product has 0', go({'labels': {'a': 1, 'b': 0}}))                # every thing that is named, not the first only
        for bad, why in (({'labels': {'a': True}}, 'a number'), ({'labels': {'a': '1'}}, 'a number'), ({'busy': {'a': 1}}, 'yes or no'),
                         ({'weight': {'a': 1}}, 'works out no weight'), ({'near': {'a': True}}, 'works out no near'),
                         ({'rank': {'a': 1}}, 'works out no rank'), ({'twice': {'a': 4}}, 'works out no twice'),      # a word that only gives a value; one about a number
                         ({}, '`works_out` holds'), ({'labels': {}}, '`works_out` holds'), (['labels'], '`works_out` holds'), ({'labels': 1}, '`works_out` holds')):
            self.assertIn('cannot be played', go(bad) or '', bad)                                           # (a check that checks nothing is a mistake)
            self.assertIn(why, go(bad), bad)

    def test_what_the_spec_works_out_as_one_of_its_words_and_for_a_thing_that_is_not_there_yet(self):
        given = {'Box': {'a': {'open': True, 'n': 2, 'kind': 'fancy'}, 'b': {'n': 5}}}
        first = lambda out: play({'given': given, 'steps': [
            {'command': 'label_open', 'inputs': {'extra': 0}, 'then': {'works_out': out}},
            {'command': 'add_label', 'inputs': {'id': ref('l1'), 'box': ref('b')}, 'then': {'works_out': {'old': {'l1': True}}}}]}, SHELF)
        self.assertIsNone(first({'sort': {'a': 'fancy', 'b': 'plain'}}))
        self.assertIn('sort(a) is "fancy", the product has "plain"', first({'sort': {'a': 'plain'}}))
        self.assertIn('"fanzy" is not what sort works out: one of plain, fancy', first({'sort': {'a': 'fanzy'}}))    # a word that is none of the choice
        self.assertIn('sort(a) is "fancy", the product has null', first({'sort': {'a': None}}))                    # nothing at all is a possible answer, and here not the spec's
        self.assertIn('after step 1 (label_open) there is no Label l1', first({'old': {'l1': True}}))               # it has a name, and is made a step later

    def test_what_the_spec_works_out_does_not_listen_to_the_inputs_of_the_step(self):
        fill = lambda out: play({'given': {'Box': {'a': {'n': 2}}}, 'steps': [{'command': 'fill', 'inputs': {'box': ref('a'), 'most': 5}, 'then': {'works_out': out}}]}, SHELF)
        self.assertIsNone(fill({'left': {'a': 4}}))                                                         # 9 of the setting, less the 5 it now holds
        self.assertIn('left(a) is 4, the product has 0', fill({'left': {'a': 0}}))                          # not the input `most` less itself

    def test_what_the_spec_works_out_can_be_nothing(self):
        given = {'Box': {'a': {'n': 2}, 'b': {'n': 2, 'day': 20003}}}
        go = lambda out: play({'given': given, 'steps': [{'command': 'label_open', 'inputs': {'extra': 0}, 'then': {'works_out': out}}]}, SHELF)
        self.assertIsNone(go({'days': {'a': None, 'b': 3}}))
        self.assertIn('days(a) is null, the product has 3', go({'days': {'a': 3}}))
        self.assertIn('days(b) is 3, the product has null', go({'days': {'b': None}}))

    def test_no_thing_of_the_kind_makes_no_new_thing(self):
        step = {'command': 'label_open', 'inputs': {'extra': 0}, 'then': {'count': {'Label': 0}, 'after': {'Box': {'c': {'n': 7}}}}}
        self.assertIsNone(play({'given': {'Box': {'c': {'open': False, 'n': 7}}}, 'steps': [step]}, SHELF))
        self.assertIsNone(play({'steps': [step | {'then': {'count': {'Label': 0, 'Box': 0}}}]}, SHELF))
        self.assertIn('there are 1 Label, the product has 0',
                      play({'given': {'Box': {'c': {'open': True, 'n': 7}}}, 'steps': [step | {'then': {'count': {'Label': 0}}}]}, SHELF))

    def test_new_things_for_every_thing_leave_the_place_of_a_later_name_free(self):
        given = {'Box': {'a': {'open': True, 'n': 2}, 'b': {'open': True, 'n': 5}}}
        every = {'command': 'label_open', 'inputs': {'extra': 0}}
        self.assertIsNone(play({'given': given, 'steps': [
            {**every, 'then': {'count': {'Label': 2}}},
            {'command': 'add_label', 'inputs': {'id': ref('l1'), 'box': ref('b')}, 'then': {'after': {'Label': {'l1': {'box': ref('b'), 'was': 6}}}, 'count': {'Label': 3}}},
            {**every, 'then': {'after': {'Label': {'l1': {'box': ref('b'), 'was': 6}, '*': {'box': ref('b'), 'was': 6}}}, 'count': {'Label': 5}}}]}, SHELF))

    def test_more_new_things_than_there_are_places(self):
        given = {'Box': {f'b{k}': {'open': True, 'n': k} for k in range(9)}}
        every = {'command': 'label_open', 'inputs': {'extra': 0}}
        case = {'given': given, 'steps': [every, every, {**every, 'then': {'count': {'Label': 27}, 'after': {'Label': {'*': {'box': ref('b8'), 'was': 10}}}}}]}
        self.assertIsNone(play(case, SHELF))                                                                # 27 labels: played again with more places
        rooms, cases.ROOMS = cases.ROOMS, 1
        try:
            self.assertEqual(play(case, SHELF), 'cannot be played: no place left for a new Label')          # never a thing less without a word
        finally:
            cases.ROOMS = rooms

    def test_a_text_that_the_spec_writes_between_quotes(self):
        tag = lambda word, then, was='': play({'given': {'Box': {'a': {'tag': was}}}, 'steps': [{'command': 'tag_box', 'inputs': {'box': ref('a'), 'tag': word}, 'then': then}]}, SHELF)
        self.assertIsNone(tag('', {'after': {'Box': {'a': {'tag': 'plain'}}}}))                             # the spec's own text, read back as it is written
        self.assertIn('a.tag is "plain", the product has "Plain"', tag('', {'after': {'Box': {'a': {'tag': 'Plain'}}}}))
        self.assertIsNone(tag('none', {'rejected': ['no_word']}))                                           # the same text in an input
        self.assertIn('is let through, the product refuses it as no_word', tag('None', {'rejected': ['no_word']}))
        self.assertIsNone(tag('red', {'rejected': ['fixed']}, 'fixed'))                                     # and in what is stored
        self.assertIsNone(tag('red', {'after': {'Box': {'a': {'tag': 'red'}}}}, 'plain'))
        self.assertIsNone(play({'given': {'Box': {'a': {}, 'b': {'tag': 'plain'}}}, 'steps': [               # two things with the same text: the same text
            {'command': 'tag_box', 'inputs': {'box': ref('a'), 'tag': ''}, 'then': {'after': {'Box': {'a': {'tag': 'plain'}, 'b': {'tag': 'plain'}}}}},
            {'command': 'tag_box', 'inputs': {'box': ref('b'), 'tag': 'fixed'}},
            {'command': 'tag_box', 'inputs': {'box': ref('b'), 'tag': 'red'}, 'then': {'rejected': ['fixed']}}]}, SHELF))

    def test_a_text_between_quotes_stays_as_it_is_written(self):
        tag = lambda word, then: play({'given': {'Box': {'a': {}}}, 'steps': [{'command': 'tag_box', 'inputs': {'box': ref('a'), 'tag': word}, 'then': then}]}, SHELF)
        self.assertIsNone(tag('Spare Label', {'rejected': ['spare']}))                                      # also when it holds a name of the glossary
        self.assertIsNone(tag('SpareLabel', {'after': {'Box': {'a': {'tag': 'SpareLabel'}}}}))

    def test_a_count_is_not_below_zero(self):
        every = {'command': 'label_open', 'inputs': {'extra': -1}}
        self.assertEqual(play({'given': {'Box': {'a': {'open': True, 'n': 2}}}, 'steps': [every]}, SHELF),
                         'cannot be played: ValueError -1 is not a count: a count is 0 or more')
        self.assertIn('-2 is not a count', play({'given': {'Box': {'a': {'n': -2}}}, 'steps': [every | {'inputs': {'extra': 0}}]}, SHELF))
        zero = every | {'inputs': {'extra': 0}}
        self.assertIn('-3 is not a date: a date is 0 or more', play({'given': {'Box': {'a': {'day': -3}}}, 'steps': [zero]}, SHELF))
        for free in ({'start': -5, 'end': 10}, {'start': 5}, 'soon', {'start': 5, 'end': '10'}):
            self.assertIn('is not a period', play({'given': {'Box': {'a': {'free': free}}}, 'steps': [zero]}, SHELF) or '', free)
        self.assertIsNone(play({'given': {'Box': {'a': {'free': {'start': 5, 'end': 10}, 'day': 3}}}, 'steps': [zero | {'then': {'after': {'Box': {'a': {'free': {'start': 5, 'end': 10}, 'day': 3}}}}}]}, SHELF))
        self.assertIn('ends before it starts', play({'given': {'Box': {'a': {'free': {'start': 9, 'end': 1}}}}, 'steps': [zero]}, SHELF))
        for now in (-5, '8', 2.5, True):
            self.assertIn('is not a moment', play({'now': now, 'steps': [zero]}, SHELF) or '', now)
            self.assertIn('is not a moment', play({'steps': [zero | {'now': now}]}, SHELF) or '', now)
        free = lambda span, then=None: play({'given': {'Box': {'a': {}}}, 'steps': [{'command': 'set_free', 'inputs': {'box': ref('a'), 'free': span}, **({'then': then} if then else {})}]}, SHELF)
        self.assertIsNone(free({'start': 5, 'end': 10}, {'after': {'Box': {'a': {'free': {'start': 5, 'end': 10}}}}}))    # a period as an input
        self.assertIn('is not a period', free({'start': -1, 'end': 10}))
        self.assertIn('is not a period', free([5, 10]))
        self.assertIsNone(free({'start': 9, 'end': 1}, {'rejected': ['backwards']}))                        # an input period may run backwards: the spec refuses it
        self.assertIsNone(play({'given': {'Box': {'a': {'open': True, 'n': 0}}}, 'steps': [every | {'inputs': {'extra': 0}, 'then': {'after': {'Label': {'*': {'was': 0}}}}}]}, SHELF))

    def test_an_unknown_thing_is_refused_by_the_spec(self):
        self.assertIsNone(play({'steps': [{'command': 'tick_product', 'inputs': {'product': ref('ghost')}, 'then': {'rejected': ['unknown_product']}}]}))


WORDS = """context Test.Words
uses Kernel.Person

glossary
  Member is a Person: someone listed in setting people.
    p is a Member means p in people
  Item: a thing on a list.
    text text, tag text, nick text, twin optional Item
    other_words(a text, b text) gives yes/no
    nick_of(p Person) gives text
    pair(i Item) gives Item

settings
  people [ann]

commands
  add(new Item id, text trimmed cut at 10, tag text, twin optional Item) by Member
    refuses text is empty as no_text [W1]
    refuses some Item i: i.text = text or not other_words(i.text, text) as there [W2]
    refuses tag is empty as no_tag [W3]
    then create Item id with text, tag, nick = nick_of(actor), twin [W4]

  link(known item) by Member
    then item.twin becomes pair(item) [W5]
"""


class Sent(unittest.TestCase):
    """a text that a step sends is read as the input says; a function answers by what stands between its brackets; a refusal for
    which the spec has more reasons than the case names is the same, and is named"""
    def add(self, text, then, tag='t', given=None, functions=True, **more):
        return {'given': {'Item': given or {}}, 'functions': {'nick_of': 'Ann', 'pair': ref('old'), 'other_words': functions}, **more, 'steps': [
            {'command': 'add', 'inputs': {'id': ref('new'), 'text': text, 'tag': tag}, 'then': then}]}

    def test_the_spec_of_this_test_has_no_errors(self):
        import fllc
        self.assertEqual([f for f in fllc.check_text(WORDS, light=True).findings if f[0] == 'error'], [])

    def test_a_text_is_read_as_the_input_says(self):
        made = lambda text, tag='t': {'after': {'Item': {'new': {'text': text, 'tag': tag}}}}
        self.assertIsNone(play(self.add('  Knuffel  ', made('Knuffel')), WORDS))
        self.assertIn('new.text is "Knuffel", the product has "  Knuffel  "', play(self.add('  Knuffel  ', made('  Knuffel  ')), WORDS))
        self.assertIsNone(play(self.add('   ', {'rejected': ['no_text']}), WORDS))                           # spaces only: the empty text
        self.assertIsNone(play(self.add(' abcdefghijklm ', made('abcdefghij')), WORDS))                      # trimmed, then cut at 10
        self.assertIsNone(play(self.add('abcdefghi  klm', made('abcdefghi ')), WORDS))                       # and not trimmed again
        self.assertIsNone(play(self.add('Knuffel', made('Knuffel', '  t  '), tag='  t  '), WORDS))           # an input without these words: as typed
        self.assertIn('is let through, the product refuses it as no_tag', play(self.add('Knuffel', {'rejected': ['no_tag']}, tag='   '), WORDS))
        old = {'old': {'text': ' Knuffel '}}                                                                 # what is stored is as it is written
        self.assertIsNone(play(self.add(' Knuffel ', made('Knuffel'), given=old), WORDS))
        self.assertIsNone(play(self.add('Knuffel', {'rejected': ['there']}, given={'old': {'text': 'Knuffel'}}), WORDS))
        self.assertIsNone(play(self.add('\tKnuffel\n', {'rejected': ['there']}, given={'old': {'text': 'Knuffel'}}), WORDS))
        for typed, read in (('\ufeff Knuffel\u2028\u00a0', 'Knuffel'), ('\x85Knuffel\x1f', '\x85Knuffel\x1f'),      # white space is what JavaScript trims
                            ('\U0001f600\U0001f600\U0001f600\U0001f600\U0001f600\U0001f600', '\U0001f600\U0001f600\U0001f600\U0001f600\U0001f600'),
                            ('abcdefghi\U0001f600', 'abcdefghi\ud83d')):                                         # and a character what it counts: 10 of them
            self.assertIsNone(play(self.add(typed, made(read)), WORDS), ascii(typed))
        self.assertEqual(play(self.add('abcdefghi\U0001f600', made('abcdefghi\U0001f600')), WORDS),
                         'after step 1 (add) new.text is "abcdefghi\ud83d", the product has "abcdefghi\U0001f600"')
        left_out = {'given': {'Item': {}}, 'functions': {'nick_of': 'Ann', 'other_words': True}, 'steps': [
            {'command': 'add', 'inputs': {'id': ref('new'), 'tag': 't'}, 'then': {'rejected': ['no_text']}}]}
        self.assertEqual(play(left_out, WORDS), 'cannot be played: ValueError add needs text')              # not sent is not the empty text

    def test_a_function_answers_by_what_stands_between_its_brackets(self):
        old = {'old': {'text': 'Cadeau'}, 'card': {'text': 'Kaartje'}}
        table = {'answers': [[['Cadeau', 'cadeau'], False]], 'else': True}
        self.assertIsNone(play(self.add('cadeau', {'rejected': ['there']}, given=old, functions=table), WORDS))
        self.assertIsNone(play(self.add('  cadeau ', {'rejected': ['there']}, given=old, functions=table), WORDS))    # asked of the text as it is read
        self.assertIsNone(play(self.add('Fles', {'after': {'Item': {'new': {'text': 'Fles', 'nick': 'Ann'}}}}, given=old, functions=table), WORDS))
        self.assertIn('is refused as there, the product lets it through', play(self.add('Fles', {'count': {'Item': 3}}, given=old, functions=False), WORDS))
        other = {'answers': [[['cadeau', 'Cadeau'], False]], 'else': True}                                  # the other way round is not said
        self.assertIn('is let through, the product refuses it as there', play(self.add('cadeau', {'rejected': ['there']}, given=old, functions=other), WORDS))
        both = {'answers': [[['Cadeau', 'cadeau'], False], [['Kaartje', 'cadeau'], True], [['Kaartje', 'kaart'], False]], 'else': True}
        self.assertIsNone(play(self.add('kaart', {'rejected': ['there']}, given=old, functions=both), WORDS))
        self.assertIsNone(play(self.add('fles', {'after': {'Item': {'new': {'text': 'fles'}}}}, given=old, functions=both), WORDS))
        people = {'given': {'Item': {}}, 'actor': 'bob', 'lists': {'people': ['ann', 'bob']}, 'functions': {
            'other_words': True, 'nick_of': {'answers': [[[ref('ann')], 'Ann']], 'else': 'Somebody'}}, 'steps': [
            {'command': 'add', 'inputs': {'id': ref('a'), 'text': 'x', 'tag': 't'}, 'actor': 'ann', 'then': {'after': {'Item': {'a': {'nick': 'Ann'}}}}},
            {'command': 'add', 'inputs': {'id': ref('b'), 'text': 'y', 'tag': 't'}, 'then': {'after': {'Item': {'b': {'nick': 'Somebody'}}}}}]}
        self.assertIsNone(play(people, WORDS))                                                               # of a person, each their own
        link = lambda pair: {'given': {'Item': {'a': {'text': 'x'}, 'b': {'text': 'y'}}}, 'functions': {'pair': pair}, 'steps': [
            {'command': 'link', 'inputs': {'item': ref('a')}, 'then': {'after': {'Item': {'a': {'twin': ref('b')}}}}}]}
        self.assertIsNone(play(link(ref('b')), WORDS))                                                       # one answer that is a thing: as before
        self.assertIsNone(play(link({'answers': [[[ref('a')], ref('b')]], 'else': ref('a')}), WORDS))
        self.assertIn('a.twin is {"ref": "a"}', play(link({'answers': [[[ref('b')], ref('b')]], 'else': ref('a')}), WORDS))

    def test_a_table_that_is_written_wrongly_says_so(self):
        old = {'old': {'text': 'Cadeau'}}
        said = lambda table: play(self.add('x', {'count': {'Item': 2}}, given=old, functions=table), WORDS)
        shape = 'what other_words answers is one value, or {"answers": [[[what stands between its brackets], answer]], "else": answer}'
        self.assertEqual(said({'answers': [], 'else': True, 'otherwise': False}), 'cannot be played: ValueError ' + shape)
        self.assertEqual(said({'answers': {'Cadeau': False}, 'else': True}), 'cannot be played: ValueError ' + shape)
        self.assertIn('{"answers": [], "other": true} is not true or false', said({'answers': [], 'other': True}))    # no `else`: no table
        for row in (['Cadeau', 'x', False], [['Cadeau'], False], [['Cadeau', 'x', 'y'], False], ['Cadeau', False], [['Cadeau', 'x']]):
            self.assertEqual(said({'answers': [row], 'else': True}), 'cannot be played: ValueError other_words takes 2 values: an answer is [[those values], what it gives]', row)
        self.assertIn('nick_of takes 1 value: an answer is [[that value], what it gives]', play({'functions': {'nick_of': {'answers': [[[], 'x']], 'else': 'y'}}, 'steps': [
            {'command': 'link', 'inputs': {'item': ref('a')}}]}, WORDS))
        self.assertEqual(said({'answers': [[['Cadeau', 'x'], False], [['Cadeau', 'x'], True]], 'else': True}),
                         'cannot be played: ValueError other_words answers twice for ["Cadeau", "x"]')
        self.assertIn('1 is not a text between quotes', said({'answers': [[['Cadeau', 1], False]], 'else': True}))
        self.assertIn('"no" is not true or false', said({'answers': [[['Cadeau', 'x'], 'no']], 'else': True}))
        self.assertIn('"yes" is not true or false', said({'answers': [], 'else': 'yes'}))
        nobody = {'given': {'Item': {}}, 'functions': {'other_words': True, 'nick_of': {'answers': [[[ref('cas')], 'Cas']], 'else': 'x'}}, 'steps': [
            {'command': 'add', 'inputs': {'id': ref('a'), 'text': 'x', 'tag': 't'}}]}
        self.assertEqual(play(nobody, WORDS), 'cannot be played: ValueError nick_of answers for cas, and there is no Person of that name')
        self.assertIsNone(play(self.add('x', {'count': {'Item': 2}}, given=old, functions={'answers': [], 'else': True}), WORDS))       # a table without rows
        things = {'given': {'Item': {'a': {'text': 'x'}}}, 'functions': {'pair': {'answers': [[[ref('a')], ref('b')]], 'else': ref('z')},     # things that are nowhere else:
                                                                        'nick_of': {'answers': [], 'else': 'n'}, 'other_words': True},   # each gets a place
                  'steps': [{'command': 'link', 'inputs': {'item': ref('a')}, 'then': {'after': {'Item': {'a': {'twin': ref('b')}}}}}]}
        self.assertIsNone(play(things, WORDS))
        for rows in ([[[ref('a')], ref('b')], [[ref('b')], ref('a')]], [[[ref('b')], ref('a')], [[ref('a')], ref('b')]],     # a row may ask about a thing that
                     [[[ref('a')], ref('b')], [[ref('z')], ref('a')]]):                                    # another row, or `else`, names: in any order
            self.assertIsNone(play({**things, 'functions': {'pair': {'answers': rows, 'else': ref('z')}}}, WORDS), rows)
        nowhere = {'pair': {'answers': [[[ref('q')], ref('b')]], 'else': ref('z')}}
        self.assertEqual(play({**things, 'functions': nowhere}, WORDS), 'cannot be played: ValueError pair answers for q, and there is no Item of that name')
        many = {**things, 'given': {'Item': {n: {'text': n} for n in 'abcdefg'}},
                'functions': {'pair': {'answers': [[[ref(n)], ref(n + n)] for n in 'abcdefg'], 'else': ref('z')}}}
        self.assertIsNone(play({**many, 'steps': [{'command': 'link', 'inputs': {'item': ref('a')}, 'then': {'after': {'Item': {'a': {'twin': ref('aa')}}}}}]}, WORDS))
        raw = {'answers': [[['Cadeau', '  x  '], False]], 'else': True}                                     # the text as it is read, not as it was sent
        self.assertIn('is let through, the product refuses it as there', play(self.add('  x  ', {'rejected': ['there']}, given=old, functions=raw), WORDS))

    def test_a_refusal_for_which_the_spec_has_more_reasons(self):
        old = {'old': {'text': 'Cadeau'}}
        also = {}
        told = [{'name': 'one reason', **ANN, **self.add('Cadeau', {'rejected': ['there']}, given=old)},
                {'name': 'more', **ANN, **self.add('Cadeau', {'rejected': ['there']}, given=old, tag='')},
                {'name': 'all named', **ANN, **self.add('Cadeau', {'rejected': ['no_tag', 'there']}, given=old, tag='')},
                {'name': 'another', **ANN, **self.add('Fles', {'rejected': ['there']}, given=old, tag='')},
                {'name': 'two steps', **ANN, 'given': {'Item': old}, 'functions': {'nick_of': 'Ann', 'other_words': True}, 'steps': [
                    {'command': 'add', 'inputs': {'id': ref('old'), 'text': '', 'tag': ''}, 'then': {'rejected': ['no_tag']}},
                    {'command': 'add', 'inputs': {'id': ref('n'), 'text': 'Cadeau', 'tag': 't'}, 'actor': 'bob', 'then': {'rejected': ['forbidden']}}]},
                {'name': 'either', 'either': [{**ANN, **self.add('Fles', {'rejected': ['there']}, given=old, tag='')},
                                              {**ANN, **self.add('Cadeau', {'rejected': ['there']}, given=old, tag='')}]},
                {'name': 'both', 'either': [{**ANN, **self.add('Cadeau', {'rejected': ['no_tag']}, given=old, tag='')},
                                            {**ANN, **self.add('Cadeau', {'rejected': ['there']}, given=old, tag='')}]},
                {'name': 'more, and then otherwise', **ANN, 'given': {'Item': old}, 'functions': {'nick_of': 'Ann', 'other_words': True}, 'steps': [
                    {'command': 'add', 'inputs': {'id': ref('n'), 'text': 'Cadeau', 'tag': ''}, 'then': {'rejected': ['there']}},
                    {'command': 'add', 'inputs': {'id': ref('n'), 'text': 'Fles', 'tag': 't'}, 'then': {'rejected': ['there']}}]}]
        got = cases.play_all(WORDS, told, also)
        self.assertEqual([(n, w is None) for n, w in got], [('one reason', True), ('more', True), ('all named', True), ('another', False), ('two steps', True),
                                                            ('either', True), ('both', True), ('more, and then otherwise', False)])
        self.assertEqual(also, {'more': ['step 1 (add) is refused as no_tag too'],
                                'two steps': ['step 1 (add) is refused as duplicate_item, no_text too', 'step 2 (add) is refused as there too'],
                                'either': ['step 1 (add) is refused as no_tag too'],                          # of the telling that is the same,
                                'both': ['step 1 (add) is refused as there too']})                            # the first of them; none for a case that is otherwise
        self.assertEqual(cases.play_all(WORDS, told), got)                                                   # without a place to put them: as before

    def test_what_it_prints(self):
        import json, subprocess, tempfile
        old = {'old': {'text': 'Cadeau'}}
        told = [{'name': 'more', **ANN, **self.add('Cadeau', {'rejected': ['there']}, given=old, tag='')},
                {'name': 'spaces', **ANN, **self.add('  Fles ', {'after': {'Item': {'new': {'text': 'Fles'}}}}, given=old)},
                {'name': 'another', **ANN, **self.add('Fles', {'rejected': ['there']}, given=old, tag='')}]
        half = [{'name': 'half a sign', **ANN, **self.add('abcdefghi\U0001f600', {'after': {'Item': {'new': {'text': 'abcdefghi\U0001f600'}}}}, given=old)}]
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('words.fll', WORDS), ('cases.json', json.dumps(told))):
                with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                    f.write(text)
            run = lambda *more: subprocess.run([sys.executable, os.path.join(LOOP, 'cases.py'), os.path.join(d, 'words.fll'), os.path.join(d, 'cases.json'), *more],
                                               capture_output=True, text=True)
            r = run()
            self.assertEqual((r.returncode, r.stderr), (1, ''))
            self.assertEqual(r.stdout, 'same       more\n           step 1 (add) is refused as no_tag too\nsame       spaces\notherwise  another\n'
                                       '           step 1 (add) is refused as no_tag, the product says there\n'
                                       '2 of 3 cases the same (1 of them with a refusal for which the spec has more reasons than the case names)\n')
            self.assertEqual(json.loads(run('--json').stdout), [
                {'name': 'more', 'same': True, 'also': ['step 1 (add) is refused as no_tag too']}, {'name': 'spaces', 'same': True},
                {'name': 'another', 'same': False, 'otherwise': 'step 1 (add) is refused as no_tag, the product says there'}])
            with open(os.path.join(d, 'cases.json'), 'w', encoding='utf-8') as f:
                json.dump(told[1:2], f)
            r = run()
            self.assertEqual((r.returncode, r.stdout), (0, 'same       spaces\n1 of 1 cases the same\n'))
            with open(os.path.join(d, 'cases.json'), 'w', encoding='utf-8') as f:                             # half a sign can be printed
                json.dump(half, f)
            r = run()
            self.assertEqual((r.returncode, r.stderr), (1, ''))
            self.assertIn('new.text is "abcdefghi\\ud83d", the product has "abcdefghi\U0001f600"', r.stdout)
            self.assertEqual(json.loads(run('--json').stdout)[0]['otherwise'],
                             'after step 1 (add) new.text is "abcdefghi\ud83d", the product has "abcdefghi\U0001f600"')


if __name__ == '__main__':
    unittest.main()
