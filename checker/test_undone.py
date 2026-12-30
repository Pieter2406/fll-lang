#!/usr/bin/env python3
"""A line `undone by put_back(shelf)`: what the checker says of it (P8) is so. Three ways:
- each kind of line and each kind of fault, with what it must say;
- a second reading: the command and its undo, played by plain calculation (reference.py) in made-up worlds. A line that is proved never
  fails there; one with a case against it fails there too;
- specs bent on purpose (an effect dropped, a comparison turned): the two readings still agree.
Run: python3 test_undone.py (about a minute)      A longer run: python3 test_undone.py 40"""
import json, os, random, re, subprocess, sys, tempfile, unittest, unittest.mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import z3
import fllc, increments, reference, slice, story
from overlooked.worlds import QUIET, World
from rulebook import briefs

HERE = os.path.dirname(os.path.abspath(__file__))
LIBRARY = """context Library
glossary
  Shelf: a shelf with books.
    name text, away yes/no, away_at optional moment, kind low | high
  Book: a book.
    title text, shelf optional Shelf, place optional count, gone yes/no, gone_at optional moment, kind low | high
  Clerk is a Person: someone who works here.
    since date
  Chief is a Person: someone who may more.
    since date
settings
  max_books 3, grace 10
commands
  add(new Book id, title trimmed, known shelf optional Shelf) by Clerk
    requires count of (Book b: not b.gone) < max_books else full  [A1]
    then create Book id with title, shelf, place = none, gone = no, gone_at = none, kind = low  [A2]
    undone by drop(book = new Book), leaving Book b with b.gone  [U1]
  drop(known book) by Clerk
    refuses book.gone as gone  [D1]
    then book.gone becomes yes; book.gone_at becomes now  [D2]
    undone by bring_back(book)  [U2]
  bring_back(known book) by Clerk
    requires book.gone else not_gone  [B1]
    then book.gone becomes no; book.gone_at becomes none  [B2]
  rename(known book, title trimmed) by Clerk
    then book.title becomes title  [R1]
    undone by rename(book, title = book.title)  [U3]
  move(known book, known to optional Shelf) by Clerk
    then book.shelf becomes to  [M1]
    undone by move(book, to = book.shelf)  [U4]
  turn(known book, kind) by Clerk, Chief
    then book.kind becomes kind  [T1]
    undone by turn(book, kind = book.kind)  [U5]
  heighten(known book) by Clerk, Chief
    then book.kind becomes high  [H1]
    undone when book.kind is low, by turn(book, kind = low)  [U6]
  clear(known shelf) by Clerk
    refuses shelf.away as away  [C1]
    then for every Book b with b.shelf = shelf and not b.gone: b.gone becomes yes; for every Book b with b.shelf = shelf and not b.gone: b.gone_at becomes now;
        shelf.away becomes yes; shelf.away_at becomes now  [C2]
    undone by restore(shelf, since = now) within 15 minutes  [U7]
  restore(known shelf, since moment) by Chief
    requires shelf.away else not_away  [S1]
    then for every Book b with b.shelf = shelf and b.gone and b.gone_at ≥ since: b.gone becomes no;
        for every Book b with b.shelf = shelf and b.gone and b.gone_at ≥ since: b.gone_at becomes none;
        shelf.away becomes no; shelf.away_at becomes none  [S2]
  place(known book, at count) by Clerk
    requires book.shelf is given else no_shelf  [P1]
    then book.place becomes at  [P2]
    undone when book.place is given, by place(book, at = book.place) within grace minutes  [U8]
  tag(known book, note optional text) by Clerk
    then book.title becomes "x"  [G1]
"""


def undone(line):
    """(its condition or None, the other command, {input: what it is sent, as a text}, its minutes or setting, [what may stay])"""
    text = re.sub(r'\s*\[[^\]]*\]$', '', line)[len('undone '):]
    when = fllc.split_when(text)
    text = (when[1] if when else text).strip()
    depth, end = 0, 0
    for end, c in enumerate(text):
        depth += (c == '(') - (c == ')')
        if c == ')' and not depth:
            break
    by, sent = text[:end].removeprefix('by ').split('(', 1)
    args = {}
    for a in fllc.split_top(sent):
        n, eq, v = a.partition('=')
        args[n.strip()] = v.strip() if eq else n.strip()
    within, _, left = text[end + 1:].partition('leaving ')
    m = re.match(r'\s*within (\w+) (d|h|m)', within)
    return when and when[0], by, args, m and (m[1], {'d': 1440, 'h': 60, 'm': 1}[m[2]]), fllc.split_top(left)


class Plain:
    """what a line `undone by …` says of one situation, by plain calculation"""
    def __init__(self, spec, types, seed):
        self.s, self.types, self.w = spec, types, World(spec, types, seed)

    def sent(self, by, args, P, post):
        """what goes into the undo; None when it needs something that is empty"""
        out, reads = {}, reference.After(self.s, self.types[P['cmd']], P)
        for n, (ft, _) in self.types[by].items():
            text = args.get(n, 'none')
            if text.startswith('new '):
                new = [i for i, rec in enumerate(post[text[4:]]) if rec['exists'] and not P['state'][text[4:]][i]['exists']]
                assert len(new) == 1, new
                a = new[0]
            else:
                a = reads.value(ft, text, {})
            if a is None and not ft.get('opt'):
                return None
            box = {'enum': lambda: {'enum': a}, 'ref': lambda: {'el': reads.r.sort_of(ft['T']), 'i': a}, 'text': lambda: {'el': 'Text', 'i': a},
                   'period': lambda: list(a)}
            out[n], out[n + '?'] = (box.get(ft['k'], lambda: a)() if a is not None else self.w.value(ft)), a is not None
        return out

    def fails(self, u, P):
        """None: the line says nothing here. Else what is not as it says, '' when it is"""
        w = self.w
        when, by, args, within, leaving = undone(u['text'])
        got = w.play(P)
        if not got or got[0]:
            return None
        post, r = got[1], reference.Reading(self.s, P, self.types[P['cmd']])
        if when and not r.run(when, {}, 'cond'):
            return None
        inputs = self.sent(by, args, P, post)
        if inputs is None:
            return 'needs'
        n = within and (int(within[0]) if within[0].isdigit() else P['settings'].get(within[0], self.s.settings.get(within[0], {}).get('default'))) * within[1]
        later = P['now'] + w.r.choice([0, 0, 1, n] if within else [0, 0, 1, 7, 2000])
        if within and later > P['now'] + n:
            later = P['now']
        for actor in [P['actor']['i'], *range(5)]:             # the same person, or else someone who may
            Q = dict(P, cmd=by, state=post, inputs=inputs, now=later, actor=dict(P['actor'], i=actor))
            why, back = w.play(Q) or (None, None)
            if why is None or 'forbidden' not in why:
                break
        if why is None or 'forbidden' in why:
            return None
        return 'refused' if why else self.other(P['state'], back, leaving, dict(P, state=back, now=later))   # the inputs and `actor` are those of the command

    def other(self, was, now, leaving, Q):
        """the first thing that is not as it was; what stands behind `leaving` may be"""
        for T, recs in was.items():
            for i, rec in enumerate(recs):
                new = now[T][i]
                if not rec['exists']:
                    if new['exists'] and not any(self.stays(l, T, i, Q) for l in leaving):
                        return f'the {T} that was made'
                    continue
                for f, ft in self.s.records[T]['fields'].items():
                    parts = [f + '.start', f + '.end'] if ft['k'] == 'period' else [f]
                    there = [not ft.get('opt') or x.get(f + '?', True) for x in (rec, new)]
                    if (there[0] != there[1] or there[0] and any(rec[p] != new[p] for p in parts)) and f'{T}.{f}' not in leaving:
                        return f'{T}.{f}'
        return ''

    def stays(self, left, T, i, Q):
        m = re.match(r'(?:([a-z]\w*) )?([A-Z]\w*)(?: (\w+) with (.*))?$', left)
        if not m or m[2] != T:
            return False
        r = reference.Reading(self.s, Q, self.types[Q['cmd']])
        env = {m[3]: (reference.ty('ref', T), i)} if m[3] else {}
        return r.of_kind(m[1], T, i) and (not m[4] or r.run(m[4], env, 'cond'))

    def tries(self, u, n):
        """[what is not as the line says] in n situations that it says something of, and how many of those there were"""
        w, cmd, out, seen = self.w, u['cmd'], [], 0
        kinds = [T for T, d in self.s.records.items()]
        for _ in range(n * 12):
            state = w.some_state(kinds)
            if state is None:
                continue
            P = w.situation(state, cmd, w.inputs(cmd, state), w.r.randrange(2))
            P = dict(P, settings={k: w.r.choice([0, 1, 2, 3, d['default']]) for k, d in self.s.settings.items() if isinstance(d.get('default'), int)})
            try:
                got = self.fails(u, P)
            except QUIET:
                continue
            if got is None:
                continue
            seen += 1
            if got:
                out.append(got)
            if seen >= n:
                break
        return out, seen


