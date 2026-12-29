#!/usr/bin/env python3
"""FLL scorecard: size, proofs, protection, and automatic single-point mutants caught by the checker.
Usage: python3 scorecard.py [label]  -> prints a table and appends it to scorecard.md"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fllc import check_text, read_spec, SpecError, uncomment
import examples as EX
import increments as I

HERE = os.path.dirname(os.path.abspath(__file__))
SPECS = ['../examples/room-booking.fll', '../examples/leave.fll', '../self/fll.fll']

def size(text):
    code = [uncomment(l) for l in text.split('\n')]
    code = [l for l in code if l.strip()]
    return len(code), sum(len(re.findall(r'\w+|[^\w\s]', l)) for l in code)

def bad(spec):
    return {(f[1], f[2]) for f in spec.findings if f[0] in ('error', 'warn')}

def rule_fields(text):
    """the reject rules of a spec: (id, {field: text}) with the fields that hold a condition"""
    doc = I.Doc(text)
    out = []
    for it in (doc.section('rules') or [0, 0, []])[2]:
        f = I.fields_of('rules', it)
        conds = {k: f[k][0] for k in ('when', 'requires', 'if') if k in f}
        if it['key'] and conds:
            out.append((it['key'], conds))
    return out

def changed(text, rid, field, old, new):
    doc = I.Doc(text)
    I._apply_op(doc, I.Op('set', target=rid, field=field, new=I.norm(new), old=I.norm(old)))
    return doc.text()

def mutants(text):
    """delete one reject rule, or flip one comparison in it"""
    out = []
    for rid, conds in rule_fields(text):
        doc = I.Doc(text)
        I._apply_op(doc, I.Op('retire', target=rid))
        out.append((f'delete {rid}', doc.text()))
        for old, new in [('≤', '<'), ('<', '≤'), ('≥', '>'), ('>', '≥'), (' and ', ' or '), (' is not ', ' is ')]:
            for field, body in conds.items():
                k = body.find(old)
                if k >= 0:
                    out.append((f'{rid}: {old.strip()}→{new.strip()}', changed(text, rid, field, body, body[:k] + new + body[k + len(old):])))
                    break
    return out

def other_mutants(text):
    """mutant kinds the example generator does not aim at: a number +1, 'or' -> 'and'"""
    out = []
    for rid, conds in rule_fields(text):
        for field, body in conds.items():
            m = re.search(r'(?<![\w.])(\d+)(?![\w.])', body)
            if m:
                out.append((f'{rid}: {m.group(1)}+1', changed(text, rid, field, body, body[:m.start()] + str(int(m.group(1)) + 1) + body[m.end():])))
            if ' or ' in body:
                out.append((f'{rid}: or→and', changed(text, rid, field, body, body.replace(' or ', ' and ', 1))))
    return out

def judge(path, mt, base):
    try:
        sp = check_text(mt)
    except SpecError:
        return 1, 1
    if bad(sp) - base:
        return 1, 1
    try:
        return 0, int(bool(EX.check(path, text=mt, first_only=True)[1]))
    except Exception:
        return 0, 1

def main():
    label = sys.argv[1] if len(sys.argv) > 1 else 'run'
    rows = []
    for rel in SPECS:
        text = read_spec(os.path.join(HERE, rel))
        spec = check_text(text)
        n = lambda lv: sum(1 for f in spec.findings if f[0] == lv)
        opaque = sum(1 for f in spec.findings if f[1] == 'A1')
        base = bad(spec)
        ms = mutants(text)
        path = os.path.join(HERE, rel)
        EX.generate(path)                       # proposed examples ...
        exs = __import__('json').load(open(path.replace('.fll', '.examples.json')))
        for e in exs:
            e['status'] = 'approved'            # ... approved (here: simulated person; in real use a person reviews them)
        __import__('json').dump(exs, open(path.replace('.fll', '.examples.json'), 'w'), indent=1)
        n_ex, f0 = EX.check(path)
        from multiprocessing import Pool
        with Pool(4) as pool:
            res = pool.starmap(judge, [(path, mt, base) for _, mt in ms])
        by_checker = sum(a for a, _ in res)
        caught = sum(b for _, b in res)
        om = other_mutants(text)
        with Pool(4) as pool:
            res2 = pool.starmap(judge, [(path, mt, base) for _, mt in om])
        other = f'{sum(b for _, b in res2)}/{len(om)}'
        print(f'  {rel}: {caught}/{len(ms)} mutants caught', flush=True)
        lines, toks = size(text)
        rows.append((os.path.basename(rel), lines, toks, n('ok'), n('error'), n('warn'), opaque,
                     f'{spec.metrics["protected"]}/{spec.metrics["rejects"]}', f'{by_checker}/{len(ms)}', f'{caught}/{len(ms)}', other, f'{n_ex} ({len(f0)} fail)'))
    head = '| spec | lines | tokens | proved | errors | warnings | opaque/abstract | rules relied on by proofs | mutants caught by proofs | … by proofs + examples | other mutants (number +1, or→and) | approved examples |'
    out = [f'\n### {label}', head, '|' + '---|' * 12] + ['| ' + ' | '.join(map(str, r)) + ' |' for r in rows]
    print('\n'.join(out))
    with open(os.path.join(HERE, 'scorecard.md'), 'a') as f:
        f.write('\n'.join(out) + '\n')

if __name__ == '__main__':
    main()
