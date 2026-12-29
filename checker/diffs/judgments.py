"""Stored judgments of the axioms: pinned to the text of what was judged, and valid while that text is unchanged."""
import hashlib, json, os, re
import fllc
from .doc import Doc, fields_of, item_text


def spec_doc_of(spec):
    return Doc(spec.raw) if hasattr(spec, 'raw') else None


def pins_for(doc, ids):
    out = {}
    for i in ids:
        f = doc.find(i)
        if f:
            out[i] = hashlib.sha256(item_text(f[2]).encode()).hexdigest()[:12]
        else:
            s = doc.find('settings')
            if s and i in fields_of('settings', s[2]):
                out[i] = hashlib.sha256(fields_of('settings', s[2])[i][0].encode()).hexdigest()[:12]
    return out


def fact_current(v, doc):
    """a stored judgment (judged fact) holds while every statement it was pinned to is unchanged"""
    if doc is None or 'pins' not in v:
        return False
    return pins_for(doc, v['pins']) == v['pins']


def pin_verdicts(path):
    """turn the judge's verdicts into stored judgments: pin each one to the exact text of what it judged"""
    vp = re.sub(r'\.fll$', '.verdicts.json', path)
    led = json.load(open(vp))
    text = fllc.read_spec(path)
    doc, spec = Doc(text), fllc.Spec(text, path)
    about = {a['id']: a.get('about') or [] for a in spec.axioms}
    for v in led:
        v['pins'] = pins_for(doc, [v['axiom']] + about.get(v['axiom'], []) + v.get('citations', []))
    json.dump(led, open(vp, 'w'), indent=1, ensure_ascii=False)
    return led


def repin(old_spec, new_spec, verdicts):
    """after a rewording that same.py calls the same: a judgment that was current for the old text is pinned to the new one;
    one that was outdated stays so. Returns how many moved"""
    old, new = Doc(old_spec), Doc(new_spec)
    moved = 0
    for v in verdicts:
        if 'pins' in v and pins_for(old, v['pins']) == v['pins']:
            pins = pins_for(new, v['pins'])
            if set(pins) == set(v['pins']):
                v['pins'], moved = pins, moved + 1
    return moved


def repin_file(path, before):
    """`repin` for the judgments stored next to a spec, given the file as it was; how many moved"""
    vp = re.sub(r'\.fll$', '.verdicts.json', path)
    with open(vp, encoding='utf-8') as f:
        led = json.load(f)
    moved = repin(fllc.read_spec(before), fllc.read_spec(path), led)
    with open(vp, 'w', encoding='utf-8') as f:
        json.dump(led, f, indent=1, ensure_ascii=False)
    return moved


def load_verdicts(path):
    vp = re.sub(r'\.fll$', '.verdicts.json', path or '')
    if path and os.path.exists(vp):
        return {v['axiom']: v for v in json.load(open(vp))}
    return {}
