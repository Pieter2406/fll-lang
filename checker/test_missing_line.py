#!/usr/bin/env python3
"""A guarantee that is not proved for want of a second one: `fll check` names that line, and only when it is proved (F19 in self/fll.fll).
Run: python3 test_missing_line.py"""
import os, re, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

LEND = '''context Lend
uses Kernel.Templates

glossary
  Tool: a thing that can be borrowed.
    name text, state in | out
  Loan: a Tool that a Person has for a while.
    tool Tool fixed, who Person fixed, status open | closed

commands
  add_tool(new Tool id, name)
    then create Tool id with name, state in                                  [T1]

  lend(new Loan id, known tool)
    requires tool.state is in else not_in                                    [L1 integrity]
    then create Loan id with tool, who = actor, status open                  [L2]
    then tool.state becomes out                                              [L3]

  bring_back(known loan)
    requires loan.status is open else closed_already                         [B1 integrity]
    then loan.status becomes closed; loan.tool.state becomes in              [B2]

invariants
  I1 integrity no two open Loan a, b: a.tool = b.tool
'''
DESK = '''context Desk
uses Kernel.Templates

glossary
  Room: a room.
    seats count fixed
  Visit: a Room with people in it.
    room Room fixed, planned count, came count, checked yes/no

commands
  add_room(new Room id, seats)
    then create Room id with seats                                           [A1]

  plan(new Visit id, known room, planned)
    requires planned ≤ room.seats else too_many                              [P1]
    then create Visit id with room, planned, came = 0, checked = no          [P2]

  arrive(known visit)
    requires visit.came < visit.planned else full                            [R1]
    then visit.came becomes visit.came + 1; visit.checked becomes yes        [R2]

invariants
  I1 functional every Visit v: v.came ≤ v.room.seats
'''


