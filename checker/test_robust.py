#!/usr/bin/env python3
"""Whatever a spec says, the checker answers with findings or one clear error, never with a crash; and it reads what is
written (a `#` in a text, a wrapped definition, a condition as a yes/no value). Run: python3 test_robust.py (half a minute)"""
import multiprocessing, os, random, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, reader

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
WORDS = ['none', 'is', 'not', 'and', 'or', '(', ')', '=', '≠', '.', 'every', 'some', 'when', ',', ':', 'optional', 'tree',
         'fixed', 'count', 'text', '"x"', '#', 'about', '3', 'known', 'given', 'in', 'create', 'with', 'then', 'refuses', 'requires', 'else', 'as', 'if', 'unless', 'becomes', '[R9]', 'apply',
         'new', 'period', 'yes', 'no', '-', '÷', '0']


def damage(text, rnd):
    """one small accident: a word lost, added, replaced or swapped, or a line twice"""
    lines = text.split('\n')
    k = rnd.randrange(len(lines))
    toks = re.findall(r'\s+|[^\s]+', lines[k])
    if not toks:
        return text
    i, op = rnd.randrange(len(toks)), rnd.randrange(5)
    if op == 0:
        del toks[i]
    elif op == 1:
        toks.insert(i, rnd.choice(WORDS) + ' ')
    elif op == 2:
        toks[i] = rnd.choice(WORDS)
    elif op == 3:
        j = rnd.randrange(len(toks)); toks[i], toks[j] = toks[j], toks[i]
    else:
        lines.insert(k, lines[k])
        return '\n'.join(lines)
    lines[k] = ''.join(toks)
    return '\n'.join(lines)


def crashes(job):
    path, seed, n, light = job
    text, rnd, out = open(path).read(), random.Random(seed), []
    for _ in range(n):
        t = damage(text, rnd)
        try:
            fllc.check_text(t, light=light, path=path)
        except fllc.SpecError:
            pass
        except Exception as e:                                # anything else is a fault in the checker
            out.append(f'{type(e).__name__}: {e}'[:120])
    return out


H = """context T
glossary
  Person: a person.
  Piece: a piece
    of a puzzle.
    kind x | y, on yes/no, boss optional Person, note text
commands
"""
EX = '  t\n    apply Exists(Piece)\n'


def errors(text):
    return [(c, m) for lv, c, m in fllc.check_text(text).findings if lv == 'error']


