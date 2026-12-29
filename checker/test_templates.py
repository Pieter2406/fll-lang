#!/usr/bin/env python3
"""Tests for the rule templates read from kernel/templates.fll. Run: python3 test_templates.py"""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc
from core import spec as model

SPEC = """context T
glossary
  Room: a room.
    name text
commands
  add_room(id, name)
  rename(room, name)
  add_room
    apply Unique(Room)
  add_room
    then create Room id with name; emits room.added(id)  [R1]
  rename
    apply Exists(Room)
  rename
    then room.name becomes name; emits room.renamed(room)  [R2]
"""

class Templates(unittest.TestCase):
    def test_loaded_from_fll(self):
        t = model.TEMPLATES
        self.assertEqual(set(t), {('Unique', 'Thing'), ('Exists', 'Thing'), ('Exists', 'input')})
        self.assertEqual(t[('Unique', 'Thing')], {'rank': 'mandatory', 'reason': 'duplicate_{thing}', 'cond': 'id is known'})

    def test_expanded_into_plain_rules(self):
        spec = fllc.check_text(SPEC)
        r = {x['id']: x for x in spec.rules}
        self.assertEqual(r['Unique(Room)@add_room']['reason'], 'duplicate_room')
        self.assertEqual(r['Exists(Room)@rename']['cond'], 'room is not known')
        self.assertFalse([f for f in spec.findings if f[0] == 'error'])

    def test_unknown_template(self):
        spec = fllc.check_text(SPEC.replace('    apply Exists(Room)\n', '    apply Missing(Room)\n', 1))
        self.assertTrue(any(c == 'S2' and 'no template Missing(Thing)' in m for _, c, m in spec.findings))

    def test_bad_template_line(self):
        with tempfile.NamedTemporaryFile('w', suffix='.fll', delete=False) as f:
            f.write('context Kernel.Templates\ntemplates\n  Unique(Thing) rejects x\n')
        with self.assertRaises(fllc.SpecError):
            model.load_templates(f.name)
        os.unlink(f.name)

    def test_a_new_template_is_just_a_line(self):
        with tempfile.NamedTemporaryFile('w', suffix='.fll', delete=False) as f:
            f.write(open(os.path.join(os.path.dirname(__file__), '..', 'kernel', 'templates.fll')).read() +
                    '  Named(Thing) on command: business rejects unnamed_{thing} when name is empty\n')
        saved = model.TEMPLATES
        try:
            model.TEMPLATES = model.load_templates(f.name)
            spec = fllc.check_text(SPEC.replace('  rename\n    apply Exists(Room)\n',
                                                '  rename\n    apply Exists(Room)\n  rename\n    apply Named(Room)\n'))
            r = {x['id']: x for x in spec.rules}
            self.assertEqual((r['Named(Room)@rename']['rank'], r['Named(Room)@rename']['reason']), ('business', 'unnamed_room'))
            self.assertFalse([x for x in spec.findings if x[0] == 'error'])
        finally:
            model.TEMPLATES = saved
            os.unlink(f.name)

if __name__ == '__main__':
    unittest.main()
