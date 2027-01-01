#!/usr/bin/env python3
"""The board of a product (viz/storymap): what board.py reads out of a spec and its stories, and the page. Run: python3 viz/test_storymap.py
(the part in a browser runs only where node and Playwright are installed)."""
import glob, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, 'storymap'))
import board
from diffs.apply import apply
from diffs.history import record
from diffs.increment import load

SPEC = os.path.join(ROOT, 'examples', 'room-booking.fll')
STORIES = sorted(glob.glob(os.path.join(ROOT, 'examples', 'increments', '*.fli')))
PLAN = {'product': 'Rooms', 'activities': ['Choose', 'Book'], 'slices': [{'name': 'First', 'about': ''}, {'name': 'Second', 'about': ''}],
        'place': {'ROOM-11': ['Book', 0], 'ROOM-12': ['Book', 1], 'ROOM-13': ['Choose', 0], 'ROOM-19': ['Choose', 1], 'ROOM-14': ['Book', 1], 'ROOM-15': ['Book', 1]}}
bad = []


def say(ok, text):
    if not ok:
        bad.append(text)


def maps(d):
    """what the maker finds; gives the maps that the browser opens"""
    by = lambda m: {s['id']: s for s in m['stories']}
    m = board.make(SPEC, STORIES, {})
    s = by(m)
    say(len(s) == 10 and all(x['status'] == 'draft' and x['slice'] is None and x['plain'] for x in s.values()), 'without a plan every story waits for a yes and is not planned')
    say(m['planned'] is False and m['product'] == 'RoomBooking', f'the product is called after its spec: {m["product"]}')
    say(s['ROOM-12']['needs'] == ['ROOM-11'], 'ROOM-12 needs ROOM-11')
    say(sorted(c[:2] for c in m['clashes']) == [['ROOM-14', 'ROOM-15'], ['ROOM-17', 'ROOM-21']], f'the clashes: {m["clashes"]}')
    say('how strict it is' in m['clashes'][0][2], f'a clash is told in words: {m["clashes"][0][2]}')

    m = board.make(SPEC, STORIES, PLAN, ['ROOM-12'])
    s = by(m)
    say([n for n, x in s.items() if x['status'] == 'built'] == ['ROOM-11', 'ROOM-12'], 'what a built story needs is built too')
    say(s['ROOM-19']['activity'] == 'Choose' and s['ROOM-19']['slice'] == 1 and s['ROOM-16']['slice'] is None, 'the plan places what it names, the rest is not planned')
    say(any('ROOM-12' in r[4] for r in m['rules']), 'a rule names the story that brought it')

    # the way of a real product: stories go in the spec, the history keeps which
    spec = os.path.join(d, 'rooms.fll')
    text, _ = open(SPEC, encoding='utf-8').read(), None
    for f in STORIES[:1] + STORIES[3:4]:                     # ROOM-11 and ROOM-14
        inc = load(f, text)
        after, undo = apply(text, inc)
        record(spec, inc, text, after, undo)
        text = after
    with open(spec, 'w', encoding='utf-8') as f:
        f.write(text)
    first = board.make(spec, STORIES, PLAN)
    s = by(first)
    say([n for n, x in s.items() if x['status'] == 'built'] == ['ROOM-11', 'ROOM-14'], 'what stands in the history is built')
    say('Was:' in s['ROOM-14']['plain'], 'a built story still says what it changed')
    say('problem' in s['ROOM-15'] and s['ROOM-15']['status'] == 'draft', 'ROOM-15 does not fit once ROOM-14 is in')
    say(by(board.make(spec, [], PLAN)).keys() == {'ROOM-11', 'ROOM-14'}, 'the history alone makes a map too')
    os.remove(spec[:-4] + '.history.json')
    say({n for n, x in by(board.make(spec, STORIES, PLAN)).items() if x['status'] == 'built'} >= {'ROOM-11'}, 'without a history: what can be taken back from the spec is built')

    # approved, exported, and then one of the stories is written anew
    for n in ('ROOM-12', 'ROOM-19'):
        s[n]['status'] = 'approved'
    s['ROOM-12']['slice'], s['ROOM-19']['slice'] = 1, 0
    first['planned'] = True
    say([x['id'] for x in board.queue(first)[0]] == ['ROOM-19', 'ROOM-12'], 'the queue goes slice by slice')
    new = os.path.join(d, 'ROOM-19.fli')
    with open(STORIES[8], encoding='utf-8') as f, open(new, 'w', encoding='utf-8') as g:
        g.write(f.read().replace('for story "', 'for story "Written anew: '))
    second = board.make(spec, [f for f in STORIES if 'ROOM-19' not in f] + [new], json.loads(json.dumps(first)))
    s = by(second)
    say(s['ROOM-12']['status'] == 'approved' and s['ROOM-12']['slice'] == 1, 'an approval and a place come along with the exported map')
    say(s['ROOM-19']['status'] == 'draft' and s['ROOM-19'].get('lapsed') and s['ROOM-19']['slice'] == 0, 'a yes counts for the text that was there')
    say(by(board.make(spec, [f for f in STORIES if 'ROOM-19' not in f] + [new], json.loads(json.dumps(second))))['ROOM-19'].get('lapsed'), 'and is still asked again after the next export')
    say([x['id'] for x in board.queue(second)[0]] == ['ROOM-12'], 'the queue leaves it out')
    say(ends(SPEC, *STORIES, '--built', 'ROOM-99', '-o', os.path.join(d, 'no.html')) == 1 and not os.path.exists(os.path.join(d, 'no.html')), 'a built story that is not there is refused')
    return board.make(SPEC, STORIES, PLAN, ['ROOM-11']), {**second, 'product': 'Rooms'}