def said(text):
    """({id: (level, message)} of the undone lines, the checker, the spec)"""
    s, ck = fllc.check_text(text, keep=True)
    return {u['id']: next(((f[0], f[2]) for f in s.findings if f[1] in ('P8', 'T5', 'S6') and re.match(rf'{u["id"]}: ', f[2])), None) for u in s.undone}, ck, s


def small(rules, more='', settings=''):
    """a spec with one kind of thing and these commands"""
    return f"""context Small
glossary
  Box: a box.
    n count, m optional count, open yes/no, label text, note optional text, next optional Box, state in | out, at optional moment
  Tag: a tag on a box.
    box Box, n count
  Owner is a Person: someone with a box.
    box Box
  Guest is a Person: someone who visits.
    since date
{more}{settings}commands
{rules}"""


class Lines(unittest.TestCase):
    def says(self, rules, id='U1', level='ok', words='', more='', settings=''):
        got, _, s = said(small(rules, more, settings))
        self.assertEqual([f for f in s.findings if f[0] == 'error' and f[1] not in ('P8', 'T5', 'S6') and 'I0.' not in f[2]], [], 'the spec of the test is wrong')
        self.assertIsNotNone(got.get(id), s.findings)
        self.assertEqual(got[id][0], level, got[id])
        for w in [words] if isinstance(words, str) else words:
            self.assertIn(w, got[id][1])
        return got[id][1]


