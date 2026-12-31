#!/usr/bin/env python3
"""The requires/refuses notation (language v0.4), and what is refused in it. Run: python3 test_notation.py"""
import json, os, subprocess, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc
from snapshot import snapshot

HERE = os.path.dirname(os.path.abspath(__file__))
HEAD = """context T
uses Kernel.Templates
glossary
  Dock: a place.
    length count, open yes/no
  Ship: a vessel.
    length count, new count, then count, dock optional Dock
  Stay: one Dock for one Ship.
    dock Dock, ship Ship, status docked | left
settings
  most 3
"""
OLD = HEAD + """commands
  open(dock)
rules
  O2 functional open does: dock.open = yes
"""
NEW = HEAD + """commands
  add_dock(new Dock id, length)
    then create Dock id with length, open = yes        [D1]
  land(new Stay id, known dock, known ship)
    requires ship.length ≤ dock.length else too_long   [R1]
    refuses some docked Stay s: s has same dock
      as taken                                         [R2 integrity]
    requires dock.open unless R5 else shut             [R3 business]
    then create Stay id with dock, ship, status docked [R4]
    then when ship.length < most, emits small.landed(id)  [R5 mandatory]
  move(known stay, known dock)
    refuses stay has same dock as same                 [V1 mandatory]
    then stay.dock becomes dock                        [V2]
  refit(known ship, new, then count, known to optional Dock)
    requires new ≤ then if to is given else odd      [F1]
    then ship.new becomes new; ship.then becomes then; ship.dock becomes to  [F2]
  open(known dock)
    then dock.open becomes yes                         [O2]
  shut(known dock)
    then dock.open becomes no                          [O3]
  open, shut
    refuses some docked Stay s: s has same dock as busy  [O1]
invariants
  I1 integrity no two docked Stay a, b: a.dock = b.dock
"""


def findings(text):
    sp = fllc.Spec(text)
    fllc.Checker(sp).run()
    return sorted((level, code, m.split('relies on')[0]) for level, code, m in sp.findings)


def errors(text):
    try:
        sp = fllc.Spec(text)
        return [m for level, code, m in sp.findings if level == 'error']
    except fllc.SpecError as e:
        return [str(e)]


class Read(unittest.TestCase):
    def test_the_whole_is_proved_but_for_what_is_broken_on_purpose(self):
        found = findings(NEW)
        self.assertEqual([(level, code, m.split(':')[0]) for level, code, m in found if level in ('error', 'warn')],
                         [('error', 'P3', 'I1 can be broken by move'), ('warn', 'G5', 'Stay.status is never set to left by any rule (unreachable value)')])
        self.assertEqual({code: sum(1 for f in found if f[:2] == ('ok', code)) for code in ('P1', 'P2', 'P3')}, {'P1': 6, 'P2': 6, 'P3': 26})

    def test_each_form_is_the_rule_it_stands_for(self):
        rules = {(r['cmd'], r['id']): r for r in fllc.Spec(NEW).rules}
        self.assertEqual(rules['land', 'R1']['cond'], 'not (ship.length ≤ dock.length)')
        self.assertEqual(rules['refit', 'F1']['cond'], '(to is given) and not (new ≤ then)')
        self.assertEqual((rules['land', 'R3']['cond'], rules['land', 'R3']['unless']), ('not (dock.open)', 'R5'))
        self.assertEqual(rules['land', 'R2']['cond'], 'some docked Stay s: s.dock = dock')
        self.assertEqual((rules['land', 'R2']['rank'], rules['land', 'R1']['rank']), ('invariant', 'functional'))
        self.assertEqual(rules['land', 'R4']['body'], 'Stay id exists with dock, ship, status docked')
        self.assertEqual(rules['refit', 'F2']['body'], 'ship.new = new; ship.then = then; ship.dock = to')
        self.assertEqual(rules['land', 'Unique(Stay)@land']['cond'], 'id is known')
        self.assertEqual(rules['land', 'Exists(Dock)@land']['cond'], 'dock is not known')
        self.assertEqual(rules['refit', 'Exists(to)@refit']['cond'], 'to is given and to is not known')
        self.assertEqual(sorted(c for c, i in rules if i == 'O1'), ['open', 'shut'])

    def test_new_and_then_stay_names(self):
        sp = fllc.Spec(NEW)
        self.assertEqual(sp.commands['refit']['args'], [('ship', None), ('new', None), ('then', 'count'), ('to', 'optional Dock')])
        self.assertEqual(errors(NEW), [])
        text = NEW.replace('refit(known ship, new, then count, known to optional Dock)', 'refit(known ship, new count, known yes/no, then count)') \
                  .replace('requires new ≤ then if to is given else odd', 'requires new ≤ then if known else odd') \
                  .replace('; ship.dock becomes to', '')
        sp = fllc.Spec(text)
        self.assertEqual(sp.commands['refit']['args'], [('ship', None), ('new', 'count'), ('known', 'yes/no'), ('then', 'count')])
        self.assertEqual([r['id'] for r in sp.rules if r['cmd'] == 'refit'], ['Exists(Ship)@refit', 'F1', 'F2'])

    def test_a_rule_broken_over_lines(self):
        text = NEW.replace('requires ship.length ≤ dock.length else too_long   [R1]',
                           'requires ship.length ≤ dock.length\n        else too_long\n      [R1]')
        self.assertEqual(snapshot(text)['rules'], snapshot(NEW)['rules'])

    def test_words_in_a_text_between_quotes_are_left_alone(self):
        text = NEW.replace('length count, open yes/no', 'length count, open yes/no, note text') \
                  .replace('then dock.open becomes no ', 'then dock.open becomes no; dock.note becomes "it becomes x if y else z as w has same q"')
        r = next(r for r in fllc.Spec(text).rules if r['id'] == 'O3')
        self.assertEqual(r['body'], 'dock.open = no; dock.note = "it becomes x if y else z as w has same q"')
        self.assertEqual(errors(text), [])


