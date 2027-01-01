#!/usr/bin/env python3
"""rules.py: the index of all rules and the brief for one task. Run: python3 checker/test_rules.py"""
import glob, os, re, subprocess, sys, tempfile, unittest
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
import fllc, increments, rules
from rulebook import briefs, pinned

HOUSE = """context House
publishes Clerk
glossary
  Clerk is a Person: someone listed in setting clerks.
    p is a Clerk means p in clerks
settings
  clerks [ann]
obligations
  KEEP mandatory behaviour: Nothing a person typed is lost.
  SHIP technical build: Tests use fakes.
"""
SHOP = """context Shop
uses Kernel.Person, House
  House: Clerk
glossary
  Shelf: a place in the shop.
    size count
    s is wide means s.size > wide_from
  Box: a crate on a Shelf.
    shelf Shelf, size count, status open | shut
settings
  wide_from 10, max_size 5
commands
  put(new Box id, known shelf, size) by Clerk
    refuses size > max_size as too_big  [B1]
    requires shelf is wide else narrow  [B2]
    then create Box id with shelf, size, status open  [B3]
  shut(known box) by Clerk
    refuses box.status is shut as already  [C1]
    then box.status becomes shut  [C2]
invariants
  I1 functional every Box b: b.size ≤ max_size
axioms
  X1 functional The label on a Box is Dutch.
"""


def seen_by_the_checker(path):
    """(context, {command: words and limits that the solver's formulas of it look at}), without proving anything"""
    s = fllc.Spec(fllc.read_spec(path), path)
    ch = fllc.Checker(s, light=True)
    ch.run()
    out = {}
    for c, d in ch.cmd_data.items():
        names = set().union(*[ch.reads(x) for _, x, _ in d['rejects']], *[ch.reads(x) for k, x in d['eff'] if k != 'frame'])
        out[c] = {('word', n.split('!')[1]) for n in names if n.startswith(('pre!', 'post!')) and n.count('!') > 1} | \
                 {('limit', n[4:]) for n in names if n.startswith('set!')}
    return s.context, out


