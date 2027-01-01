"""Stored judgments of the axioms: pinned to the text of what was judged, and valid while that text is unchanged."""
import hashlib, json, os, re
import fllc
from core.whole import put
from .doc import Doc, fields_of, item_text


def spec_doc_of(spec):
    return doc_of(spec.raw, spec) if hasattr(spec, 'raw') else None


def doc_of(text, spec):
    """the text of a spec by its statements, with what other specs ask of it (`Platform.O1`): that stands in their files, and a judgment leans on it all the same"""
    doc = Doc(text)
    doc.inherited = {a['id']: f'{a["rank"]} {a["text"]}' for a in spec.inherited}
    return doc


def pins_for(doc, ids):
    out = {}
    for i in ids:
        f = doc.find(i)
        if f:
            out[i] = hashlib.sha256(item_text(f[2]).encode()).hexdigest()[:12]
        elif i in getattr(doc, 'inherited', {}):
            out[i] = hashlib.sha256(doc.inherited[i].encode()).hexdigest()[:12]
        else:
            s = doc.find('settings')
            if s and i in fields_of('settings', s[2]):
                out[i] = hashlib.sha256(fields_of('settings', s[2])[i][0].encode()).hexdigest()[:12]
    return out


def fact_current(v, doc):
    """a stored judgment (judged fact) holds while every statement it was pinned to is unchanged, and no other came or went"""
    if doc is None or 'pins' not in v:
        return False
    return pins_for(doc, v['pins']) == v['pins'] and same_statements(v, doc)


def statements(doc):
    """a short mark of which statements the spec has. A new action may break what an older judgment found in order, and no pin sees that"""
    names = sorted(f'{section} {it["key"]}' for section, _, items in doc.sections if section != 'axioms' for it in items if it['key'])
    return hashlib.sha256('\n'.join(names).encode()).hexdigest()[:12]


def same_statements(v, doc):
    """false when statements came or went since. A judgment from before this was kept does not know"""
    return v.get('statements') in (None, statements(doc))


def pinned(v, doc, names):
    """this judgment, held to these statements as they are now"""
    v.update(pins=pins_for(doc, names), statements=statements(doc))


def pin_verdicts(path):
    """turn the judge's verdicts into stored judgments: pin each one to the exact text of what it judged"""
    vp = re.sub(r'\.fll$', '.verdicts.json', path)
    led = json.load(open(vp))
    text = fllc.read_spec(path)
    spec = fllc.Spec(text, path)
    doc = doc_of(text, spec)
    about = {a['id']: a.get('about') or [] for a in spec.axioms}
    for v in led:
        pinned(v, doc, [v['axiom']] + about.get(v['axiom'], []) + v.get('citations', []))
    put({vp: json.dumps(led, indent=1, ensure_ascii=False)})
    return led


def repin(old_spec, new_spec, verdicts):
    """after a rewording that same.py calls the same: a judgment that was current for the old text is pinned to the new one;
    one that was outdated stays so. Returns how many moved"""
    old, new = (x if isinstance(x, Doc) else Doc(x) for x in (old_spec, new_spec))
    moved = 0
    for v in verdicts:
        if fact_current(v, old):
            pins = pins_for(new, v['pins'])
            if set(pins) == set(v['pins']):
                v['pins'], moved = pins, moved + 1
                if 'statements' in v:
                    v['statements'] = statements(new)
    return moved


def repin_file(path, before):
    """`repin` for the judgments stored next to a spec, given the file as it was; how many moved"""
    vp = re.sub(r'\.fll$', '.verdicts.json', path)
    with open(vp, encoding='utf-8') as f:
        led = json.load(f)
    moved = repin(*(doc_of(text, fllc.Spec(text, path)) for text in (fllc.read_spec(before), fllc.read_spec(path))), led)
    put({vp: json.dumps(led, indent=1, ensure_ascii=False)})
    return moved


def load_verdicts(path):
    vp = re.sub(r'\.fll$', '.verdicts.json', path or '')
    if path and os.path.exists(vp):
        return {v['axiom']: v for v in json.load(open(vp))}
    return {}