class Robust(unittest.TestCase):
    def test_damaged_specs_never_crash_the_checker(self):
        specs = ['examples/leave.fll', 'examples/room-booking.fll', 'examples/screen-parts.fll', 'examples/pantry.fll',
                 'examples/two-files/loans.fll', 'self/explorer.fll', 'self/fll.fll', 'loop/rooms/specs/5.fll']
        jobs = [(os.path.join(ROOT, p), n, 40, True) for n, p in enumerate(specs)]
        jobs += [(os.path.join(ROOT, 'examples/docking.fll'), 99, 12, False)]          # and with its proofs
        with multiprocessing.Pool() as pool:
            found = [c for cs in pool.map(crashes, jobs) for c in cs]
        self.assertEqual(found, [])

    def test_a_definition_wraps_and_ends_with_a_full_stop(self):
        spec = fllc.Spec(H)
        self.assertEqual(sorted(spec.records['Piece']['fields']), ['boss', 'kind', 'note', 'on'])
        self.assertTrue(spec.terms['Piece']['def'].endswith('of a puzzle.'))
        lost = fllc.Spec(H.replace('of a puzzle.', 'of a puzzle'))          # else the fields would be read as its words
        self.assertEqual([c for lv, c, m in lost.findings if lv == 'error'], ['SY'])

    def test_a_hash_inside_a_text_is_no_comment(self):
        self.assertEqual(fllc.uncomment('    then p.note becomes "a # b"  [R1]   # why'), '    then p.note becomes "a # b"  [R1]')
        self.assertEqual(fllc.uncomment('  Screen: a 27" display.   # the big one'), '  Screen: a 27" display.')
        self.assertEqual(errors(H + '  t(piece)\n' + EX + '  t\n    then piece.note becomes "a # b"  [R2]   # why\n'), [])

    def test_a_yes_no_field_takes_a_condition(self):
        text = H + '  t(piece, a yes/no, b yes/no)\n' + EX + '  t\n    then piece.on becomes (a and not b)  [R2]\ninvariants\n  I1 functional every Piece p: p.on or p.kind is x or p.kind is y\n'
        self.assertEqual(errors(text), [])
        self.assertEqual([c for c, _ in errors(text.replace('piece.on becomes (a and not b)', 'piece.note becomes (a and not b)'))], ['T4'])
        # without brackets `and` could be meant to start a second effect: that stays an error
        self.assertEqual([c for c, _ in errors(text.replace('piece.on becomes (a and not b)', 'piece.on becomes a and piece.kind = x'))], ['SY'])

    def test_a_person_is_known_when_there_is_one(self):
        ch = fllc.check_text(H + '  t(piece)\n' + EX + '  t\n    then piece.on becomes yes  [R2]\n', keep=True, light=True)[1]
        import z3
        for cond, same in (('piece.boss is known', 'piece.boss is not none'), ('actor is known', '1 = 1')):
            a, b = ch.E('t').cond(reader.cond(cond)), ch.E('t').cond(reader.cond(same))
            s = z3.Solver(); s.add(a != b)
            self.assertEqual(s.check(), z3.unsat, cond)

    def test_about_is_a_list_of_names_or_plain_words(self):
        ax = '  t(piece)\n' + EX + '  t\n    then piece.on becomes yes  [R2]\naxioms\n'
        spec = fllc.check_text(H + ax + '  X1 business It says nothing about money or people.\n  X2 business Pieces stay about Piece\n')
        self.assertEqual([a['about'] for a in spec.axioms], [None, ['Piece']])
        self.assertEqual([c for c, _ in errors(H + ax + '  X3 business Kept about Peice\n')], ['W2'])
        self.assertEqual([c for c, _ in errors(H + ax + '  X4 business Kept about Piece, the Room\n')], ['W2'])
        last = fllc.check_text(H + ax + '  X5 business It talks about rooms, kept about Piece\n')
        self.assertEqual(last.axioms[0]['about'], ['Piece'])

    def test_small_slips_give_a_clear_error(self):
        t = '  t(piece)\n' + EX
        for bad in ('  t\n    then create Piece piece with kind x, -  [R2]\n',
                    '  t\n    refuses -piece.note = 3 as no  [R2]\n'):
            try:
                found = errors(H + t + bad)
            except fllc.SpecError as e:
                found = [('ERROR', str(e))]
            self.assertTrue(found, bad)

    def test_making_a_thing_the_glossary_does_not_know_is_an_error(self):
        # and no crash, also when an input of the command is a field of another thing
        found = errors(H + '  t(piece, kind)\n' + EX + '  t\n    then create Lesson new with kind x  [R2]\n')
        self.assertTrue(any('Lesson' in m for c, m in found), found)

    def test_a_used_context_is_found_near_the_spec(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('app.fll', 'context App\n'), ('app/part.fll', 'context Part\n'), ('shared/rules.fll', 'context Rules\n')):
                os.makedirs(os.path.dirname(os.path.join(d, name)), exist_ok=True)
                open(os.path.join(d, name), 'w').write(text)
            for near in ('app.fll', 'app/part.fll'):               # a folder below, and a sibling folder
                found = fllc.find_context('Rules', os.path.join(d, near))
                self.assertEqual(os.path.basename(found or ''), 'rules.fll', near)
            self.assertIsNone(fllc.find_context('Nowhere', os.path.join(d, 'app.fll')))


if __name__ == '__main__':
    unittest.main()
