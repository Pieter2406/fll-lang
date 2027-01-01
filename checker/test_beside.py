#!/usr/bin/env python3
"""What stands beside the specs: relations, facts of an app, who handles a shared rule; and the files among many that fit a story. Run: python3 checker/test_beside.py"""
import json, os, re, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import increments, rules
from rulebook import beside, briefs, relations
from test_rules import HOUSE, SHOP

TILL = SHOP.replace('context Shop', 'context Till').replace('put(', 'pay(')
RELATION = {'from': 'put', 'kind': 'reacts to', 'to': 'Till.pay', 'why': 'a paid box goes on the shelf'}


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        for name, text in (('house.fll', HOUSE), ('shop.fll', SHOP), ('till.fll', TILL)):
            self.write(name, text)

    def write(self, name, what):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as h:
            h.write(what if isinstance(what, str) else json.dumps(what))
        return path

    def run_it(self, *a):
        got = subprocess.run([sys.executable, os.path.join(HERE, 'rules.py'), *a], capture_output=True, text=True)
        self.assertNotIn('Traceback', got.stderr)
        return got


class Relations(Case):
    def wrong(self, **parts):
        self.write('shop.meta.json', parts)
        db = rules.build(self.root)
        self.addCleanup(db.close)
        return [says for _, says in relations.wrong(db)]

    def test_both_ends_see_it(self):
        self.assertEqual(self.wrong(relations=[RELATION]), [])
        there = rules.uses(rules.source(self.root), 'Shop.put')
        self.assertIn('reacts to Till.pay (command)', there)
        self.assertIn('a paid box goes on the shelf', there)
        self.assertIn('is set off by Shop.put (command)', rules.uses(rules.source(self.root), 'Till.pay'))

    def test_an_end_that_is_gone_is_wrong(self):
        for change, says in (({'from': 'sell'}, 'there is no sell in Shop'), ({'to': 'Till.sell'}, 'there is no Till.sell'), ({'to': 'pay'}, 'write it as Context.name'),
                             ({'to': 'Shop.put'}, 'itself')):
            got = self.wrong(relations=[{**RELATION, **change}])
            self.assertEqual(len(got), 1)
            self.assertIn(says, got[0])

    def test_a_word_that_nobody_reads_is_wrong(self):
        for parts, says in (({'relation': []}, '"relation" means nothing'), ({'relations': {}}, 'must be a list'), ({'relations': [{**RELATION, 'kind': 'likes'}]}, 'no kind of relation'),
                            ({'relations': [{**RELATION, 'becuase': 'x'}]}, '"becuase"'), ({'relations': [{'from': 'put'}]}, 'a relation is'),
                            ({'app': {'website': 'yes'}}, 'true or false'), ({'app': {'not a website': True}}, '"a website": false'),
                            ({'relations': [{**RELATION, 'kind': 'leaves open'}]}, 'only an article of a law')):
            self.assertIn(says, ' '.join(self.wrong(**parts)))
        self.write('shop.meta.json', '{"app": {"a": true, "a": false}}')
        self.assertIn('"a" stands there twice', relations.wrong(rules.build(self.root))[0][1])
        self.write('shop.meta.json', '{')
        self.assertIn('no JSON', relations.wrong(rules.build(self.root))[0][1])

    def test_a_file_beside_nothing_is_wrong(self):
        self.write('shpo.meta.json', {'relations': []})
        self.assertIn('no shpo.fll', relations.wrong(rules.build(self.root))[0][1])

    def test_from_the_command_line(self):
        self.write('shop.meta.json', {'relations': [RELATION]})
        got = self.run_it('relations', self.root)
        self.assertEqual((got.returncode, got.stdout), (0, '✓ 1 relations are right: 1 reacts to\n'))
        self.write('till.fll', TILL.replace('pay(', 'pays('))
        got = self.run_it('relations', self.root)
        self.assertEqual(got.returncode, 1)
        self.assertIn('✗ shop.meta.json: put reacts to Till.pay: there is no Till.pay', got.stdout)

    def test_a_builder_sees_what_belongs_to_the_rules(self):
        """both ways, from the files that were picked; and for a story in FLL only what belongs to the rules that it changes"""
        self.write('shop.meta.json', {'relations': [RELATION, {'from': 'C1', 'kind': 'exception to', 'to': 'Till.B1'}]})
        story = self.write('story.md', 'A box can be opened again.\n')
        text = rules.build_brief(self.root, story, ['shop.fll'])
        self.assertIn('Shop.put reacts to Till.pay, because a paid box goes on the shelf: `pay(new Box id, known shelf, size) by Clerk`', text)
        self.assertIn('Shop.C1 exception to Till.B1: `refuses size > max_size as too_big [B1]`', text)
        self.assertIn('Till.pay is set off by Shop.put', rules.build_brief(self.root, story, ['till.fll']))
        self.assertNotIn('Related rules', rules.build_brief(self.root, story, ['house.fll']))
        fli = self.write('s.fli', f'increment S-1 for story "T", based on {increments.spec_hash(SHOP)}\n  retire C1\n')
        brief = rules.brief(self.root, 'Shop', [fli])[0]
        self.assertIn('Shop.C1 exception to', brief)
        self.assertNotIn('Shop.put reacts to', brief)

    def test_what_looks_like_a_relation(self):
        self.write('shop.fll', SHOP.replace('context Shop', 'context Shop\n# what is paid (till.fll) comes here'))
        self.assertIn('Shop names Till', self.run_it('relations', self.root, '--missing').stdout)
        self.write('shop.meta.json', {'relations': [RELATION]})
        self.assertIn('nothing that looks like', self.run_it('relations', self.root, '--missing').stdout)