class Refused(unittest.TestCase):
    def one(self, old, new, part):
        text = NEW.replace(old, new)
        self.assertNotEqual(text, NEW)
        found = errors(text)
        self.assertTrue(any(part in m for m in found), found)

    def test_the_old_notation_is_refused(self):
        with self.assertRaises(fllc.SpecError) as e:
            fllc.check_text(OLD)
        self.assertIn('language-v0.4.md, section 2', str(e.exception))

    def test_two_notations_in_one_file(self):
        self.one('invariants\n', 'rules\n  X1 functional open rejects no when dock.length > 3\ninvariants\n', 'v0.3 notation')

    def test_a_rule_without_id(self):
        self.one('else too_long   [R1]', 'else too_long', 'expected the id of the rule at the end')

    def test_requires_without_else(self):
        self.one('requires ship.length ≤ dock.length else too_long', 'requires ship.length ≤ dock.length as too_long', 'expected "else"')

    def test_refuses_without_as(self):
        self.one('refuses stay has same dock as same', 'refuses stay has same dock else same', 'expected "as"')

    def test_an_effect_in_the_old_spelling(self):
        self.one('then stay.dock becomes dock', 'then stay.dock = dock', 'becomes')
        self.one('then create Stay id with dock, ship, status docked', 'then Stay id exists with dock, ship, status docked', 'expected "create"')

    def test_requires_nothing(self):
        self.one('requires dock.open unless R5 else shut', 'requires else shut', 'a condition')

    def test_a_file_without_any_rule_is_read_the_same_way(self):
        """nothing under a command is skipped, and the rank is `integrity`, also when no line of the file is a rule"""
        bare = HEAD + 'commands\n  ren(dock, length)\n    require length > 0 else bad  [R1]\ninvariants\n  I1 invariant every Dock d: d.length ≥ 0\n'
        got = errors(bare)
        self.assertTrue(any('require length > 0' in m for m in got), got)
        self.assertTrue(any('is written "integrity"' in m for m in got), got)

    def test_has_same_is_read_wherever_a_condition_stands(self):
        text = NEW.replace('I1 integrity no two docked Stay a, b: a.dock = b.dock',
                           'I1 integrity no two docked Stay a, b: a.dock = b.dock\n'
                           '  I2 functional every Stay s: some Dock dock: s has same dock\n'
                           'queries\n  board(dock) gives every Stay s with s has same dock, by status')
        self.assertNotEqual(text, NEW)
        self.assertEqual(errors(text), [])
        self.assertEqual(snapshot(text), snapshot(text.replace('s has same dock\n', 's.dock = dock\n').replace('s has same dock,', 's.dock = dock,')))
        self.assertFalse([f for f in findings(text) if f[0] == 'error' and f[1][0] in 'QTSG'])    # NEW has a broken I1 on purpose
        bad = findings(text.replace('with s has same dock,', 'with s has same dock.length,'))      # a path is not a name
        self.assertTrue([f for f in bad if f[0] == 'error' and f[1] == 'Q2'], bad)

    def test_a_used_spec_in_the_old_notation_is_named(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, 'yard.fll'), 'w').write(OLD.replace('context T', 'context Yard'))
            app = os.path.join(d, 'app.fll')
            with self.assertRaises(fllc.SpecError) as e:
                fllc.Spec(NEW.replace('uses Kernel.Templates', 'uses Kernel.Templates, Yard'), app)
            self.assertIn('yard.fll (used as Yard)', str(e.exception))

    def test_the_old_rank_word(self):
        self.one('[R2 integrity]', '[R2 invariant]', 'is written "integrity"')
        self.one('I1 integrity', 'I1 invariant', 'is written "integrity"')

    def test_an_unknown_rank(self):
        text = NEW.replace('[R3 business]', '[R3 urgent]')
        sp = fllc.Spec(text)
        fllc.Checker(sp).run()
        self.assertTrue(any(code == 'SY' for level, code, m in sp.findings), sp.findings)

    def test_another_line_under_a_command(self):
        self.one('    then dock.open becomes no ', '    dock.open becomes no ', 'expected "apply" or "refuses" or "requires" or "then"')

    def test_rules_for_something_that_is_no_command(self):
        self.one('  open, shut\n', '  open, close\n', 'which is not a command')

    def test_a_new_thing_under_another_name(self):
        self.one('add_dock(new Dock id, length)', 'add_dock(new Dock dock, length)', 'is called id')


