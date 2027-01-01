#!/usr/bin/env python3
"""fllviz: builds one self-contained HTML page that shows FLL specs and fllc's evidence for them.

Usage (from the repo root):
  python3 viz/fllviz.py                          -> viz/fll-visualizer.html with every spec in examples/ and self/fll.fll
  python3 viz/fllviz.py examples/leave.fll -o x.html -> only the specs named

It runs checker/fllc.py as it is (proofs, findings) and reads the files next to each spec:
  <spec>.verdicts.json  the LLM judge's verdicts on the axioms (as fllc's report shows them)
  <spec>.examples.json  generated and approved examples (summarised per command and rule)
The page reads the specs itself with viz/fll-parse.js (a port of fllc's reader), so a .fll file opened in
the browser is drawn the same way. It needs no server and no network.
"""
import argparse, glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'checker'))
import fllc
from core import ends
from core.whole import keeps, page as save
from explorer import shown  # noqa: E402

DEFAULT_GLOBS = ['examples/*.fll', 'self/fll.fll']


# ---------------------------------------------------------------- findings with the judge's verdicts
def judged(findings, vpath):
    """the same merge fllc.main() does: J1 notes become satisfied / violated / cannot tell"""
    if not os.path.exists(vpath):
        return findings, {}
    led = {v['axiom']: v for v in json.load(open(vpath))}
    out = []
    for lv, code, msg in findings:
        m = re.match(r'([\w.]+) \(axiom', msg) if code == 'J1' else None
        v = led.get(m.group(1)) if m else None
        if v is None:
            out.append((lv, code, msg)); continue
        cite = ', '.join(v.get('citations', []))
        if v['answer'] == 'satisfied':
            out.append(('ok', 'J1', f'{m.group(1)} judged satisfied by {v["judge_model"]} (cites {cite})'))
        elif v['answer'] == 'violated':
            out.append(('error', 'J1', f'{m.group(1)} judged VIOLATED by {v["judge_model"]}: {v.get("case") or v.get("why")}'))
        else:
            out.append(('warn', 'J1', f'{m.group(1)}: the judge cannot tell; a person decides'))
    return out, led


# ---------------------------------------------------------------- one spec: what only fllc knows
def examples_summary(epath):
    """the page summarises examples itself; only the fields it uses are kept (the files are large)"""
    if not os.path.exists(epath):
        return None
    return [{'id': e['id'], 'about': e['about'], 'status': e.get('status'),
             'situation': {'cmd': e.get('situation', {}).get('cmd')}, 'expect': {'reasons': e['expect'].get('reasons', [])}}
            for e in json.load(open(epath))]

def model(path):
    """the raw material for one spec: its source, fllc's findings (judge verdicts merged), verdicts, examples.
    The page reads the spec itself (fll-parse.js), so a .fll file opened in the browser looks the same."""
    with open(path, encoding='utf-8') as f:
        raw = f.read()
    rel = shown(path)
    out = {'path': rel, 'source': raw}
    try:
        spec = fllc.check_text(raw, path=path)
        linked = fllc.link(raw, path, [])                 # with the words it takes from other contexts written out
        if linked != raw:
            out['linked'] = linked
    except fllc.SpecError as e:
        out['findings'] = [{'level': 'error', 'code': 'S0', 'msg': str(e)}]
        return out
    findings, led = judged(spec.findings, re.sub(r'\.fll$', '.verdicts.json', path))
    out['findings'] = [{'level': a, 'code': b, 'msg': c} for a, b, c in findings]
    out['verdicts'] = list(led.values())
    out['examples'] = examples_summary(re.sub(r'\.fll$', '.examples.json', path))
    out['inherited'] = [{'id': x['id'], 'rank': x['rank'], 'text': x['text'], 'about': None, 'kind': x.get('kind'),
                         'inherited': x['inherited']} for x in spec.inherited if x.get('kind') != 'build']
    out['context'] = spec.context
    out['counts'] = {k: sum(1 for f in findings if f[0] == k) for k in ('ok', 'error', 'warn', 'info')}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('specs', nargs='*')
    ap.add_argument('-o', '--out', help='the page to write; without it: next to where you stand, or viz/fll-visualizer.html when no spec is named')
    ap.add_argument('--json', help='also write the data as JSON to this path')
    ap.add_argument('--home', help='link shown as "What is FLL?" (e.g. ../ on the website)')
    a = ap.parse_args()
    paths = [os.path.abspath(p) for p in a.specs] or \
        [p for g in DEFAULT_GLOBS for p in sorted(glob.glob(os.path.join(ROOT, g)))]
    a.out = a.out or ('fll-visualizer.html' if a.specs else os.path.join(HERE, 'fll-visualizer.html'))
    for place in filter(None, (a.out, a.json)):                # before the work, and before one of the two is there
        keeps(place)
    data = []
    for p in paths:
        m = model(p)
        data.append(m)
        c = m.get('counts') or {}
        print(f'{m["path"]}: {m.get("context", "?")}, {c.get("ok", 0)} proved, {c.get("error", 0)} errors, '
              f'{c.get("warn", 0)} warnings', file=sys.stderr)
    blob = json.dumps({'specs': data}, ensure_ascii=False).replace('</', '<\\/')
    parser = open(os.path.join(HERE, 'fll-parse.js')).read().replace('</', '<\\/')
    page = open(os.path.join(HERE, 'template.html')).read()
    page = page.replace('/*__FLL_HOME__*/null', json.dumps(a.home))
    page = page.replace('/*__FLL_PARSE__*/', parser).replace('/*__FLL_DATA__*/null', blob)
    save(a.out, page)
    if a.json:
        save(a.json, json.dumps({'specs': data}, ensure_ascii=False, indent=1))
    print(f'wrote {os.path.relpath(a.out)} ({len(page) // 1024} KB, {len(data)} specs)', file=sys.stderr)
    sys.exit(1 if any((m.get('counts') or {'error': 1})['error'] for m in data) else 0)


if __name__ == '__main__':
    main()
