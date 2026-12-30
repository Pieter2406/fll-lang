#!/usr/bin/env python3
"""grammar/fll.grammar is the syntax of FLL: every spec and story here is read by it, every example in it is true, what it lets through
the checker can read, and the program of the website says the same as this one. Run: python3 test_grammar.py (half a minute)"""
import glob, json, multiprocessing, os, random, re, shutil, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, grammar, reader, test_robust

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
G = grammar.the()
# what the checker's reader says when a line does not have the form of FLL (its other errors are about words, types and proofs)
def read(path):
    with open(os.path.join(ROOT, path), encoding='utf-8') as f:
        return f.read()


def files(kind):
    out = sorted(os.path.relpath(f, ROOT) for f in glob.glob(os.path.join(ROOT, '**', '*.' + kind), recursive=True))
    return out


def damaged(paths, n, seed):
    rnd = random.Random(seed)
    return [test_robust.damage(read(p), rnd) for p in paths for _ in range(n)]


def small(most=9000):
    return [f for f in files('fll') if 1500 < os.path.getsize(os.path.join(ROOT, f)) < most and not f.startswith('kernel')]


def form_errors(text, path=None):
    """what the checker cannot read. It works with parts of the file (the words of other specs written in, a condition out of
    a rule, `not (…)` made of what is required), so also those must be FLL"""
    try:
        spec = fllc.Spec(text, path)
        for r in spec.rules:
            reader.cond(r['cond']) if r['kind'] == 'reject' else reader.effects(r['then'])
        for b in [i['text'] for i in spec.invariants] + [b for *_, b, _ in spec.preds]:
            reader.cond(b)
        for d in spec.funcs.values():
            reader.value(d['body']) if d['how'] == 'means' else reader.type_of(d['body'])
        for q in spec.queries:
            reader.query(q)
    except fllc.SpecError as e:
        return [str(e)]
    return [m for lv, code, m in spec.findings if code == 'SY']


def disagree(text):
    return None if grammar.check(text) else (form_errors(text) or None)


def literals(x):
    """the words and signs that a piece of the grammar names"""
    return {x[1]} if x[0] == 'lit' else {w for y in x[1:] for z in (y if isinstance(y, list) else [y]) if isinstance(z, tuple) for w in literals(z)}


class Sentences:
    """random FLL, made by following the grammar from a rule down"""
    SAMPLES = {'Definition': ['a thing.', 'what a person has, by 3 rules.'], 'Term': ['Box', 'Stay', 'Dock'], 'Name': ['a', 'box', 'slot'],
               'FieldName': ['size', 'dock', 'is'], 'Word': ['open', 'left'], 'Id': ['R1', 'X12'], 'Number': ['3', '40'], 'Quoted': ['"a # b"', '""'],
               'Prose': ['people understand it'], 'SettingName': ['cap'], 'SettingValue': ['30', '09:00', '03-31', '[ann, bob]'], 'ContextName': ['Docking', 'Kernel.Time'],
               'EventName': ['box.sent'], 'Path': ['a', 'box.size', 'a.dock.size'], 'Target': ['box.size'], 'Mark': ['[R1]', '[R2 mandatory]'], 'Opens': ['add', 'f'], 'TemplateUse': ['Exists(a)'], 'PhraseWord': ['late', 'on', 'the'], 'Published': ['Box(size)', 'Box']}

    def __init__(self, seed):
        self.rnd = random.Random(seed)

    def make(self, x, depth=0):
        kind = x[0]
        if kind == 'ref':
            if x[1] in self.SAMPLES:
                return ' ' + self.rnd.choice(self.SAMPLES[x[1]])
            return self.make(G.rules[x[1]][1], depth + 1)
        if kind == 'lit':
            return ('' if x[1] == '(' else ' ') + x[1]
        if kind == 'mark':
            return {'SECTION': '\n', 'ITEM': '\n  ', 'LINE': '\n    '}[x[1]]
        if kind == 'seq':
            return ''.join(self.make(y, depth) for y in x[1])
        if kind == 'alt':
            return self.make(self.rnd.choice(x[1][-2:] if depth > 13 else x[1]), depth)
        if kind in ('opt', 'star', 'plus'):
            often = 0 if depth > 11 else self.rnd.randrange(2 if kind == 'opt' else 3)
            return ''.join(self.make(x[1], depth) for _ in range(max(often, kind == 'plus')))
        return ''                                                       # a look ahead and the end write nothing

    def rule(self, name):
        words = '|'.join({w for r in G.rules.values() for w in literals(r[1]) if w.isalpha()})
        return re.sub(rf'\b({words})\(', r'\1 (', self.make(('ref', name)).strip())


