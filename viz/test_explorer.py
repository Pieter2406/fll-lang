#!/usr/bin/env python3
"""viz/structure.js puts every statement of every spec at exactly one place of the map, and the page works. Run: python3 viz/test_explorer.py
(needs node; the part in a browser runs only where Playwright is installed)."""
import glob, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import explorer

NODE = r"""
const [here, ...files] = process.argv.slice(1), fs = require('fs'), F = require(here + '/fll-parse.js'), G = require(here + '/structure.js');
const bad = [], say = (ok, t) => ok || bad.push(t), read = f => F.model({path: f, source: fs.readFileSync(f, 'utf8')});
const all = n => [n, ...n.kids.flatMap(all)], one = {};
const check = (models, what) => {
  const S = G.structure(models), list = all(S.top);
  say(new Set(list.map(n => n.id)).size === list.length, `${what}: two places have one id: ${list.map(n => n.id).filter((x, i, a) => a.indexOf(x) !== i).slice(0, 3)}`);
  say(list.every(n => n.links.every(l => !l.to || S.index[l.to])), `${what}: a link to nowhere`);
  say(list.every(n => n.kids.every(k => k.up === n)), `${what}: a box that does not know what it is in`);
  const c = k => list.filter(n => k.includes(n.kind)).length, want = f => models.filter(m => !m.fatal).reduce((a, m) => a + f(m), 0);
  for (const [kinds, f] of [[['context'], () => 1], [['command'], m => m.commands.length], [['refuses', 'then', 'undone'], m => m.rules.filter(r => !r.template).length], [['invariant'], m => m.invariants.length],
      [['promise'], m => m.promises.length], [['axiom'], m => m.axioms.length], [['query'], m => m.queries.length], [['setting'], m => m.settings.length], [['obligation'], m => m.obligations.length], [['thing', 'role', 'word'], m => m.terms.length]])
    if (!(kinds[0] === 'context' && models.some(m => m.fatal))) say(c(kinds) === want(f), `${what}: ${c(kinds)} of ${want(f)} ${kinds[0]}`);
  return S;
};
const models = files.map(read); models.forEach(m => check([m], m.path)); const S = check(models, 'all files together');
// the same place twice over: a file opened with a second version of itself
check([models[0], models[0]], 'one file twice');
// what the hierarchy must be, on a small spec of its own
const spec = `context Shop.Desk
glossary
  Clerk is a Person: someone who sells.
    p is a Clerk means p in clerks
  Order: what one customer wants.
    status open | sent
  Line: one row of an Order.
    order Order, amount count
settings
  clerks [ann], most 3
commands
  start(new Order id) by Clerk
    then create Order id with status open  [S1]
  add(new Line id, known order, amount) by Clerk
    refuses amount > most as too_many  [A1 business]
    then create Line id with order, amount  [A2]
  send(known order) by Clerk
    refuses order.status is sent as twice  [B0]
    requires order.status is open else gone  [B1 mandatory]
    then order.status becomes sent; for every Line l with l.order = order: l.amount becomes 0  [B2]
invariants
  I1 integrity every Line l: l.amount ≤ most
axioms
  X1 functional The desk is calm.
`;
const T = G.structure([F.model({path: 'a.fll', source: spec}), F.model({path: 'b.fll', source: 'context Shop\nglossary\n  Shelf: a place.\n    name text\n'}), F.model({path: 'c.fll', source: 'nonsense'})]);
const at = (id, up) => say(T.index[id] && T.index[id].up.id === up, `${id} stands in ${T.index[id] && T.index[id].up.id}, not in ${up}`);
at('Shop.Desk', 'Shop'); at('Shop.Desk/Line', 'Shop.Desk/Order'); at('Shop.Desk/start()', 'Shop.Desk/Order'); at('Shop.Desk/add()', 'Shop.Desk/Line');
at('Shop.Desk/send()', 'Shop.Desk/Order'); at('Shop.Desk/add()/A1', 'Shop.Desk/add()'); at('Shop.Desk/invariant/I1', 'Shop.Desk/Line');
at('Shop.Desk/send()/B1', 'Shop.Desk/send()'); say(T.index['Shop.Desk/send()'].kids.map(k => k.name).join() === 'B1,B0,B2', 'the strictest refusal first, then what happens: ' + T.index['Shop.Desk/send()'].kids.map(k => k.name));
// the hierarchy inside a rule: when it counts, what it asks, what overrules it
const shape = c => c.op ? `${c.op}(${c.kids.map(shape).join('; ')})` : c.text, is = (t, want, inputs) => say(shape(G.condition(t, inputs)) === want, `${t} -> ${shape(G.condition(t, inputs))}`);
is('a or b and (c or d)', 'or(a; and(b; or(c; d)))'); is('x.s is open or done', 'x.s is open or done'); is('x.s is open or passed', 'or(x.s is open; passed)', ['passed']);
is('no Line l: l.a = 1 or l.b = 2', 'no Line l: l.a = 1 or l.b = 2'); is('p is none or some Line l: l.a = 1 and l.b = 2', 'or(p is none; some Line l: l.a = 1 and l.b = 2)'); is('x = "a or b"', 'x = "a or b"');
const D = S.index['Docking/land()/R4'], M = S.index['Docking/land()/M1'];
say(D.except && D.except.name === 'M1' && shape(D.except.when) === 'ship.cargo is medicine' && M.overrules[0] === D.id, 'M1 stands under R4 as its exception');
say(shape(M.inside.when) === 'ship.cargo is medicine' && M.inside.does === 'emits medics.called(id)', 'what M1 does, and when: ' + JSON.stringify(M.inside));
for (const n of all(S.top)) if (n.inside) say(n.inside.does || n.inside.asks && n.inside.asks.text, `${n.id}: nothing inside the rule`);
say(T.index['Shop.Desk/add()/A1'].settings.join() === 'most', 'A1 uses the setting most');
say(T.index['Shop.Desk/send()'].links.some(l => l.to === 'Shop.Desk/Line'), 'send touches Line');
say(T.top.kids.some(k => k.fatal), 'a file that is no FLL stays on the map and says so');
bad.slice(0, 20).forEach(b => console.log('FAILED ', b));
console.log(`${files.length} specs, ${all(S.top).length} places on the map, ${bad.length} faults`); process.exit(bad.length ? 1 : 0);
"""