class TheLine(Lines):
    """each kind of line, and what the checker says of it"""
    # ---- what is sent
    def test_the_old_value_is_worked_out_before_the_command(self):
        self.says('  set(known box, label)\n    then box.label becomes label [R1]\n    undone by set(box, label = box.label) [U1]')
        self.says('  set(known box, label)\n    then box.label becomes label [R1]\n    undone by set(box, label) [U1]', level='error', words='does not put back Box.label')

    def test_an_input_that_may_be_empty_is_left_out_or_sent_as_it_was(self):
        note = '  jot(known box, note optional text)\n    then box.note becomes note [R1]\n    undone by jot({}) [U1]'
        self.says(note.format('box, note = box.note'))
        self.says(note.format('box'), level='error', words='does not put back Box.note')
        self.says(note.format('box, note = none'), level='error', words='does not put back Box.note')

    def test_an_input_that_is_not_mentioned_is_not_given(self):
        self.says('  shut(known box)\n    requires box.open else shut [R0]\n    then box.open becomes no [R1]\n    undone by open(box) [U1]\n'
                  '  open(known box, note optional text)\n    then box.open becomes yes [R2]\n    then when note is given, box.note becomes note [R3]')

    def test_what_the_undo_needs_can_be_empty(self):
        go = '  go(known box, known to Box)\n    then box.next becomes to [R1]\n    undone {}by go(box, to = box.next) [U1]'
        self.says(go.format(''), level='error', words=['go needs to, and what this line gives it can be empty', '(next none)'])
        self.says(go.format('when box.next is given, '))

    def test_the_undo_has_to_get_all_that_it_needs(self):
        rule = '  set(known box, label)\n    then box.label becomes label [R1]\n    undone by {} [U1]'
        for by, words in (('set(box)', 'set needs label'), ('set(box, label = box.label, size = 1)', 'set has no input size'),
                          ('set(box, label = box.n)', 'that input is a text, and this is a int'), ('set(box = box.label, label)', 'that input is a Box, and this is a text')):
            self.says(rule.format(by), level='error', words=words)

    def test_a_word_of_a_choice(self):
        rule = '  leave(known box)\n    requires box.state is in else out [R0]\n    then box.state becomes out [R1]\n    undone by put(box, state = {}) [U1]\n' \
               '  put(known box, state)\n    then box.state becomes state [R2]\n    undone by put(box, state = box.state) [U2]'
        self.says(rule.format('in'))
        self.says(rule.format('in'), id='U2')
        self.says(rule.format('out'), level='error', words='does not put back Box.state')
        self.says(rule.format('gone'), level='error', words='gone')

    def test_a_choice_with_its_own_words(self):
        """an input that lists its words itself: they are the same words, or one is missing"""
        rule = '  put(known box, to {})\n    then when to is in, box.state becomes in [R1]\n    then when to is out, box.state becomes out [R2]\n    undone by put(box, to = box.state) [U1]'
        self.says(rule.format('in | out'))
        self.says(rule.format('out | in | gone'))
        rule = rule.replace('    then when to is in, box.state becomes in [R1]\n', '')
        self.says(rule.format('out | gone'), level='error', words='it can be in, which that input does not know')

    def test_the_new_thing(self):
        make = '  make(new Box id)\n    then create Box id with n = 0, open = yes, label = "a", state = in{} [R1]\n    undone by shut(box = {}), leaving Box b with not b.open [U1]\n' \
               '  shut(known box)\n    then box.open becomes no [R2]'
        self.says(make.format('', 'new Box'), words='all that make changed but the Box that was made (proved)')
        self.says(make.format('', 'id'))
        self.says(make.format('; create Box new with n = 1, open = yes, label = "b", state = in', 'new Box'), level='error', words='makes more than one Box')
        self.says(make.format('', 'new Tag'), level='error', words='make makes no Tag')

    def test_a_new_thing_without_a_name(self):
        self.says('  tag(known box)\n    then create Tag new with box, n = 1 [R1]\n    undone by untag(tag = new Tag), leaving Tag t with t.n = 0 [U1]\n'
                  '  untag(known tag)\n    then tag.n becomes 0 [R2]')

    def test_a_command_that_makes_a_new_thing_each_time(self):
        """what it makes the second time is another thing, also when it undoes itself"""
        self.says('  flip(known box)\n    then when box.open, box.open becomes no [R1]\n    then when not box.open, box.open becomes yes [R2]\n'
                  '    then create Tag new with box, n = 1 [R3]\n    undone by flip(box), leaving Tag t with t.n = 1 [U1]')
        rule = '  tag(known box)\n    then create Tag new with box, n = {} [R1]\n    undone by tag(box), leaving Tag t with t.n = 0 [U1]'
        self.says(rule.format(0))
        self.says(rule.format('box.n'), level='error', words='does not put back the Tag that was made')

    def test_what_is_found_in_a_command_is_said_once(self):
        got = said(small('  shut(known box)\n    then create Tag new with box [R1]\n    undone by shut(box), leaving Tag [U1]'))[2].findings
        self.assertEqual([f[1] for f in got if 'a new Tag gets no n' in f[2]], ['G4'])

    def test_every_box_gets_a_tag(self):
        self.says('  all()\n    then for every Box b: create Tag new with box = b, n = 1 [R1]\n    undone by none_left(), leaving Tag [U1]\n'
                  '  none_left()\n    then for every Tag t: t.n becomes 0 [R2]', level='error', words='does not put back Tag.n')

    def test_a_text_that_is_trimmed_when_it_is_sent_again(self):
        """` Ann ` stored by one command does not come back through an undo that trims what it gets"""
        rule = '  make(new Box id, label{0})\n    then create Box id with n = 0, open = yes, label, state = in [R0]\n' \
               '  name(known box, label{1})\n    then box.label becomes label [R1]\n    undone by name(box, label = box.label) [U1]{2}'
        for first, then, more, level, words in (
                ('', '', '', 'ok', '(proved)'), (' trimmed', ' trimmed', '', 'ok', '(proved)'), (' trimmed', '', '', 'ok', '(proved)'),
                ('', ' trimmed', '', 'warn', 'name gets label trimmed, and Box.label (by R0) can be a text that is changed by that'),
                (' cut at 5', ' cut at 5', '', 'ok', '(proved)'), (' cut at 4', ' cut at 5', '', 'ok', '(proved)'), (' cut at 6', ' cut at 5', '', 'warn', '(by R0)'),
                (' trimmed cut at 5', ' trimmed cut at 5', '', 'ok', '(proved; a text that was cut just behind a space loses that space)'),
                (' trimmed cut at 5', ' trimmed', '', 'ok', '(proved; a text that was cut just behind a space loses that space)'),
                (' trimmed', ' trimmed', '\n  all()\n    then for every Box b: b.label becomes b.label; for every Box b: b.note becomes " a" [R2]', 'ok', '(proved)'),
                (' trimmed', ' trimmed', '\n  all()\n    then for every Box b: b.label becomes " a" [R2]', 'warn', 'Box.label (by R2)'),
                (' trimmed', ' trimmed', '\n  all()\n    then for every Box b: b.label becomes "a" [R2]', 'ok', '(proved)'),
                (' trimmed', ' trimmed', '\n  all(note text)\n    then for every Box b: b.label becomes b.note; for every Box b: b.note becomes note [R2]', 'warn', 'Box.note (by R')):
            with self.subTest(first=first, then=then, more=more):
                self.says(rule.format(first, then, more), level=level, words=words)

    def test_a_text_that_comes_from_another_context(self):
        """nobody here knows how the owner of that word stores it"""
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'people.fll'), 'w', encoding='utf-8') as f:
                f.write('context Test.People\npublishes Friend(name)\nglossary\n  Friend: somebody we know.\n    name text\ncommands\n  meet(new Friend id, name trimmed)\n    then create Friend id with name [F1]\n')
            text = """context Test.Boxes
uses Test.People: Friend
glossary
  Box: a box.
    label text, friend Friend
commands
  make(new Box id, label trimmed, known friend)
    then create Box id with label, friend [R1]
  name(known box, label trimmed)
    then box.label becomes label [R2]
    undone by name(box, label = box.label) [U1]
"""
            path = os.path.join(d, 'boxes.fll')
            for more, level in (('', 'ok'), ('  call(known box)\n    then box.label becomes box.friend.name [R3]\n', 'warn')):
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(text + more)
                got = fllc.check_text(fllc.read_spec(path), path=path).findings
                self.assertEqual([f for f in got if f[0] == 'error'], [])
                self.assertEqual([f[0] for f in got if f[1] == 'P8'], [level])
            self.assertIn('Friend.name can be a text that is changed by that', next(f[2] for f in got if f[1] == 'P8'))

    # ---- what stays otherwise
    def test_a_field_may_stay_otherwise(self):
        rule = '  shut(known box)\n    requires box.open else shut [R0]\n    then box.open becomes no; box.n becomes box.n + 1 [R1]\n    undone by open(box){} [U1]\n' \
               '  open(known box)\n    then box.open becomes yes [R2]'
        self.says(rule.format(''), level='error', words='does not put back Box.n')
        self.says(rule.format(', leaving Box.n'), words='all that shut changed but Box.n (proved)')
        self.says(rule.format(', leaving Box.label'), level='error', words='neither shut nor open changes it')
        self.says(rule.format(', leaving Box.size'), level='error', words='no such field')
        self.says(rule.format(', leaving Box'), level='error', words='neither shut nor open makes it')
        self.says(rule.format(', leaving Bax'), level='error', words='no such term')

    def test_what_is_under_an_empty_value_counts_for_nothing(self):
        self.says('  stamp(known box)\n    refuses box.at is given as stamped [R0]\n    then box.at becomes now [R1]\n    undone by wipe(box) [U1]\n'
                  '  wipe(known box)\n    then box.at becomes none [R2]')

    # ---- when, and by whom
    def test_only_then(self):
        rule = '  shut(known box)\n    then box.open becomes no [R1]\n    undone {}by open(box) [U1]\n  open(known box)\n    then box.open becomes yes [R2]'
        self.says(rule.format(''), level='error', words='does not put back Box.open')
        self.says(rule.format('when box.open, '))
        self.says(rule.format('when box.open and not box.open, '), level='error', words='never has anything to undo')

    def test_the_time_that_an_undo_has(self):
        rule = '  stamp(known box)\n    refuses box.at is given as stamped [R0]\n    then box.at becomes now [R1]\n    undone by wipe(box){} [U1]\n' \
               '  wipe(known box)\n    requires box.at is given and now ≤ box.at + {} else too_late [W1]\n    then box.at becomes none [R2]'
        patience = 'settings\n  patience 10, other 10\n'
        for within, limit, level in (('', '10', 'error'), (' within 10 minutes', '10', 'ok'), (' within 11 minutes', '10', 'error'), (' within 1 hour', '60', 'ok'), (' within 2 hours', '60', 'error'),
                                     (' within 1 day', '1440', 'ok'), (' within 2 days', '1440', 'error'), (' within patience minutes', 'patience', 'ok'),
                                     (' within patience hours', '60 × patience', 'ok'), (' within patience minutes', 'other', 'error')):
            with self.subTest(within=within, limit=limit):
                self.says(rule.format(within, limit), level=level, settings=patience, words='' if level == 'ok' else 'can be refused right after stamp, by W1 (too_late)')
        self.says(rule.format(' within nope minutes', '10'), level='error', words='no setting', settings=patience)

    def test_the_same_person_or_one_who_may(self):
        rule = '  shut(known box) by {}\n    requires box.open else shut [R0]\n    then box.open becomes no [R1]\n    undone by open(box) [U1]\n' \
               '  open(known box) by {}\n    {}then box.open becomes yes [R2]'
        self.says(rule.format('Guest', 'Guest', ''))
        self.says(rule.format('Guest', 'Owner', ''))                     # another person than the one who shut it
        for by, level in (('Guest', 'error'), ('Owner', 'error')):       # the same guest, or an owner: not all of them are helpers
            self.says(rule.format('Guest', by, 'requires actor in helpers else no_helper [W1]\n    '), level=level, settings='settings\n  helpers [anna, ben]\n',
                      words='can be refused right after shut, by W1 (no_helper)')
        helper = rule.replace('requires box.open else shut', 'requires box.open and actor in helpers else shut')
        self.says(helper.format('Guest', 'Guest', 'requires actor in helpers else no_helper [W1]\n    '), settings='settings\n  helpers [anna, ben]\n')

    def test_the_one_who_did_it_undoes_it(self):
        """a rule about the one who gives the command: it is the same person, as long as that one may"""
        spec = small('  take(known box) by Guest\n    refuses box.at is given as taken [R0]\n    then box.at becomes now; box.by becomes actor [R1]\n'
                     '    undone by leave(box), leaving Box.by [U1]\n'
                     '  leave(known box) by {}\n    requires box.by = actor else not_yours [W1]\n    then box.at becomes none [R2]').replace('note optional text,', 'note optional text, by optional Guest,')
        self.assertEqual(said(spec.format('Guest'))[0]['U1'][0], 'ok')
        self.assertEqual(said(spec.format('Owner'))[0]['U1'][0], 'error')

    # ---- commands with more in them
    def test_the_limits_of_the_spec_are_known(self):
        rule = '  add(known box)\n    requires box.n < 9 else full [R0]\n    then box.n becomes box.n + 1 [R1]\n    undone by take(box) [U1]\n' \
               '  take(known box)\n    requires box.n > 0 else none_left [T0]\n    then box.n becomes box.n - 1 [R2]\n    undone by add(box) [U2]{}'
        self.says(rule.format(''), id='U2', level='error', words='can be refused right after take, by R0 (full)')
        self.says(rule.format('\ninvariants\n  I1 functional every Box b: b.n ≤ 9'), id='U2')

    def test_a_count_that_the_undo_asks_about(self):
        rule = '  shut(known box)\n    requires box.open else shut [R0]\n    then box.open becomes no [R1]\n    undone by open(box) [U1]\n' \
               '  open(known box)\n    requires count of (Box b: b.open) < 3 else full [W1]\n    then box.open becomes yes [R2]{}'
        self.says(rule.format(''), level='error', words='can be refused right after shut, by W1 (full)')
        self.says(rule.format('\ninvariants\n  I1 functional count of (Box b: b.open) ≤ 3'))

    def test_a_command_that_undoes_itself(self):
        self.says('  flip(known box)\n    then when box.open, box.open becomes no [R1]\n    then when not box.open, box.open becomes yes [R2]\n    undone by flip(box) [U1]')

    def test_a_line_of_shared_rules(self):
        got = said(small('  shut(known box)\n    requires box.open else shut [R0]\n    then box.open becomes no [R1]\n  shut_all(known box)\n    requires box.open else shut [R2]\n'
                         '    then box.open becomes no [R3]\n  open(known box)\n    then box.open becomes yes [R4]\n  shut, shut_all\n    undone by open(box) [U1]'))
        self.assertEqual([f for f in got[2].findings if f[1] == 'S5'], [])
        self.assertEqual(sorted(f[2] for f in got[2].findings if f[1] == 'P8'),
                         [f'U1: open puts back all that {c} changed (proved)' for c in ('shut', 'shut_all')])

    def test_a_tree(self):
        spec = small('  hang(known box, known to optional Box)\n    refuses to = box or to is inside box as circle [R0]\n    then box.up becomes to [R1]\n'
                     '    undone by hang(box, to = box.up) [U1]').replace('note optional text,', 'note optional text, up optional Box tree,')
        self.assertEqual(said(spec)[0]['U1'][0], 'ok')

    def test_a_function_that_nobody_knows_the_answer_of(self):
        """a case that leans on what a function outside the spec answers is only told as a warning"""
        spec = small('  shut(known box)\n    requires box.open else shut [R0]\n    then box.open becomes no [R1]\n    undone by open(box) [U1]\n'
                     '  open(known box)\n    requires fits(box.label) else odd [W1]\n    then box.open becomes yes [R2]').replace('  Tag: a', '    fits(a text) gives yes/no\n  Tag: a')
        self.assertEqual(said(spec)[0]['U1'][0], 'warn', said(spec)[0])
        self.assertIn('if the glossary functions in it can answer so', said(spec)[0]['U1'][1])

    def test_a_command_that_cannot_be_read(self):
        """one of its rules says something that is no FLL: that is an error of its own, and nothing is said of the undo"""
        rule = '  shut(known box)\n    {}then box.open becomes {} [R1]\n    undone when box.open, by open(box) [U1]\n  open(known box)\n    {}then box.open becomes yes [R2]'
        for a, b, c, code in (('requires box.nope else x [N1]\n    ', 'no', '', 'T3'), ('', 'no', 'requires box.nope else x [N1]\n    ', 'T3'), ('', 'maybe', '', 'T4'), ('', 'no', '', None)):
            got, _, s = said(small(rule.format(a, b, c)))
            self.assertEqual([f[1] for f in s.findings if f[0] == 'error'], [code] * bool(code))
            self.assertEqual(got['U1'] is None, bool(code), got)

    def test_a_solver_that_cannot_tell(self):
        """then it is said so: it is never called proved"""
        rule = '  shut(known box)\n    then box.open becomes no [R1]\n    undone when box.open, by open(box) [U1]\n  open(known box)\n    then box.open becomes yes [R2]'
        with unittest.mock.patch('core.undone.solver', lambda *a: unittest.mock.Mock(check=lambda: z3.unknown)):
            self.says(rule, level='warn', words='the checker found neither a proof nor a small case (keep it tested)')
        self.says(rule)

    def test_the_names_and_the_ids(self):
        rule = '  shut(known box)\n    then box.open becomes no [R1]\n    undone when box.open, by {} [{}]\n  open(known box)\n    then box.open becomes yes [R2]'
        self.says(rule.format('reopen(box)', 'U1'), level='error', words='there is no command reopen')
        findings = said(small(rule.format('open(box)', 'R2')))[2].findings
        self.assertIn(('error', 'S5', 'id R2 is used twice'), findings)

    def test_the_other_proofs_are_the_same_with_it_and_without(self):
        """such a line changes nothing in what the spec does: every other finding stays, and in the same words"""
        bare = '\n'.join(l for l in LIBRARY.split('\n') if not l.strip().startswith('undone '))
        rest = lambda t: sorted(re.sub(r':? ?\(?(proved; )?relies on.*|: counterexample.*', '', f[2]) for f in fllc.check_text(t).findings if f[1] != 'P8')
        self.assertEqual(rest(LIBRARY), rest(bare))