class Shared(Case):
    def groups(self, path='shop.fll'):
        from rulebook.reading import specs
        s = next(s for _, f, s, _ in specs(self.root) if f.endswith(path))
        return {k: [(o['id'], why) for o, why in v] for k, v in beside.sorted_out(os.path.join(self.root, path), s.inherited).items() if v}

    def test_without_labels_all_go_along(self):
        self.assertEqual(self.groups(), {'builder': [('House.KEEP', []), ('House.SHIP', [])]})

    def test_who_handles_it_and_when_it_applies(self):
        self.write('house.meta.json', {'shared': {'KEEP': {'when': ['website', 'not read only']}, 'SHIP': {'by': 'release check'}}})
        self.assertEqual(self.groups(), {'builder': [('House.KEEP', ['website', 'read only'])], 'release check': [('House.SHIP', [])]})
        self.write('shop.meta.json', {'app': {'website': True, 'read only': True}})
        self.assertEqual(self.groups()['does not apply'], [('House.KEEP', ['not read only'])])
        self.write('shop.meta.json', {'app': {'website': True, 'read only': False}})
        self.assertEqual(self.groups()['builder'], [('House.KEEP', [])])

    def test_the_facts_of_an_app_of_several_specs(self):
        """shop.meta.json is for shop.fll and for all in shop/; what stands nearer wins"""
        self.write('shop/back.fll', SHOP.replace('context Shop', 'context Shop.Back'))
        self.write('shop.meta.json', {'app': {'website': True, 'read only': True}})
        self.write('shop/back.meta.json', {'app': {'read only': False}})
        self.assertEqual(beside.facts(os.path.join(self.root, 'shop/back.fll')), {'website': True, 'read only': False})
        self.assertEqual(beside.facts(os.path.join(self.root, 'till.fll')), {})

    def test_the_builder_gets_only_what_is_for_the_builder(self):
        self.write('house.meta.json', {'shared': {'KEEP': {'when': ['website']}, 'SHIP': {'by': 'platform'}}})
        story = self.write('story.md', 'x')
        for text in (rules.build_brief(self.root, story, ['shop.fll']), rules.brief(self.root, 'Shop')[0]):
            self.assertIn('Nothing a person typed is lost. (Nobody said of this app whether it is so: website.)', text)
            self.assertIn('The platform takes care of: House.SHIP', text)
            self.assertNotIn('Tests use fakes.', text)
        self.write('shop.meta.json', {'app': {'website': False}})
        for text in (rules.build_brief(self.root, story, ['shop.fll']), rules.brief(self.root, 'Shop')[0]):
            self.assertNotIn('House.KEEP', text)

    def test_a_label_that_means_nothing_is_wrong(self):
        for shared, says in (({'KEPT': {}}, 'no obligation KEPT'), ({'KEEP': {'by': 'nobody'}}, '"nobody" handles nothing'), ({'KEEP': {'when': 'website'}}, 'list of facts'),
                             ({'KEEP': {'when': ['websit']}}, 'no app says whether that is so'), ({'KEEP': {'if': []}}, 'must be')):
            self.write('house.meta.json', {'shared': shared})
            self.write('shop.meta.json', {'app': {'website': True}})
            self.assertIn(says, self.run_it('relations', self.root).stdout)

    def test_from_the_command_line(self):
        self.write('house.meta.json', {'shared': {'KEEP': {'when': ['website']}, 'SHIP': {'by': 'platform'}}})
        got = self.run_it('shared', self.root, 'Shop').stdout
        self.assertRegex(got, re.compile(r'For who builds a story:\n  House.KEEP.*nobody said of this app whether it is so: website\nThe platform takes care:\n  House.SHIP', re.S))

    def test_the_copy_for_the_app_holds_only_what_applies(self):
        self.write('house.meta.json', {'shared': {'KEEP': {'when': ['website']}, 'SHIP': {'by': 'platform'}}})
        self.write('shop.meta.json', {'app': {'website': False}})
        got = rules.pin(self.root, ['Shop'])['shared']
        self.assertEqual((list(got), got['House.SHIP']['by']), (['House.SHIP'], 'platform'))
        self.assertEqual(sorted(rules.pin(self.root, ['Shop', 'Till'])['shared']), ['House.KEEP', 'House.SHIP'])


