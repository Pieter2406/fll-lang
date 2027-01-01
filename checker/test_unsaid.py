#!/usr/bin/env python3
"""unsaid.py: what a story has no place for is asked of every command the story writes, and of nothing else.
Run: python3 test_unsaid.py"""
import json, os, re, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fllc, unsaid
from overlooked import first

OLD = """context Test.Shelf
uses Kernel.Person

glossary
  Member is a Person: someone listed in setting people.
    p is a Member means p in people
  Keeper is a Person: someone listed in setting keepers.
    p is a Keeper means p in keepers
  Note: a note on the shelf.
    title text, pages count, due optional date, kind plain | urgent, done yes/no
    n is long means n.pages > most
  Card: a card on the shelf.
    title text

settings
  people [ann], keepers [ann], most 9

commands
  add_note(new Note id, title, pages, kind) by Member
    refuses pages > most as too_long            [N1]
    then create Note id with title, pages, kind, done = no  [N2]

  tick(known note) by Member
    refuses note.done as done_already           [N3]
    then note.done becomes yes                  [N4]

  retitle(known note, title) by Member
    then note.title becomes title               [N5]

  shorten(known note) by Member
    refuses not note is long as short_enough    [N6]
    then note.pages becomes most                [N7]

  pad(known note, extra count) by Member
    then note.pages becomes note.pages + extra  [N9]

  grow(known note, first count, then_more count) by Member
    then note.pages becomes note.pages + first + then_more  [N10]

  file(known note, known under Note) by Member
    then note.done becomes yes                  [N14]

  burn(known note) by Keeper
    then note.done becomes yes                  [N11]

axioms
  A1 functional Notes are shown newest first, and the newest of all in bold.
  A2 technical  The shelf is one page.
  A3 functional A note that is done is grey.
"""
# the story: one command more with an input of every kind, tick loses a rule, retitle is for another person, pad takes another kind of
# number, grow takes its inputs in another order, burn is gone, add_note has its rules in another order, with another rank and
# spacing, `most` is lower (shorten behaves differently, its lines are the same), one sentence is longer, one shorter, one new, one gone
NEW = (OLD.replace('    refuses pages > most as too_long            [N1]\n    then create Note id with title, pages, kind, done = no  [N2]',
                   '    then create Note id with title, pages, kind, done = no  [N2]\n    refuses pages  >  most as too_long [N1 mandatory]')
       .replace('    refuses note.done as done_already           [N3]\n', '')
       .replace('retitle(known note, title) by Member', 'retitle(known note, title) by Keeper')
       .replace('most 9', 'most 5')
       .replace('pad(known note, extra count)', 'pad(known note, extra percent)')
       .replace('grow(known note, first count, then_more count)', 'grow(known note, then_more count, first count)')
       .replace('  burn(known note) by Keeper\n    then note.done becomes yes                  [N11]\n\n', '')
       .replace('  A2 technical  The shelf is one page.\n', '')
       .replace('A note that is done is grey.', 'A note that is done is grey, and it comes last.')
       .replace('Notes are shown newest first, and the newest of all in bold.', 'Notes are shown newest first.')
       .replace('axioms\n', """  plan(known note, due, on date, at moment, free period, cost money, shift number, share percent, kind, other plain | odd | none,
       sure yes/no, why text, extra optional count, mood optional calm | wild) by Member
    then note.due becomes due  [N8]

axioms
  A4 functional The day of a note is shown as a weekday, and a note without a day is shown below all the others, in the order in which they were made.
"""))
SENT = 'Is anything sent with it that the story does not take (a number, a text, a choice)? What does that change?'
KEPT = 'Does it change or keep anything that the story has no place for?'


def TAKES(names):
    return (f'The story lets it take {names}. Is each of these sent with it in the product? For one that is not: where does the product get '
            'it from, or does it not have it at all?')


def TAKES_ONE(name):
    return f'The story lets it take {name}. Is that sent with it in the product? If not: where does the product get it from, or does it not have it at all?'


def TYPED(names):
    return (f'{names} a text that the story takes as it is typed. Does the product change such a text before it judges or stores it: drop '
            'the spaces around it, cut it at a length, anything else? And what happens with one of spaces only?')


def LOOKS(what):
    return (f'In the story its rules read {what}. Does the product look at anything else to decide what happens: more of one of these '
            '(another field, a kind of it or a state it can be in that the story has no word for), or another thing?')


def BACK(what):
    return (f'It {what}. Can that be taken back right after? If so: with which action, what is sent with it, for how long can it be done, and '
            'what is then not as it was before?')


PRINTED = f"""What has the story no place for? Say of each what the product does.

Start with these five. On earlier stories such questions most often told something that was missing.
  1. {TYPED('title is')}
     retitle
  2. {LOOKS('note (only that it is there), settings (people) and who does it')}
     tick and plan
  3. {BACK('changes note (done)')}
     tick
  4. Is there an action in this change that none of these stands for?
  5. The story takes burn away. Is that gone from the product too?

And then the other 25.

Asked of more than one action. Say it for each of them.
  6. {SENT}
     tick, retitle, pad, grow and plan
  7. {KEPT}
     tick, retitle, pad, grow and plan
  8. {LOOKS('note (pages), settings (people) and who does it')}
     pad and grow
  9. {BACK('changes note (pages)')}
     pad and grow

Tick
 10. {TAKES_ONE('note')}

Retitle
 11. {LOOKS('note (only that it is there), settings (keepers) and who does it')}
 12. {TAKES('note and title')}
 13. {BACK('changes note (title)')}

Pad
 14. extra is a percentage. What happens with a number below 0, or one that is not whole?
 15. {TAKES('note and extra')}

Grow
 16. then more and first are each a count. What happens with a number below 0, or one that is not whole?
 17. {TAKES('note, then more and first')}

Plan
 18. due and on are each a date. What happens with what is no date (a word, 31 February)?
 19. at is a moment. What happens with what is no moment (a word, a day without a time)?
 20. free is a period. What happens with what is no period (a start without an end)?
 21. cost is an amount. What happens with what is no amount (a word, a third decimal)?
 22. shift is a whole number. What happens with a number that is not whole?
 23. share is a percentage. What happens with a number below 0, or one that is not whole?
 24. kind is one of plain or urgent. What happens with a word that is none of these?
 25. other is one of plain, odd or none. What happens with a word that is none of these?
 26. extra is a count. What happens with a number below 0, or one that is not whole?
 27. mood is one of calm or wild. What happens with a word that is none of these?
 28. {TYPED('why is')}
 29. {TAKES('note, due, on, at, free, cost, shift, share, kind, other, sure, why, extra and mood')}
 30. {BACK('changes note (due)')}

Said in a sentence only (3). No case plays a sentence and no test holds a build to it: what the product refuses, changes
or keeps in an order is better said in a rule.
   A4 (new): The day of a note is shown as a weekday, and a note without a day is shown below all the others, in the order …
   A1 (changed): Notes are shown newest first.
   A3 (changed): A note that is done is grey, and it comes last.
"""