BENDS = [(' becomes no', ' becomes yes'), (' becomes yes', ' becomes no'), ('becomes none', 'becomes now'), (' ≥ since', ' > since'), ('= no', '= yes'), (' and not b.gone', ''),
         ('book.gone else', 'not book.gone else'), ('title = book.title', 'title = "x"'), ('to = book.shelf', 'to = none'), ('when book.kind is low, ', ''),
         ('when book.place is given, ', ''), ('within 15', 'within 90'), ('by Clerk', 'by Chief'), ('by Chief', 'by Clerk'), (' with b.gone', ' with not b.gone'), ('kind = low)', 'kind = high)'),
         ('refuses book.gone as', 'refuses not book.gone as'), ('at = book.place', 'at = 3'), ('requires book.shelf is given else', 'requires at > 1 else')]


def bent(text, rnd):
    """the library with one or two mistakes in it"""
    for _ in range(rnd.choice([1, 1, 2])):
        a, b = rnd.choice([x for x in BENDS if x[0] in text])
        at = rnd.choice([m.start() for m in re.finditer(re.escape(a), text)])
        text = text[:at] + b + text[at + len(a):]
        if rnd.random() < .3:                                  # an effect that is forgotten
            many = [m for m in re.finditer(r'; [a-z][^;\[]*(?=;|  \[)', text)]
            if many:
                m = rnd.choice(many)
                text = text[:m.start()] + text[m.end():]
    return text


