#!/usr/bin/env python3
"""Words of another context: `uses House: Contact` and `publishes Contact(name)`. Run: python3 checker/test_words.py"""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import examples, fllc, increments, same, story
from diffs import independence

HOUSE = """context House
publishes Owner, Contact(name, code)

glossary
  Owner is a Person: someone listed in setting owners.   # the household
    p is an Owner means p in owners
  Contact: somebody we know,
    of the house.
    name text, code text fixed, archived yes/no
    c is archived means c.archived
    c is nameless means c.name is empty
    known by(c) means c.name = "x"

settings
  owners [olga], most_letters 3

commands
  add(new Contact id, name, code) by Owner
    then create Contact id with name, code, archived = no  [A1]
  hide(known contact) by Owner
    then contact.archived becomes yes  [A2]
"""

LETTERS = """context Letters
uses Kernel.Person
  House: Owner, Contact

glossary
  Letter: a letter to a contact.
    whom Contact fixed, code text fixed, status draft | sent

commands
  write(new Letter id, known contact) by Owner
    requires contact is not nameless else no_name  [B1]
    then create Letter id with whom = contact, code = contact.code, status draft  [B2]
  send(known letter) by Owner
    requires actor is an Owner else not_yours  [B0]
    requires letter.status is draft else already_sent  [B3]
    then letter.status becomes sent  [B4]

invariants
  I1 mandatory every Letter l: l.code = l.whom.code
"""