class Unsaid(unittest.TestCase):
    def setUp(self):
        self.got = unsaid.unsaid(OLD, NEW)
        self.of = {c['command'].split('(')[0]: c for c in self.got['commands']}

    def asked(self, new, old=OLD):
        return [c['command'].split('(')[0] for c in unsaid.unsaid(old, new)['commands']]

    def test_the_specs_of_this_test_have_no_errors(self):
        for text in (OLD, NEW):
            self.assertEqual([f for f in fllc.check_text(text, light=True).findings if f[0] == 'error'], [])

    def test_only_the_commands_whose_own_lines_the_story_writes(self):
        # not add_note (the same rules in another order, with another rank and other spacing), not shorten (a setting)
        self.assertEqual(list(self.of), ['tick', 'retitle', 'pad', 'grow', 'plan'])          # in the order of the spec
        self.assertEqual(self.asked(OLD.replace('refuses pages > most as too_long', 'refuses pages ≥ most as too_long')), ['add_note'])
        self.assertEqual(self.asked(OLD.replace('as too_long ', 'as too_many ')), ['add_note'])                  # another reason
        self.assertEqual(self.asked(OLD.replace('done = no  [N2]', 'done = yes  [N2]')), ['add_note'])           # another effect
        self.assertEqual(self.asked(OLD.replace('[N5]', '[N5]\n    then note.done becomes no  [N50]')), ['retitle'])       # one rule more
        self.assertEqual(self.asked(OLD.replace('[N1]', '[N12 business]')), [])                                  # only a rule's id and rank
        self.assertEqual(self.asked(OLD.replace('tick(known note) by Member', 'tick(known note) by Member, Keeper')), ['tick'])
        self.assertEqual(self.asked(OLD.replace('retitle(known note, title)', 'retitle(known note, name text)').replace('becomes title ', 'becomes name ')), ['retitle'])
        guarded = OLD.replace('    then note.done becomes yes                  [N4]', '    then when note.pages > 3, note.done becomes yes  [N4]')
        self.assertEqual(self.asked(guarded.replace('refuses note.done as', 'refuses note.done unless N4 as'), guarded), ['tick'])        # an unless
        quoted = OLD.replace('    then note.title becomes title               [N5]', '    refuses title = "Stop  it" as stopped  [N51]\n    then note.title becomes title  [N5]')
        self.assertEqual(self.asked(quoted.replace('"Stop  it"', '"stop  it"'), quoted), ['retitle'])           # a text is its capitals
        self.assertEqual(self.asked(quoted.replace('"Stop  it"', '"Stop it"'), quoted), ['retitle'])            # and its spaces
        self.assertEqual(self.asked(quoted.replace('title = "Stop  it" as', 'title  =  "Stop  it"   as'), quoted), [])

    def test_a_kind_that_an_input_takes_from_a_field(self):
        """the story changes a field and no line of the command: the input is of another kind all the same"""
        got = unsaid.unsaid(OLD, OLD.replace('pages count', 'pages number'))
        self.assertEqual([c['command'] for c in got['commands']], ['add_note(id, title, pages, kind)'])           # not pad: its extra is its own
        self.assertEqual(got['commands'][0]['questions'][3], {'sort': 'out', 'about': ['pages'], 'text': 'pages is a whole number. What happens with a number that is not whole?'})
        got = unsaid.unsaid(OLD, OLD.replace('kind plain | urgent,', 'kind plain | urgent | late,'))
        self.assertEqual([c['command'] for c in got['commands']], ['add_note(id, title, pages, kind)'])
        self.assertIn('kind is one of plain, urgent or late.', got['commands'][0]['questions'][4]['text'])
        self.assertEqual(self.asked(OLD.replace('due optional date', 'due optional moment')), [])                # no command takes a due
        self.assertEqual(self.asked(OLD.replace('known under Note', 'known under Card')), ['file'])              # it names another kind of thing
        self.assertEqual(self.asked(OLD.replace('title text, pages count', 'title optional text, pages count')), ['add_note', 'retitle'])

    def test_every_command_is_asked_what_more_is_sent_and_what_more_it_keeps(self):
        for c in self.got['commands']:
            self.assertEqual([q for q in c['questions'][:2]], [{'sort': 'sent', 'about': [], 'text': SENT}, {'sort': 'kept', 'about': [], 'text': KEPT}], c['command'])
            self.assertEqual((c['questions'][2]['about'], c['questions'][2]['text'][:28]), ([], 'In the story its rules read '), c['command'])
        self.assertEqual(len(self.of['tick']['questions']), 5)             # a thing that is there leaves nothing out
        self.assertEqual(len(self.of['retitle']['questions']), 6)          # nor does a text: that one is asked how it is read
        self.assertEqual(self.of['plan']['command'].count(','), 13)        # every input by its name

    def test_a_kind_that_cannot_hold_all_that_can_be_sent_is_asked_about_once_for_the_inputs_that_have_it(self):
        self.assertEqual([q['about'] for q in self.of['plan']['questions'][3:-1]],
                         [['due', 'on'], ['at'], ['free'], ['cost'], ['shift'], ['share'], ['kind'], ['other'], ['extra'], ['mood'], ['why'],
                          ['note', 'due', 'on', 'at', 'free', 'cost', 'shift', 'share', 'kind', 'other', 'sure', 'why', 'extra', 'mood']])
        self.assertEqual([q['about'] for q in self.of['grow']['questions'][3:-2]], [['then_more', 'first']])     # not sure, why and note

    def test_how_a_command_is_taken_back(self):
        """asked of every command of the story that makes or changes something, unless the story says it (`undone by …`)"""
        asked = lambda new: [c['command'].split('(')[0] for c in unsaid.unsaid(OLD, new)['commands'] if any(q['text'].startswith('It ') and 'taken back' in q['text'] for q in c['questions'])]
        extra = NEW.rstrip().replace('\ncommands\n', """
commands
  open_again(known note) by Member
    then note.done becomes no  [N90]
  look_at(known note) by Member
    requires note.done else open  [N91]
  copy(known note) by Member
    then create Note new with title = note.title, pages = 0, done = no, kind = plain; note.pages becomes note.pages + 1  [N92]
""", 1)
        self.assertEqual(asked(extra), ['open_again', 'copy', 'tick', 'retitle', 'pad', 'grow', 'plan'])      # look_at changes nothing
        got = unsaid.unsaid(OLD, extra)['commands'][2]
        self.assertEqual((got['command'], got['questions'][-1]), ('copy(note)', {'sort': 'back', 'about': [], 'text': BACK('makes a Note and changes Note (pages)')}))
        said = extra.replace('    then note.done becomes no  [N90]', '    then note.done becomes no  [N90]\n    undone by tick(note)  [N93]')
        self.assertEqual(asked(said), ['copy', 'tick', 'retitle', 'pad', 'grow', 'plan'])      # tick, which takes another one back, too: it is done by itself as well
        half = said.replace('undone by tick(note)', 'undone when note.pages > 3, by tick(note)')
        self.assertEqual(asked(half), asked(extra))
        self.assertEqual(unsaid.unsaid(OLD, half)['commands'][0]['questions'][-1]['text'],
                         'It changes Note (done). The story says how that is taken back when note.pages > 3. And else: can that be taken back right after? '
                         + BACK('').split('right after? ')[1])
        quoted = said.replace('undone by tick(note)', 'undone when note.title ≠ "x, by tick(note)", by tick(note)')
        self.assertIn('taken back when note.title ≠ "x, by tick(note)". And else', unsaid.unsaid(OLD, quoted)['commands'][0]['questions'][-1]['text'])
        for rest, all_ in (('note.pages ≤ 3', True), ('not note.pages > 3', True), ('note.pages < 3', False)):
            both = half.replace('  [N93]\n', f'  [N93]\n    undone when {rest}, by tick(note), leaving Note.title  [N94]\n')
            self.assertEqual('open_again' in asked(both), not all_, rest)
        self.assertEqual(self.asked(OLD.replace('[N5]', '[N5]\n    undone by retitle(note, title = note.title)  [N50]')), [])       # nor does such a line change the command

    def test_the_story_as_a_whole(self):
        self.assertEqual(self.got['gone'], ['burn'])
        self.assertEqual(self.got['story'], ['The story takes burn away. Is that gone from the product too?',
                                             'Is there an action in this change that none of these commands stands for?'])
        one = unsaid.unsaid(OLD, OLD.replace('    refuses note.done as done_already           [N3]\n', ''))
        self.assertEqual(([c['command'] for c in one['commands']], one['story'], one['gone']),
                         (['tick(note)'], ['Is there an action in this change that none of these commands stands for?'], []))
        two = unsaid.unsaid(OLD.replace('  burn(known note)', '  rip(known note) by Keeper\n    then note.done becomes yes  [N13]\n\n  burn(known note)'), NEW)
        self.assertEqual(two['story'][0], 'The story takes rip and burn away. Is that gone from the product too?')
        only_gone = unsaid.unsaid(OLD, OLD.replace('  burn(known note) by Keeper\n    then note.done becomes yes                  [N11]\n\n', ''))
        self.assertEqual((only_gone['commands'], only_gone['story'][1:]), ([], ['Is there an action in this change? The story has no command for one.']))

    def test_the_sentences_the_story_adds_or_rewrites(self):
        self.assertEqual([(x['id'], x['was']) for x in self.got['sentences']], [('A4', 'new'), ('A1', 'changed'), ('A3', 'changed')])
        self.assertEqual(self.got['sentences'][2]['text'], 'A note that is done is grey, and it comes last.')    # whole, in the spec's order
        only = unsaid.unsaid(OLD, OLD.replace('one page.', 'one page, without a menu.'))                         # a technical one too
        self.assertEqual((only['commands'], only['story'], [x['id'] for x in only['sentences']], only['gone']),
                         ([], ['Is there an action in this change? The story has no command for one.'], ['A2'], []))

    def test_a_story_that_writes_nothing_asks_nothing(self):
        for same in (OLD, OLD.replace('most 9', 'most 5'), OLD.replace('  A2 technical  The shelf is one page.\n', '')):
            self.assertEqual(unsaid.unsaid(OLD, same), {'commands': [], 'words': [], 'states': [], 'fields': [], 'story': [], 'sentences': [], 'gone': []})

    def test_a_spec_with_errors(self):
        """it is refused, before the story or after it: a command that cannot be read would be left out without a word, and after one
        that cannot be read every command would count as written. By the quick checks: what only a proof finds is not looked for"""
        bad = OLD.replace('pad(known note, extra count)', 'pad(known note, extra)')
        worse = bad.replace('by Keeper', 'by Nobody')
        for old, new, when in ((OLD, bad, 'after'), (bad, OLD, 'before'), (OLD.replace('tick(known note) by Member', 'tick(known note by Member'), OLD, 'before')):
            with self.assertRaises(fllc.SpecError) as e:
                unsaid.unsaid(old, new)
            self.assertIn(f' {when} the story, put ', str(e.exception))
        with self.assertRaises(fllc.SpecError) as e:
            unsaid.unsaid(OLD, bad)
        self.assertIn('the spec has 1 error after the story, put that right first: [', str(e.exception))
        with self.assertRaises(fllc.SpecError) as e:
            unsaid.unsaid(OLD, worse)
        self.assertIn('the spec has 2 errors after the story, put those right first: [', str(e.exception))
        first, last = [f'[{code}] {text}' for level, code, text in fllc.check_text(worse, light=True).findings if level == 'error']
        self.assertTrue(str(e.exception).endswith(first) and first != last, (str(e.exception), first, last))       # the first one
        broken = OLD.replace('axioms\n', 'invariants\n  I1 integrity  every Note n: n.pages ≤ most\n\naxioms\n')         # pad can break it
        self.assertTrue([f for f in fllc.check_text(broken).findings if f[0] == 'error'])
        self.assertEqual(self.asked(broken, broken), [])

    def run_it(self, *args):
        return subprocess.run([sys.executable, os.path.join(HERE, 'unsaid.py'), *args], capture_output=True, text=True)

    def test_what_it_prints(self):
        with tempfile.TemporaryDirectory() as d:
            texts = {'old': OLD, 'new': NEW, 'same': OLD.replace('most 9', 'most 5'), 'bad': OLD.replace('extra count', 'extra'),
                     'gone': OLD.replace('  burn(known note) by Keeper\n    then note.done becomes yes                  [N11]\n\n', ''),
                     'link': OLD.replace('uses Kernel.Person', 'uses Kernel.Person, Nowhere'),
                     'two': OLD.replace('one page.', 'one page, without a menu.').replace('is grey.', 'is dark grey.'),
                     'one': OLD.replace('    refuses note.done as done_already           [N3]\n', ''),
                     'whole': OLD.replace('The shelf is one page.', 'The shelf is one page, ' + 'and one more, ' * 5 + 'and that is all..'),
                     'long': OLD.replace('The shelf is one page.', 'The shelf is one page, ' + 'and then one more page, ' * 8 + 'and that is all.')}
            for name, text in texts.items():
                with open(os.path.join(d, name + '.fll'), 'w', encoding='utf-8') as f:
                    f.write(text)
            run = lambda new, *more: self.run_it('--from', os.path.join(d, 'old.fll'), os.path.join(d, new + '.fll'), *more)
            r = run('new')
            self.assertEqual((r.returncode, ' '.join(r.stdout.split()), r.stderr), (0, ' '.join(PRINTED.split()), ''))
            self.assertEqual(json.loads(run('new', '--json').stdout), self.got)
            r = run('same')
            self.assertEqual((r.returncode, r.stdout), (0, 'The story adds no action, takes none away, changes no line of one, gives no word a '
                                                           'meaning (but who is on a list) and writes no sentence: nothing to ask here.\n'))
            self.assertEqual(json.loads(run('same', '--json').stdout), {'commands': [], 'words': [], 'states': [], 'fields': [], 'story': [], 'sentences': [], 'gone': []})
            lines = run('one').stdout.splitlines()                          # one command: the same frame around it
            self.assertEqual((lines[0], lines[2], lines[-2], lines[-1][:4], len(lines)), (PRINTED.splitlines()[0], 'Tick', 'The story', '  6.', 15))
            self.assertNotIn('more than one action', run('one').stdout)
            self.assertEqual(run('gone').stdout.splitlines()[1:], ['', 'The story', '  1. The story takes burn away. Is that gone from the product too?',
                                                                    '  2. Is there an action in this change? The story has no action for one.'])
            two = run('two').stdout.splitlines()                            # two sentences and no command
            self.assertEqual((two[3], two[5][:31], len(two)), ('  1. Is there an action in this change? The story has no action for one.',
                                                               'Said in a sentence only (2). No', 9))
            r = run('link')                                                 # it names a context that is nowhere near
            self.assertEqual((r.returncode, r.stdout, r.stderr[:67]), (1, '', '✗ the spec has 1 error after the story, put that right first: [L1] '))
            out = run('long').stdout                                        # no command is written: only the sentence
            self.assertEqual(out.splitlines()[:4], [PRINTED.splitlines()[0], '', 'The story', '  1. Is there an action in this change? The story has '
                                                    'no action for one.'])
            self.assertIn('\nSaid in a sentence only (1). No case plays a sentence', out)
            shown = out.splitlines()[-1]
            self.assertEqual(shown, '   A2 (changed): The shelf is one page, and then one more page, and then one more page, and then one more page, and then one …')
            whole = run('whole').stdout.splitlines()[-1]                    # as long as may be: not cut
            self.assertEqual((len(whole) - len('   A2 (changed): '), whole[-17:]), (110, 'and that is all..'))
            r = run('bad')
            self.assertEqual((r.returncode, r.stdout, r.stderr[:54]), (1, '', '✗ the spec has 1 error after the story, put that right'))
            for wrong in ((), ('--from', os.path.join(d, 'old.fll')), (os.path.join(d, 'old.fll'),)):               # how to call it
                r = self.run_it(*wrong)
                self.assertEqual((r.returncode, r.stdout), (2, ''), wrong)
                self.assertIn('python3 checker/unsaid.py spec.fll [earlier.fli …] story.fli', r.stderr)
            gone = self.run_it('no-such.fll', 'no-such.fli')
            self.assertEqual((gone.returncode, gone.stdout, gone.stderr[:1]), (2, '', '✗'))
            with open(os.path.join(d, 'bytes.fll'), 'wb') as f:
                f.write(b'\xff\xfe no text')
            r = run('bytes')
            self.assertEqual((r.returncode, r.stdout, r.stderr[:1], 'Traceback' in r.stderr), (2, '', '✗', False))

    def test_the_five_that_come_first(self):
        """one of a sort in turn, in the order of the counts; every question once, also in a story of two actions with the same questions"""
        sort = {'a': 'again', 'b': 'yes', 'c': 'yes', 'd': 'typed', 'e': 'looks'}
        self.assertEqual(first.in_turn(list('abcde'), sort.get), list('dbeac'))
        self.assertEqual(first.in_turn([], sort.get), [])
        asked = [(q['sort'], q['text']) for of in ([q for c in self.got['commands'] for q in c['questions']], self.got['words'], self.got['states']) for q in of]
        self.assertLessEqual({s for s, _ in asked}, set(first.ORDER))
        heads = unsaid.parts(self.got)
        told = [q for _, those in heads for q, _ in those]
        self.assertEqual((len(heads[0][1]), len(told), set(told)), (5, 30, {q for _, q in asked} | set(self.got['story'])))
        few = unsaid.unsaid(OLD, OLD.replace('retitle(known note, title) by Member', 'retitle(known note, title) by Keeper'))
        self.assertNotIn(unsaid.START, [head for head, _ in unsaid.parts(few)])             # a few questions: as they stand in the story
        few['commands'][0]['questions'] = [{'sort': 'out', 'about': [], 'text': str(n)} for n in range(first.FEW - 1)]       # and one of the whole story
        self.assertNotEqual(unsaid.parts(few)[0][0], unsaid.START)
        few['commands'][0]['questions'].append({'sort': 'out', 'about': [], 'text': 'one more'})
        self.assertEqual(unsaid.parts(few)[0], (unsaid.START, [(unsaid.ACTION, []), *((str(n), ['retitle']) for n in range(4))]))

    @unittest.skipUnless(os.path.exists(os.path.join(HERE, '..', 'loop', 'analyst', 'worth.py')), 'the answers are not in this copy')
    def test_the_counts_that_the_order_rests_on(self):
        out = subprocess.run([sys.executable, os.path.join(HERE, '..', 'loop', 'analyst', 'worth.py')], capture_output=True, text=True)
        self.assertEqual((out.returncode, out.stderr), (0, ''))
        self.assertIn('two unseen stories: 19 of 20 told something, in the order of the story 14', out.stdout)
        share = [int(m[1]) / int(m[2]) for m in re.finditer(r'(?m)^\w+ +(\d+) of (\d+) ', out.stdout)]          # on the first four stories
        self.assertEqual((len(share), share[:-1]), (12, sorted(share[:-1], reverse=True)))                       # `again` was counted afterwards

    def test_on_the_examples(self):
        ex = lambda *names: [os.path.join(HERE, '..', 'examples', n) for n in names]
        r = self.run_it(*ex('docking.fll', 'docking.DOCK-7.fli'))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([l for l in r.stdout.splitlines() if l and l[0] != ' '], [PRINTED.splitlines()[0], 'Asked of more than one action. Say it for each of them.', 'Land', 'Move', 'The story', 'An answer goes into the story: as a rule, a field or a word, and as a line under `# Answers`. Then see its cases again:'])
        said, folded = ' '.join(r.stdout.split()), lambda text: ' '.join(text.split())
        self.assertIn(folded(f'  1. {SENT}\n     land and move\n  2. {KEPT}\n     land and move\n\nLand'), said)
        self.assertIn(folded(f'  3. {LOOKS("dock (length), ship (length, cargo), stay (dock, slot, status) and settings (open from)")}\n'
                      '  4. slot is a period. What happens with what is no period (a start without an end)?'), said)
        self.assertIn(folded(f'  5. {TAKES("dock, ship and slot")}\n'), said)                # not the id of the Stay that it makes
        self.assertIn(folded(f'  6. {BACK("makes a stay")}\n'), said)
        self.assertIn(folded(f'  7. {LOOKS("dock (length), ship (length) and stay (dock, ship, slot, status)")}\n'), said)
        self.assertIn(folded('  8. It changes a stay. land, which makes one, refuses as “explosives” and “closed” on what it reads of ship.' + THEN.replace('command', 'action') +
                      f'\n  9. {TAKES("stay and dock")}\n 10. {BACK("changes stay (dock)")}\n\nThe story\n 11. '), said)
        self.assertNotIn('sentence', r.stdout)                             # this story writes none
        data = json.loads(self.run_it(*ex('docking.fll', 'docking.DOCK-7.fli'), '--json').stdout)
        self.assertEqual([c['command'] for c in data['commands']], ['land(id, dock, ship, slot)', 'move(stay, dock)'])
        # a story that only gives a rule another rank asks nothing; the one after it is written against the spec before that story,
        # so it applies when the earlier one is left out, and is refused after it: the earlier increments are applied
        r = self.run_it(*ex('room-booking.fll', 'increments/ROOM-14.fli'))
        self.assertEqual((r.returncode, r.stdout[:25]), (0, 'The story adds no action,'))
        self.assertEqual(self.run_it(*ex('room-booking.fll', 'increments/ROOM-15.fli')).returncode, 0)
        r = self.run_it(*ex('room-booking.fll', 'increments/ROOM-14.fli', 'increments/ROOM-15.fli'))
        self.assertEqual((r.returncode, r.stdout, r.stderr[:16]), (1, '', '✗ set R7.rank: i'))