class WhatTheReviewFound(Lines):
    """lines that were called proved and were not, or the other way round"""
    SHUT = """  shut(known box)
    requires box.open else shut [R0]
    requires {0} else full [R3]
    then box.open becomes no [R1]
    undone by open(box) [U1]
  open(known box)
    requires {0} else full [W1]
    then box.open becomes yes [R2]
"""

    def test_a_count_that_looks_at_the_time_is_another_number_later(self):
        late = "    b is late means b.at < now\n"
        for count, more in (('count of (Box b: b.at < now) < 2', ''), ('sum of b.n over (Box b: date(b.at) = today) < 3', ''),
                            ('count of (Box b: b is late) < 2', late)):
            with self.subTest(count):
                self.says(self.SHUT.format(count).replace('undone by open(box)', 'undone by open(box) within 1 day'), level='error', words='refused right after shut, by W1',
                          more='', settings='') if not more else None
                if more:
                    text = small(self.SHUT.format(count)).replace('  Tag: a tag', more + '  Tag: a tag')
                    self.assertEqual(said(text)[0]['U1'][0], 'error', said(text)[0])
        self.says(self.SHUT.format('count of (Box b: b.n > 3) < 2'))      # and one that does not look at it is the same number

    def test_a_count_that_looks_at_who_does_it_is_another_number_for_another(self):
        rules = self.SHUT.format('count of (Tag t: t.box = box and t.n > 0 and actor is a Guest) < 1').replace('known box)', 'known box) by Owner', 1)
        rules = rules.replace('  open(known box)', '  open(known box) by Guest')
        self.says(rules, level='error', words='refused right after shut, by W1')

    def test_a_number_that_cannot_be_sent(self):
        self.says('  add(known box, amount count)\n    then box.n becomes box.n + amount [R1]\n    undone by add(box, amount = 0 - amount) [U1]',
                  level='error', words='add takes no amount below 0, and what this line gives it can be')
        self.says('  add(known box, amount number)\n    refuses box.n + amount < 0 as few [R0]\n    then box.n becomes box.n + amount [R1]\n'
                  '    undone by add(box, amount = 0 - amount) [U1]')
        self.says('  take(known box, amount optional count)\n    refuses amount is given and box.n < amount as few [R0]\n'
                  '    then when amount is given, box.n becomes box.n - amount [R1]\n    undone by give(box, amount) [U1]\n'
                  '  give(known box, amount optional count)\n    then when amount is given, box.n becomes box.n + amount [R2]')

    def test_a_function_of_a_thing_that_changed_is_said(self):
        fits = '  shut(known box)\n    requires box.open and fits(box) else shut [R0]\n    then box.open becomes no [R1]\n    then box.n becomes {} [R2]\n' \
               '    undone by open(box, n = box.n) [U1]\n  open(known box, n count)\n    requires fits(box) else small [W0]\n' \
               '    then box.open becomes yes [W1]\n    then box.n becomes n [W2]'
        text = small(fits.format('0')).replace('  Tag: a tag', '    fits(b Box) gives yes/no\n  Tag: a tag')
        level, message = said(text)[0]['U1']
        self.assertEqual(level, 'ok', message)
        self.assertIn('fits(…) is taken to give the same after shut as before', message)

    def test_a_case_that_an_invariant_with_a_count_rules_out(self):
        rules = """  shut(known box)
    requires box.open and box.n > 0 else shut [R0]
    then box.open becomes no [R1]
    undone by open(box) [U1]
  open(known box)
    requires some Tag t: t.box = box else notag [W1]
    then box.open becomes yes [W2]
invariants
  I1 functional every Box b: b.n = count of (Tag t: t.box = b)
"""
        self.says(rules)

    def test_what_stays_can_be_told_with_a_count_or_a_function(self):
        tag = '  tag(known box, n count)\n    then create Tag new with box, n [R1]\n    undone by drop(box), leaving Tag t with {} [U1]\n' \
              '  drop(known box)\n    then box.count2 becomes 0 [R2]'
        tag = tag.replace('box.count2', 'box.m')
        base = lambda cond: tag.format(cond).replace('undone by drop(box)', 'undone by drop(box)').replace(' [U1]', ', Box.m [U1]')
        self.says(base('count of (Tag u: u.box = t.box) > 0'))
        self.says(base('count of (Tag u: u.box = t.box) > 1'), level='error', words='is still there')
        text = small(base('odd(t.n)')).replace('  Tag: a tag', '    odd(n number) gives yes/no\n  Tag: a tag')
        self.assertEqual(said(text)[0]['U1'][0], 'warn', said(text)[0])

    def test_a_text_that_stands_only_in_this_line_is_a_text_of_its_own(self):
        up = '  up(known box)\n    then box.open becomes yes [R1]\n    undone by down(box, was = box.open, why = {}) [U1]\n' \
             '  down(known box, was yes/no, why text)\n    refuses {} as bad [W0]\n    then box.open becomes was [W1]'
        self.says(up.format('"oops"', 'why = "c"'))
        self.says(up.format('"c"', 'why = "c"'), level='error', words='refused')
        self.says(up.format('""', 'why is not empty'))
        self.says(up.format('""', 'why is empty'), level='error', words='refused')
        self.says(up.format('"oops"', 'why is empty'))

    def test_what_stays_is_looked_at_when_the_undo_is_done(self):
        make = '  make(new Box id, n count)\n    then create Box id with n = n, open = yes, label = "", state = in [R1]\n' \
               '    undone by shut(box = new Box), leaving Box b with {} [U1]\n' \
               '  shut(known box)\n    then box.at becomes now [R2]'
        self.says(make.format('b.at is given and b.at ≤ now'))
        self.says(make.format('b.at is given and b.at = now'))
        self.says(make.format('b.at is given and b.at < now'), level='error', words='is still there')

    def test_the_words_behind_leaving_are_those_of_the_command(self):
        tag = '  {}(known box, n count)\n    then create Tag new with box, n [R1]\n    undone by {}(box, n = n + 1), leaving Tag t with t.n ≥ n [U1]'
        self.says(tag.format('tag', 'tag'))
        self.says(tag.format('tag', 'tag').replace('t.n ≥ n', 't.n > n'), level='error', words='is still there')
        self.says(tag.format('tag', 'tag2') + '\n  tag2(known box, n count)\n    then create Tag new with box, n [R2]')

    def test_an_input_that_is_told_twice(self):
        self.says('  set(known box, label)\n    then box.label becomes label [R1]\n    undone by set(box, label, label = box.label) [U1]', level='error', words='told twice what label is')

    def test_a_case_tells_the_setting_that_stands_only_behind_leaving(self):
        tag = '  tag(known box, n count)\n    then create Tag new with box, n [R1]\n    undone by drop(box), leaving Tag t with t.n < most, Box.m [U1]\n' \
              '  drop(known box)\n    then box.m becomes 0 [R2]'
        self.assertRegex(self.says(tag, level='error', words='is still there', settings='settings\n  most 4\n'), r'settings: most \d')

    def test_the_answer_says_that_the_line_has_a_condition(self):
        self.says('  shut(known box)\n    then box.open becomes no [R1]\n    undone when box.open, by open(box), leaving Box.n [U1]\n  open(known box)\n    then box.open becomes yes; box.n becomes 0 [R2]',
                  words='open puts back all that shut changed but Box.n, when the condition of this line holds (proved)')


