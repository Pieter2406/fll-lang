#!/usr/bin/env python3
"""The page on which somebody approves a story (F11 in self/fll.fll). Run: python3 test_storypage.py"""
import html, json, os, re, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_wording import MORE, SPEC
import increments

WORDS = '<script>alert("1")</script> & Co'                      # a text of the story is shown, never run


class StoryPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        story = MORE.replace('based on {}', f'based on {increments.spec_hash(SPEC)}')
        for name, text in (('app.fll', SPEC), ('CAN-1.fli', re.sub(r'(for story )"[^"]*"', lambda m: m[1] + f'"{WORDS}"'.replace('"1"', '1'), story)),
                           ('NONE-1.fli', f'increment NONE-1 for story "Only a sentence", based on {increments.spec_hash(SPEC)}\n  add axiom A9 functional The list is one page.\n')):
            with open(os.path.join(cls.dir.name, name), 'w', encoding='utf-8') as f:
                f.write(text)
        cls.made = cls.run_('storypage.py', 'CAN-1.fli', '--minutes', '10')
        with open(os.path.join(cls.dir.name, 'CAN-1.html'), encoding='utf-8') as f:
            cls.page = f.read()
        cls.seen = ' '.join(html.unescape(re.sub(r'<[^>]*>', ' ', re.sub(r'(?s)<(script|style)>.*?</\1>', '', cls.page))).split())

    @classmethod
    def run_(cls, tool, *args):
        return subprocess.run([sys.executable, os.path.join(HERE, tool), 'app.fll', *args], capture_output=True, text=True, cwd=cls.dir.name)

    def shown(self, line):
        line = ' '.join(re.sub(r'^\s*(- |#+ |\d+\. )', '', line).replace('**', '').split())
        return line in self.seen

    def test_all_of_it_is_there(self):
        self.assertEqual((self.made.returncode, [l for l in self.made.stderr.splitlines() if not l.startswith("  … ")]), (0, []), self.made.stdout)   # (a slow machine tells how far it is)
        self.assertIn('CAN-1.html', self.made.stdout)
        read = self.run_('english.py', 'CAN-1.fli').stdout
        parts = [' '.join(p.split()) for p in re.split(r'\n(?=\s*- |#|\n)', read)]
        self.assertGreater(len(parts), 20)
        self.assertEqual([p for p in parts if p and not self.shown(p)], [])
        asked = [' '.join(p.split()) for p in re.split(r'\n(?= *\d+\. |\w|\n)', self.run_('unsaid.py', 'CAN-1.fli').stdout) if re.match(r' *\d+\. ', p)]
        self.assertGreater(len(asked), 15)
        self.assertEqual([re.sub(r'(\?) [\w, ]+$', r'\1', a) for a in asked if not self.shown(re.sub(r'(\?) [\w, ]+$', r'\1', a))], [])
        got = json.loads(self.run_('gaps.py', 'CAN-1.fli', '--json').stdout)
        self.assertEqual(self.page.count('class="case"'), sum(len(c['does']) + len(c['refused']) + len(c['also']) for c in got['commands']) + len(got['cases']) + 1)     # and what was assumed
        for words in ('until now', 'refused: “room closed”', 'By anybody (it does not say who)', 'refused: “room closed”, after close.'):
            self.assertIn(words, self.seen)

    def test_the_questions_that_can_wait_are_folded(self):
        """five in sight, the others one tap away, and the sentences in sight again"""
        before, folded, after = re.split('<details>|</details>', self.page)
        self.assertEqual(before.count('<legend>Question '), 5)
        self.assertRegex(folded, rf'^<summary>The other {folded.count("<legend>Question ")} questions</summary>')
        self.assertNotIn('<legend>Question ', after)

    def test_lines_of_their_own(self):
        self.assertRegex(self.page, r'<p>Who: anybody<br>Given: ')
        self.assertRegex(self.page, r'<li>Was: [^<]*<br>Now: ')

    def test_it_runs_nothing_of_the_story_and_loads_nothing(self):
        self.assertEqual(self.page.count('<script>'), 1)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt; &amp; Co', self.page)
        self.assertEqual(re.findall(r'https?:|\bsrc=|@import|fetch\(', self.page), [])

    def test_every_field_has_a_name(self):
        for tag in re.findall(r'<(?:input|textarea)[^>]*>', self.page):
            id = re.search(r' id="([^"]+)"', tag)[1]
            self.assertEqual(self.page.count(f' id="{id}"'), 1)
            self.assertIn(f'for="{id}"', self.page)

    @unittest.skipUnless(shutil.which('node'), 'node is not installed here')
    def test_what_it_gives_back(self):
        js = re.search(r'(?s)<script>(.*?)// ---', self.page)[1]
        asks = [{'what': 'Book, case 1', 'said': 'right', 'text': ''}, {'what': 'Book, case 2', 'said': 'not', 'text': 'It is refused.\nAlways.'},
                {'what': 'Question 3', 'said': '', 'text': 'No.'}, {'what': 'Question 4', 'said': '', 'text': ' '}, {'what': 'Close, case 1', 'said': 'not', 'text': ''}]
        out = subprocess.run(['node', '-e', js + f'\nconsole.log(back("CAN-1", {json.dumps(asks)}))'], capture_output=True, text=True)
        self.assertEqual(out.stdout, 'CAN-1\n\nNot right:\n- Book, case 2\n  It is refused. Always.\n- Close, case 1\n  (nothing was written)\n\nAnswers:\n- Question 3\n  No.\n\n'
                                     'Right:\n- Book, case 1\n\nNothing said yet:\n- Question 4\n', out.stderr)

    def test_a_story_without_cases(self):
        r = self.run_('storypage.py', 'NONE-1.fli', '-o', 'none.html')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.dir.name, 'none.html'), encoding='utf-8') as f:
            page = f.read()
        self.assertIn('No action does anything else after this story', page)
        self.assertEqual(re.findall(r'class="case" data-what="([^"]*)"', page), ['Sentence A9: The list is one page.'])
        out = self.run_('gaps.py', 'NONE-1.fli').stdout
        self.assertIn('No action does anything else after this story', out)
        self.assertNotIn('Say of each case', out)

    def test_everything_can_be_answered(self):
        whats = [html.unescape(w) for w in re.findall(r'data-what="([^"]*)"', self.page)]
        self.assertEqual(len(whats), len(set(whats)))                       # what was said is kept under this name
        for part in ('Assumed: Who may cancel? Only who booked it', 'Nobody answered this yet: Can it be opened again?', 'To decide before it is built: “status” of a booking is new', 'What changes'):
            self.assertTrue([w for w in whats if w.startswith(part)], (part, whats))

    def test_the_time_was_up(self):
        r = self.run_('storypage.py', 'CAN-1.fli', '-o', 'short.html', '--minutes', '0.001')
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.dir.name, 'short.html'), encoding='utf-8') as f:
            self.assertIn('The time was up', f.read())
        self.assertNotIn('The time was up', self.page)

    @unittest.skipUnless(shutil.which('node') and not subprocess.run(['node', '-e', 'require("playwright")'], capture_output=True).returncode, 'no browser is installed here')
    def test_nothing_typed_is_lost_when_the_page_loads_again(self):
        """straight after the last key, 60 times: a browser writes what a page keeps a moment later, and that moment may not count"""
        js = '''const {chromium} = require('playwright'), [file] = process.argv.slice(1);
        (async () => { const b = await chromium.launch(), out = []
          const one = async () => { const c = await b.newContext(), p = await c.newPage(); await p.goto('file://' + file)
            const field = () => p.locator('[data-what] textarea').first()
            await field().fill('a first thought'); await field().fill('Only by the owner.'); await p.reload(); out.push(await field().inputValue())
            const q = await c.newPage(); await q.goto('file://' + file)                     // and in a new tab, where only the stores of the browser know it
            await q.waitForTimeout(200); out.push(await q.locator('[data-what] textarea').first().inputValue()); await c.close() }
          for (let i = 0; i < 10; i++) await Promise.all([1, 2, 3, 4, 5, 6].map(one))
          console.log(JSON.stringify(out)); await b.close() })()'''
        r = subprocess.run(['node', '-e', js, os.path.join(self.dir.name, 'CAN-1.html')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        said = json.loads(r.stdout)
        self.assertEqual((len(said), set(said)), (120, {'Only by the owner.'}))

    @unittest.skipUnless(shutil.which('node') and not subprocess.run(['node', '-e', 'require("playwright")'], capture_output=True).returncode, 'no browser is installed here')
    def test_in_a_browser(self):
        '''said, kept, shown again under the same case also when the page has other cases, and given back'''
        page = os.path.join(self.dir.name, 'CAN-1.html')
        js = '''const {chromium} = require('playwright'), fs = require('fs'), [file] = process.argv.slice(1);
        (async () => { const b = await chromium.launch(), p = await b.newPage({viewport: {width: 375, height: 700}}), out = {errors: []}
          p.on('pageerror', e => out.errors.push(e.message)); p.on('dialog', d => { out.errors.push('dialog'); d.dismiss() })
          const was = fs.readFileSync(file, 'utf8'); await p.goto('file://' + file)
          const at = await p.evaluate(() => [...document.querySelectorAll('[data-what]')].findIndex(f => f.dataset.what.startsWith('Close, case 1')))
          out.hidden = await p.locator('[data-what]').nth(at).locator('textarea').isHidden()
          await p.locator('[data-what]').nth(at).getByText('Not right').click()
          await p.locator('[data-what]').nth(at).locator('textarea').fill('Only by the owner.')
          await p.reload()
          fs.writeFileSync(file, fs.readFileSync(file, 'utf8').replace(/<fieldset class="case".*?<\\/fieldset>/s, ''))
          await p.reload()
          await p.click('#copy'); out.said = await p.inputValue('#all'); out.count = await p.textContent('#count')
          out.wide = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth)
          fs.writeFileSync(file, fs.readFileSync(file, 'utf8').replace(/<fieldset class="case".*?<\\/fieldset>/gs, ''))      // the case itself is gone for a while
          await p.reload(); const other = p.locator('[data-what] textarea').first(); await other.fill('Another answer.')
          fs.writeFileSync(file, was); await p.reload()
          out.back = await p.locator('[data-what]').nth(at).locator('textarea').inputValue()
          console.log(JSON.stringify(out)); await b.close() })()'''
        with open(page, encoding='utf-8') as f:
            kept = f.read()
        r = subprocess.run(['node', '-e', js, page], capture_output=True, text=True)
        with open(page, 'w', encoding='utf-8') as f:
            f.write(kept)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        self.assertEqual((got['errors'], got['hidden'], got['wide']), ([], True, False))
        self.assertEqual(got['back'], 'Only by the owner.')
        self.assertRegex(got['said'], r'Not right:\n- Close, case 1: .*\n  Only by the owner\.\n\nNothing said yet:')

    def test_what_goes_wrong_is_told(self):
        for args, words in ((('gone.fli',), 'gone.fli'), ((), 'storypage.py')):
            r = self.run_('storypage.py', *args)
            self.assertEqual((r.returncode, 'Traceback' in r.stderr), (2, False), r.stderr)
            self.assertIn(words, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