LOOK = """context Test.Look
uses Kernel.Person

glossary
  Member is a Person: someone listed in setting people.
    p is a Member means p in people
  Keeper is a Person: someone who holds a shelf.
    p is a Keeper means some Shelf s: s.holder = p
  Shelf: a place for notes.
    name text, open yes/no, keeper optional text, part optional Shelf tree, free period, holder optional Person
    worn(s Shelf) gives yes/no
    dusty(s Shelf) gives yes/no
    s is roomy means s.open and not worn(s)
  Note: a note on a shelf.
    shelf Shelf, title text, pages count, done yes/no, due optional date
  Card: a card.
    title text

settings
  people [ann], most 9, least 2, crew [bob]

commands
  put(new Note id, known shelf, title, pages) by Member
    refuses not shelf is roomy as no_room                                     [L1]
    refuses count of (Note n: n.shelf = shelf and not n.done) ≥ most as full  [L2]
    then create Note id with shelf, title, pages, done = no                   [L3]

  move(known shelf, known to Shelf)
    refuses to = shelf or to is inside shelf as circle                        [L4 integrity]
    refuses shelf.keeper is given and actor is not a Member as kept           [L5]
    then shelf.part becomes to                                                [L6]

  book(known shelf, slot period)
    refuses slot overlaps shelf.free as taken                                 [L7]
    refuses slot.start < now as past                                          [L8]
    refuses slot.end < slot.start as backwards                                [L8b integrity]
    then shelf.free becomes slot                                              [L9]

  stamp(known note)
    then note.done becomes yes                                                [L10]

  late(known note) by Member
    refuses note.due is none or note.due ≥ today as not_late                  [L11]
    then note.title becomes "late"                                            [L12]

  judge(known note, known shelf)
    refuses dusty(shelf) or worn(shelf) as bad                                [L14]
    refuses note.pages < least or note.pages > most as odd                    [L15]
    refuses actor in people or actor in crew as theirs                        [L15b]
    then note.done becomes yes                                                [L16]

  clear(known shelf)
    then for every Note n with n.shelf = shelf and n.done: n.title becomes "old"  [L17]

  peek(known note)
    refuses not note.shelf.open as closed                                     [L18]
    then when note.pages > most, note.done becomes yes                        [L19]

  wipe(known shelf)
    then for every Card c: c.title becomes "none"                             [L20]

  write(word text)
    then create Card new with title = word                                    [L13]

  add(new Card id, title)
    then create Card id with title                                            [L21]

  twin(word text)
    then create Card new with title = word                                    [L22]
    then when count of (Card c: c.title = word) < least, create Card new with title = "twin"  [L23]

  pair(word text)
    then create Card new with title = word                                    [L22b]
    then create Card new with title = "two"                                   [L22c]

  stack(known shelf)
    then for every Note n with n.shelf = shelf: create Card new with title = n.title  [L24]

  unhang(known shelf)
    then shelf.part becomes none                                              [L25]

  shut(known shelf) by Keeper
    then shelf.open becomes no                                                [L26]

  tell(known note)
    then when note.pages > most, emits note.long(note)                        [L27]

  send(known note)
    then emits note.sent(note, shelf = note.shelf, late = note.due < today, by = actor)  [L28]

  free(known shelf)
    then emits shelf.free(free = shelf.free, shelf)                           [L29]

  starts(known shelf)
    refuses shelf.free.start < 5 as early                                     [L30]
    then shelf.open becomes yes                                               [L31]

  ends(known shelf)
    refuses shelf.free.end < 5 as over                                        [L32]
    then shelf.open becomes yes                                               [L33]

  touch(known note)
    then note.due becomes today                                               [L34]

  sign(known shelf)
    then shelf.holder becomes actor                                           [L35]

  crew_shut(known shelf)
    then when shelf.holder in crew, shelf.open becomes no                     [L36]

  dust(known shelf)
    then when dusty(shelf), shelf.open becomes no                             [L37]

  rename(known shelf, name)
    refuses name is empty as no_name                                          [L38]
    then shelf.name becomes name                                              [L39]

  shout(known note)
    then emits note.one(note, pages = note.pages); emits note.two(note, title = note.title)  [L40]

  alarm(known note)
    then when note.pages > most, emits alarm()                                [L41]

  claim(new Card id, known shelf, title)
    refuses title is empty as no_title                                        [L42]
    then create Note new with shelf, title, pages = 1, done = no              [L43]

  again(known card)
    then create Card new with title = "again"                                 [L44]

axioms
  X1 functional A shelf is worn when its board bends, and dusty when nobody touched it for a year.
"""
ELSE = ('Does the product look at anything else to decide what happens: more of one of these (another field, a kind of it or a state it can '
        'be in that the story has no word for), or another thing?')