class WhatTheSecondReviewFound(Lines):
    """a fresh reading of the mended code"""
    def with_word(self, rules, word, level, words):
        got = said(small(rules).replace('  Tag: a tag', f'    {word}\n  Tag: a tag'))[0]['U1']
        self.assertEqual(got[0], level, got)
        self.assertIn(words, got[1])

    def test_a_function_of_a_value_that_is_gone(self):
        """`box.m` was emptied, so big(box.m) was asked about the old number and is now asked about nothing"""
        rules = '  clear(known box)\n    requires box.{0} is given and big(box.{0}) else small [R0]\n    then box.{0} becomes none [R1]\n    undone by put(box, v = box.{0}) [U1]\n' \
                '  put(known box, v {1})\n    requires big({2}) else small [W0]\n    then box.{0} becomes v [R2]'
        for field, kind in (('m', 'number'), ('note', 'text')):
            word = f'big(a {kind}) gives yes/no'
            self.with_word(rules.format(field, kind, f'box.{field}'), word, 'warn', 'can be refused right after clear, by W0 (small)')
            self.with_word(rules.format(field, kind, 'v'), word, 'ok', 'all that clear changed (proved)')
        self.with_word(rules.format('m', 'number', 'box.m'), 'big(a number) means a > 3', 'error', 'by W0 (small)')

    def test_an_input_that_is_left_out_both_times(self):
        self.with_word('  shut(known box, note optional text)\n    requires box.open and fits(note) else x [R0]\n    then box.open becomes no [R1]\n    undone when note is none, by open(box) [U1]\n'
                       '  open(known box, note optional text)\n    requires fits(note) else x [W0]\n    then box.open becomes yes [R2]', 'fits(a text) gives yes/no', 'ok', '(proved)')

    def test_a_function_that_can_look_at_what_changed_is_said(self):
        """of a thing it can look at all that has to do with it, and without an input at anything; of a number only at that number"""
        rules = '  cut(known tag)\n    requires {0} > 3 else few [R0]\n    then tag.n becomes 0 [R1]\n    undone by fill(tag, n = tag.n) [U1]\n' \
                '  fill(known tag, n count)\n    requires {0} > 3 else few [W0]\n    then tag.n becomes n [R2]'
        same = 'total(…) is taken to give the same after cut as before'
        for word, call, words in (('total(b Box) gives count', 'total(tag.box)', same), ('total() gives count', 'total()', same), ('total(n number) gives count', 'total(tag.box.n)', '(proved)')):
            with self.subTest(word):
                self.with_word(rules.format(call), word, 'ok', words)
        self.with_word('  tag(known box)\n    requires dead(box) else alive [R0]\n    then create Tag new with box, n = 1 [R1]\n    undone by untag(tag = new Tag), leaving Tag t with dead(t.box) [U1]\n'
                       '  untag(known tag)\n    then tag.n becomes 0 [R2]', 'dead(b Box) gives yes/no', 'ok', 'dead(…) is taken to give the same after tag as before')

    def test_a_text_that_comes_from_another_thing(self):
        """`for every Box b …: b.label becomes b.next.label`: the name b stands for a Box in the longer path too"""
        rules = '  make(new Box id, label{})\n    then create Box id with n = 0, open = yes, label, state = in [R0]\n' \
                '  same_as_next()\n    then for every Box b with b.next is given: b.label becomes b.next.label [R3]\n' \
                '  copy()\n    then for every Tag t: create Box new with n = 0, open = yes, label = t.box.label, state = in [R4]\n' \
                '  name(known box, label trimmed)\n    then box.label becomes label [R1]\n    undone by name(box, label = box.label) [U1]'
        self.says(rules.format(' trimmed'))
        self.says(rules.format(''), level='warn', words='Box.label (by R0)')
        self.says(rules.format(' trimmed').replace('b.next.label', 'b.next.note') + '\n  jot(known box, note text)\n    then box.note becomes note [R5]', level='warn', words='Box.note (by R')

    def test_a_text_that_nobody_gives(self):
        """the builder may choose it then, so it need not be trimmed"""
        self.says('  make(new Box id)\n    then create Box id with n = 0, open = yes, state = in [R0]\n  name(known box, label trimmed)\n    then box.label becomes label [R1]\n'
                  '    undone by name(box, label = box.label) [U1]', level='warn', words='Box.label (by R0)')
        self.says('  make(new Box id, label trimmed)\n    then create Box id with n = 0, open = yes, state = in [R0]\n    then create Box id with label [R9]\n'
                  '  name(known box, label trimmed)\n    then box.label becomes label [R1]\n    undone by name(box, label = box.label) [U1]')

    def test_a_text_between_quotes_is_sent_as_the_rules_get_it(self):
        rules = '  up(known box)\n    requires not box.open else is_open [R0]\n    then box.open becomes yes [R1]\n    undone by down(box, why = "{}") [U1]\n' \
                '  down(known box, why text {})\n    requires why = "oops" else bad [W0]\n    then box.open becomes no [W1]'
        self.says(rules.format('oops ', 'trimmed'))
        self.says(rules.format('oops, a lot', 'cut at 4'))
        self.says(rules.format('oops ', ''), level='error', words='by W0 (bad)')
        self.says(rules.format('oops !', 'trimmed'), level='error', words='why="oops !"')

    def test_a_case_tells_who_gives_the_undo_when_it_is_another(self):
        rule = '  shut(known box) by Guest\n    requires box.open and actor in helpers else shut [R0]\n    then box.open becomes no [R1]\n    undone by open(box) [U1]\n' \
               '  open(known box) by {}\n    requires {} in helpers else no_helper [W1]\n    then box.open becomes yes [R2]'
        helpers = 'settings\n  helpers [anna, ben]\n'
        self.assertRegex(self.says(rule.format('Owner', 'actor'), level='error', settings=helpers), r'actor=Person 1.*; then open\(box=Box 1\) by Person 2 at')
        self.assertRegex(self.says(rule.format('Guest', 'not actor'), level='error', settings=helpers), r'; then open\(box=Box 1\) at')