class Missing(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def check(self, text, tool='plainly.py'):
        with open(os.path.join(self.dir.name, 'app.fll'), 'w', encoding='utf-8') as f:
            f.write(text)
        r = subprocess.run([sys.executable, os.path.join(HERE, tool), 'app.fll'], capture_output=True, text=True, cwd=self.dir.name)
        self.assertEqual(r.stderr, '')
        return r.returncode, r.stdout

    def named(self, out):
        """the line that the report gives"""
        return re.search(r'^ +(I\d+ \w+ (?:every|no) .*)$', out.split('What to do:')[1], re.M).group(1)

    def heals(self, text):
        """what is named, put in the spec as it stands there, and nothing is left to mend"""
        code, out = self.check(text)
        self.assertEqual(code, 1)
        self.assertIn('can never come about', out)
        line = self.named(out)
        code, after = self.check(text + '  ' + line + '\n')
        self.assertEqual(code, 0, after)
        return out, line

    def test_the_line_is_named_and_it_is_right(self):
        out, line = self.heals(LEND)
        self.assertRegex(line, r'^I2 integrity every open Loan \w: \w\.tool\.state is (out|not in)$')
        self.assertIn('With that line I1 is proved', out)
        self.assertNotIn('let lend refuse', out)                    # the advice that adds a rule nobody needs

    def test_numbers(self):
        _, line = self.heals(DESK)
        self.assertRegex(line, r'^I2 functional every Visit \w: \w\.planned ≤ \w\.room\.seats$')

    def test_a_real_mistake_gets_no_line(self):
        """here a tool can be lent twice: nothing may say that the case never comes about"""
        code, out = self.check(LEND.replace('    then tool.state becomes out                                              [L3]\n', '').replace('; loan.tool.state becomes in', ''))
        self.assertEqual(code, 1)
        self.assertIn('I1 can be broken by lend', out)
        self.assertNotIn('can never come about', out)
        self.assertIn('let lend refuse this case', out)

    def test_what_is_not_known_is_said(self):
        """here it takes more steps than are tried (test_lives.py: with fewer they are found)"""
        text = LEND.replace('status open | closed\n', 'status open | closed, renewals count\n').replace('status open      ', 'status open, renewals = 0')
        code, out = self.check(text.replace('invariants\n', '  renew(known loan)\n    then loan.renewals becomes loan.renewals + 1  [N1]\n\ninvariants\n') + '  I2 functional every Loan l: l.renewals ≤ 20\n  I3 integrity every open Loan l: l.tool.state is out\n')
        self.assertIn('I2 can be broken by renew', out)
        self.assertIn('No steps that lead to it were found', ' '.join(out.split()))
        self.assertRegex(' '.join(out.split()), r'[Cc]an what stood there before never come about\? Then say what always holds')

    def test_nothing_is_said_of_what_no_action_makes(self):
        """every action keeps `every Guest g: g.vip`, for none makes a guest. That does not make it true"""
        for guest in ('Guest is a Person: whoever comes.', 'Guest: a party.'):
            code, out = self.check('context Bar\nuses Kernel.Templates\n\nglossary\n  ' + guest + '\n    seats count, vip yes/no\n  Order: an order.\n    guest Guest fixed, n count fixed\n\ncommands\n'
                                   '  order(new Order id, known guest, n)\n    requires n ≤ 5 else many  [R1]\n    then create Order id with guest, n  [R2]\n\n'
                                   'invariants\n  I1 functional every Order o: o.n ≤ o.guest.seats or o.guest.vip\n')
            self.assertIn('I1 can be broken by order', out)
            self.assertNotIn('Add this line', out)
            self.assertNotIn('can never come about', out)

    def test_it_leans_on_no_guarantee_that_is_broken(self):
        """I3 only stays true while I2 does, and `wear` breaks I2: then nothing is sure before that is mended"""
        text = LEND.replace('state in | out', 'state in | out, spare yes/no').replace('with name, state in  ', 'with name, state in, spare = yes  ').replace(
            'invariants\n', '  wear(known tool)\n    then tool.spare becomes no  [W1]\n\n  mend(known tool)\n    then when not tool.spare, tool.state becomes in  [W2]\n\ninvariants\n')
        code, out = self.check(text + '  I2 integrity every Tool t: t.spare\n')
        self.assertIn('I2 can be broken by wear', out)
        self.assertNotIn('never come about, but', out)
        if 'Add this line' in out:
            self.assertIn('mend the other things first', out)
        self.assertNotIn('Add this line', self.check(text)[1])                      # without I2 at all the line is not true

    def test_the_rules_that_must_weigh_more_are_named(self):
        out = self.check(LEND.replace('[L1 integrity]', '[L1]').replace('[B1 integrity]', '[B1]'))[1]
        self.assertRegex(' '.join(out.split()), r'[Gg]ive (B1 and L1|L1 and B1) the rank integrity too')

    def test_the_id_is_free(self):
        self.assertTrue(self.heals(LEND.replace('  I1 integrity no', '  I1 integrity no').replace('[T1]', '[I2]'))[1].startswith('I3 '))

    def test_what_another_spec_can_change_is_no_reason(self):
        """a tool of another spec can come back by itself at any moment, so no line about its state may be given"""
        with open(os.path.join(self.dir.name, 'shed.fll'), 'w', encoding='utf-8') as f:
            f.write('context Shed\npublishes Tool(state)\n\nglossary\n  Tool: a thing.\n    state in | out\n\ncommands\n  add_tool(new Tool id)\n    then create Tool id with state in  [T1]\n'
                    '  take(known tool)\n    then tool.state becomes out  [T2]\n')
        code, out = self.check(LEND[:LEND.index('  Tool: a')].replace('uses Kernel.Templates', 'uses Kernel.Templates\n  Shed: Tool') + LEND[LEND.index('  Loan: a'):LEND.index('  add_tool')]
                               + LEND[LEND.index('  lend('):].replace('    then tool.state becomes out                                              [L3]\n', '').replace('; loan.tool.state becomes in', ''))
        self.assertIn('I1 can be broken by lend', out)
        self.assertNotIn('With that line', out)

    def test_one_line_for_two_guarantees_weighs_as_the_heaviest(self):
        code, out = self.check(LEND + '  I2 business no two open Loan a, b: a.tool = b.tool and a.who = b.who\n')
        self.assertEqual(set(re.findall(r'I3 (\w+) every', out)), {'integrity'})

    def test_the_list_of_proofs_has_it_too(self):
        self.assertIn('every open Loan', self.check(LEND, 'fllc.py')[1])


if __name__ == '__main__':
    unittest.main()