class Looks(unittest.TestCase):
    """what the rules of a command read: the third question names it, so that who answers can say what else the product looks at"""

    def setUp(self):
        self.spec, self.ck = fllc.check_text(LOOK, keep=True, light=True)

    def looks(self, cmd):
        return unsaid.looks(self.spec, unsaid.read(self.spec, self.ck, cmd))

    def test_the_spec_of_this_test_has_no_errors(self):
        self.assertEqual([f for f in self.spec.findings if f[0] == 'error'], [])
        self.assertEqual(len(self.spec.commands), 30)

    def test_the_fields_that_its_rules_read(self):
        # a word with a meaning is what the meaning reads (roomy: open, and worn); a count is what it counts over; the kinds in the
        # order of the glossary and the fields in the order of the kind; what it only writes (title, pages) is not read
        self.assertEqual(self.looks('put'), ['Shelf (open)', 'Note (shelf, done)', 'words the story leaves open (worn)', 'settings (most, people)',
                                             'who does it'])
        # a field that is given or not; `is inside` reads the field that says what a shelf is in; who is on a list; the one who does it
        self.assertEqual(self.looks('move'), ['Shelf (keeper, part)', 'settings (people)', 'who does it'])
        self.assertEqual(self.looks('book'), ['Shelf (free)', 'the time'])                 # a period is one field; `now`
        self.assertEqual(self.looks('starts'), ['Shelf (free)'])                           # also when only its start is read,
        self.assertEqual(self.looks('ends'), ['Shelf (free)'])                             # or only its end
        self.assertEqual(self.looks('late'), ['Note (due)', 'settings (people)', 'the time', 'who does it'])    # `today`
        # through a field to another thing; the `when` of a rule that changes something
        self.assertEqual(self.looks('peek'), ['Shelf (open)', 'Note (shelf, pages)', 'settings (most)'])
        self.assertEqual(self.looks('clear'), ['Shelf (none of its fields)', 'Note (shelf, done)'])     # `for every … with`

    def test_a_thing_of_which_no_field_is_read(self):
        self.assertEqual(self.looks('stamp'), ['Note (none of its fields)'])               # it sets done, and reads only that the note is there
        self.assertEqual(self.looks('judge')[0], 'Shelf (none of its fields)')
        self.assertEqual(self.looks('wipe'), ['Shelf (none of its fields)', 'Card (none of its fields)'])     # every card that is there

    def test_words_and_settings(self):
        """the words in the order of the glossary; the settings that are a number in the order of the spec, then the lists by alphabet"""
        self.assertEqual(self.looks('judge')[2:], ['words the story leaves open (worn, dusty)', 'settings (most, least, crew, people)', 'who does it'])
        self.assertEqual(list(self.spec.settings), ['most', 'least'])
        self.assertLess(LOOK.index('people ['), LOOK.index('crew ['))

    def test_a_word_of_the_language_is_no_word_of_the_story(self):
        self.assertIn('empty', self.ck.w.opaque)                                           # `is empty` is kept the same way as `worn`
        self.assertEqual(self.looks('rename'), ['Shelf (none of its fields)'])
        self.assertEqual(unsaid.read(self.spec, self.ck, 'rename')['words'], set())        # nor is it kept as one: a story that only
        self.assertEqual(unsaid.read(self.spec, self.ck, 'dust')['words'], {'dusty'})      # starts to ask it reads the same things

    def test_what_a_command_makes_is_not_what_it_reads(self):
        self.assertEqual(self.looks('write'), [])                                          # that the new card was not there before
        self.assertEqual([m[0] for m in self.ck.cmd_data['write']['made']], ['Card'])
        self.assertEqual(self.looks('pair'), [])                                           # nor that two new cards were not
        self.assertEqual(self.looks('add'), [])                                            # nor that no card has the id that is sent
        self.assertEqual([r['tmpl'] for r, _, _ in self.ck.cmd_data['add']['rejects']], ['Unique'])
        # a command that takes a new id and makes no card under it (it makes a note) does read that no card has that id
        self.assertEqual(self.looks('claim'), ['Shelf (none of its fields)', 'Card (none of its fields)'])
        self.assertEqual([r.get('tmpl') for r, _, _ in self.ck.cmd_data['claim']['rejects']], ['Unique', 'Exists', None])
        # and one that makes a card reads that the card it is sent is there
        self.assertEqual(self.looks('again'), ['Card (none of its fields)'])
        # a card for every note: the notes are read, the cards are not
        self.assertEqual(self.looks('stack'), ['Shelf (none of its fields)', 'Note (shelf, title)'])
        # but a command that makes a card and counts the cards that are there reads them
        self.assertEqual(self.looks('twin'), ['Card (title)', 'settings (least)'])
        self.assertEqual({m[0] for m in self.ck.cmd_data['twin']['made']}, {'Card'})

    def test_what_a_command_only_writes_is_not_what_it_reads(self):
        # hanging a shelf elsewhere changes what is inside what: the checker works that out from what was inside what, the rule does not ask it
        self.assertEqual(self.looks('unhang'), ['Shelf (none of its fields)'])
        self.assertIn('pre!Shelf!inside!', set().union(*[self.ck.reads(c) for _, c in self.ck.cmd_data['unhang']['eff']]))
        self.assertEqual(self.looks('move')[0], 'Shelf (keeper, part)')                    # here a refusal asks it

    def test_what_is_read_only_where_something_changes(self):
        self.assertEqual(self.looks('touch'), ['Note (none of its fields)', 'the time'])               # a value that is set
        self.assertEqual(self.looks('sign'), ['Shelf (none of its fields)', 'who does it'])
        self.assertEqual(self.looks('crew_shut'), ['Shelf (holder)', 'settings (crew)'])               # the `when` of a rule
        self.assertEqual(self.looks('dust'), ['Shelf (none of its fields)', 'words the story leaves open (dusty)'])

    def test_what_an_event_is_sent_with(self):
        self.assertEqual(self.looks('tell'), ['Note (pages)', 'settings (most)'])          # its `when`, where nothing else changes
        # what it is sent with: a field, a test on a field that can be empty, the one who does it
        self.assertEqual(self.looks('send'), ['Note (shelf, due)', 'the time', 'who does it'])
        self.assertEqual(self.looks('free'), ['Shelf (free)'])                             # a period is two values in one
        self.assertEqual([len(e[3]) for e in self.ck.cmd_data['send']['events']], [4])
        self.assertEqual(self.looks('shout'), ['Note (title, pages)'])                     # every event of a command
        self.assertEqual(self.looks('alarm'), ['Note (pages)', 'settings (most)'])         # the `when` of one that is sent with nothing

    def test_a_value_of_a_choice_is_not_the_time(self):
        """a choice may have a value that is called `now` or `actor`: a rule that asks or sets it reads the field, not the time"""
        spec, ck = fllc.check_text("""context Test.Names
uses Kernel.Person

glossary
  Task: a thing to do.
    title text, due now | later, by actor | system

commands
  rush(known task)
    refuses task.due is now as already          [E1]
    then task.due becomes now                   [E2]

  own(known task)
    refuses task.by is system as not_yours      [E3]
    then task.by becomes actor                  [E4]

  plan(known task, speed now | later)
    refuses speed is now as fast                [E5]
    then task.title becomes "planned"           [E6]

  stamp(known task)
    refuses task.due is now and now < 5 as early  [E7]
    then task.title becomes "stamped"           [E8]
""", keep=True, light=True)
        self.assertEqual([f for f in spec.findings if f[0] == 'error'], [])
        looks = lambda cmd: unsaid.looks(spec, unsaid.read(spec, ck, cmd))
        self.assertEqual((looks('rush'), looks('own'), looks('plan')), (['Task (due)'], ['Task (by)'], ['Task (none of its fields)']))
        self.assertEqual(looks('stamp'), ['Task (due)', 'the time'])                       # the moment itself still is
        self.assertNotIn('now', ck.reads(ck.cmd_data['rush']['rejects'][-1][1]))

    def test_who_does_it(self):
        """`by Member` is who does it, and what says who a member is is read too; so is a kind of thing that says who a keeper is"""
        self.assertEqual(self.looks('put')[-2:], ['settings (most, people)', 'who does it'])
        self.assertEqual(self.looks('shut'), ['Shelf (holder)', 'who does it'])
        self.assertEqual(self.looks('move')[1:], ['settings (people)', 'who does it'])     # a rule that asks whether the actor is a member
        self.assertNotIn('who does it', self.looks('book'))

    def test_the_question(self):
        without = LOOK.replace('  stamp(known note)\n    then note.done becomes yes                                                [L10]\n\n', '') \
            .replace('  write(word text)\n    then create Card new with title = word                                    [L13]\n\n', '')
        self.assertNotIn('stamp(', without)
        self.assertNotIn('write(', without)
        got = unsaid.unsaid(without, LOOK)
        self.assertEqual([c['command'] for c in got['commands']], ['stamp(note)', 'write(word)'])
        self.assertEqual([c['questions'][2] for c in got['commands']], [
            {'sort': 'looks', 'about': [], 'text': 'In the story its rules read Note (none of its fields). ' + ELSE},
            {'sort': 'looks', 'about': [], 'text': 'In the story its rules read nothing but what is sent. Does the product look at anything else to decide what happens: a '
                                  'thing that is stored, a state it is in, the time, who does it?'}])
        got = unsaid.unsaid(LOOK.replace('refuses dusty(shelf) or worn(shelf) as bad', 'refuses dusty(shelf) as bad'), LOOK)
        self.assertEqual(got['commands'][0]['questions'][2]['text'], 'In the story its rules read Shelf (none of its fields), Note (pages), words the '
                         'story leaves open (worn, dusty), settings (most, least, crew, people) and who does it. ' + ELSE)

    def test_a_word_of_the_glossary_that_reads_something_else(self):
        """the story leaves the lines of a command as they are and gives a word that it uses another meaning: the command reads something
        else now, and it is asked that one question. With a meaning that reads the same, nothing is asked (gaps.py shows the cases)"""
        roomy = 's is roomy means s.open and not worn(s)'
        got = unsaid.unsaid(LOOK.replace(roomy, 's is roomy means s.open'), LOOK)
        self.assertEqual(got['commands'], [{'command': 'put(id, shelf, title, pages)', 'questions': [{'sort': 'looks', 'about': [], 'text':
            'In the story its rules read Shelf (open), Note (shelf, done), words the story leaves open (worn), settings (most, people) and who '
            'does it. ' + ELSE}]}])
        self.assertEqual(got['story'], [unsaid.ACTION])
        self.assertEqual(unsaid.unsaid(LOOK.replace(roomy, 's is roomy means s.open or worn(s)'), LOOK)['commands'], [])
        # who a keeper is: the one command that only a keeper may do; a list of people with other names on it reads the same
        got = unsaid.unsaid(LOOK.replace('some Shelf s: s.holder = p', 'some Shelf s: s.holder = p and s.open'), LOOK)
        self.assertEqual([(c['command'], len(c['questions'])) for c in got['commands']], [('shut(shelf)', 1)])
        self.assertEqual(unsaid.unsaid(LOOK.replace('people [ann]', 'people [ann, cas]'), LOOK)['commands'], [])
        # the same things in another order are the same things: settings, words, fields and kinds that the story only moves
        for old, new in (('people [ann], most 9, least 2, crew [bob]', 'crew [bob], least 2, most 9, people [ann]'),
                         ('    worn(s Shelf) gives yes/no\n    dusty(s Shelf) gives yes/no\n', '    dusty(s Shelf) gives yes/no\n    worn(s Shelf) gives yes/no\n'),
                         ('shelf Shelf, title text, pages count', 'pages count, title text, shelf Shelf'),
                         ('  Card: a card.\n    title text\n', '')):
            self.assertEqual(LOOK.count(old), 1, old)
            moved = LOOK.replace(old, new) if new else LOOK.replace(old, '').replace('  Shelf: a place for notes.', old + '  Shelf: a place for notes.')
            self.assertNotEqual(moved, LOOK)
            self.assertEqual((unsaid.unsaid(moved, LOOK)['commands'], unsaid.unsaid(moved, LOOK)['story']), ([], []), old)
        # a command whose own lines change too gets all its questions, once
        got = unsaid.unsaid(LOOK.replace(roomy, 's is roomy means s.open').replace('as full ', 'as many '), LOOK)
        self.assertEqual([(c['command'], len(c['questions'])) for c in got['commands']], [('put(id, shelf, title, pages)', 7)])


class Takes(unittest.TestCase):
    """what a command takes: is each input sent, and is a text read as it was typed?"""
    def of(self, new, old=OLD, cmd='retitle'):
        got = unsaid.unsaid(old, new)
        return next(([q for q in c['questions'] if q['about']] for c in got['commands'] if c['command'].split('(')[0] == cmd), None)

    def test_a_text_as_it_is_typed(self):
        titled = lambda how: OLD.replace('retitle(known note, title) by Member', f'retitle(known note, title{how}) by Keeper')
        self.assertEqual(self.of(titled('')), [{'sort': 'typed', 'about': ['title'], 'text': TYPED('title is')}, {'sort': 'takes', 'about': ['note', 'title'], 'text': TAKES('note and title')}])
        for how in (' trimmed', ' cut at 80', ' trimmed cut at 80', ' text trimmed', ' optional text cut at 3'):       # the story says what is done to it
            self.assertEqual(self.of(titled(how)), [{'sort': 'takes', 'about': ['note', 'title'], 'text': TAKES('note and title')}], how)
        self.assertEqual(self.of(titled(' optional text'))[0], {'sort': 'typed', 'about': ['title'], 'text': TYPED('title is')})      # one that may be left out too
        two = titled(', why text, sure yes/no, short text trimmed').replace('[N5]', '[N5]\n    refuses why is empty or short is empty or sure as odd [N50]')
        self.assertEqual(self.of(two)[0], {'sort': 'typed', 'about': ['title', 'why'], 'text': TYPED('title and why are each')})       # not the one that is trimmed

    def test_a_story_that_only_says_what_is_done_to_a_text(self):
        """the command reads another text than before, so it is one that the story writes: it gets its questions, and its tests anew"""
        trimmed = OLD.replace('retitle(known note, title) by Member', 'retitle(known note, title trimmed) by Member')
        self.assertEqual(self.of(trimmed), [{'sort': 'takes', 'about': ['note', 'title'], 'text': TAKES('note and title')}])
        self.assertEqual(self.of(trimmed.replace('title trimmed', 'title trimmed cut at 80'), trimmed), [{'sort': 'takes', 'about': ['note', 'title'], 'text': TAKES('note and title')}])
        self.assertEqual(self.of(trimmed.replace('title trimmed', 'title cut at 80'), trimmed.replace('title trimmed', 'title cut at 81')),
                         [{'sort': 'takes', 'about': ['note', 'title'], 'text': TAKES('note and title')}])
        self.assertIsNone(self.of(trimmed, trimmed.replace('title trimmed', 'title  trimmed')))                      # only its spacing
        self.assertEqual(self.of(OLD, trimmed)[0], {'sort': 'typed', 'about': ['title'], 'text': TYPED('title is')})                  # and taken away again

    def test_is_each_input_sent(self):
        self.assertEqual(self.of(NEW, cmd='tick'), [{'sort': 'takes', 'about': ['note'], 'text': TAKES_ONE('note')}])
        made = OLD.replace('add_note(new Note id, title, pages, kind) by Member', 'add_note(new Note id, title, pages, kind) by Keeper')
        self.assertEqual(self.of(made, cmd='add_note')[-1], {'sort': 'takes', 'about': ['title', 'pages', 'kind'], 'text': TAKES('title, pages and kind')})   # not the id of what it makes
        bare = OLD.replace('axioms\n', '  blank(new Card id)\n    then create Card id with title = ""  [N60]\n\n  wipe()\n    then for every Note n: n.done becomes no  [N61]\n\naxioms\n')
        self.assertEqual((self.of(bare, cmd='blank'), self.of(bare, cmd='wipe')), ([], []))                          # it takes nothing but that id, or nothing
        named = OLD.replace('retitle(known note, title) by Member', 'retitle(known note, title, id count) by Keeper')
        self.assertEqual(self.of(named)[-1]['about'], ['note', 'title', 'id'])                                       # an input that is called id

    def test_a_command_that_the_story_leaves_as_it_is(self):
        self.assertIsNone(self.of(OLD.replace('most 9', 'most 5')))
        self.assertIsNone(self.of(NEW, cmd='shorten'))
        got = unsaid.unsaid(LOOK.replace('s is roomy means s.open and not worn(s)', 's is roomy means s.open'), LOOK)  # a word with another meaning
        self.assertEqual([[q['text'][:12] for q in c['questions']] for c in got['commands']], [['In the story']])


ROOMS = """context Test.Rooms
uses Kernel.Person

glossary
  Room: a room.
    name text, open yes/no, seats count
  Booking: a room for a day.
    room Room, day date, seats count, status asked | fixed | gone
  Key: a key that is given out for a booking.
    booking Booking, out yes/no

settings
  most 3

commands
  book(new Booking id, known room, day date, seats count)
    refuses not room.open as closed                                           [A1]
    refuses seats > room.seats as too_many                                    [A2]
    refuses day < today as past                                               [A3]
    refuses count of (Booking b: b.room = room and b.day = day) ≥ most as full  [A4]
    refuses seats = 0 as nobody                                               [A5]
    then create Booking id with room, day, seats, status = asked              [A6]

  walk_in(known room, seats count)
    refuses seats > room.seats or seats > most as too_many                    [A7]
    refuses not room.open as shut                                             [A8]
    then create Booking new with room, day = today, seats, status = fixed     [A9]

  fix(known booking)
    refuses booking.status is not asked as not_asked                          [A10]
    refuses booking.day < today as past                                       [A11]
    then booking.status becomes fixed                                         [A12]

  drop(known booking)
    then booking.status becomes gone                                          [A13]

  close(known last Booking)
    then last.status becomes gone                                             [A14]

  give_key(new Key id, known booking)
    refuses booking.status is not fixed as not_fixed                          [A15]
    refuses id = id and not booking.room.open as shut                         [A16]
    then create Key id with booking, out = yes                                [A17]

  take_key(known key)
    then key.out becomes no                                                   [A18]

  look(known booking)
    then emits booking.seen(booking)                                          [A19]
"""
PAIRS = """context Test.Pairs
uses Kernel.Person

glossary
  Room: a room.
    open yes/no, seats count
  Seat: a seat that someone took.
    room Room, free yes/no
  Tag: the tag of someone who is in.
    room Room, worn yes/no

commands
  enter(known room, n count)
    refuses not room.open as closed                                           [P1]
    refuses n > room.seats as too_many                                        [P2]
    then create Seat new with room, free = no                                 [P3]
    then create Tag new with room, worn = no                                  [P4]

  leave(known seat, known tag)
    then seat.free becomes yes; tag.worn becomes yes                          [P5]
"""
THEN = (' That can have changed since, and this command does not refuse on it under those names. For each: when it would be refused now, '
        'does the product refuse here too? If not, what happens?')