class Words(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.at = lambda f: os.path.join(self.tmp.name, f)
        for d in ('a', 'b'):
            os.mkdir(self.at(d))
        self.write(HOUSE.replace('    known by(c) means c.name = "x"\n', ''), 'a/house.fll')
        self.path = self.write(LETTERS, 'b/letters.fll')

    def write(self, text, f):
        with open(self.at(f), 'w') as h:
            h.write(text)
        return self.at(f)

    def house(self, old, new):
        with open(self.at('a/house.fll')) as f:
            text = f.read()
        self.assertIn(old, text)
        self.write(text.replace(old, new), 'a/house.fll')

    def found(self, old='', new='', level='error'):
        self.assertIn(old, LETTERS)
        s = fllc.check_text(LETTERS.replace(old, new, 1) if old else LETTERS, path=self.path)
        return [f'{c} {m}' for lv, c, m in s.findings if lv == level]

    def refused(self, says, old='', new=''):
        got = self.found(old, new)
        self.assertTrue(any(says in m for m in got), got)

    def test_the_words_come_along(self):
        s = fllc.check_text(LETTERS, path=self.path)
        self.assertEqual([f for f in s.findings if f[0] in ('error', 'warn')], [])
        self.assertEqual(s.uses, ['Kernel.Person', 'House'])
        self.assertEqual(list(s.terms), ['Owner', 'Contact', 'Letter'])
        self.assertEqual(s.terms['Contact']['def'], 'somebody we know, of the house.')
        self.assertEqual(list(s.terms['Contact']['fields']), ['name', 'code'])      # archived is not published
        self.assertEqual(s.list_settings, {'owners'})                               # and no setting that nothing here needs
        self.assertTrue(any(c == 'P3' and lv == 'ok' and m.startswith('I1 ') for lv, c, m in s.findings))
        self.assertTrue(any('"c is archived"' in m for m in self.found(level='info')))

    def test_written_out_it_stands_alone(self):
        text = fllc.read_spec(self.path)
        self.assertEqual(fllc.link(text, self.path), text)
        a, b = fllc.Spec(LETTERS, self.path), fllc.Spec(text)
        self.assertEqual((a.terms, a.rules, a.commands, a.list_settings, a.preds), (b.terms, b.rules, b.commands, b.list_settings, b.preds))
        plain = LETTERS.replace('\n  House: Owner, Contact', '')
        self.assertEqual(fllc.link(plain, self.path), plain)                         # nothing taken: not a letter changes

    def test_words_on_several_lines(self):
        text = LETTERS.replace('House: Owner, Contact', 'House: Owner   # signs (A-1)\n  House: Contact')
        self.assertEqual(fllc.Spec(text, self.path).terms, fllc.Spec(LETTERS, self.path).terms)
        self.assertIn('    published by House  # signs (A-1)\n    p is an Owner', fllc.link(text, self.path))

    def test_who_is_an_owner_is_checked(self):
        w = [e['about'] for e in examples.propose(fllc.read_spec(self.path), only=['send'])]
        self.assertTrue(any('not_yours' in x for x in w), w)

    def test_a_context_that_is_not_there(self):
        self.refused('L2 uses Hous, but there is no spec', 'House:', 'Hous:')
        self.refused('L1 uses Kernel.Persn, but there is no spec', 'Kernel.Person', 'Kernel.Persn')
        self.refused('L1 uses Barn, but there is no spec', 'Kernel.Person', 'Kernel.Person, Barn')
        s = fllc.Spec(LETTERS.replace('Kernel.Person', 'Kernel.Persn').replace('\n  House: Owner, Contact', ''))
        self.assertTrue(any(c == 'L1' for _, c, _ in s.findings))                     # the kernel has its place, whatever the path

    def test_a_word_that_is_not_published(self):
        self.refused('House does not publish Guest (it publishes Owner, Contact)', 'Owner, Contact', 'Owner, Contact, Guest')
        self.house('publishes Owner, Contact(name, code)\n', '')
        self.refused('House does not publish Owner (it publishes nothing)')

    def test_a_field_that_is_not_published(self):
        got = self.found('contact is not nameless', 'contact.archived is no')
        self.assertTrue(got and all('archived' in m for m in got), got)

    def test_a_clash(self):
        self.refused('Contact is a word of House and of this context', '  Letter: a', '  Contact: mine.\n    size count\n  Letter: a')
        self.refused('setting owners comes with the words of House', 'commands\n', 'settings\n  owners [x]\n\ncommands\n')
        self.refused('"is nameless" comes with House.Contact', 'draft | sent\n', 'draft | sent\n    l is nameless means l.status is draft\n')

    def test_only_the_owner_makes_and_changes_it(self):
        self.refused('only that context makes or changes one', 'letter.status becomes sent', 'letter.status becomes sent; letter.whom.name becomes "x"')
        self.refused('only that context makes or changes one', 'with whom = contact, code = contact.code, status draft',
                     'with whom = contact, code = contact.code, status draft; create Contact new with name = "x", code = "y"')

    def test_no_invariant_on_what_another_context_may_change(self):
        self.refused('L5 I1 reads Contact.name', 'l.code = l.whom.code', 'l.whom.name is not empty or l.status is draft or l.status is sent')
        self.refused('L5 I1 speaks of every or some Contact', 'every Letter l: l.code = l.whom.code', 'every Contact c: c.code = c.code or c.code is empty')

    def test_what_can_be_published(self):
        def said(old, new):
            s = fllc.check_text(HOUSE.replace('    known by(c) means c.name = "x"\n', '').replace(old, new), path=self.at('a/house.fll'))
            return [m for lv, c, m in s.findings if c == 'L4']
        self.assertEqual(said('x', 'x'), [])
        self.assertIn('which is not a word', said('Owner, Contact(', 'Guest, Contact(')[0])
        self.assertIn('has no field size', said('(name, code)', '(name, size)')[0])
        chain = fllc.Spec(LETTERS.replace('context Letters', 'context Letters\npublishes Contact'), self.path)
        self.assertTrue(any(c == 'L4' and 'is a word of House' in m for _, c, m in chain.findings))

    def test_a_field_that_holds_a_thing(self):
        self.house('Contact(name, code)', 'Contact(name, code, town), Town')
        self.house('archived yes/no', 'archived yes/no, town Town')
        self.house('  Contact: somebody', '  Town: a place.\n    zip text\n  Contact: somebody')
        self.refused('Contact.town is about a Town: take that word too, "House: Owner, Contact, Town"')
        self.assertEqual(self.found('Owner, Contact', 'Owner,\n    Contact, Town'), [])

    def test_a_word_of_two_words(self):
        self.house('publishes Owner, ', 'publishes Owner, Post Box(street), ')
        self.house('  Contact: somebody', '  Post Box: a box.\n    street text\n  Contact: somebody')
        s = fllc.check_text(LETTERS.replace('Owner, Contact', 'Owner, Contact, Post Box').replace('status draft | sent', 'status draft | sent, box Post Box'), path=self.path)
        self.assertEqual([m for lv, _, m in s.findings if lv == 'error'], [])
        self.assertIn('PostBox', s.records)

    def test_the_tools_read_the_words_too(self):
        inc = self.write(f'increment I based on {increments.spec_hash(LETTERS)}\n'
                         '  add rule to send: requires letter.whom.code is not empty else no_code  [B5]\n', 'b/x.fli')
        old, new, path, _ = story.versions([self.path, inc])
        self.assertIn('published by House', old)
        self.assertIn('no_code', new)
        self.assertEqual(same.compare(old, old, path)[0], 0)
        got = subprocess.run([sys.executable, os.path.join(HERE, 'same.py'), self.path, self.path], capture_output=True, text=True)
        self.assertEqual(got.returncode, 0, got.stdout + got.stderr)

    def test_to_take_a_word_is_no_other_behaviour(self):
        own = fllc.read_spec(self.path).replace(', House', '').replace('    published by House\n', '')
        new = fllc.read_spec(self.path)
        code, lines = same.compare(own.replace('    published by House', ''), new, self.path)
        self.assertNotEqual(code, 1, lines)
        self.write(HOUSE.replace('    known by(c) means c.name = "x"\n', '') + '\nobligations\n  H1 functional behaviour: keep letters.\n', 'a/house.fll')
        same.KEPT.clear()
        code, lines = same.compare(own, new, self.path)
        self.assertTrue(code == 1 and any('`uses` differs' in l for l in lines), lines)      # now it hands down a duty

    def test_no_simulation_of_a_thing_that_nothing_here_makes(self):
        sys.path.insert(0, os.path.join(HERE, '..', 'quint'))
        import fll2qnt
        text = fllc.read_spec(self.path)
        with self.assertRaisesRegex(fllc.SpecError, 'Contact is a thing of House'):
            fll2qnt.Model(fllc.Spec(text))

    def test_an_increment_keeps_the_section(self):
        doc = increments.Doc(LETTERS)
        self.assertEqual(doc.text(), LETTERS)
        self.assertEqual(increments.Doc(HOUSE).text(), HOUSE)

    def test_a_judgment_rests_on_the_words_it_was_given(self):
        text = LETTERS + '\naxioms\n  X1 business a letter is polite.  about Contact\n'
        path = self.write(text, 'b/letters.fll')
        with open(self.at('b/letters.verdicts.json'), 'w') as f:
            json.dump([{'axiom': 'X1', 'answer': 'satisfied', 'citations': ['B1']}], f)
        led = increments.pin_verdicts(path)
        self.assertEqual(set(led[0]['pins']), {'X1', 'Contact', 'B1'})
        holds = lambda: increments.fact_current(led[0], increments.spec_doc_of(increments.check_text_raw(text, path)[0]))
        self.assertTrue(holds())
        independence._MEMO.clear()
        self.house('somebody we know', 'somebody we met once')
        self.assertFalse(holds())


class Kernel(unittest.TestCase):
    def test_every_kernel_context_that_a_spec_names_is_there(self):
        for f in ('person', 'time', 'belgium', 'templates'):
            path = os.path.join(HERE, '..', 'kernel', f + '.fll')
            name = 'Kernel.' + f.capitalize()
            self.assertEqual(os.path.realpath(fllc.find_context(name, None)), os.path.realpath(path))


if __name__ == '__main__':
    unittest.main()