BROWSER = r"""
let pw; try { pw = require('playwright'); } catch (e) { console.log('skipped the browser: Playwright is not installed here'); process.exit(0); }
const [page, a, b, zip] = process.argv.slice(1), bad = [], say = (ok, t) => ok || bad.push(t);
(async () => {
  const br = await pw.chromium.launch(), ctx = await br.newContext({viewport: {width: 1200, height: 800}}), p = await ctx.newPage(), out = [];
  await ctx.route(/^https?:/, r => (out.push(r.request().url()), r.abort()));
  p.on('pageerror', e => bad.push('error in the page: ' + e.message));
  await p.goto('file://' + page); await p.waitForFunction(() => window.FLLExplorer.G);
  const E = f => p.evaluate(f), seen = () => E(() => FLLExplorer.sel.id), head = () => p.textContent('#panel h1');
  say(await seen() === '', 'it opens on everything');
  await p.click('#panel [data-go="Docking"]'); say(await head() === 'Docking', 'a button in the panel goes in');
  await p.fill('#q', 'dock_taken'); await p.keyboard.press('Enter'); await p.waitForTimeout(700);
  say(await seen() === 'Docking/land()/R3', 'find goes to the rule: ' + await seen()); say((await p.textContent('#panel')).includes('dock_taken'), 'the panel says the reason');
  say((await p.getAttribute('#panel p a', 'href')) === '../viz/#docking-rules~R3', 'the link to the proof');
  say((await p.textContent('#crumbs')).replace(/\s+/g, '') === 'allEverything›fileDocking›thingStay›actionland›ruleR3', 'every level says what it is: ' + await p.textContent('#crumbs'));
  await p.click('#crumbs [data-go="Docking"]'); say((await p.textContent('#panel')).includes('Rules with an exception'), 'a file lists its exceptions');
  await p.click('#panel [data-go="Docking/land()/R4"]'); say(/Except when this rule applies\s*M1/.test(await p.textContent('#panel .over')) && (await p.textContent('#panel .over')).includes('mandatory against business'), 'the exception under its rule, and why it wins');
  await p.click('#panel .over [data-go]'); say((await p.textContent('#panel')).includes('Overrules'), 'and back from the exception');
  await p.goBack(); await p.waitForTimeout(100); await p.goBack(); await p.waitForTimeout(100); await p.goBack(); await p.waitForTimeout(100);
  await p.goBack(); await p.waitForTimeout(700); say(await seen() === 'Docking', 'back goes back: ' + await seen());
  // a tap in the middle of a box chooses that box; a second tap goes out
  const mid = await E(() => { const n = FLLExplorer.G.index['Docking/land()'], c = FLLExplorer.cam; return [(n.ax + n.w / 2) * c.k + c.x, (n.ay + 12) * c.k + c.y]; });
  await p.mouse.click(mid[0], mid[1] + (await p.locator('#stage').boundingBox()).y); await p.waitForTimeout(700); say((await seen()).startsWith('Docking/land()'), 'a tap on the map chooses: ' + await seen());
  await p.mouse.move(500, 400); const k = await E(() => FLLExplorer.cam.k); await p.mouse.wheel(0, -400); await p.waitForTimeout(100); say(await E(() => FLLExplorer.cam.k) > k, 'the wheel zooms in');
  // what the visualizer kept from an older FLL does not take the place of the examples, nor stand between files that are opened now
  const old = {path: 'examples/leave.fll', source: 'context Leave\nglossary\n  Box: a thing.\n    name text\ncommands\n  add(id, name)\nrules\n  A1 functional add does: Box id exists with name\n'};
  await p.goto('about:blank'); await p.goto('file://' + page); await p.evaluate(o => localStorage.setItem('fllviz-opened', JSON.stringify([o])), old);
  await p.goto('about:blank'); await p.goto('file://' + page); await p.waitForFunction(() => window.FLLExplorer.G);
  say(await head() === 'Examples' && await E(() => !!FLLExplorer.G.index.Docking), 'old files kept: it opens on the examples');
  // files of the visitor
  await p.setInputFiles('#pick', [a, b]); await p.waitForFunction(() => FLLExplorer.G.index.Mine); say(await head() === 'Your files' && await E(() => FLLExplorer.G.top.kids.every(k => !k.fatal)), 'two files opened, and no old one between them');
  await p.reload(); await p.waitForFunction(() => window.FLLExplorer.G); say(await E(() => !!FLLExplorer.G.index.Mine), 'the files are still there after a reload'); say(await E(() => FLLExplorer.G.top.kids.length === 1), 'and still without the old one');
  await p.setInputFiles('#pick', zip); await p.waitForFunction(() => FLLExplorer.G.index.Zipped); say(await E(() => !!FLLExplorer.G.index.Stored), 'a .zip, packed and not packed');
  say(await E(() => JSON.parse(localStorage.getItem('fllviz-opened')).length) === 5, 'kept where the visualizer finds them');
  await p.setInputFiles('#pick', page); await p.waitForSelector('#dlg[open]'); say((await p.textContent('#dlg')).includes('no .fll file'), 'another kind of file is refused in words');
  await p.click('[data-do=clear]'); say(await E(() => !!FLLExplorer.G.index.Docking && !localStorage.getItem('fllviz-opened').includes('Mine')), 'removed, and the examples are back');
  say(out.every(u => /^https:\/\/fonts\.g(oogleapis|static)\.com\//.test(u)), 'it sends something out: ' + out);
  bad.forEach(x => console.log('FAILED ', x)); console.log(`in the browser: ${bad.length} faults`); await br.close(); process.exit(bad.length ? 1 : 0);
})().catch(e => { console.log('FAILED ', e.message); process.exit(1); });
"""