THEN_ONE = (' That can have changed since, and this command does not refuse on it under that name. When it would be refused now, '
            'does the product refuse here too? If not, what happens?')
SEATS = 'name text, open yes/no, seats count'
NOBODY = '    refuses seats = 0 as nobody '


class Again(unittest.TestCase):
    """a command that changes a thing another command made: what that command refused on then can have changed since. The question
    names the refusals of the maker that the command does not have"""

    def setUp(self):
        self.spec, self.ck = fllc.check_text(ROOMS, keep=True, light=True)

    def since(self, cmd):
        return unsaid.since(self.spec, self.ck, cmd)

    def again(self, cmd):
        return unsaid.again(self.spec, self.ck, self.since(cmd))

    def variant(self, *pairs, of=ROOMS):
        text = of
        for old, new in pairs:
            self.assertEqual(text.count(old), 1, old)
            text = text.replace(old, new)
        spec, ck = fllc.check_text(text, keep=True, light=True)
        self.assertEqual([f for f in spec.findings if f[0] == 'error'], [])
        return spec, ck

    def book(self, rule, *more):
        """the rooms with one more refusal in `book`: what `fix` is asked about that maker"""
        spec, ck = self.variant((NOBODY, f'    {rule}  [A40]\n' + NOBODY), *more)
        return unsaid.since(spec, ck, 'fix')['Booking', 'book']

    def test_the_spec_of_this_test_has_no_errors(self):
        self.assertEqual([f for f in fllc.check_text(ROOMS).findings if f[0] == 'error'], [])
        self.assertEqual([f for f in fllc.check_text(PAIRS).findings if f[0] == 'error'], [])

    def test_the_refusals_of_the_maker_that_it_does_not_have(self):
        # not `past`, which `fix` has itself; not `full`, which reads only the bookings; not `nobody`, which reads only what is sent
        self.assertEqual(self.since('fix'), {('Booking', 'book'): {'closed': {'Room'}, 'too_many': {'Room'}},
                                             ('Booking', 'walk_in'): {'too_many': {'Room'}, 'shut': {'Room'}}})
        self.assertEqual(self.since('drop'), {('Booking', 'book'): {'closed': {'Room'}, 'too_many': {'Room'}, 'past': {'the time'}},
                                              ('Booking', 'walk_in'): {'too_many': {'Room'}, 'shut': {'Room'}}})
        self.assertEqual(self.since('close'), self.since('drop'))                          # a booking under a name of its own
        self.assertEqual(self.since('take_key'), {('Key', 'give_key'): {'not_fixed': {'Booking'}, 'shut': {'Room', 'Booking'}}})

    def test_what_it_changes(self):
        """it changes a kind when it sets a field of a thing that is there: one that is sent, known or not; one that such a thing
        points at; every one of a `for every`. Not a thing it only points at, reads or makes"""
        for cmd in ('give_key', 'look', 'book', 'walk_in'):          # takes a booking and makes a key; sets nothing; makes a booking
            self.assertEqual(self.since(cmd), {}, cmd)
        spec, ck = self.variant(('  drop(known booking)\n    then booking.status becomes gone ', '  drop(booking)\n    then when booking is known, booking.status becomes gone '))
        self.assertEqual(unsaid.since(spec, ck, 'drop'), self.since('drop'))
        spec, ck = self.variant(('then key.out becomes no ', 'then key.out becomes no; key.booking.status becomes gone '))
        self.assertEqual(unsaid.since(spec, ck, 'take_key'), {**self.since('take_key'), **self.since('drop')})
        spec, ck = self.variant(('  look(known booking)', '  wipe(known room)\n    then for every Booking b with b.room = room: b.status becomes gone  [A43]\n\n  look(known booking)'))
        self.assertEqual(unsaid.since(spec, ck, 'wipe'), self.since('drop'))
        # a command that takes a booking and makes one more changes none; it is a maker for the others
        again = ('  look(known booking)', '  again(new Booking id, known booking)\n    refuses not booking.room.open as shut  [A31]\n'
                 '    then create Booking id with room = booking.room, day = booking.day, seats = booking.seats, status = asked  [A32]\n\n  look(known booking)')
        spec, ck = self.variant(again)
        self.assertEqual(unsaid.since(spec, ck, 'again'), {})
        self.assertEqual(unsaid.since(spec, ck, 'fix')['Booking', 'again'], {'shut': {'Room'}})
        # nor does it change one when it sets a field of the booking that it makes itself; it does when it also sets one of the other
        more = ('status = asked  [A32]\n', 'status = asked  [A32]\n    then id.seats becomes 1  [A33]\n')
        spec, ck = self.variant(again, more)
        self.assertEqual(unsaid.since(spec, ck, 'again'), {})
        spec, ck = self.variant(again, more, ('[A33]\n', '[A33]\n    then booking.status becomes gone  [A34]\n'))
        self.assertEqual(unsaid.since(spec, ck, 'again'), {('Booking', 'book'): {'closed': {'Room'}, 'too_many': {'Room'}, 'past': {'the time'}},
                                                           ('Booking', 'walk_in'): {'too_many': {'Room'}}})
        # a maker that takes the id of its new thing as a plain input
        spec, ck = self.variant(('book(new Booking id, known room, day date, seats count)', 'book(id, known room, day date, seats count)\n    refuses id is known as taken  [A41]'))
        self.assertEqual(unsaid.since(spec, ck, 'book'), {})
        self.assertEqual(unsaid.since(spec, ck, 'fix'), self.since('fix'))

    def test_what_can_be_otherwise_later(self):
        """a refusal of the maker counts for what it reads that can have changed: not a fixed field, not that a thing it takes is there"""
        was = {'closed': {'Room'}, 'too_many': {'Room'}}
        self.assertEqual(self.book('refuses room.kind is small as too_small', (SEATS, SEATS + ', kind small | big')), {**was, 'too_small': {'Room'}})
        self.assertEqual(self.book('refuses room.kind is small as too_small', (SEATS, SEATS + ', kind small | big fixed')), was)
        self.assertEqual(self.book('refuses room.owner is none as no_owner', (SEATS, SEATS + ', owner optional Person')), {**was, 'no_owner': {'Room'}})
        self.assertEqual(self.book('refuses room.owner is none as no_owner', (SEATS, SEATS + ', owner optional Person fixed')), was)
        hall = ('book(new Booking id, known room, ', 'book(new Booking id, known room, known hall Room, ')
        self.assertEqual(self.book('refuses room is inside hall as inner', hall, (SEATS, SEATS + ', wing optional Room tree')), {**was, 'inner': {'Room'}})
        self.assertEqual(self.book('refuses room is inside hall as inner', hall, (SEATS, SEATS + ', wing optional Room tree fixed')), was)
        # which things there are of another kind can be otherwise (one more was made); that the room which is sent is there cannot
        self.assertEqual(self.book('refuses some Key k: k = k as keys_out'), {**was, 'keys_out': {'Key'}})
        self.assertEqual(self.book('refuses count of (Key k: k.out) ≥ most as keys_out'), {**was, 'keys_out': {'Key'}})    # also what a count reads
        # a thing that is sent and may not be there: one can have been made since
        other = ('book(new Booking id, known room, ', 'book(new Booking id, known room, other Room, ')
        self.assertEqual(self.book('refuses other is known as two_rooms', other), {**was, 'two_rooms': {'Room'}})
        self.assertEqual(self.book('requires other is known else one_room', other), was)
        spec, ck = self.variant(('  walk_in(known room, seats count)\n', '  walk_in(room, seats count)\n    requires room is known else no_room  [A42]\n'))
        self.assertEqual(unsaid.since(spec, ck, 'fix'), self.since('fix'))
        # the time; a value of a choice that is called `now` is not the time
        self.assertEqual(self.book('refuses day > today + 30 as too_far'), {**was, 'too_far': {'the time'}})
        self.assertEqual(self.book('refuses room.kind is now as busy', (SEATS, SEATS + ', kind now | later')), {**was, 'busy': {'Room'}})
        # a period is one field
        self.assertEqual(self.book('refuses room.works.end < now as works_over', (SEATS, SEATS + ', works period')), {**was, 'works_over': {'Room', 'the time'}})
        self.assertEqual(self.book('refuses room.works.end < now as works_over', (SEATS, SEATS + ', works period fixed')), {**was, 'works_over': {'the time'}})
        self.assertEqual(self.book('refuses room.works.start > now as not_yet', (SEATS, SEATS + ', works period')), {**was, 'not_yet': {'Room', 'the time'}})
        self.assertEqual(self.book('refuses room.works.start > now as not_yet', (SEATS, SEATS + ', works period fixed')), {**was, 'not_yet': {'the time'}})

    def test_a_thing_that_it_lets_point_elsewhere(self):
        """a command that sets what a thing points at: the maker's refusals on that kind count with its fixed fields too, because
        the thing that was read then is another one now"""
        fixed = (SEATS, 'name text, open yes/no fixed, seats count fixed')
        spec, ck = self.variant(fixed)
        self.assertEqual(unsaid.since(spec, ck, 'fix'), {})
        self.assertEqual(unsaid.since(spec, ck, 'drop'), {('Booking', 'book'): {'past': {'the time'}}})
        spec, ck = self.variant(fixed, ('  fix(known booking)\n', '  fix(known booking, known room)\n'),
                                ('    then booking.status becomes fixed ', '    then booking.status becomes fixed; booking.room becomes room '))
        self.assertEqual(unsaid.since(spec, ck, 'fix'), self.since('fix'))
        spec, ck = self.variant(fixed, ('    then key.out becomes no ', '    then key.out becomes no; key.booking.room becomes key.booking.room '))
        self.assertEqual(unsaid.since(spec, ck, 'take_key')['Booking', 'walk_in'], {'too_many': {'Room'}, 'shut': {'Room'}})
        # only for the kind whose pointer it sets: the key itself points at no room, so its maker's refusal on a room that was sent stays out
        spec, ck = self.variant(fixed, ('    then key.out becomes no ', '    then key.out becomes no; key.booking.room becomes key.booking.room '),
                                ('  give_key(new Key id, known booking)\n', '  give_key(new Key id, known booking, known room)\n    refuses not room.open as other_shut  [A46]\n'))
        self.assertEqual(unsaid.since(spec, ck, 'take_key')['Key', 'give_key'], {'not_fixed': {'Booking'}, 'shut': {'Booking'}})

    def test_a_maker_of_two_kinds_under_a_new_id(self):
        """that the id of the one is free is not a refusal to ask about for the other"""
        spec, ck = self.variant(('  enter(known room, n count)', '  enter(new Seat id, known room, n count)'), ('create Seat new with', 'create Seat id with'), of=PAIRS)
        self.assertEqual(unsaid.since(spec, ck, 'leave'), {('Seat', 'enter'): {'closed': {'Room'}, 'too_many': {'Room'}}, ('Tag', 'enter'): {'closed': {'Room'}, 'too_many': {'Room'}}})

    def test_who_may_do_it(self):
        """the line that says who may make one is not asked again; a refusal that reads who does it beside a stored thing is"""
        spec, ck = self.variant(('  Room: a room.\n', '  Owner is a Person: someone who has a room.\n    p is an Owner means some Room r: r.owner = p\n  Room: a room.\n'),
                                (SEATS, SEATS + ', owner optional Person'), ('day date, seats count)\n', 'day date, seats count) by Owner\n'))
        self.assertIn('owner', unsaid.read(spec, ck, 'book')['things']['Room'])              # the rule that says who may book reads a room
        self.assertEqual(unsaid.since(spec, ck, 'fix'), self.since('fix'))
        self.assertEqual(self.book('refuses actor ≠ room.owner as not_yours', (SEATS, SEATS + ', owner optional Person'))['not_yours'], {'Room'})

    def test_a_refusal_of_that_name_that_reads_something_else(self):
        """the command has the refusal when one of its own, under that name, reads some of what the maker's reads"""
        spec, ck = self.variant(('  drop(known booking)\n', '  drop(known booking)\n    refuses not booking.room.open as closed  [A44]\n'))
        self.assertEqual(unsaid.since(spec, ck, 'drop')['Booking', 'book'], {'too_many': {'Room'}, 'past': {'the time'}})
        spec, ck = self.variant(('  drop(known booking)\n', '  drop(known booking)\n    refuses booking.status is gone as closed  [A44]\n'))
        self.assertEqual(unsaid.since(spec, ck, 'drop'), self.since('drop'))                 # `closed` there is about the booking, not the room
        spec, ck = self.variant(('  drop(known booking)\n', '  drop(known booking)\n    refuses booking.day < today as closed  [A44]\n'))
        self.assertEqual(unsaid.since(spec, ck, 'drop'), self.since('drop'))                 # nor does the time under another name count for `past`
        # two refusals of its own under the name: what either reads; and some of what the maker's reads is enough
        spec, ck = self.variant(('  drop(known booking)\n', '  drop(known booking)\n    refuses not booking.room.open as closed  [A44]\n    refuses booking.status is gone as closed  [A45]\n'),
                                ('refuses not room.open as closed ', 'refuses not room.open or day < today as closed '))
        self.assertEqual(unsaid.since(spec, ck, 'drop')['Booking', 'book'], {'too_many': {'Room'}, 'past': {'the time'}})

    def test_two_refusals_under_one_name(self):
        """two refusals of the maker under one name are one reason, which reads what either of them reads; each is held against
        what the command reads under that name"""
        spec, ck = self.variant(('refuses day < today as past ', 'refuses day < today as closed '))
        self.assertEqual(unsaid.since(spec, ck, 'drop')['Booking', 'book'], {'closed': {'Room', 'the time'}, 'too_many': {'Room'}})
        self.assertEqual(unsaid.again(spec, ck, unsaid.since(spec, ck, 'drop')).split(';')[0],
                         'It changes a Booking. book, which makes one, refuses as closed and too_many on what it reads of Room and the time')
        spec, ck = self.variant(('refuses not room.open as closed ', 'refuses not room.open as past '))
        self.assertEqual(unsaid.since(spec, ck, 'fix')['Booking', 'book'], {'past': {'Room'}, 'too_many': {'Room'}})   # its own `past` reads the time

    def test_two_kinds_from_one_maker(self):
        """two kinds that the same commands make, with the same refusals to ask about, are named together: the reasons once"""
        def words(*pairs):
            spec, ck = self.variant(*pairs, of=PAIRS)
            return unsaid.again(spec, ck, unsaid.since(spec, ck, 'leave'))
        self.assertEqual(words(), 'It changes a Seat and a Tag. enter, which makes them, refuses as closed and too_many on what it reads of Room.' + THEN)
        # one more maker for one of them: each on its own
        sit = ('  leave(known', '  sit(known room)\n    refuses room.seats = 0 as none  [P7]\n    then create Seat new with room, free = no  [P8]\n\n  leave(known')
        self.assertEqual(words(sit), 'It changes a Seat. enter, which makes one, refuses as closed and too_many on what it reads of Room; sit, which makes one, '
                         'refuses as none on what it reads of Room. It changes a Tag. enter, which makes one, refuses as closed and too_many on what it reads of Room.' + THEN)
        # a refusal that reads only seats is asked for the tag and not for the seat: each on its own
        free = '    refuses some Seat s: s.free as free_seat  [P6]\n    then create Seat new'
        self.assertEqual(words(('    then create Seat new', free)),
                         'It changes a Seat. enter, which makes one, refuses as closed and too_many on what it reads of Room. '
                         'It changes a Tag. enter, which makes one, refuses as closed, too_many and free_seat on what it reads of Room and Seat.' + THEN)
        # the same refusals, which read more for the one than for the other: together, with all that either reads
        self.assertEqual(words(('    then create Seat new', free.replace('s.free as', 's.free and s.room.open as'))),
                         'It changes a Seat and a Tag. enter, which makes them, refuses as closed, too_many and free_seat on what it reads of Room and Seat.' + THEN)
        self.assertEqual(words(('    then create Seat new', '    refuses some Tag t: t.worn and t.room.open as worn_tag  [P6]\n    then create Seat new')),
                         'It changes a Seat and a Tag. enter, which makes them, refuses as closed, too_many and worn_tag on what it reads of Room and Tag.' + THEN)
        # the same two makers for both, in the order of the commands
        self.assertEqual(words((sit[0], sit[1].replace('  [P8]', '  [P8]\n    then create Tag new with room, worn = no  [P9]'))),
                         'It changes a Seat and a Tag. enter, which makes them, refuses as closed and too_many on what it reads of Room; '
                         'sit, which makes them, refuses as none on what it reads of Room.' + THEN)

    def test_in_words(self):
        self.assertEqual(self.again('fix'), 'It changes a Booking. book, which makes one, refuses as closed and too_many on what it reads of Room; '
                         'walk_in, which makes one, refuses as too_many and shut on what it reads of Room.' + THEN)
        self.assertEqual(self.again('drop'), 'It changes a Booking. book, which makes one, refuses as closed, too_many and past on what it reads of '
                         'Room and the time; walk_in, which makes one, refuses as too_many and shut on what it reads of Room.' + THEN)
        self.assertEqual(self.again('take_key'), 'It changes a Key. give_key, which makes one, refuses as not_fixed and shut on what it reads of '
                         'Room and Booking.' + THEN)
        # two kinds in the order of the glossary (not of the alphabet), the makers in the order of the commands
        spec, ck = self.variant(('walk_in(', 'arrive('), ('then key.out becomes no ', 'then key.out becomes no; key.order.status becomes gone '),
                                ('  Room: a room.\n    ' + SEATS + '\n', ''), ('  Key: a key', '  Room: an old room.\n    ' + SEATS + '\n  Key: a key'),
                                of=ROOMS.replace('Booking', 'Order').replace('booking', 'order'))
        self.assertEqual((list(spec.records), list(spec.commands)[:2]), (['Order', 'Room', 'Key'], ['book', 'arrive']))
        self.assertEqual(unsaid.again(spec, ck, unsaid.since(spec, ck, 'take_key')),
                         'It changes an Order. book, which makes one, refuses as closed, too_many and past on what it reads of Room and the time; '
                         'arrive, which makes one, refuses as too_many and shut on what it reads of Room. It changes a Key. give_key, which makes '
                         'one, refuses as not_fixed and shut on what it reads of Order and Room.' + THEN)
        # one refusal to ask about, also when two makers have it: no "for each"
        spec, ck = self.variant(('    refuses booking.status is not fixed as not_fixed                          [A15]\n', ''))
        self.assertEqual(unsaid.again(spec, ck, unsaid.since(spec, ck, 'take_key')),
                         'It changes a Key. give_key, which makes one, refuses as shut on what it reads of Room and Booking.' + THEN_ONE)
        spec, ck = self.variant(('refuses not room.open as closed ', 'refuses not room.open as shut '),
                                ('    refuses seats > room.seats as too_many                                    [A2]\n', ''),
                                ('refuses seats > room.seats or seats > most as too_many ', 'refuses seats > most as too_many '))
        self.assertEqual(unsaid.again(spec, ck, unsaid.since(spec, ck, 'fix')), 'It changes a Booking. book, which makes one, refuses as shut on what it reads '
                         'of Room; walk_in, which makes one, refuses as shut on what it reads of Room.' + THEN_ONE)

    def test_a_or_an(self):
        self.assertEqual([unsaid.a(name) for name in ('Order', 'Item', 'Hour', 'Honest', 'Upload', 'Uncle', 'Unanswered', 'Unit', 'Use', 'User', 'Euro', 'OneTime', 'Booking', 'Home')],
                         ['an Order', 'an Item', 'an Hour', 'an Honest', 'an Upload', 'an Uncle', 'an Unanswered', 'a Unit', 'a Use', 'a User', 'a Euro', 'a OneTime', 'a Booking', 'a Home'])
        self.assertEqual([unsaid.a(name) for name in ('HR', 'SMS', 'URL', 'UI', 'PDF', 'IDCard')], ['an HR', 'an SMS', 'a URL', 'a UI', 'a PDF', 'an IDCard'])

    def without(self, cmd):
        start = ROOMS.index(f'  {cmd}(')
        return ROOMS[:start] + (ROOMS + '\n')[(ROOMS + '\n').index('\n\n', start) + 2:]

    def test_the_question(self):
        got = unsaid.unsaid(self.without('fix'), ROOMS)                                    # a story that adds `fix`
        self.assertEqual([c['command'] for c in got['commands']], ['fix(booking)'])
        self.assertEqual([q['text'][:28] for q in got['commands'][0]['questions']],
                         [SENT[:28], KEPT[:28], 'In the story its rules read ', 'It changes a Booking. book, ', 'The story lets it take booki', 'It changes Booking (status).'])
        self.assertEqual(got['commands'][0]['questions'][3], {'sort': 'again', 'about': [], 'text': self.again('fix')})
        got = unsaid.unsaid(self.without('look'), ROOMS)                                   # nothing it changes: this question is not asked
        self.assertEqual([[q['text'][:12] for q in c['questions']] for c in got['commands']], [[SENT[:12], KEPT[:12], 'In the story', 'The story le']])
        got = unsaid.unsaid(self.without('book'), ROOMS)                                   # a maker: only the kinds of its inputs
        self.assertEqual([q['text'][:12] for q in got['commands'][0]['questions']][3:], ['day is a dat', 'seats is a c', 'The story le', 'It makes a B'])
        counted = ROOMS.replace('  fix(known booking)\n', '  fix(known booking, seats count)\n')  # the kind of an input comes after it
        got = unsaid.unsaid(self.without('fix'), counted)
        self.assertEqual([q['text'][:12] for q in got['commands'][0]['questions']], [SENT[:12], KEPT[:12], 'In the story', 'It changes a', 'seats is a c', 'The story le', 'It changes B'])

    def test_a_maker_that_refuses_on_more(self):
        """the story leaves a command as it is and gives the command that makes what it changes one more refusal: the command is asked
        about that refusal, and about no other"""
        asked = lambda got: [(c['command'], len(c['questions'])) for c in got['commands']]
        more = '    refuses room.seats = 0 as no_seats                                        [A20]\n'
        got = unsaid.unsaid(ROOMS, ROOMS.replace('    refuses day < today as past ', more + '    refuses day < today as past '))
        self.assertEqual(asked(got), [('book(id, room, day, seats)', 7), ('fix(booking)', 1), ('drop(booking)', 1), ('close(last)', 1)])
        self.assertEqual(got['commands'][1]['questions'][0]['text'],
                         'It changes a Booking. book, which makes one, refuses as no_seats on what it reads of Room.' + THEN_ONE)
        # a refusal that another maker has already: it is new for this maker
        got = unsaid.unsaid(ROOMS, ROOMS.replace('    refuses day < today as past ', more.replace('no_seats', 'shut    ') + '    refuses day < today as past '))
        self.assertEqual(asked(got)[1:], [('fix(booking)', 1), ('drop(booking)', 1), ('close(last)', 1)])
        self.assertEqual(got['commands'][1]['questions'][0]['text'], 'It changes a Booking. book, which makes one, refuses as shut on what it reads of Room.' + THEN_ONE)
        # a refusal under an old name that reads something more: asked again, with what it reads now
        got = unsaid.unsaid(ROOMS, ROOMS.replace('refuses not room.open as closed ', 'refuses not room.open as past '))
        self.assertEqual(asked(got)[1:], [('fix(booking)', 1), ('drop(booking)', 1), ('close(last)', 1)])
        self.assertEqual([c['questions'][0]['text'] for c in got['commands'][1:3]],
                         ['It changes a Booking. book, which makes one, refuses as past on what it reads of Room.' + THEN_ONE,
                          'It changes a Booking. book, which makes one, refuses as past on what it reads of Room and the time.' + THEN_ONE])
        # a refusal under its old name that reads another field of the same kind: asked again too
        got = unsaid.unsaid(ROOMS, ROOMS.replace('refuses not room.open as closed ', 'refuses room.seats = 0 as closed '))
        self.assertEqual(asked(got)[1:], [('fix(booking)', 1), ('drop(booking)', 1), ('close(last)', 1)])
        # a refusal that reads only bookings, one that reads nothing stored any more, one that reads less, and one less: nothing more to ask
        both = ROOMS.replace('refuses not room.open as closed ', 'refuses not room.open or day < today as closed ')
        for old, new, of in (('≥ most as full ', '> most as crowded ', ROOMS), ('refuses seats > room.seats or seats > most as too_many ', 'refuses seats > most as too_many ', ROOMS),
                             ('refuses not room.open or day < today as closed ', 'refuses not room.open as closed ', both),
                             ('    refuses not room.open as shut                                             [A8]\n', '', ROOMS)):
            self.assertEqual(of.count(old), 1, old)
            got = unsaid.unsaid(of, of.replace(old, new))
            self.assertEqual([c['command'] for c in got['commands'] if c['command'][:2] in ('fi', 'dr', 'cl')], [], old)
        # a rule that only moves, or gets another id, asks nothing
        self.assertEqual(unsaid.unsaid(ROOMS, ROOMS.replace('[A2]', '[A22]'))['commands'], [])
        # a command that changes itself gets the whole list
        got = unsaid.unsaid(ROOMS, ROOMS.replace('    then booking.status becomes gone                                          [A13]', more.replace('room.', 'booking.room.').replace('A20', 'A21') +
                                                 '    then booking.status becomes gone                                          [A13]'))
        self.assertEqual([c['command'] for c in got['commands']], ['drop(booking)'])
        self.assertEqual(got['commands'][0]['questions'][3]['text'], self.again('drop'))

    def test_what_it_prints(self):
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('old', self.without('take_key')), ('new', ROOMS)):
                with open(os.path.join(d, name + '.fll'), 'w', encoding='utf-8') as f:
                    f.write(text)
            r = subprocess.run([sys.executable, os.path.join(HERE, 'unsaid.py'), '--from', os.path.join(d, 'old.fll'), os.path.join(d, 'new.fll')],
                               capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr), (0, ''))
        self.assertEqual(' '.join(r.stdout.split()), ' '.join( f"""What has the story no place for? Say of each what the product does.

Take key
  1. {SENT}
  2. {KEPT}
  3. {LOOKS('key (only that it is there)')}
  4. It changes a key. give key, which makes one, refuses as “not fixed” and “shut” on what it reads of room and booking.{THEN.replace('command', 'action')}
  5. {TAKES_ONE('key')}
  6. {BACK('changes key (out)')}

The story
  7. Is there an action in this change that none of these stands for?
""".split()))