SENT = """context Test.Sent

glossary
  Box: a box.
    label text, note optional text, size count

commands
  add(new Box id, label trimmed, note cut at 12, size)
    refuses label is empty as no_label [S1]
    then create Box id with label, note, size [S2]

  name(known box, label text trimmed cut at 80, why optional text trimmed, trimmed text, cut count)
    refuses trimmed is empty or cut > 3 as odd [S3]
    then box.label becomes label; box.note becomes why [S4]
"""


class Sent(unittest.TestCase):
    """`label text trimmed cut at 80`: what is done to a text that is sent, before any rule reads it"""
    def test_it_stands_behind_the_input_and_is_no_part_of_its_type(self):
        sp, ck = fllc.check_text(SENT, keep=True)
        self.assertEqual([f for f in sp.findings if f[0] in ('error', 'warn')], [])
        self.assertEqual(sp.commands['add'], {'args': [('id', None), ('label', None), ('note', None), ('size', None)], 'roles': [],
                                              'shapes': {'label': {'trimmed': True}, 'note': {'cut': 12}}})
        self.assertEqual((sp.commands['name']['args'], sp.commands['name']['shapes']),
                         ([('box', None), ('label', 'text'), ('why', 'optional text'), ('trimmed', 'text'), ('cut', 'count')],
                          {'label': {'trimmed': True, 'cut': 80}, 'why': {'trimmed': True}}))
        kinds = lambda c: {n: (ft['k'], ft.get('opt', False), ft.get('trimmed'), ft.get('cut')) for n, (ft, _) in ck.input_types[c].items()}
        self.assertEqual(kinds('add'), {'id': ('ref', False, None, None), 'label': ('text', False, True, None), 'note': ('text', True, None, 12),
                                        'size': ('int', False, None, None)})                      # the kind comes from the field, as without
        self.assertEqual(kinds('name'), {'box': ('ref', False, None, None), 'label': ('text', False, True, 80), 'why': ('text', True, True, None),
                                         'trimmed': ('text', False, None, None), 'cut': ('int', False, None, None)})
        self.assertEqual(fllc.Spec(SENT.replace('label trimmed, note cut at 12', 'label   trimmed,note  cut  at  12')).commands['add'], sp.commands['add'])

    def test_only_a_text(self):
        for bad, said in (('size)', 'size trimmed)'), ('size)', 'size cut at 3)'), ('cut count)', 'cut count trimmed cut at 2)')):
            name = said.split()[0]
            words = ' and '.join(w for w in ('trimmed', 'cut') if w in said.rstrip(')').split()[1:])
            cmd = 'add' if name == 'size' else 'name'
            self.assertEqual([f for f in fllc.check_text(SENT.replace(bad, said), light=True).findings if f[0] == 'error'],
                             [('error', 'S1', f'{cmd}: {name} is no text: only a text that is sent can be {words}')])
        self.assertEqual([f for f in fllc.check_text(SENT.replace('cut at 12', 'cut at 0'), light=True).findings if f[0] == 'error'],
                         [('error', 'S1', 'add: note is cut at 0, so nothing of it is left: cut it at 1 or more')])
        self.assertEqual([f for f in fllc.check_text(SENT.replace('cut at 12', 'cut at 1'), light=True).findings if f[0] == 'error'], [])
        for wrong in ('new Box id trimmed', 'known box trimmed', 'label trimmed trimmed', 'label cut at', 'label cut 80', 'label trimmed at 80',
                      'label cut at 80 trimmed', 'label trimmed text', 'label optional trimmed', 'label text trimmedcut at 80', 'label cut at -1'):
            text = SENT.replace('new Box id' if wrong.startswith('new') else 'known box' if wrong.startswith('known') else 'label text trimmed cut at 80', wrong)
            self.assertNotEqual(text, SENT)
            self.assertEqual([f[1] for f in fllc.Spec(text).findings if f[0] == 'error'][:1], ['SY'], wrong)

    def test_a_text_as_the_rules_read_it(self):
        for ft, sent, read in (({}, '  a b  ', '  a b  '), ({'trimmed': True}, '  a b  ', 'a b'), ({'trimmed': True}, '\t a\n\r\n', 'a'),
                               ({'trimmed': True}, '   ', ''), ({'trimmed': True}, '', ''), ({'cut': 3}, 'abcdef', 'abc'), ({'cut': 3}, 'abc', 'abc'),
                               ({'cut': 3}, 'ab', 'ab'), ({'cut': 3}, '  abc', '  a'), ({'cut': 1}, '', ''), ({'trimmed': True, 'cut': 4}, ' ab cd ', 'ab c'),
                               ({'trimmed': True, 'cut': 3}, ' ab cd ', 'ab '), ({'trimmed': True, 'cut': 2}, '     ', ''),
                               ({'k': 'text', 'opt': True, 'trimmed': True, 'cut': 80, 'src': ('Box', 'label')}, ' x' * 50, ('x ' * 40)[:80])):
            self.assertEqual(fllc.sent(ft, sent), read, (ft, sent))
        js = lambda text, trimmed, cut: json.loads(subprocess.run(                                      # as JavaScript does it: loop/CONTRACT.md
            ['node', '-e', 'const [t, trim, cut] = JSON.parse(process.argv[1]); const r = trim ? t.trim() : t; '
                           'console.log(JSON.stringify(cut === null ? r : r.slice(0, cut)))', json.dumps([text, trimmed, cut])],
            capture_output=True, text=True, check=True).stdout)
        white = ''.join(chr(c) for c in range(0x3001) if chr(c).isspace() or c in (0x85, 0x180e, 0x200b, 0x2060)) + '\ufeff'
        for text in (white + 'a' + white, '\ufeffa\ufeff', '\x85a\x1c', '\u200ba', ' \U0001f600\U0001f600\U0001f600 ', 'ab\U0001f600c', '\U0001f600'):
            for trimmed, cut in ((True, None), (False, 3), (True, 4), (True, 1), (False, 200)):
                ft = {**({'trimmed': True} if trimmed else {}), **({} if cut is None else {'cut': cut})}
                self.assertEqual(fllc.sent(ft, text), js(text, trimmed, cut), (ascii(text), ft))
        self.assertEqual((fllc.sent({'cut': 3}, 'a\U0001f600b'), fllc.sent({'cut': 2}, 'a\U0001f600b')), ('a\U0001f600', 'a\ud83d'))   # half a sign
        both = {'trimmed': True, 'cut': 4}
        for ft, text, can in (({}, '  a  ', True), ({'trimmed': True}, 'a b', True), ({'trimmed': True}, '', True), ({'trimmed': True}, ' a', False),
                              ({'trimmed': True}, 'a\t', False), ({'trimmed': True}, '\ufeffa', False), ({'trimmed': True}, '\x85a', True),
                              ({'cut': 4}, 'abcd', True), ({'cut': 4}, 'abcde', False), ({'cut': 4}, '    ', True), ({'cut': 4}, '\U0001f600\U0001f600', True),
                              ({'cut': 3}, '\U0001f600\U0001f600', False), (both, 'abcd', True), (both, 'abc ', True), (both, 'ab ', False),
                              (both, ' abc', False), (both, 'a   ', True), (both, '', True), (both, 'abcde', False), (both, '    ', False)):
            self.assertEqual(fllc.can_be_read(ft, text), can, (ft, text))
            if can and text == fllc.sent(ft, text) or not can:                                       # (a text with the cut in it is read from a longer one)
                self.assertEqual(fllc.sent(ft, text) == text, can, (ft, text))
        self.assertEqual((fllc.sent(both, 'abc de'), fllc.sent(both, 'a   b')), ('abc ', 'a   '))
        self.assertEqual([fllc.shape_words(ft) for ft in ({}, {'trimmed': True}, {'cut': 80}, {'trimmed': True, 'cut': 80}, {'k': 'text', 'cut': 1})],
                         ['', 'trimmed', 'cut at 80', 'trimmed cut at 80', 'cut at 1'])

    def test_a_text_that_is_never_read(self):
        """a rule that asks for a text which a trimmed or cut text can never be is a dead rule, and the proofs say so"""
        dead = """context Dead
glossary
  Note: a line somebody wrote.
    text text
commands
  write(new Note id, text trimmed cut at 10)
    requires text = "I agree with all of it" else not_agreed [N1]
    then create Note id with text [N2]
  pad(new Note id, text trimmed)
    refuses text = " " as blank [N3]
    refuses text = "ok" as fine [N4]
    refuses text = "" as none [N5]
    then create Note id with text [N6]
"""
        errors = lambda text: [f[2] for f in fllc.check_text(text).findings if f[0] == 'error']
        self.assertEqual(errors(dead), ['write: can never be accepted (the reject rules cover every case: N1)',
                                        'N3: can never apply (dead rule): its condition is impossible'])
        for old, new in (('cut at 10', 'cut at 22'), ('"I agree with all of it"', '"I agree"'), ('"I agree with all of it"', '"I agree   "')):
            fixed = dead.replace(old, new)                                 # long enough; short enough; with spaces where the cut fell
            self.assertEqual(errors(fixed), ['N3: can never apply (dead rule): its condition is impossible'], (old, new))
        self.assertEqual(len(errors(dead.replace('"I agree with all of it"', '"I agree  "'))), 2)   # spaces at its end, and not cut there
        self.assertEqual(errors(dead.replace('"I agree with all of it"', '"I agree"').replace('" "', '"a b"')), [])   # a space inside stays
        self.assertEqual(len(errors(dead.replace('"I agree with all of it"', '" I agree"').replace('" "', '"a b"'))), 1)   # a space in front does not
        plain = dead.replace('text trimmed cut at 10', 'text').replace('text trimmed', 'text')                              # as it is typed: any text
        self.assertEqual(errors(plain), [])
        sp, ck = fllc.check_text(dead.replace('"I agree with all of it"', '"I agree"'), keep=True, light=True)
        self.assertEqual(len(ck.never_read()), 2)                                                    # " ", for each of the two inputs
        self.assertEqual(fllc.check_text(plain, keep=True, light=True)[1].never_read(), [])

    def test_an_input_that_is_called_new_or_known(self):
        text = SENT.replace('name(known box, label text trimmed cut at 80,', 'name(known box, label text trimmed cut at 80, new text trimmed, known text cut at 080, mode plain | trimmed,')
        sp = fllc.Spec(text)
        self.assertEqual([f for f in sp.findings if f[0] == 'error'], [])
        self.assertEqual((sp.commands['name']['args'][2:5], sp.commands['name']['shapes']),
                         ([('new', 'text'), ('known', 'text'), ('mode', 'plain | trimmed')],
                          {'label': {'trimmed': True, 'cut': 80}, 'new': {'trimmed': True}, 'known': {'cut': 80}, 'why': {'trimmed': True}}))

    def test_it_is_part_of_what_the_checker_understands(self):
        plain = SENT.replace('label trimmed, note cut at 12', 'label, note')
        self.assertEqual(snapshot(SENT)['commands']['add'], {'inputs': [['id', None], ['label', None], ['note', None], ['size', None]], 'by': [],
                                                             'shapes': {'label': {'trimmed': True}, 'note': {'cut': 12}}})
        self.assertEqual(snapshot(plain)['commands']['add'], {'inputs': [['id', None], ['label', None], ['note', None], ['size', None]], 'by': []})
        self.assertNotEqual(snapshot(SENT), snapshot(SENT.replace('cut at 12', 'cut at 13')))
        self.assertEqual({k: v for k, v in snapshot(SENT).items() if k != 'commands'}, {k: v for k, v in snapshot(plain).items() if k != 'commands'})


if __name__ == '__main__':
    unittest.main()