class TheGrammar(unittest.TestCase):
    def test_every_example_in_the_grammar_is_read_by_its_rule(self):
        self.assertGreater(sum(map(len, G.examples.values())), 70)
        for rule, texts in G.examples.items():
            for t in texts:
                tree, err = G.read(('\n§' if rule == 'Spec' else '') + t, rule)
                self.assertIsNotNone(tree, f'{rule}: {t}: {err}')

    def test_every_spec_and_story_is_read(self):
        every = files('fll') + files('fli')
        self.assertGreater(len(every), 30)
        for f in every:
            self.assertEqual(grammar.check(read(f)), [], f)

    def test_every_rule_is_used(self):
        """a rule that reads nothing in all of these files and examples is a rule nobody needs, or one that cannot be reached"""
        seen, todo = set(), []
        for f in files('fll') + files('fli'):
            s = grammar.layout(read(f))[0]
            todo.append(G.read(s, 'Story' if s.startswith('\n§increment') else 'Spec')[0])
        todo += [G.read(('\n§' if r == 'Spec' else '') + t, r)[0] for r, ts in G.examples.items() for t in ts]
        while todo:
            node = todo.pop()
            seen.add(node.rule); todo += node.kids
        only_looked_at = {'Reserved', 'Joint', 'InputEnd', 'AfterWord', 'Operator', 'Builtin'}
        self.assertEqual(set(G.rules) - seen - only_looked_at, set())

    def test_the_keywords_of_the_language_and_of_the_grammar_are_the_same(self):
        story = {'Story', 'Change', 'Depends', 'Toggle', 'Retire', 'Set', 'Add', 'Remove', 'WhenPart', 'Template', 'Templates'}
        spec = {w for n, (_, x) in G.rules.items() if n not in story for w in literals(x) if w[0].isalpha()}
        doc = read(next(f for f in sorted(os.listdir(ROOT), reverse=True) if f.startswith('language-v')))
        table = re.search(r'## 3\..*?(?=\n## 4)', doc, re.S)[0]
        told = set(re.findall(r'[A-Za-z]+(?:/[a-z]+)?', table))
        told |= {w + 's' for w in re.findall(r'(\w+)\(s\)', table)}
        self.assertEqual({w for w in spec if w not in told}, set(), 'the grammar has words that section 3 of the language does not')

    def test_a_grammar_with_a_fault_is_refused(self):
        for bad in ('A = B', 'A = "x" |', 'A = ("x"', 'A = "x"\nA = "y"', 'A "x"'):
            with self.assertRaises(grammar.GrammarError, msg=bad):
                grammar.Grammar(bad)