LOANS = """context Test.Loans
uses Kernel.Person

glossary
  Member is a Person: someone listed in setting people.
    p is a Member means p in people
  Friend is a Person: someone who may take more.
    p is a Friend means p in friends and not p in people
  Book: a book.
    title text, away yes/no
  Loan: a book that somebody has.
    book Book, by Person, back optional date, fee count
    overdue(l Loan) gives yes/no
    price(l Loan, on date) gives count
    named(l Loan) gives text
    late(l Loan) means l.back is given and overdue(l)
    l is a worry means late(l) and l.fee > most and not l.book.title = "overdue(x)  y"

settings
  people [ann], friends [], most 9

commands
  lend(new Loan id, known book, by) by Member
    refuses some Loan l: l.by = by and l is a worry as worry   [L1]
    then create Loan id with book, by, fee = 0                 [L2]

  charge(known loan, on date) by Member
    refuses not overdue(loan) as in_time                       [L3]
    then loan.fee becomes price(loan, on)                      [L4]

  look(known loan) by Member
    then loan.fee becomes 0                                    [L5]
"""
WORDS = """
    overdue(l Loan) gives yes/no
    price(l Loan, on date) gives count
    named(l Loan) gives text
    late(l Loan) means l.back is given and overdue(l)
    l is a worry means late(l) and l.fee > most and not l.book.title = "overdue(x)  y"
"""


