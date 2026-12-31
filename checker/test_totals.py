"""Counts and sums in proofs. A count or sum is a number the checker does not add up, but it knows what a command does to it:
the things the command makes or sets a field of add what they are worth afterwards minus what they were worth before.

  python3 checker/test_totals.py
"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc

SPEC = """context T
glossary
  Msg: a message.
    text text
  Button: a button of a message.
    message Msg, gone yes/no, weight count
settings
  top 2
commands
  add_msg(id, text)
  add_button(id, msg, weight)
  drop(button)
  move(button, msg)
  drop_all(msg)
  add_msg
    apply Unique(Msg)
  add_msg
    then create Msg id with text  [M1]
  add_button
    apply Unique(Button)
  add_button
    apply Exists(Msg)
  {add}
  add_button
    then create Button id with message = msg, gone = no, weight  [R2]
  drop
    apply Exists(Button)
  drop
    then button.gone becomes yes  [D1]
  move
    apply Exists(Button)
  move
    apply Exists(Msg)
  {move}
  move
    then button.message becomes msg  [V2]
  drop_all
    apply Exists(Msg)
  drop_all
    then for every Button b with b.message = msg: b.gone becomes yes  [A1]
invariants
  I1 functional every Msg m: count of (Button b: b.message = m and not b.gone) ≤ top
  I3 functional every Msg m: sum of b.weight over (Button b: b.message = m and not b.gone) ≤ 10
"""
ADD = ('add_button\n    refuses count of (Button b: b.message = msg and not b.gone) ≥ top as full  [R1]\n'
       '  add_button\n    refuses sum of b.weight over (Button b: b.message = msg and not b.gone) + weight > 10 as heavy  [R1s]')
MOVE = ('move\n    refuses count of (Button b: b.message = msg and not b.gone) ≥ top as full  [V1]\n'
        '  move\n    refuses sum of b.weight over (Button b: b.message = msg and not b.gone) '
        '+ button.weight > 10 as heavy  [V1s]')


def p3(text):
    """{(invariant, command): level} of the P3 findings on the spec's own invariants"""
    out = {}
    for level, code, msg in fllc.check_text(text).findings:
        if code == 'P3' and not msg.startswith(('N0.', 'I0.')):
            inv = msg.split()[0]
            cmd = next(c for c in ('add_msg', 'add_button', 'drop_all', 'drop', 'move', 'flag', 'resize', 'revive')
                       if f' {c}' in msg.replace(':', ' ') + ' ')
            out[(inv, cmd)] = (level, msg)
    return out