class TheChecker(unittest.TestCase):
    def test_what_the_grammar_lets_through_the_checker_can_read(self):
        """damaged specs: no line passes the grammar that fllc then cannot read"""
        texts = damaged(small(), 50, 7)
        with multiprocessing.Pool() as pool:
            found = pool.map(disagree, texts, chunksize=20)
        self.assertGreater(len(texts), 400)
        self.assertEqual([(d, [l for l in t.split('\n') if d[0][-40:] in l]) for t, d in zip(texts, found) if d], [])

    def test_a_damaged_story_is_refused_or_read(self):
        import increments
        read_too = 0
        for text in damaged(files('fli'), 30, 3) + ['increment X-1\n  set R1.requires to"a > 1", was "a > 2"\n']:
            try:
                read_too += bool(increments.Increment(text).ops)
            except increments.IncError as e:
                self.assertIn('not well-formed FLL', str(e), text)
        self.assertGreater(read_too, 200)

    def test_a_missing_space_is_told_by_the_grammar(self):
        """found by damaging thousands of specs: `owners[ann]` and its like are no FLL"""
        for rule, good, bad in (('Setting', 'owners [ann]', 'owners[ann]'), ('Rule', 'requires has(a, b) else no [R1]', 'requires has(a, b)else no [R1]'),
                                ('Rule', 'refuses - 3 > 4 as odd [R1]', 'refuses- 3 > 4 as odd [R1]'), ('Axiom', 'A1 business Fair.', 'A1 business) Fair.')):
            self.assertIsNotNone(grammar.the().read(good, rule)[0], good)
            self.assertIsNone(grammar.the().read(bad, rule)[0], bad)

    def test_sentences_made_from_the_grammar_are_read_by_both(self):
        made = Sentences(3)
        for n in range(500):
            body = ''.join('\n    ' + made.rule('Rule') for _ in range(3))
            text = f'context T\nglossary\n  Box: a thing.\n    {made.rule("Fields")}\ncommands\n  {made.rule("Head")}{body}\ninvariants\n  {made.rule("Invariant")}'
            if grammar.check(text):                   # such as `x is a` made out of a word that may not stand there
                continue
            self.assertEqual(form_errors(text), [], text)

    def test_most_sentences_made_from_the_grammar_are_fll(self):
        made, bad = Sentences(4), 0
        for n in range(500):
            bad += G.read(made.rule('Rule'), 'Rule')[0] is None
        self.assertLess(bad, 100)

    def test_fllc_stops_at_a_mistake_and_says_where(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'x.fll')
            with open(p, 'w', encoding='utf-8') as f:
                f.write(read('examples/docking.fll').replace('else too_long                         [R1]', 'else too_long', 1))
            got = subprocess.run([sys.executable, os.path.join(HERE, 'fllc.py'), p], capture_output=True, text=True)
            self.assertEqual(got.returncode, 1, got.stdout)
            self.assertRegex(got.stdout, r'\[SY\] line 24, column 53: the line stops too early: expected the id of the rule at the end')
            self.assertNotIn('proved,', got.stdout)

    def test_a_story_that_is_no_fll_is_not_applied(self):
        import increments
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'x.fli')
            with open(p, 'w', encoding='utf-8') as f:
                f.write('increment X-1\n  add rule to land: refuses ship.length >> 3 as big  [R50]\n')
            with self.assertRaises(increments.IncError) as e:
                increments.load(p, read('examples/docking.fll'))
            self.assertIn(':2:', str(e.exception))


# a story that takes a word of another spec and gives words of its own: the names of several words come from its own lines
GIVES = 'increment X-2\n  add use of House: Big Box\n  add published Open item(owner)\n  add published field to Open item: state\n  remove published Open item\n'

SPEC = """context T
glossary
  Open item: a thing to do.
    owner Person, state open | done
commands
  add(new Open item id, owner)
    then create Open item id with owner, state open  [R1]
invariants
  I1 business every open Open item i: i.owner is not none
"""