class Rules(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.write('house.fll', HOUSE)
        self.write('shop.fll', SHOP)

    def write(self, name, text):
        with open(os.path.join(self.root, name), 'w') as h:
            h.write(text)
        return os.path.join(self.root, name)

    def story(self, body):
        return self.write('s.fli', f'increment S-1 for story "Test", based on {increments.spec_hash(SHOP)}\n  {body}\n')

    def users(self, name):
        db = rules.build(self.root)
        first, then = rules.users(db, rules.named(db, name)[0])
        return {y.name for y in first}, {y.name for y in then}

    def test_what_is_done_to_a_text_that_is_sent_is_part_of_the_face(self):
        """a neighbour that sends the text must know that it is trimmed and cut"""
        from test_notation import SENT
        lines = rules.face(fllc.Spec(SENT), SENT).splitlines()
        self.assertIn('add(id, label trimmed, note cut at 12, size)', lines)
        self.assertIn('name(box, label text trimmed cut at 80, why optional text trimmed, trimmed text, cut count)', lines)

    def test_who_uses(self):
        self.assertEqual(self.users('max_size'), ({'put', 'B1', 'I1'}, set()))
        self.assertEqual(self.users('wide_from'), ({'wide'}, {'put', 'B2'}))       # through the meaning `is wide`
        self.assertEqual(self.users('B1')[0], {'put'})
        self.assertIn('X1', self.users('Box')[0])

    def test_a_taken_word_is_the_owners(self):
        self.assertEqual(self.users('Clerk')[0], {'put', 'shut', 'Shop', 'a clerk'})
        self.assertEqual([x.context for x in rules.named(rules.build(self.root), 'Clerk')], ['House'])

    def test_rule_and_find(self):
        db = rules.build(self.root)
        self.assertIn('Shop.B1 (rule', rules.rule(db, 'Shop.B1'))
        self.assertIn('shop.fll:14', rules.rule(db, 'B1'))
        self.assertIn('refuses size > max_size as too_big', rules.rule(db, 'B1'))
        self.assertIn('Shop.max_size', rules.find(db, 'max size'))
        with self.assertRaises(rules.Ask):
            rules.named(db, 'Nope')

    def test_the_file_gives_the_same_as_the_folder(self):
        f = os.path.join(self.root, 'rules.db')
        for _ in range(2):                                          # a second time over the first
            rules.build(self.root, f)
        self.assertEqual(rules.uses(rules.source(f), 'max_size'), rules.uses(rules.source(self.root), 'max_size'))

    def test_brief_holds_all_that_binds(self):
        text, _ = rules.brief(self.root, 'Shop')
        for part in ('House.KEEP', 'Tests use fakes.', 'Nothing a person typed is lost.', 'p is a Clerk means p in clerks', '`put`: B1, B2, B3',
                     '`shut`: C1, C2', 'I1', 'X1', increments.spec_hash(SHOP)):
            self.assertIn(part, text)

    def test_brief_with_a_neighbour(self):
        self.write('till.fll', SHOP.replace('context Shop', 'context Till'))
        text = rules.brief(self.root, 'Till', others=['Shop'])[0].split('What Shop shows')[1]
        self.assertIn('put(id, shelf, size) by Clerk', text)
        self.assertIn('too_big, narrow', text)
        self.assertNotIn('refuses size', text)                        # how it works inside is not shown

    def test_story(self):
        self.assertIn('touches: `put`.', rules.brief(self.root, 'Shop', [self.story('set setting.wide_from to 20, was 10')])[0])
        self.assertIn('touches: `shut`.', rules.brief(self.root, 'Shop', [self.story('retire C1')])[0])
        gone = rules.brief(self.root, 'Shop', [self.story('retire C1')])[0].split('## Ids to satisfy')[1]
        self.assertIn('- `shut`: C2', gone)
        self.assertNotIn('`put`', gone)

    def test_a_story_that_does_not_fit(self):
        with self.assertRaises((rules.Ask, increments.IncError)):
            rules.brief(self.root, 'Shop', [self.story('set setting.wide_from to 20, was 11')])

    def test_a_spec_with_an_error(self):
        self.write('shop.fll', SHOP.replace('s is wide means s.size', 'is wide means its size'))
        with self.assertRaises(rules.Ask):
            rules.brief(self.root, 'Shop')

    def test_wrong_questions(self):
        def run(*a):
            return subprocess.run([sys.executable, os.path.join(HERE, 'rules.py'), *a], capture_output=True, text=True)
        for args, says in ((('brief', self.root, 'Sho'), 'did you mean Shop?'), (('rule', self.root, 'Nope'), 'nothing is called'),
                           (('uses', self.root + '/shop.fll', 'B1'), 'no index'), ((), 'python3 checker/rules.py')):
            got = run(*args)
            self.assertEqual(got.returncode, 2 if not args else 1)
            self.assertIn(says, got.stderr)
            self.assertNotIn('Traceback', got.stderr)

    def test_the_pinned_copy(self):
        """what an app keeps in its own repo: every rule by id, with what its sentence leaves unsaid"""
        got = rules.pin(self.root, ['Shop'])
        mine = got['contexts']['Shop']['rules']
        self.assertEqual(list(mine), ['B1', 'B2', 'B3', 'C1', 'C2', 'I1', 'X1'])
        self.assertEqual([mine[i]['kind'] for i in ('B1', 'B3', 'I1', 'X1')], ['refusal', 'effect', 'invariant', 'axiom'])
        self.assertEqual(list(got['shared']), ['House.KEEP', 'House.SHIP'])
        self.assertEqual(mine['B1']['with'], {'max_size': '5'})
        self.assertEqual(mine['B2']['with'], {'is wide': 'Shelf is wide means s.size > wide_from', 'wide_from': '10'})
        self.assertNotIn('with', mine['C2'])

    def test_what_changed_since_the_copy(self):
        old = rules.pin(self.root, ['Shop'])
        said = lambda *change: (self.write('shop.fll', SHOP.replace(*change)), [x.split('\n')[0] for x in rules.behind(self.root, old)])[1]
        self.assertEqual(said('', '', 0), [])
        self.assertEqual(said('wide_from 10', 'wide_from 12'), ['Shop.B2 changed'])             # through a meaning
        self.assertEqual(said('max_size 5', 'max_size 6'), ['Shop.B1 changed', 'Shop.I1 changed'])
        self.assertEqual(said('s.size > wide_from', 's.size ≥ wide_from'), ['Shop.B2 changed'])
        self.assertEqual(said('X1 functional', 'X1 mandatory'), ['Shop.X1 changed'])
        self.assertEqual(said('then box.status becomes shut  [C2]', 'then box.status becomes shut  [C9]'),
                         ['Shop.C2 is gone: then box.status becomes shut [C2]', 'Shop.C9 is new: then box.status becomes shut [C9]'])
        self.assertEqual(said('context Shop', '# a remark\ncontext Shop'), [])
        self.write('shop.fll', SHOP)
        self.write('house.fll', HOUSE.replace('is lost', 'is ever lost'))
        self.assertEqual([x.split('\n')[0] for x in rules.behind(self.root, old)], ['House.KEEP changed'])

    def test_the_pinned_copy_from_the_command_line(self):
        def run(*a):
            return subprocess.run([sys.executable, os.path.join(HERE, 'rules.py'), *a], capture_output=True, text=True)
        file = os.path.join(self.root, 'pinned.json')
        self.assertEqual(run('pin', self.root, 'Shop', '-o', file).returncode, 0)
        same = run('behind', self.root, file)
        self.assertEqual((same.returncode, same.stdout), (0, 'nothing changed\n'))
        self.write('shop.fll', SHOP.replace('max_size 5', 'max_size 6'))
        got = run('behind', self.root, file)
        self.assertEqual(got.returncode, 1)
        self.assertIn('was max_size: 5\n  now max_size: 6', got.stdout)
        for text, says in (('{}', 'is not made by'), ('no', 'no JSON')):
            got = run('behind', self.root, self.write('bad.json', text))
            self.assertEqual(got.returncode, 2 if text == 'no' else 1)
            self.assertIn(says, got.stderr)
            self.assertNotIn('Traceback', got.stderr)
        self.assertIn('there is no context Nope', run('pin', self.root, 'Nope').stderr)

    def test_pick_shows_what_the_app_has_and_no_rules(self):
        text = rules.pick(self.root, self.write('story.md', 'A box can be opened again.\n'))
        for part in ('A box can be opened again.', '### shop.fll: Shop', '### house.fll: House', 'Fields: shelf, size, status.',
                     '- put(new Box id, known shelf, size) by Clerk\n', '- shut(known box) by Clerk'):
            self.assertIn(part, text)
        for rule in ('refuses', 'B1', 'I1', 'KEEP'):
            self.assertNotIn(rule, text)

    def test_build_gives_the_picked_files_whole(self):
        story = self.write('story.md', 'A box can be opened again.\n')
        text = rules.build_brief(self.root, story, ['shop.fll'])
        for part in ('A box can be opened again.', 'KEEP', rules.strip(fllc.read_spec(os.path.join(self.root, 'shop.fll'))), 'world.newId()',
                     'refused with `r` when A holds'):
            self.assertIn(part, text)
        self.assertNotIn('context House', text)
        self.assertNotIn('language-v0.4', text)                       # the developer gets no other file, so nothing points to one
        both = rules.build_brief(self.root, story, [self.write('files.txt', '- `shop.fll`\nhouse.fll\n')])
        self.assertIn('context House', both)
        self.assertIn('context Shop', both)
        own = rules.build_brief(self.root, story, ['shop.fll'], self.write('own.md', '# Ours\nWrite Python.'))
        self.assertIn('Write Python.', own)
        self.assertNotIn('world.newId()', own)

    def test_build_never_passes_over_a_file(self):
        story = self.write('story.md', 'A box can be opened again.\n')
        for names, says in ((['shop.fll', 'till.fll'], 'no spec file till.fll; it has: house.fll, shop.fll'), ([], 'rules.py pick'),
                            ([self.write('files.txt', 'shop.fll\nI also looked at the till')], 'no spec file I also'),
                            ([self.write('none.txt', '\n')], 'is empty')):
            with self.assertRaisesRegex(rules.Ask, re.escape(says)):
                rules.build_brief(self.root, story, names)
        with self.assertRaises(rules.Ask):
            rules.pick(self.root, self.write('empty.md', ' \n'))
        self.write('shop.fll', SHOP.replace('s is wide means s.size', 'is wide means its size'))
        with self.assertRaisesRegex(rules.Ask, 'has an error'):
            rules.build_brief(self.root, story, ['shop.fll'])

    def test_an_app_is_its_folder_and_the_spec_beside_it(self):
        os.mkdir(os.path.join(self.root, 'shop'))
        self.write('shop/till.fll', SHOP.replace('context Shop', 'context Till'))
        self.assertEqual(list(rules.app_specs(os.path.join(self.root, 'shop') + '/')), ['shop.fll', 'shop/till.fll'])
        one = os.path.join(self.root, 'shop.fll')
        self.assertIn('context Shop', rules.build_brief(one, self.write('story.md', 'x')))       # one spec: nothing to pick
        with self.assertRaises(rules.Ask):
            rules.app_specs(os.path.join(self.root, 'nope'))

    def test_pick_and_build_from_the_command_line(self):
        def run(*a):
            return subprocess.run([sys.executable, os.path.join(HERE, 'rules.py'), *a], capture_output=True, text=True)
        story, out = self.write('story.md', 'A box can be opened again.\n'), os.path.join(self.root, 'out.md')
        self.assertEqual((run('pick', self.root, story, '-o', out).returncode, os.path.getsize(out) > 500), (0, True))
        self.assertIn('nothing to pick', run('pick', self.root + '/shop.fll', story).stderr)
        self.assertIn('context Shop', run('build', self.root, story, 'shop.fll').stdout)
        got = run('build', self.root, story, 'nope.fll')
        self.assertEqual(got.returncode, 1)
        self.assertIn('no spec file nope.fll', got.stderr)
        self.assertNotIn('Traceback', got.stderr)

    def test_two_specs_with_one_name(self):
        self.write('again.fll', SHOP)
        with self.assertRaises(rules.Ask):
            rules.build(self.root)


class Examples(unittest.TestCase):
    """the example specs: what the index and the briefs miss, against what the checker itself reads"""

    def test_the_index_misses_nothing_a_command_looks_at(self):
        db = rules.build(os.path.join(ROOT, 'examples'))
        with Pool(4) as pool:
            seen = pool.map(seen_by_the_checker, sorted(glob.glob(os.path.join(ROOT, 'examples', '**', '*.fll'), recursive=True)))
        total, missed = 0, []
        for context, cmds in seen:
            for c, need in cmds.items():
                todo, have = [db.execute("select id from item where context = ? and kind = 'command' and name = ?", (context, c)).fetchone()[0]], set()
                while todo:
                    for i, k, n in db.execute('select id, kind, name from link join item on id = dst where src = ?', (todo.pop(),)):
                        if (k, n) not in have:
                            have.add((k, n))
                            todo += [i] if k in ('meaning', 'function') else []
                total += len(need)
                missed += [(context, c, x) for x in need - have]
        self.assertGreater(total, 50)
        self.assertEqual(missed, [])

    def test_every_brief_holds_every_id(self):
        root = os.path.join(ROOT, 'examples')
        read = rules.specs(root)
        keep, briefs.specs = briefs.specs, lambda *a: read             # reading all specs again and again is not what is tested
        self.addCleanup(setattr, briefs, 'specs', keep)
        for _, _, s, _ in read:
            listed = set(re.findall(r'[\w.]+', rules.brief(root, s.context)[0].split('## Ids to satisfy')[1]))
            all_ids = {x['id'] for k in ('rules', 'invariants', 'promises', 'axioms', 'obligations', 'inherited') for x in getattr(s, k)}
            self.assertEqual({i for i in all_ids if '@' not in i} - listed, set(), s.context)

    def test_every_pinned_copy_holds_every_id(self):
        root = os.path.join(ROOT, 'examples')
        read = rules.specs(root)
        keep, pinned.specs = pinned.specs, lambda *a: read
        self.addCleanup(setattr, pinned, 'specs', keep)
        got = rules.pin(root, [s.context for _, _, s, _ in read])
        for _, _, s, _ in read:
            mine = {x['id'] for k in ('rules', 'undone', 'invariants', 'promises', 'axioms', 'obligations') for x in getattr(s, k) if '@' not in x['id'] and not x.get('inherited')}
            self.assertEqual(set(got['contexts'][s.context]['rules']), mine, s.context)
            self.assertLessEqual({x['id'] for x in s.inherited}, set(got['shared']), s.context)


if __name__ == '__main__':
    unittest.main()