def node(code, *args):
    got = subprocess.run(['node', '-e', code, *args], capture_output=True, text=True)
    print((got.stdout + got.stderr).strip()[-3000:])
    return got.returncode


def main():
    files = [f for f in sorted(glob.glob(os.path.join(ROOT, '**', '*.fll'), recursive=True))]
    bad = node(NODE, HERE, *files)
    import zipfile
    with tempfile.TemporaryDirectory() as d:
        at = lambda n: os.path.join(d, n)
        with open(at('page.html'), 'w', encoding='utf-8') as f:
            f.write(explorer.page([os.path.join(ROOT, 'examples', n) for n in ('docking.fll', 'leave.fll')]))
        spec = 'context %s\nglossary\n  Box: a thing.\n    name text\ncommands\n  add(new Box id, name)\n    then create Box id with name  [A1]\n'
        for n, c in (('a.fll', 'Mine'), ('b.fll', 'Mine.Part')):
            with open(at(n), 'w') as f:
                f.write(spec % c)
        with zipfile.ZipFile(at('z.zip'), 'w') as z:
            z.writestr('x/zipped.fll', spec % 'Zipped', zipfile.ZIP_DEFLATED); z.writestr('x/stored.fll', spec % 'Stored', zipfile.ZIP_STORED); z.writestr('x/readme.txt', 'no spec')
        bad |= node(BROWSER, at('page.html'), at('a.fll'), at('b.fll'), at('z.zip'))
    sys.exit(bad)


if __name__ == '__main__':
    main()