class Mistakes(unittest.TestCase):
    """what somebody gets to read who writes it wrong: (what was right, what they wrote, line, column, words of the message)"""
    WRONG = [
        ('a thing to do.', 'a thing to do', 3, 14, 'expected a definition that ends with a full stop'),
        ('  [R1]\n', '\n', 7, 52, 'the line stops too early'),
        ('[R1]', '[R1 functional]', 7, 54, 'write [R1]'),
        ('then create', 'then make', 7, 10, '"make" cannot stand here'),
        ('commands\n', 'comands\n', 5, 1, '"comands" cannot stand here'),
        ('I1 business', 'I1 important', 9, 6, 'expected a rank'),
        ('I1 business every', 'I1 business each', 9, 20, '"open" cannot stand here'),
        ('state open | done', 'state open, done', 4, 29, '"," cannot stand here'),
        ('is not none', '== none', 9, 48, 'cannot stand here'),
        ('new Open item id, owner)', 'new Open item id owner)', 6, 29, 'cannot stand here'),
        ('then create', 'then when(1 = 1), create', 7, 10, 'a space is missing between "when" and the bracket'),
        ('context T', 'spec T', 1, 1, 'expected "context"'),
    ]

    def test_the_right_one(self):
        self.assertEqual(grammar.check(SPEC), [])

    def test_a_mistake_is_found_where_it_is(self):
        for right, wrong, line, col, words in self.WRONG:
            with self.subTest(wrong=wrong):
                self.assertIn(right, SPEC)
                found = grammar.check(SPEC.replace(right, wrong, 1))
                self.assertTrue(found)
                self.assertEqual(found[0][:2], (line, col), found)
                self.assertIn(words, found[0][2])

    def test_more_than_one_mistake_in_one_go(self):
        found = grammar.check(SPEC.replace('[R1]', '').replace('business', 'big').replace('do.', 'do'))
        self.assertEqual([n for n, _, _ in found], [3, 7, 9])

    def test_lines(self):
        ok = SPEC.replace('id with owner, state open', 'id with owner,\n        state open')          # a deeper line goes on
        self.assertEqual(grammar.check(ok), [])
        ok = SPEC.replace('(new Open item id, owner)', '(new Open item id,\n      owner)')              # a list of inputs until its bracket closes
        self.assertEqual(grammar.check(ok), [])
        self.assertEqual(grammar.check(SPEC.replace('[R1]', '[R1]  # why [not] "this')), [])           # a comment
        self.assertTrue(grammar.check(SPEC.replace('    then', '\tthen')))
        self.assertTrue(grammar.check(SPEC.replace('[R1]\n', '[R1]\n    refuses 1 = 2 as x  [R2]\n').replace('    then', '      then')))

    def test_the_old_notation_is_named(self):
        found = grammar.check('context Old\nrules\n  R1 functional land rejects too_long when ship.length > dock.length\n')
        self.assertEqual(len(found), 1)
        self.assertIn('language-v0.4.md', found[0][2])

    def test_names_of_several_words_come_from_the_spec_of_a_story(self):
        story = 'increment X-1\n  add invariant I2 business every open Open item i: i.owner is known\n'
        self.assertTrue(grammar.check(story))
        self.assertEqual(grammar.check(story, grammar.several(SPEC)), [])

    def test_a_word_of_another_spec_is_named_by_the_story_that_takes_it(self):
        self.assertEqual(grammar.several(GIVES), ['Big Box', 'Open item', 'Open item', 'Open item'])
        self.assertEqual(grammar.check(GIVES), [])
        self.assertTrue(grammar.check(GIVES.replace('Big Box', 'big Box')))


@unittest.skipUnless(shutil.which('node'), 'node is not installed here')
@unittest.skipUnless(shutil.which('node'), 'node is not installed here')
class TheWebsite(unittest.TestCase):
    JS = """const fs = require('fs'), G = require(process.argv[1]).load(fs.readFileSync(process.argv[2], 'utf8'));
const inn = JSON.parse(fs.readFileSync(0, 'utf8')), flat = t => [t.rule, t.start, t.end, t.kids.map(flat)];
console.log(JSON.stringify({files: inn.files.map(t => G.check(t)), pieces: inn.pieces.map(([r, t]) => { const g = G.read(t, r); return g.tree ? flat(g.tree) : [g.at, g.expected]; })}));"""

    def test_grammar_js_says_the_same(self):
        texts = [read(f) for f in files('fll') + files('fli')] + damaged(small()[::3] + files('fli')[:12], 12, 5) + ['', '\n', 'x', 'context', 'context T\n\tx', GIVES]
        pieces = [[r, t] for r, ts in G.examples.items() for t in ts] + [['Rule', Sentences(n).rule('Rule')] for n in range(300)]
        flat = lambda t: [t.rule, t.start, t.end, [flat(k) for k in t.kids]]
        got = subprocess.run(['node', '-e', self.JS, os.path.join(ROOT, 'grammar', 'grammar.js'), grammar.GRAMMAR],
                             input=json.dumps({'files': texts, 'pieces': pieces}), capture_output=True, text=True)
        self.assertEqual(got.returncode, 0, got.stderr[-800:])
        got = json.loads(got.stdout)
        for t, there in zip(texts, got['files']):
            self.assertEqual([list(x) for x in grammar.check(t)], there, t[:300])
        for (r, t), there in zip(pieces, got['pieces']):
            tree, err = G.read(t, r)
            self.assertEqual(flat(tree) if tree else [err[0], err[1]], there, f'{r}: {t}')


if __name__ == '__main__':
    unittest.main()
