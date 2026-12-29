"""Are two increments independent? Commuting, no proof lost on the combined spec, and a grade (D1, D10)."""
import hashlib, os, re
import fllc
from core import contexts
from .lines import IncError
from .doc import fields_of
from .apply import apply_all
from .commuting import commute, fkey, footprint
from .judgments import fact_current, load_verdicts, spec_doc_of


def findings(text, path=None):
    try:
        spec = fllc.check_text(text, path=path)
    except fllc.SpecError as e:
        return None, {('error', 'READ', str(e))}
    return spec, {f for f in spec.findings if f[0] in ('ok', 'error', 'warn')}


HIDDEN = re.compile(r'\b(count of|sum of)\b')


def touched_ids(incs):
    return {o.field if o.target == 'settings' else o.target for i in incs for o in i.changes}


def grade(spec, incs, verdicts):
    """proved / judged / tested for the statements the increments touch (in the combined spec)"""
    ids = touched_ids(incs)
    opaque = {n for n, f in spec.funcs.items() if f.get('how') == 'gives'}
    texts = {r['id']: r.get('text', '') for r in spec.rules + spec.undone}
    texts.update({x['id']: x['text'] for x in spec.invariants + spec.promises})
    tested = sorted(i for i in ids if i in texts and (HIDDEN.search(texts[i]) or
                    any(re.search(r'\b' + re.escape(f) + r'\(', texts[i]) for f in opaque)))
    axioms = {a['id']: a for a in spec.axioms}
    doc = spec_doc_of(spec)
    mentions = set()
    for i in incs:
        mentions |= footprint(i, doc.keys() | set(fields_of('settings', doc.find('settings')[2]) if doc.find('settings') else ()))[1]
    judged, stale = [], []
    for ax in axioms.values():
        about = set(ax.get('about') or [])
        v = verdicts.get(ax['id'])
        cites = set(v.get('citations', [])) if v else set()
        if ax['id'] in ids or (about | cites) & (ids | mentions):
            judged.append(ax['id'])
            if not v or not fact_current(v, doc):
                stale.append(ax['id'])
    g = 'tested' if tested else 'judged' if judged else 'proved'
    return g, tested, judged, stale


_MEMO = {}


def check_text_raw(text, path):
    key = (hashlib.sha256(text.encode()).hexdigest(), path, contexts.OTHERS)
    if key in _MEMO:
        return _MEMO[key]
    spec, fs = findings(text, path)
    _MEMO[key] = (spec, fs)
    if spec is not None:
        spec.raw = fllc.link(text, path, [])               # a judgment also rests on the words taken from other specs
    return spec, fs


def independent(text, a, b, path=None, examples=False):
    """the full check of D1: commute + non-interference, graded"""
    ok_c, clashes, needs = commute(text, a, b, path)
    res = {'pair': [a.name, b.name], 'commute': ok_c, 'clashes': clashes, 'needs': needs,
           'interference': [], 'grade': None}
    if clashes or any('fails' in n for n in needs):
        res['independent'] = False
        return res
    _, fs = check_text_raw(text, path)
    _, fa = check_text_raw(apply_all(text, [a]), path)
    _, fb = check_text_raw(apply_all(text, [b]), path)
    sab, fab = check_text_raw(apply_all(text, [a, b]), path)
    for who, mine in (('the spec before the stories', fs), (a.name, fa), (b.name, fb)):
        for lv, code, m in sorted(mine):                   # no verdict on the pair …
            if lv == 'error' and code in ('READ', 'SY') and (mine is fs or m.startswith('--others ')):
                raise IncError(m if m.startswith('--others ') else f'{who} cannot be read: {m}')    # … when the spec cannot be read,
            if lv == 'error' and ' does not publish ' in m:                                         # or a word is not given yet
                raise IncError(f'{who}: {contexts.not_given(m, contexts.OTHERS)}')
    K = lambda fs_: {fkey(f) for f in fs_}
    ks, ka, kb, kab = K(fs), K(fa), K(fb), K(fab)
    for mine, other, who in ((fa, kb, a.name), (fb, ka, b.name)):
        for f in sorted(mine):
            k = fkey(f)
            if f[0] == 'ok' and k not in kab and (k not in ks or k in other):
                res['interference'].append(f'{who}: proof lost on the combined spec: [{f[1]}] {f[2][:140]}')
    for f in sorted(fab):
        if f[0] in ('error', 'warn') and fkey(f) not in ka | kb:
            res['interference'].append(f'new {f[0]} on the combined spec: [{f[1]}] {f[2][:140]}')
    if sab is not None:
        g, tested, judged, stale = grade(sab, [a, b], load_verdicts(path))
        res.update(grade=g, hidden=tested, principles=judged, to_judge=stale)
        if examples and tested and path and os.path.exists(re.sub(r'\.fll$', '.examples.json', path)):
            import examples as ex
            n, fails = ex.check(path, text=apply_all(text, [a, b]))
            res['examples'] = {'checked': n, 'failed': fails}
            for i, f in fails:
                res['interference'].append(f'example {i} fails on the combined spec: {f}')
        elif tested:
            res['examples'] = 'not replayed (add --examples)'
    res['independent'] = not res['interference'] and not needs
    return res