class Totals(unittest.TestCase):
    def test_counts_are_tried_after_no_answer(self):
        """the first question has no counts in it. When the solver gives no answer to that one, the one with the counts is asked all the same"""
        proofs = sys.modules[fllc.Checker.induction.__module__]
        real = proofs.solver

        def tired(facts, limit, core=False):
            sol = real(facts, limit, core)
            if core:
                sol.set('rlimit', 1)                              # (what is asked with the counts gets its own limit)
            return sol
        proofs.solver = tired
        try:
            got = p3(SPEC.format(add=ADD, move=MOVE))
        finally:
            proofs.solver = real
        self.assertEqual({k: level for k, (level, _) in got.items() if k[1] in ('add_button', 'move')},
                         {(i, c): 'ok' for i in ('I1', 'I3') for c in ('add_button', 'move')}, got)

    def test_guarded_limits_are_proved(self):
        """a limit on a count and on a sum, guarded where a thing comes in: proved for every command, also the one that
        takes many things out at once and the one that makes the thing the count is about"""
        got = p3(SPEC.format(add=ADD, move=MOVE))
        self.assertEqual(len(got), 10)
        for key, (level, msg) in got.items():
            self.assertEqual(level, 'ok', msg)
        self.assertIn('relies on R1)', got[('I1', 'add_button')][1])
        self.assertIn('relies on R1s)', got[('I3', 'add_button')][1])
        self.assertIn('relies on V1)', got[('I1', 'move')][1])

    def test_missing_guard_is_an_error_with_a_real_case(self):
        for add, move, cmd in ((' ', MOVE, 'add_button'), (ADD, ' ', 'move')):
            got = p3(SPEC.format(add=add.strip(), move=move.strip()))
            for inv in ('I1', 'I3'):
                self.assertEqual(got[(inv, cmd)][0], 'error', got[(inv, cmd)][1])
                self.assertIn('can be broken by', got[(inv, cmd)][1])
            others = [v for k, v in got.items() if k[1] != cmd]
            self.assertTrue(all(level == 'ok' for level, _ in others), others)

    def test_a_guard_on_the_wrong_number_proves_nothing(self):
        """the guard looks at all buttons, also the ones that are gone: one too few is counted for the rule"""
        wrong = 'add_button\n    refuses count of (Button b: b.message = msg and b.gone) ≥ top as full  [R1]'
        got = p3(SPEC.format(add=wrong, move=MOVE))
        self.assertEqual(got[('I1', 'add_button')][0], 'error')

    def test_one_number_per_thing(self):
        """`every Box b: count of (Item i: i.box = b) = b.size` says each box has its own number of items; it does not make
        all boxes the same size (the checker used to read it so, and proved I2 with it)"""
        got = p3('''context T
glossary
  Box: a box.
    size count, mark yes/no
  Item: a thing in a box.
    box Box
commands
  flag(a Box, b Box)
  flag
    refuses not a is known or not b is known as unknown  [R3]
  flag
    then a.mark becomes (a.size = b.size)  [R4]
invariants
  I1 functional every Box b: count of (Item i: i.box = b) = b.size
  I2 functional every Box b: b.mark
''')
        self.assertEqual(got[('I1', 'flag')][0], 'ok')
        self.assertEqual(got[('I2', 'flag')][0], 'error')

    def test_a_count_looks_at_what_its_text_looks_at(self):
        """a command that makes a Button changes a count of Buttons, also when the invariant names no field of a Button
        outside the count (the checker used to skip the proof: nothing it looks at changes)"""
        got = p3(SPEC.format(add='', move=MOVE).replace('  I3 ', '  I2 functional count of (Button b: not b.gone) ≤ 2\n  I3 '))
        self.assertEqual(got[('I1', 'add_button')][0], 'error')
        self.assertEqual(got[('I2', 'add_button')][0], 'error')
        self.assertEqual(got[('I2', 'drop')][0], 'ok')
        self.assertEqual(got[('I2', 'add_msg')][0], 'ok')

    def test_an_input_that_may_be_empty(self):
        """the rule counts about an input that may be empty, the invariant about every thing: when the input is there, it
        is the same number (and a small case adds each thing once: this gave an error before)"""
        got = p3("""context T
glossary
  Rcd: a device.
    ma count
  Circuit: a circuit.
    rcd optional Rcd, removed yes/no
settings
  top 2
commands
  resize(id, rcd optional Rcd)
  resize
    apply Unique(Circuit)
  resize
    apply Exists(rcd)
  resize
    refuses rcd is given and rcd.ma ≤ 30 and count of (Circuit c: c.rcd = rcd and not c.removed) ≥ top as full  [R1 business]
  resize
    then create Circuit id with rcd, removed = no  [R2]
invariants
  Z1 business every Rcd r: r.ma > 30 or count of (Circuit c: c.rcd = r and not c.removed) ≤ top
""")
        self.assertEqual(got[('Z1', 'resize')][0], 'ok', got)
        self.assertIn('R1', got[('Z1', 'resize')][1])

    def test_a_count_only_in_a_reject_rule(self):
        """`refuses count of (…) > 0 as used`: accepted means no thing counts, so no Button stands on the message (this
        was an error with a case in which the count was 0 while a Button was there)"""
        got = p3("""context T
glossary
  Msg: a message.
    closed yes/no
  Button: a button of a message.
    message Msg
commands
  add_msg(id)
  add_button(id, msg)
  resize(msg)
  add_msg
    apply Unique(Msg)
  add_msg
    then create Msg id with closed = no  [M1]
  add_button
    apply Unique(Button)
  add_button
    apply Exists(Msg)
  add_button
    refuses msg.closed as closed  [R1]
  add_button
    then create Button id with message = msg  [R2]
  resize
    apply Exists(Msg)
  resize
    refuses count of (Button b: b.message = msg) > 0 as used  [C1]
  resize
    then msg.closed becomes yes  [C2]
invariants
  I1 functional every Button b: not b.message.closed
""")
        self.assertEqual(got[('I1', 'resize')][0], 'ok', got)
        self.assertIn('C1', got[('I1', 'resize')][1])

    def test_a_definition_sees_no_command(self):
        """`b is heavy means b.weight ≥ lim` reads the setting lim, also in a rule of a command that has an input lim: else
        the rule and the invariant would count different things under the same words"""
        text = """context T
glossary
  Msg: a message.
    cap count
  Button: a button of a message.
    message Msg, weight count
    b is heavy means b.weight ≥ lim
settings
  lim 3, top 2
commands
  add_msg(id, cap)
  add_button(id, msg, weight, lim count)
  add_msg
    apply Unique(Msg)
  add_msg
    then create Msg id with cap  [M1]
  add_button
    apply Unique(Button)
  add_button
    apply Exists(Msg)
  add_button
    refuses count of (heavy Button b: b.message = msg) ≥ top as full  [R1]
  add_button
    refuses lim < 1 as small  [R0]
  add_button
    then create Button id with message = msg, weight  [R2]
invariants
  I1 functional every Msg m: count of (heavy Button b: b.message = m) ≤ top
"""
        got = p3(text)
        self.assertEqual(got[('I1', 'add_button')][0], 'ok', got)
        s = fllc.check_text(text.replace('lim 3, top 2', 'top 2'))              # without the setting, lim is no word there
        self.assertTrue(any(level == 'error' and 'unknown word "lim"' in m for level, c, m in s.findings))

    def test_two_lists_are_a_finding(self):
        """an input with its own list of values compared with a field that has another list: a finding, no crash"""
        s = fllc.check_text("""context T
glossary
  Button: a button.
    kind red | blue
commands
  paint(button, kind green | blue)
  paint
    apply Exists(Button)
  paint
    refuses count of (Button b: b.kind = kind) > 3 as same  [P1]
  paint
    then button.kind becomes blue  [P2]
""")
        self.assertTrue(any(level == 'error' and 'two different lists' in m for level, c, m in s.findings),
                        [f for f in s.findings if f[0] != 'ok'])

    def test_a_value_reached_through_a_thing(self):
        """`b.message = button.message` in the rule, `b.message = m` in the invariant: the count is about the message, however
        the rule gets to it"""
        text = SPEC.format(add=ADD, move=MOVE).replace('commands\n', 'commands\n  revive(button)\n').replace(
            'invariants\n', '  revive\n    apply Exists(Button)\n'
            '  revive\n    refuses not button.gone as not_gone  [W0]\n'
            '  {guard}\n'
            '  revive\n    then button.gone becomes no  [W2]\ninvariants\n').replace('  I3 functional', '  # I3 functional')
        guard = 'revive\n    refuses count of (Button b: b.message = button.message and not b.gone) ≥ top as full  [W1]'
        got = p3(text.replace('{guard}', guard).replace("'revive'", ''))
        self.assertEqual(got[('I1', 'revive')][0], 'ok', got[('I1', 'revive')])
        self.assertIn('W1', got[('I1', 'revive')][1])
        got = p3(text.replace('  {guard}\n', ''))
        self.assertEqual(got[('I1', 'revive')][0], 'error', got[('I1', 'revive')])

    def test_a_kept_number_equals_its_count(self):
        """`m.n = count of (…)` and `m.heavy = sum of …`: a number kept next to the things it counts. Proved where the
        command keeps both in step, an error with a real case where it forgets (drop_all, wake_all). That n never goes
        below 0 follows from the count (it was an error: "can bring Msg.n below 0"). Taking many things away at once
        never brings a count above its limit."""
        s = fllc.check_text("""context T
glossary
  Msg: a message.
    n count, heavy count
  Button: a button of a message.
    message Msg, gone yes/no, weight count
settings
  top 2
commands
  add_msg(id)
  add_button(id, msg, weight)
  drop(button)
  drop_all(msg)
  wake_all(msg)
  add_msg
    apply Unique(Msg)
  add_msg
    then create Msg id with n = 0, heavy = 0  [M1]
  add_button
    apply Unique(Button)
  add_button
    apply Exists(Msg)
  add_button
    refuses count of (Button b: not b.gone) ≥ top as full  [R1]
  add_button
    then create Button id with message = msg, gone = no, weight; msg.n becomes msg.n + 1;
        msg.heavy becomes msg.heavy + weight  [R2]
  drop
    apply Exists(Button)
  drop
    refuses button.gone as gone  [D0]
  drop
    then button.gone becomes yes; button.message.n becomes button.message.n - 1;
        button.message.heavy becomes button.message.heavy - button.weight  [D1]
  drop_all
    apply Exists(Msg)
  drop_all
    then for every Button b with b.message = msg: b.gone becomes yes  [A1]
  wake_all
    apply Exists(Msg)
  wake_all
    then for every Button b with b.message = msg: b.gone becomes no  [W1]
invariants
  I1 functional every Msg m: m.n = count of (Button b: b.message = m and not b.gone)
  I2 functional count of (Button b: not b.gone) ≤ top
  I3 functional every Msg m: m.heavy = sum of b.weight over (Button b: b.message = m and not b.gone)
""")
        got = {}
        for level, code, msg in s.findings:
            if code == 'P3' and level != 'ok':
                got[(msg.split()[0], msg.split(':')[0].split()[-1])] = level
        self.assertEqual(got, {('I1', 'drop_all'): 'error', ('I3', 'drop_all'): 'error', ('I1', 'wake_all'): 'error',
                               ('I2', 'wake_all'): 'error', ('I3', 'wake_all'): 'error'})
        self.assertFalse([f for f in s.findings if f[0] != 'ok' and f[1] not in ('P3', 'M1', 'A1')],)

    def test_a_name_is_given_once_inside_a_count(self):
        s = fllc.check_text(SPEC.format(add=ADD, move=MOVE).replace(
            '  I3 ', '  I4 functional every Msg m: count of (Button b: some Msg m: b.message = m) ≤ 0\n  I3 '))
        self.assertTrue(any(level == 'error' and m.startswith('I4: "m" already names something here') for level, c, m in s.findings),
                        [f for f in s.findings if f[0] == 'error'])

    def test_a_plain_error_stays_an_error(self):
        """an invariant without a count, in a spec that has one with a count, broken in a case with five things"""
        text = SPEC.format(add=ADD, move=MOVE).replace('text text', 'text text, n count').replace(
            'commands\n', 'commands\n  resize(a Msg, b Msg, c Msg, d Msg, e Msg)\n').replace(
            'invariants\n', '  resize\n    refuses not a is known or not b is known or not c is known '
            'or not d is known or not e is known as unknown  [B0]\n'
            '  resize\n    refuses a = b or a = c or a = d or a = e or b = c or b = d or b = e or c = d '
            'or c = e or d = e as same  [B1]\n'
            '  resize\n    then a.n becomes 7  [B2]\ninvariants\n  I5 functional every Msg m: m.n < 5\n')
        got = p3(text.replace('then create Msg id with text', 'then create Msg id with text, n = 0'))
        self.assertEqual(got[('I5', 'resize')][0], 'error', got[('I5', 'resize')])
        self.assertIn('Msg 1.n becomes 7', got[('I5', 'resize')][1])

    def test_rank_does_not_depend_on_the_order_of_the_rules(self):
        """two rules with the same condition, the lower-ranked one first: the invariant holds by the other one alone"""
        low = '\n'.join(ADD.split('\n')[:2]).replace('as full  [R1]', 'as full_too  [R0 technical]')
        for add in (low + '\n  ' + ADD, ADD + '\n  ' + low):
            s = fllc.check_text(SPEC.format(add=add, move=MOVE).replace('I1 functional', 'I1 mandatory')
                                .replace('[R1]', '[R1 mandatory]').replace('[V1]', '[V1 mandatory]'))
            self.assertFalse([f for f in s.findings if f[1] == 'P4'])
            self.assertTrue(any(c == 'P3' and level == 'ok' and m.startswith('I1 is kept by add_button') and 'R1' in m
                                for level, c, m in s.findings))

    def test_nothing_exists_nothing_counts(self):
        """at the start every count and sum is 0 (P0)"""
        s = fllc.check_text(SPEC.format(add=ADD, move=MOVE).replace('  I3 ', '  I2 functional count of (Button b: not b.gone) ≥ 1\n  I3 '))
        self.assertTrue(any(c == 'P0' and level == 'error' and m.startswith('I2 ') for level, c, m in s.findings))
        s = fllc.check_text(SPEC.format(add=ADD, move=MOVE))
        self.assertFalse(any(c == 'P0' and level != 'ok' for level, c, m in s.findings))

    def test_same_text_same_number(self):
        """`≥ top` and `< top` on the same count cover every case, whatever the names are called"""
        text = SPEC.format(add=ADD, move=MOVE).replace('  drop\n    apply Exists(Button)\n', '  drop\n    apply Exists(Button)\n'
            '  drop\n    refuses count of (Button c: c.message = button.message and not c.gone) < top as few  [D0]\n'
            '  drop\n    refuses count of (Button b: b.message = button.message and not b.gone) ≥ top as many  [D9]\n')
        s = fllc.check_text(text)
        self.assertTrue(any(c == 'P1' and level == 'error' and 'drop' in m for level, c, m in s.findings),
                        [f for f in s.findings if f[1] == 'P1'])


if __name__ == '__main__':
    unittest.main()