BROWSER = r"""
let pw; try { pw = require('playwright'); } catch (e) { console.log('skipped the browser: Playwright is not installed here'); process.exit(0); }
const [page, newer, spec, shots] = process.argv.slice(1), fs = require('fs'), bad = [], say = (ok, t) => ok || bad.push(t);
(async () => {
  const br = await pw.chromium.launch(), out = [];
  const make = async o => { const c = await br.newContext({...o, acceptDownloads: true}); await c.route(/^https?:/, r => (out.push(r.request().url()), r.abort())); const p = await c.newPage(); p.on('pageerror', e => bad.push('error in the page: ' + e.message)); await p.goto('file://' + page); await p.waitForSelector('.c'); return p; };
  const p = await make({viewport: {width: 1200, height: 800}}), toast = () => p.textContent('#toast'), lane = id => p.locator(`.list:has(.c[data-id="${id}"])`).getAttribute('data-lane');
  const cell = id => p.locator(`.cell:has(.c[data-id="${id}"])`).evaluate(e => [e.dataset.a, e.dataset.l].join()), rows = () => p.locator('.slice b').allTextContents();
  const drag = async (id, to) => { const a = await p.locator(`.c[data-id="${id}"]`).first(); await a.scrollIntoViewIfNeeded(); const A = await a.boundingBox(); await p.mouse.move(A.x + 20, A.y + 12); await p.mouse.down(); await p.mouse.move(A.x + 40, A.y + 20); const B = await p.locator(to).first().boundingBox(); await p.mouse.move(B.x + 30, B.y + 25, {steps: 4}); await p.mouse.up(); await p.waitForTimeout(400); };
  const map = () => p.click('[data-v=map]'), setting = async (open, name, press) => { await p.click(open); if (name !== null) await p.fill('#name', name); await p.click(press); };
  // follow up: approve, the lists, a clash, a story that waits
  await p.click('.c[data-id="ROOM-14"]'); say((await p.textContent('#story')).includes('Both change R7'), 'a clash stands on the story'); await p.click('#approve'); await p.click('#shut'); say(await lane('ROOM-14') === 'ready', 'approved: ready');
  await drag('ROOM-15', '[data-lane=ready]'); say((await toast()).startsWith('Not approved: it clashes') && await lane('ROOM-15') === 'draft', 'a clash with an approved story is refused: ' + await toast());
  await drag('ROOM-13', '[data-lane=built]'); say(await lane('ROOM-13') === 'draft', 'nobody drags a story to built');
  // plan: a story that is not planned, rows and columns
  await map(); say((await rows()).join() === 'First,Second,Not planned yet,Add a slice', 'the last row is what is not planned: ' + await rows());
  await drag('ROOM-16', '.cell[data-a=Book][data-l="1"]'); say(await cell('ROOM-16') === 'Book,1', 'planned by a drag: ' + await cell('ROOM-16'));
  await setting('#addslice', '  ', '#named'); say(await p.isVisible('#wrong'), 'a name is needed'); await p.fill('#name', ' Third '); await p.keyboard.press('Enter'); say((await rows())[2] === 'Third', 'a new slice at the end: ' + await rows());
  await setting('#addact', 'Book', '#named'); say((await p.textContent('#wrong')).includes('already'), 'two columns cannot have one name'); await p.fill('#name', 'Manage'); await p.click('#named'); say(await p.locator('[data-act]').count() === 3, 'a new column');
  await setting('[data-act="1"]', 'Reserve', '#named'); say(await cell('ROOM-16') === 'Reserve,1', 'a column keeps its stories under its new name: ' + await cell('ROOM-16'));
  await setting('[data-act="1"]', null, '#remove'); say((await toast()).includes('still holds'), 'a column with stories stays');
  await setting('[data-act="2"]', null, '#before'); say((await p.locator('[data-act]').allTextContents()).join() === 'Choose,Manage,Reserve', 'a column moves');
  await setting('[data-row="1"]', null, '#before'); say((await rows()).slice(0, 2).join() === 'Second,First' && await cell('ROOM-16') === 'Reserve,0', 'a slice moves up with its stories: ' + await rows());
  await setting('[data-row="0"]', null, '#remove'); say((await rows())[0] === 'First' && await cell('ROOM-16') === 'Reserve,0' && (await toast()).includes('stand in “First”'), 'the stories of a removed slice go to the next: ' + await toast());
  await p.click('#undo'); say((await rows())[0] === 'Second', 'undo puts the slice back'); await p.click('#undo'); say((await rows())[0] === 'First' && await cell('ROOM-16') === 'Reserve,1', 'and the order');
  // it stays, says what is not exported, and one file holds it all
  await p.reload(); await p.waitForSelector('.c'); await map(); say(await cell('ROOM-16') === 'Reserve,1' && (await rows())[2] === 'Third', 'all of it is still there after a reload');
  await p.click('#dots'); say((await p.textContent('#menu')).includes('Changes not exported yet'), 'it says what is not exported'); await p.click('#dots');
  // a newer file while the plan here is not exported
  await p.setInputFiles('#file', newer); await p.waitForTimeout(200); say((await toast()).includes('Your own plan stays'), 'the plan stays: ' + await toast()); say(await cell('ROOM-16') === 'Reserve,1' && await p.textContent('.c[data-id="ROOM-19"] b') !== '' && (await p.textContent('.c[data-id="ROOM-19"] b')).startsWith('Written anew'), 'the stories are those of the file');
  await p.reload(); await p.waitForSelector('.c'); await p.click('[data-v=board]'); say((await p.textContent('.c[data-id="ROOM-19"] b')).startsWith('Written anew'), 'the newer file is still there after a reload');
  await p.setInputFiles('#file', newer); await p.click('[data-theirs]'); await map(); say((await rows()).join() === 'First,Second,Not planned yet,Add a slice', 'one tap takes the plan of the file: ' + await rows()); await p.click('#undo'); say((await rows())[2] === 'Third', 'and one brings mine back');
  await p.click('#dots'); const [d] = await Promise.all([p.waitForEvent('download'), p.click('#export')]), file = JSON.parse(fs.readFileSync(await d.path(), 'utf8')); say(file.slices.length === 3 && file.activities.includes('Reserve') && d.suggestedFilename() === 'rooms.storymap.json', 'the exported file holds the plan'); fs.writeFileSync(newer + '.out.json', JSON.stringify(file));
  await p.click('#dots'); say(!(await p.textContent('#menu')).includes('not exported'), 'after the export nothing is left to export'); await p.click('#dots');
  // approved text that changed, a story that does not fit
  const q = await make({viewport: {width: 390, height: 780}, hasTouch: true, isMobile: true}); await q.setInputFiles('#file', newer + '.out.json'); await q.waitForTimeout(200);
  await q.tap('.c[data-id="ROOM-19"]'); say((await q.textContent('#story')).includes('Changed since you approved it') || file.stories.find(s => s.id === 'ROOM-19').status === 'draft', 'the story says why it asks again'); await q.tap('#shut');
  await q.setInputFiles('#file', newer); await q.waitForTimeout(200); await q.tap('.c[data-id="ROOM-19"]'); say((await q.textContent('#story')).includes('Changed since you approved it'), 'changed since the yes'); await q.tap('#approve'); say(!(await q.textContent('#story')).includes('Changed since'), 'a new yes settles it'); await q.tap('#shut');
  await q.tap('.c[data-id="ROOM-15"]'); await q.tap('#approve'); say((await q.textContent('#toast')).includes('no longer fits'), 'a story that does not fit is not approved: ' + await q.textContent('#toast')); await q.tap('#shut');
  for (const v of ['board', 'map', 'rules']) { await q.tap(`[data-v=${v}]`); say(await q.evaluate(() => document.documentElement.scrollWidth <= innerWidth), v + ': the page is wider than the phone'); if (shots) await q.screenshot({path: `${shots}/${v}.png`}); }
  await q.tap('[data-v=map]'); await q.tap('[data-row="0"]'); if (shots) await q.screenshot({path: shots + '/edit.png'}); await q.tap('#leave');
  await q.setInputFiles('#file', spec); await q.waitForTimeout(100); say((await q.textContent('#toast')).includes('fll board'), 'a spec is refused, with the way to go');
  if (shots) { await p.screenshot({path: shots + '/wide.png'}); }
  say(!out.length, 'it sends something out: ' + out);
  bad.forEach(x => console.log('FAILED ', x)); console.log(`in the browser: ${bad.length} faults`); await br.close(); process.exit(bad.length ? 1 : 0);
})().catch(e => { bad.forEach(x => console.log('FAILED ', x)); console.log('FAILED ', e.message); process.exit(1); });
"""


def ends(*args):
    try:
        return board.main(list(args))
    except SystemExit as e:
        return e.code


def main():
    with tempfile.TemporaryDirectory() as d:
        first, second = maps(d)
        for b in bad:
            print('FAILED ', b)
        print(f'the maker: {len(bad)} faults')
        code = bool(bad)
        if shutil.which('node'):
            with open(os.path.join(d, 'page.html'), 'w', encoding='utf-8') as f:
                f.write(board.page([first]))
            with open(os.path.join(d, 'newer.json'), 'w', encoding='utf-8') as f:
                json.dump(second, f)
            got = subprocess.run(['node', '-e', BROWSER, os.path.join(d, 'page.html'), os.path.join(d, 'newer.json'), SPEC, *sys.argv[1:2]], capture_output=True, text=True)
            print((got.stdout + got.stderr).strip()[-3000:])
            code |= bool(got.returncode)
    sys.exit(code)


if __name__ == '__main__':
    main()
