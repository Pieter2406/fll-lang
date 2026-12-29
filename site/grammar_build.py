#!/usr/bin/env python3
"""Builds the grammar page (docs/grammar/index.html) from site/grammar.html, with grammar/fll.grammar and grammar/grammar.js put
in. Stops when an example on the page is not what the page says of it: every ✓ must be FLL, every ✗ must not be."""
import json, os, re, shutil, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'checker'))
import grammar

SECTION_RULE = {'promises': 'Promise', 'axioms': 'Axiom', 'obligations': 'Obligation', 'queries': 'Query', 'uses': 'UsesLine', 'publishes': 'Published'}


def faults(page):
    """what the page says that the grammar does not"""
    G = grammar.the()
    data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S)[1])
    reads = lambda rule, text: G.read(text, rule)[0] is not None
    for s in data['steps']:
        for rule, good, bad in ((s['box'], s['good'], s.get('bad', [])), (s.get('box2'), s.get('good2', []), [])):
            yield from (f'{s["id"]}: not a {rule}: {t}' for t, _ in good if not reads(rule, t))
            yield from (f'{s["id"]}: is a {rule} after all: {t}' for t in bad if reads(rule, t))
        for sec, text, _ in s.get('table', []):
            for t in re.split(r'(?<=\)), ', text) if sec == 'publishes' else [text]:
                if not reads(SECTION_RULE[sec], t):
                    yield f'{s["id"]}: not a {SECTION_RULE[sec]}: {t}'
        yield from (f'{s["id"]}: no rule {r}' for r in s['rules'] if r not in G.rules)
    small, wrong, story = (grammar.check(x['text']) for x in data['samples'])
    if small or story:
        yield f'a sample is not FLL: {small + story}'
    if len(wrong) != 5:
        yield f'the sample with five mistakes has {len(wrong)}: {wrong}'
    shape = '\n'.join(re.sub(r'<[^>]*>', '', l) for l in re.findall(r'<pre>(.*?)</pre>', page.split('id="shape"')[1].split('</section>')[0]))
    if grammar.check(shape):
        yield f'the spec that shows the shape is not FLL: {grammar.check(shape)}'


def build(page):
    with open(os.path.join(ROOT, 'grammar', 'grammar.js'), encoding='utf-8') as f:
        js = f.read()
    with open(grammar.GRAMMAR, encoding='utf-8') as f:
        rules = f.read()
    assert '</script' not in js + rules and '/*GRAMMAR_JS*/' in page and '/*GRAMMAR*/' in page
    return page.replace('/*GRAMMAR_JS*/', js).replace('/*GRAMMAR*/', rules)


def main():
    with open(os.path.join(ROOT, 'site', 'grammar.html'), encoding='utf-8') as f:
        page = f.read()
    found = list(faults(page))
    if found:
        sys.exit('\n'.join(found))
    out = os.path.join(ROOT, 'docs', 'grammar')
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(build(page))
    for name in ('fll.grammar', 'grammar.js'):
        shutil.copyfile(os.path.join(ROOT, 'grammar', name), os.path.join(out, name))
    print(f'wrote docs/grammar ({len(grammar.the().rules)} rules)')


if __name__ == '__main__':
    main()