DESK = """context Test.Desk
uses Kernel.Person

glossary
  Desk: a desk.
    name text, seats count
  Stay: a desk for a day.
    desk Desk, day date, seats count, kind short | long
    s is today means s.day = today

settings
  most 3

commands
  add_desk(new Desk id, name, seats)
    then create Desk id with name, seats                                      [D1]

  take(new Stay id, known desk, day, seats, kind)
    refuses some Stay s: s.desk = desk and s.day = day as taken               [T1]
    refuses count of (Stay s: s is today) ≥ most as full                      [T2]
    refuses seats > desk.seats as too_many                                    [T3]
    then create Stay id with desk, day, seats, kind                           [T4]

  clear(known desk)
    then for every Stay s with s.desk = desk: s.seats becomes 0               [C1]

  move(known stay, day)
    then stay.day becomes day                                                 [M1]

invariants
  I1 integrity  no two Stay a, b: a.desk = b.desk and a.day = b.day and a.day > today and b.day > today and a.seats > 90
  I2 functional every Stay s: s.seats ≥ 0

queries
  of_desk(desk) gives every Stay s with s.desk = desk
"""
OFF = DESK.replace('kind short | long\n', 'kind short | long, status open | off\n').replace('seats, kind   ', 'seats, kind, status open   ').replace(
    '\ninvariants\n', '\n  call_off(known stay)\n    refuses stay.status is off as off_already  [O1]\n    then stay.status becomes off  [O2]\n\ninvariants\n')


class States(unittest.TestCase):
    """a new state of a thing that is there: what goes through all of them and does not look at it?"""
    def asked(self, new, old=DESK):
        return {q['field']: q['text'] for q in reversed(unsaid.unsaid(old, new)['states'])}          # (the first of a field: what goes past it)

    def test_another_kind_has_a_field_of_that_name(self):
        """the state of the desk is not the state of the stay"""
        old = DESK.replace('name text, seats count', 'name text, seats count, status free | full').replace('with name, seats ', 'with name, seats, status free ').replace(
            '\ninvariants\n', '''
  sweep(known desk)
    then for every Stay s with s.desk = desk and desk.status is full: s.seats becomes 1  [S1]
  close(known desk)
    then when some Stay s: s.desk = desk, desk.status becomes full            [S2]
  tidy(known desk)
    then for every Stay s with s.desk = desk and s.status is open: s.seats becomes 1          [S3]

invariants
''').replace('\nqueries\n', '\nqueries\n  busy(desk) gives every Stay s with s.desk = desk and desk.status is full\n')
        new = old.replace('kind short | long\n', 'kind short | long, status open | off\n').replace('seats, kind   ', 'seats, kind, status open   ')
        self.assertEqual([f for f in fllc.check_text(new, light=True).findings if f[0] == 'error'], [])
        got = self.asked(new, old.replace(' and s.status is open', ''))['Stay.status']
        for name in ('sweep (what S1 does)', 'close (what S2 does)', 'the list busy', 'clear (what C1 does)'):
            self.assertIn(name, got)
        self.assertNotIn('tidy', got)

    def test_on_which_side_a_new_value_falls(self):
        """every rule looks at `open`, so one that did not show up stops counting without a word"""
        old = OFF.replace('s.day = day as', 's.day = day and s.status is open as')
        both = [q['text'] for q in unsaid.unsaid(old, old.replace('open | off', 'open | off | no_show'))['states']]
        self.assertEqual(len(both), 2)
        self.assertTrue(both[1].startswith('Stay.status can now be no_show too. This looks at the status: take (refuses as taken). Does a Stay that is no_show count there or not?'), both)

    def test_a_field_that_can_be_empty(self):
        new = DESK.replace('kind short | long\n', 'kind short | long, off_on optional date\n')
        self.assertTrue(self.asked(new)['Stay.off_on'].startswith('Stay.off_on is new and can be empty. These look at every Stay, whatever its off_on: take ('), self.asked(new))
        got = self.asked(new.replace('s.day = day as', 's.day = day and s.off_on is none as').replace('s.day = today', 's.day = today and s.off_on is none'))['Stay.off_on']
        self.assertNotIn('take', got)

    def test_a_new_choice(self):
        got = self.asked(OFF)
        self.assertEqual(list(got), ['Stay.status'])
        self.assertTrue(got['Stay.status'].startswith('Stay.status is new (open or off). These look at every Stay, whatever its status: '
                                                      'take (refuses as taken and as full); clear (what C1 does); I1 (no two Stay a, b: '), got)
        self.assertIn('; the list of_desk. Is it so in the product, each of them, or is there one that does not count?', got['Stay.status'])
        self.assertNotIn('I2', got['Stay.status'])               # a limit on each by itself
        self.assertNotIn('move', got['Stay.status'])             # one thing, that was named

    def test_what_looks_at_it_is_not_named(self):
        some = OFF.replace('s.desk = desk and s.day = day as', 's.desk = desk and s.day = day and s.status is open as').replace(
            's.desk = desk: s.seats', 's.desk = desk and s is live: s.seats').replace('    s is today means', '    s is live means s.status is open\n    s is today means').replace(
            'with s.desk = desk\n', 'with s.desk = desk and s is live\n').replace('a.seats > 90', 'a.seats > 90 and a.status is open')
        self.assertEqual([f for f in fllc.check_text(some, light=True).findings if f[0] == 'error'], [])
        self.assertEqual(self.asked(some), {'Stay.status': 'Stay.status is new (open or off). This looks at every Stay, whatever its status: take (refuses as full). '
                                                          'Is it so in the product, or is there one that does not count?'})
        self.assertEqual(self.asked(some.replace('s is today) ≥', 's is today and s is live) ≥')), {})

    def test_a_value_more_and_yes_or_no(self):
        self.assertTrue(self.asked(DESK.replace('short | long', 'short | long | night'))['Stay.kind'].startswith('Stay.kind can now be night too. These look'))
        gone = DESK.replace('kind short | long\n', 'kind short | long, gone yes/no\n').replace('seats, kind   ', 'seats, kind, gone = no   ')
        self.assertTrue(self.asked(gone)['Stay.gone'].startswith('Stay.gone is new (yes or no). '))

    def test_not_asked(self):
        self.assertEqual(self.asked(DESK), {})
        self.assertEqual(self.asked(DESK.replace('seats count, kind', 'seats count, note text, kind').replace('day, seats, kind   ', 'day, seats, kind, note = ""   ')), {})
        more = '  Lamp: a lamp.\n    desk Desk, on yes/no\n\nsettings\n'       # a new kind of thing: all that is said of it is new
        self.assertEqual(self.asked(DESK.replace('\nsettings\n', more)), {})
        self.assertEqual(self.asked(DESK, OFF), {})                            # a state that goes

    def test_what_it_prints(self):
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('old', DESK), ('new', OFF), ('field', DESK.replace('short | long', 'short | long | night'))):
                with open(os.path.join(d, name + '.fll'), 'w', encoding='utf-8') as f:
                    f.write(text)
            out = lambda new: subprocess.run([sys.executable, os.path.join(HERE, 'unsaid.py'), '--from', os.path.join(d, 'old.fll'), os.path.join(d, new)],
                                             capture_output=True, text=True).stdout
            self.assertIn('\nWhat a thing can be from now on\n', out('new.fll'))
            self.assertIn('. “status” of a stay is new (open or off). ', out('new.fll'))
            self.assertIn('. “kind” of a stay can now be night too. ', out('field.fll'))
            with open(os.path.join(d, 'plain.fll'), 'w', encoding='utf-8') as f:
                f.write(DESK.replace('name text, seats count', 'name text, seats count, floor count'))
            said = out('plain.fll')
            self.assertIn('It does give a thing something new: “floor” of a desk. No rule of the story looks at it.', said)