class WhatIsKnown(Lines):
    """each thing that the proof knows or looks at: without it, one of these lines would get another answer"""
    OPEN = '  shut(known box)\n    requires box.open else shut [R0]\n    then box.open becomes no [R1]\n    undone by open(box) [U1]\n' \
           '  open(known box)\n    {}then box.open becomes yes [R2]'

    def test_the_undo_does_not_come_before_the_command(self):
        rule = '  stamp(known box)\n    refuses box.at is given as stamped [R0]\n    then box.at becomes now [R1]\n    undone by wipe(box) [U1]\n' \
               '  wipe(known box)\n    requires box.at is given and now {} box.at else early [W1]\n    then box.at becomes none [R2]'
        self.says(rule.format('≥'))
        self.says(rule.format('>'), level='error', words='can be refused right after stamp, by W1 (early)')

    def test_without_roles_it_is_the_same_person(self):
        helper = self.OPEN.format('requires actor in helpers else no_helper [W1]\n    ')
        self.says(helper.replace('requires box.open else', 'requires box.open and actor in helpers else'), settings='settings\n  helpers [anna, ben]\n')
        self.says(helper, level='error', words='by W1 (no_helper)', settings='settings\n  helpers [anna, ben]\n')

    def test_an_undo_that_says_two_things_at_once_proves_nothing(self):
        got = said(small(self.OPEN.format('').replace('yes [R2]', 'yes; box.n becomes 1; box.n becomes 2 [R2]')))[0]['U1']
        self.assertEqual(got[0], 'error', got)
        self.assertIn('open can never be accepted right after shut', got[1])

    def test_a_count_is_never_below_0(self):
        some = 'count of (Tag t, u: t.box = {} and u.box = t.box) {} 0'      # of pairs nothing else is known
        self.says(self.OPEN.format(f'requires {some.format("box", "≥")} and box.n < 9 else odd [W1]\n    ').replace('box.open else', 'box.open and box.n < 9 else'))
        self.says(self.OPEN.format('').replace('undone by', f'undone when {some.format("box", "<")}, by'), level='error', words='never has anything to undo')
        self.says('  tag(known box, n count)\n    then create Tag new with box, n [R1]\n    undone by drop(box), leaving Box.m, Tag t with '
                  + some.format('t.box', '≥') + ' [U1]\n  drop(known box)\n    then box.m becomes 0 [R2]')

    def test_a_count_can_be_sent(self):
        rule = '  shut(known box)\n    requires box.open else shut [R0]\n    then box.open becomes no [R1]\n    undone by open(box, tags = count of (Tag t, u: t.box = box and u.box = box)) [U1]\n' \
               '  open(known box, tags {})\n    requires tags ≥ 0 and box.n < 9 else odd [W1]\n    then box.open becomes yes [R2]'
        rule = rule.replace('box.open else', 'box.open and box.n < 9 else')
        for kind in ('count', 'number'):
            self.says(rule.format(kind))

    def test_a_number_that_is_not_there_is_not_below_0(self):
        rule = '  shut(known box)\n    requires box.open else shut [R0]\n    then box.open becomes no [R1]\n    undone by open(box, size = box.m{}) [U1]\n' \
               '  open(known box, size optional count)\n    then box.open becomes yes [R2]'
        self.says(rule.format(''))
        self.says(rule.format(' - 1'), level='error', words='takes no size below 0')
        self.says(rule.format(' - 1').replace('requires box.open', 'refuses box.m is given and box.m < 1 as small [R9]\n    requires box.open'))

    def test_only_a_thing_with_that_word_may_stay(self):
        rule = '  make(new Box id, state)\n    then create Box id with n = 0, open = yes, label = "a", state [R1]\n    undone by put(box = new Box), leaving {} Box [U1]\n' \
               '  put(known box)\n    then box.state becomes out [R2]'
        self.says(rule.format('out'))
        self.says(rule.format('in'), level='error', words='does not put back the Box that was made')
        self.says(rule.format('wet'), level='error', words='"wet" is not a status value')

    def test_what_the_undo_makes_does_not_belong_there(self):
        rule = self.OPEN.format('').replace('yes [R2]', 'yes; create Tag new with box, n = 1 [R2]')
        self.says(rule, level='error', words='does not put back the Tag that was made')
        self.says(rule.replace('open(box) [U1]', 'open(box), leaving Tag [U1]'))

    def test_what_the_command_makes_counts_when_the_undo_is_asked(self):
        self.says('  tag(known box)\n    then create Tag new with box, n = 1 [R1]\n    undone by drop(box), leaving Tag, Box.m [U1]\n'
                  '  drop(known box)\n    requires count of (Tag t: t.box = box) > 0 else untagged [W1]\n    then box.m becomes 0 [R2]')
        full = '  tag(known box)\n    requires count of (Tag t: t.box = box) < 3 else full [R0]\n    then create Tag new with box, n = 1 [R1]\n' \
               '    undone by drop(box), leaving Tag, Box.m [U1]\n  drop(known box)\n    requires count of (Tag t: t.box = box) ≤ {} else many [W1]\n    then box.m becomes 0 [R2]'
        self.says(full.format(3))
        self.says(full.format(2), level='error', words='by W1 (many)')

    def test_a_count_in_a_count_that_looks_at_the_time(self):
        late = 'requires count of (Box b: count of (Box c: c.next = b and c.at is given and c.at < now) > 0) < 2 else full [{}]\n    '
        rule = self.OPEN.format(late.format('W1')).replace('    then box.open becomes no', '    ' + late.format('R3') + 'then box.open becomes no')
        self.says(rule, level='error', words='can be refused right after shut, by W1 (full)')
        self.says(rule.replace(' and c.at < now', ''))

    def test_two_commands_that_each_shut_many(self):
        """the box that makes the number go down the first time need not be the one that does it the second time"""
        open_ = 'count of (Box b: b.open)'
        self.says(f'  shut(known box)\n    requires {open_} ≥ 2 else few [R0]\n    then for every Box b with b.n = 0: b.open becomes no; create Tag new with box, n = 0 [R1]\n'
                  f'    undone by more(tag = new Tag), leaving Box.open, Tag t with t.n ≥ 2 or t.n = {open_} [U1]\n'
                  f'  more(known tag)\n    then for every Box b with b.n = 1: b.open becomes no; tag.n becomes {open_} [R2]', level='error', words='is still there')

    def test_a_number_that_is_not_added_up_is_no_case(self):
        """found in no small world: with a count in it that is no case, and without one it is"""
        with unittest.mock.patch.object(fllc.Checker, 'small_case', lambda *a, **k: None):
            for rule, level, words in (('count of (Tag t: t.box = box) > 3', 'warn', 'found neither a proof nor a small case'), ('box.n > 3', 'error', 'by W1 (odd)')):
                self.says(self.OPEN.format(f'requires {rule} else odd [W1]\n    '), level=level, words=words)

    def test_the_time_for_a_line_is_up(self):
        """what was not looked at any more is not proved, and is told apart from what has a case"""
        rule = '  wipe(known box)\n    then box.label becomes "a"; box.n becomes 0 [R1]\n    undone by same(box) [U1]\n  same(known box)\n    then box.m becomes box.m [R2]'
        for clock, level, words in (([0, 0, 1000, 1000, 1000], 'warn', ['may not put back Box.label, Box.m, Box.n after wipe', 'neither a proof nor a small case']),
                                    ([0, 0, 1000, 0, 0], 'error', ['does not put back Box.n (not decided: Box.label) after wipe']),
                                    ([0, 0, 0, 0, 1000], 'error', ['does not put back Box.label (not decided: Box.n) after wipe']),
                                    ([0, 0, 0, 0, 0], 'error', ['does not put back Box.label (nor Box.n) after wipe'])):
            with self.subTest(clock), unittest.mock.patch('core.undone.time', unittest.mock.Mock(monotonic=unittest.mock.Mock(side_effect=clock))):
                self.says(rule, level=level, words=words)

    def test_who_only_reads_a_spec_does_not_prove_it(self):
        spec = small(self.OPEN.format(''))
        self.assertEqual([len([f for f in fllc.check_text(spec, light=light).findings if f[1] == 'P8']) for light in (True, False)], [0, 1])


class TheSecondReading(unittest.TestCase):
    """the same lines by plain calculation, in made-up worlds"""
    def compare(self, text, seed, n=150):
        """[where the two readings differ], and how many lines were proved and how many not"""
        got, ck, s = said(text)
        plain, wrong, count = Plain(s, ck.input_types, seed), [], {'ok': 0, 'error': 0}
        for u in s.undone:
            level, msg = got[u['id']] or (None, None)
            if level not in count:
                continue
            bad, seen = plain.tries(u, n)
            if level == 'ok' and bad or level == 'error' and seen > 100 and not bad and 'never' not in msg:
                wrong.append((msg, sorted(set(bad)), seen))
            count[level] += seen > 20
        return wrong, count

    def test_the_library(self):
        wrong, count = self.compare(LIBRARY, 1, 400)
        self.assertEqual(wrong, [])
        self.assertEqual(count, {'ok': 6, 'error': 2})

    def test_bent_libraries(self):
        rnd, total = random.Random(5), {'ok': 0, 'error': 0}
        for i in range(MANY):
            text = bent(LIBRARY, rnd)
            wrong, count = self.compare(text, i)
            self.assertEqual(wrong, [], f'copy {i}:\n{text}')
            for k in total:
                total[k] += count[k]
        self.assertGreater(min(total.values()), MANY)