class Many(Case):
    """a folder with too much to read for one"""
    def setUp(self):
        super().setUp()
        for i in range(60):
            self.write(f'x{i}/main.fll', SHOP.replace('context Shop', f'context X{i}').replace('Shelf', f'Plank{i}').replace('shelf', f'plank{i}'))
        self.write('x7/more.fll', SHOP.replace('context Shop', 'context X7.More'))
        self.write('shop.meta.json', {'relations': [RELATION]})
        keep = briefs.TOO_LONG
        self.addCleanup(setattr, briefs, 'TOO_LONG', keep)

    def names(self, text):
        return re.findall(r'(?m)^### (\S+):', text)

    def test_all_are_shown_while_they_fit(self):
        db = rules.source(self.root)
        text = rules.pick(self.root, self.write('story.md', 'Open plank7.'), db)
        self.assertEqual(len(self.names(text)), 64)
        self.assertNotIn('MISSING', text)
        self.assertEqual(text, rules.pick(self.root, os.path.join(self.root, 'story.md')))

    def test_the_best_their_apps_and_what_is_related(self):
        briefs.TOO_LONG = 1000
        got = rules.pick(self.root, self.write('story.md', 'A box on plank7 can be seen in the shop.'), rules.source(self.root))
        self.assertTrue({'x7/main.fll', 'x7/more.fll', 'shop.fll', 'till.fll'} <= set(self.names(got)))
        self.assertLess(len(self.names(got)), 20)
        self.assertIn('of the 64 spec files', got)
        self.assertIn('MISSING', got)

    def test_from_an_index(self):
        f, story = os.path.join(self.root, 'rules.db'), self.write('story.md', 'Open plank7.')
        self.assertEqual(self.run_it('index', self.root, '-o', f).returncode, 0)
        got = self.run_it('pick', f, story)
        self.assertEqual((got.returncode, got.stdout), (0, self.run_it('pick', self.root, story).stdout))

    def test_build_reads_only_what_was_picked(self):
        self.write('x3/main.fll', 'context X3\nglossary\n  nonsense')
        self.assertIn('context X7', rules.build_brief(self.root, self.write('story.md', 'x'), ['x7/main.fll']))


if __name__ == '__main__':
    unittest.main()