class Words(unittest.TestCase):
    """a word of the glossary that the story adds or gives another meaning: no command is asked about it"""
    def asked(self, old, new=LOANS):
        return {w['word']: w['text'] for w in unsaid.unsaid(old, new)['words']}

    def test_every_word_that_the_story_adds(self):
        bare = LOANS.replace(WORDS, '\n').replace('    refuses some Loan l: l.by = by and l is a worry as worry   [L1]\n', '').replace(
            '    refuses not overdue(loan) as in_time                       [L3]\n', '').replace('becomes price(loan, on)', 'becomes 1')
        for text in (LOANS, bare):
            self.assertEqual([f for f in fllc.check_text(text, light=True).findings if f[0] == 'error'], [])
        more = 'Is it the same in the product? What more does it look at, or when does something else come out?'
        self.assertEqual(list(self.asked(bare).items()), [
            ('overdue(l Loan)', 'overdue(l Loan) gives yes/no. The story leaves open when it is yes. What does the product look at for it? The story asks it in '
                                'late and charge: is it enough there by itself, or must something else hold too?'),      # not in the text between quotes
            ('price(l Loan, on date)', 'price(l Loan, on date) gives count. The story leaves open how. What does the product work it out from, and what comes out when '
                                       'that is not there? The story asks it in charge: does the product use the same there?'),
            ('named(l Loan)', 'named(l Loan) gives text. The story leaves open how. What does the product work it out from, and what comes out when that is not there?'),
            ('late(l Loan)', f'late(l Loan) means l.back is given and overdue(l). {more}'),
            ('Loan: l is a worry', f'Loan: l is a worry means late(l) and l.fee > most and not l.book.title = "overdue(x)  y". {more}')])
        self.assertEqual(self.asked(LOANS), {})                                                                   # nothing new: nothing to ask

    def test_a_word_that_gets_another_meaning(self):
        for old, new, word in (('l.back is given and', 'l.fee > 2 and', 'late(l Loan)'), ('late(l) and l.fee > most', 'late(l) and l.fee ≥ most', 'Loan: l is a worry'),
                               ('price(l Loan, on date) gives count', 'price(l Loan, on date) gives number', 'price(l Loan, on date)'),
                               ('named(l Loan) gives text', 'named(l Loan, by Person) gives text', 'named(l Loan, by Person)'),
                               ('"overdue(x)  y"', '"overdue(x) y"', 'Loan: l is a worry'), ('l.fee > most and', 'l.fee >= most and', 'Loan: l is a worry')):
            self.assertEqual(LOANS.count(old), 1, old)
            self.assertEqual(list(self.asked(LOANS, LOANS.replace(old, new))), [word], old)
        got = unsaid.unsaid(LOANS, LOANS.replace('l.back is given and', 'l.back is none and'))
        self.assertEqual((got['commands'], got['story'], len(got['words'])), ([], [], 1))                         # the word alone: no action to ask about
        for same in (LOANS.replace('l.back is given and', 'l.back  is given   and'),
                     LOANS.replace('l.fee > most and', 'l.fee>most and'), LOANS.replace('late(l) and l.fee', 'late( l )  and l.fee'), LOANS.replace('most 9', 'most 8'),            # spacing; a setting
                     LOANS.replace('    named(l Loan) gives text\n', '')):                                        # one that goes
            self.assertEqual(self.asked(LOANS, same), {})
        moved = LOANS.replace('    named(l Loan) gives text\n', '').replace('    overdue(l Loan)', '    named(l Loan) gives text\n    overdue(l Loan)')
        self.assertEqual(self.asked(LOANS, moved), {})                                                            # in another order

    def test_the_order_of_the_spec_and_a_phrase_as_it_is_written(self):
        """words of two terms, functions and phrases by turns, phrases of one word and of more, a term of two words"""
        new = LOANS.replace('Book: a book.\n    title text, away yes/no\n', """Book: a book.
    title text, away yes/no
    b is Torn means overlate(b)
    zone(b Book) gives date
    b is a very dear one means zone(b) = 3 and not b is Torn
    overlate(b Book) gives yes/no
  Open slip: a slip.
    of Book, nr count
    first(o Open slip) gives yes/no
    n is within reach means n < most
    keeper(o Open slip) gives Person
    b is a very old one means keeper_of(b) = zone(b)
    keeper_of(b Book) gives date
""").replace('  look(known loan)', """  zap(known book, nr count) by Member
    refuses late_one(book) or overlate(book) as so             [Z1]
    refuses not nr is within reach as far                      [Z2]
    then book.away becomes yes; emits book.first(book)         [Z3]

  look(known loan)""").replace('    late(l Loan)', '    late_one(b Book) gives yes/no\n    late(l Loan)')
        self.assertEqual([f for f in fllc.check_text(new, light=True).findings if f[0] == 'error'], [])
        got = self.asked(LOANS, new)
        self.assertEqual(list(got), ['Book: b is Torn', 'zone(b Book)', 'Book: b is a very dear one', 'overlate(b Book)', 'first(o OpenSlip)', 'OpenSlip: n is within reach',
                                     'keeper(o OpenSlip)', 'OpenSlip: b is a very old one', 'keeper_of(b Book)', 'late_one(b Book)'])
        self.assertIn('gives date. The story leaves open how. What does the product work it out from, and what comes out when that is not there? The story asks it in '
                      '"b is a very dear one" and "b is a very old one": does the product use the same there?', got['zone(b Book)'])
        self.assertIn('The story asks it in "b is Torn" and zap: is it enough', got['overlate(b Book)'])            # not in late_one( or late(
        self.assertIn('gives Person. The story leaves open how.', got['keeper(o OpenSlip)'])
        self.assertTrue(got['first(o OpenSlip)'].endswith('What does the product look at for it?'))                 # an event of that name is not the word
        self.assertIn('Book: b is Torn means overlate(b). Is it the same in the product?', got['Book: b is Torn'])
        for old, to, word in (('means n < most', 'means n ≤ most', 'OpenSlip: n is within reach'), ('means overlate(b)', 'means not overlate(b)', 'Book: b is Torn'),
                              ('= 3 and not', '= 4 and not', 'Book: b is a very dear one'), ('keeper_of(b) = zone', 'keeper_of(b) < zone', 'OpenSlip: b is a very old one')):
            self.assertEqual((new.count(old), list(self.asked(new, new.replace(old, to)))), (1, [word]))

    def test_what_is_the_same_however_it_is_written(self):
        for one, two in (('a>=1', 'a ≥ 1'), ('a <= 1', 'a  ≤ 1'), ('a != 1', 'a ≠ 1'), ('2*a / 3', '2 × a ÷ 3'), ('late( l )', 'late(l)')):
            self.assertEqual(unsaid.tokens(one), unsaid.tokens(two))
        for one, two in (('a <= 1', 'a < 1'), ('(1 + 2) × 3', '1 + 2 × 3'), ('a - b', 'b - a'), ('a way', 'away'), ('l.fee > 1 0', 'l.fee > 10'),
                         ('"a <= b"', '"a ≤ b"'), ('"a  b"', '"a b"'), ('"a * b"', '"a × b"')):
            self.assertNotEqual(unsaid.tokens(one), unsaid.tokens(two))
        spaced = LOANS.replace('refuses not overdue(loan) as in_time', 'refuses loan.fee >= 3 or loan.book.title = "a <= b" as in_time')
        for old, new in (('loan.fee >= 3', 'loan.fee≥3'), ('l.by = by and', 'l.by=by  and')):                            # a line of a command too
            got = unsaid.unsaid(spaced, spaced.replace(old, new))
            self.assertEqual((spaced.count(old), got['commands'], got['words']), (1, [], []))
        got = unsaid.unsaid(spaced, spaced.replace('"a <= b"', '"a ≤ b"'))
        self.assertEqual([c['command'] for c in got['commands']], ['charge(loan, on)'])                               # another text
        for new in (LOANS.replace('    l is a worry means', '    l is a Worry means'),
                    LOANS.replace('    late(l Loan) means l.back is given and overdue(l)\n', '').replace('    title text, away yes/no\n', '    title text, away yes/no\n    late(l Loan) means l.back is given and overdue(l)\n'),
                    LOANS.replace(LOANS[LOANS.index('    l is a worry means'):LOANS.index('\nsettings')], '').replace(
                        '    title text, away yes/no\n', '    title text, away yes/no\n' + LOANS[LOANS.index('    l is a worry means'):LOANS.index('\nsettings')])):
            self.assertNotEqual(new, LOANS)
            self.assertEqual(self.asked(LOANS, new), {})                                                              # under another term

    def test_a_function_and_a_phrase_of_one_name_are_two_words(self):
        both = LOANS.replace('    late(l Loan) means', '    l is late means late(l) and l.fee > 0\n    l is overdue means l.fee > 2\n    late(l Loan) means').replace(
            'refuses not overdue(loan) as in_time', 'refuses loan is overdue as in_time')
        self.assertEqual(self.asked(both, both.replace('most 9', 'most 8')), {})
        self.assertEqual(list(self.asked(both, both.replace('late(l) and l.fee > 0', 'late(l) and l.fee > 1'))), ['Loan: l is late'])
        self.assertEqual(list(self.asked(both, both.replace('l.back is given and', 'l.back is none and'))), ['late(l Loan)'])
        self.assertIn('The story asks it in late: is it', self.asked(both, both.replace('overdue(l Loan)', 'overdue(l Loan, on date)').replace('overdue(l)', 'overdue(l, 3)'))['overdue(l Loan, on date)'])   # `is overdue` is not it

    def test_where_a_function_is_asked(self):
        """behind `..` and with a space before its bracket; an event of that name is not it"""
        new = LOANS.replace('    named(l Loan) gives text\n', '    named(l Loan) gives text\n    till(b Book) gives count\n    ill(b Book) gives count\n').replace(
            '    then loan.fee becomes 0   ', '    refuses 1..till(loan.book) overlaps 3..4 as closed    [L6]\n    refuses named (loan) = "x" as x    [L7]\n    then loan.fee becomes 0; emits till(loan.book)   ').replace(
            'becomes price(loan, on)  ', 'becomes price(loan, on); emits named(loan)  ')
        self.assertEqual([f for f in fllc.check_text(new, light=True).findings if f[0] == 'error'], [])
        got = self.asked(LOANS.replace('    named(l Loan) gives text\n', ''), new)
        self.assertEqual({w: q.split('when that is not there?')[1].split(':')[0] for w, q in got.items()},
                         {'named(l Loan)': ' The story asks it in look', 'till(b Book)': ' The story asks it in look', 'ill(b Book)': ''})

    def test_the_commands_that_ask_it_are_named_in_the_order_of_the_spec(self):
        new = LOANS.replace('  charge(', '  zap(known loan) by Member\n    refuses overdue(loan) as so        [Z1]\n    then loan.fee becomes 0    [Z2]\n\n  charge(')
        self.assertIn('in late, zap and charge: is it', self.asked(LOANS.replace(WORDS, '\n').replace('l is a worry', 'l.fee > 1').replace('not overdue(loan)', 'loan.fee > 1')
                                                                   .replace('price(loan, on)', '1'), new)['overdue(l Loan)'])

    def test_who_is_on_a_list_is_not_asked(self):
        """a new word that says only that; one that says more is, and one that said something else"""
        add = lambda line: self.asked(LOANS, LOANS.replace('  Book: a book.', f'    {line}\n  Book: a book.'))
        self.assertEqual((add('p is a Guest means p in friends'), add('p is known here means p in people'), add('pal(p Person) means p in friends')), ({}, {}, {}))
        for line, word in (('p is a Guest means not p in friends', 'Friend: p is a Guest'), ('pal(l Loan) means l.by in friends', 'pal(l Loan)'),
                           ('p is a Guest means p in friends or p in people', 'Friend: p is a Guest')):
            self.assertEqual(list(add(line)), [word])
        self.assertEqual(list(self.asked(LOANS.replace('and not p in people', 'and p in people'))), ['Friend: p is a Friend'])
        for old in ('p in friends and not p in people', 'p in people'):
            self.assertEqual(list(self.asked(LOANS.replace('Friend means p in friends and not p in people', 'Friend means ' + old),
                                             LOANS.replace('Friend means p in friends and not p in people', 'Friend means p in friends'))), ['Friend: p is a Friend'])

    def test_a_word_of_another_file_is_asked_there(self):
        members = """context Members
uses Kernel.Person
publishes Librarian, Card(nr)

glossary
  Librarian is a Person: someone listed in setting desk.
    p is a Librarian means p in desk
  Card: a card.
    nr count, stopped yes/no
    c is good means not c.nr = 0 and valid(c)
    valid(c Card) gives yes/no

settings
  desk [ann]

commands
  add_card(new Card id, nr) by Librarian
    then create Card id with nr, stopped = no    [M1]
"""
        loans = """context Loans
uses Kernel.Person
  Members: Librarian

glossary
  Slip: a slip.
    nr count

commands
  add_slip(new Slip id, nr) by Librarian
    then create Slip id with nr    [L1]
"""
        new = loans.replace('Members: Librarian', 'Members: Librarian, Card').replace('new Slip id, nr)', 'new Slip id, nr, known card)').replace('    nr count\n', '    nr count\n    s is high means s.nr > 9\n')
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('members', members), ('loans', new)):
                with open(os.path.join(d, name + '.fll'), 'w', encoding='utf-8') as f:
                    f.write(text)
            path = os.path.join(d, 'loans.fll')
            self.assertIn('valid', fllc.Spec(new, path).funcs)   # it came along
            self.assertEqual([w['word'] for w in unsaid.unsaid(loans, new, path)['words']], ['Slip: s is high'])

    def test_what_it_prints(self):
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('old', LOANS), ('new', LOANS.replace('l.back is given and', 'l.back is none and')), ('more', LOANS.replace('l.back is given and', 'l.back is none and').replace('becomes 0   ', 'becomes 1   '))):
                with open(os.path.join(d, name + '.fll'), 'w', encoding='utf-8') as f:
                    f.write(text)
            out = lambda new: subprocess.run([sys.executable, os.path.join(HERE, 'unsaid.py'), '--from', os.path.join(d, 'old.fll'), os.path.join(d, new)], capture_output=True, text=True).stdout
            late = '“The late of the loan is yes when the loan’s back is left open and the “overdue” of the loan is yes, and no otherwise.” Is it the same in the product? What more does it look at, or when does something else come out?'
            self.assertEqual(' '.join(out('new.fll').split()), f'What has the story no place for? Say of each what the product does. The words of the glossary 1. {late}')
            lines = re.sub(r'\n {5}', ' ', out('more.fll')).splitlines()
        n = next(k for k, line in enumerate(lines) if line == 'The words of the glossary')
        self.assertEqual((lines[n - 1], lines[n + 1].split('. ', 1)[1], lines[n + 2:]), ('', late, ['', 'The story', f'{int(lines[n + 1].split(".")[0]) + 1:3}. ' + 'Is there an action in this change that none of these stands for?']))


if __name__ == '__main__':
    unittest.main()