BACK = """increment DOCK-9 for story "A ship that left can come back at once"
  add command come_back(known stay)
      requires stay.status is left else not_left  [B1]
      requires no docked Stay s: s.dock = stay.dock and s.slot overlaps stay.slot else dock_taken  [B2 integrity]
      requires stay.ship.length ≤ stay.dock.length else too_long  [B5]
      refuses stay.ship.cargo is explosives as explosives  [B6 mandatory]
      then stay.status becomes docked  [B3]
      undone by depart(stay)  [B4]
  add rule to depart:
      undone by come_back(stay)  [L3]
  add rule to move: undone by move(stay, dock = stay.dock)  [V5 business]
"""


class TheOtherTools(unittest.TestCase):
    """a line `undone by …` is there for the tools that read or change a spec, and is no rule of what the command does"""
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(HERE, '..', 'examples', 'docking.fll'), encoding='utf-8') as f:
            cls.old = f.read()
        cls.new = increments.apply(cls.old, increments.Increment(BACK, 'back.fli'))[0]

    def test_it_is_proved_in_the_story(self):
        self.assertEqual({k: v[0] for k, v in said(self.new)[0].items()}, {'V5': 'ok', 'L3': 'ok', 'B4': 'ok'})

    def test_nothing_is_built_again_for_it(self):
        got = story.story(self.old, self.new)
        self.assertEqual({c: d['do'] for c, d in got['commands'].items()}, {**{c: 'keep' for c in ('add_dock', 'register', 'land', 'move', 'depart')}, 'come_back': 'new'})
        self.assertIn('undo new or changed: move undone by move(stay, dock = stay.dock) ( business )', got['read'])
        self.assertTrue(got['tests'])
        self.assertNotIn('B4', json.dumps([got['uncaught'], got['tests']]))        # to forget such a line is no mistake in the code
        self.assertEqual({t['id'].split('-')[0].split('.')[0] for t in got['tests']}, {'come_back'})
        bare = '\n'.join(l for l in self.new.split('\n') if not l.strip().startswith('undone '))
        self.assertEqual({d['do'] for d in story.story(bare, self.new)['commands'].values()}, {'keep'})

    def test_a_part_of_the_spec_keeps_it_with_the_command_it_names(self):
        for cmds, there in ((['depart'], []), (['depart', 'come_back'], ['L3', 'B4']), (['move'], ['V5'])):
            text, _ = slice.part(self.new, cmds)
            self.assertEqual([u['id'] for u in fllc.Spec(text).undone], there)
            self.assertEqual([f for f in fllc.check_text(text).findings if f[0] == 'error'], [])

    def test_a_builder_reads_it_and_an_app_is_pinned_to_it(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'docking.fll'), 'w', encoding='utf-8') as f:
                f.write(self.new)
            run = lambda *a: subprocess.run([sys.executable, os.path.join(HERE, 'rules.py'), *a], capture_output=True, text=True, check=True).stdout
            self.assertIn('- `move`: V1, V2, V3, V4, V5\n', run('brief', d, 'Docking'))
            self.assertIn('undone by move(stay, dock = stay.dock)', run('rule', d, 'V5'))
            self.assertEqual(json.loads(run('pin', d, 'Docking'))['contexts']['Docking']['rules']['V5'],
                             {'kind': 'undo', 'rank': 'business', 'commands': ['move'], 'text': 'undone by move(stay, dock = stay.dock) [V5 business]'})


SHELF = """context Small
glossary
  Box: a box.
    n count, open yes/no, kind low | high
  Clerk is a Person: someone who works here.
    since date
settings
  grace 10, limit 4
commands
  make(new Box id, n) by Clerk
    requires n < 5 else huge  [M0]
    then create Box id with n, open = yes, kind = low  [M1]
  shut(known box) by Clerk
    requires box.open else shut  [R0]
    then box.open becomes no  [R1]
    undone when box.kind is low, by open(box) within grace minutes  [U1]
  open(known box) by Clerk
    requires box.n < 5 else big  [W1]
    then box.open becomes yes  [R4]
  raise(known box) by Clerk
    then box.kind becomes high  [K1]
invariants
  I1 functional every Box b: b.kind is high or b.n < 5
"""


class TheOtherToolsAgain(unittest.TestCase):
    """what a review found in them"""
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.path = os.path.join(self.d.name, 'small.fll')
        self.write(SHELF)

    def write(self, text):
        with open(self.path, 'w', encoding='utf-8') as f:
            f.write(text)

    def run_(self, tool, *args, code=0):
        got = subprocess.run([sys.executable, os.path.join(HERE, tool), *args], capture_output=True, text=True)
        self.assertEqual(got.returncode, code, got.stdout + got.stderr)
        return got.stdout

    def test_an_answer_can_point_to_it(self):
        self.write('# Answers\n#   Q1 Can shutting be taken back? | yes, for ten minutes | U1\n' + SHELF)
        self.assertNotIn('no such thing', self.run_('answers.py', self.path))
        self.write('# Answers\n#   Q1 Can shutting be taken back? | yes, for ten minutes | U9\n' + SHELF)
        self.assertIn('U9, and the spec has no such thing', self.run_('answers.py', self.path, code=1))

    def test_what_it_names_is_used_by_it(self):
        for name, by in (('grace', 'U1'), ('open', 'U1')):
            self.assertIn(by, self.run_('rules.py', 'uses', self.d.name, name).split('used by', 1)[1], name)
        self.assertIn('used by 0 items', self.run_('rules.py', 'uses', self.d.name, 'limit'))

    def test_a_story_that_touches_what_it_names_touches_the_command(self):
        spec = fllc.Spec(SHELF)
        for change, there in (('set setting.grace to 20, was 10', ['shut']), ('set setting.limit to 5, was 4', []), ('set W1.requires to "box.n < 4", was "box.n < 5"', ['shut', 'open'])):
            with self.subTest(change):
                inc = increments.Increment(f'increment SMALL-1 for story "x"\n  {change}\n', 'x.fli')
                self.assertEqual(briefs.touched(spec, [inc])[0], there)

    def test_a_part_keeps_the_invariants_it_rests_on(self):
        for prove in ([], ['--prove']):
            text = self.run_('slice.py', *prove, self.path, 'shut', 'open')
            self.assertIn('I1 functional', text)
            self.assertEqual({k: v[0] for k, v in said(text)[0].items()}, {'U1': 'ok'})
        self.assertNotIn('I1 functional', slice.part(SHELF, ['shut'])[0])
        far = SHELF.replace('  Clerk is a Person', '  Row: a row.\n    n count\n  Clerk is a Person').replace('or b.n < 5', 'or b.n < 5 or some Row r: r.n > 9').replace(
            'invariants\n', 'invariants\n  I2 functional every Row r: r.n < 9\n')
        text, _, why = slice.fitting(far, ['shut', 'open'])                     # both speak of a kind of thing that is not in the part
        self.assertEqual((why, said(text)[0]['U1'][0]), ({'shut': [], 'open': []}, 'ok'))

    def test_a_part_that_proves_more_than_the_whole_spec(self):
        """the command that stores a text with spaces around it is not in the part"""
        text = small('  make(new Box id, label)\n    then create Box id with n = 0, open = yes, label, next = none, state = in [R0]\n'
                     '  name(known box, label trimmed)\n    then box.label becomes label [R1]\n    undone by name(box, label = box.label) [U1]')
        self.assertEqual(slice.fitting(text, ['name'])[2], {'name': ['U1 is proved in the part, and not in the whole spec']})
        self.assertEqual(slice.fitting(text, ['name', 'make'])[2], {'name': [], 'make': []})


MANY = 12
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        MANY = int(sys.argv.pop(1))
    unittest.main()
