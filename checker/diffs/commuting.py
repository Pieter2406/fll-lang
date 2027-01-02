"""Do two increments commute? By their texts, and by what fllc can read of the spec with one or both (D1-D3)."""
import re
import fllc
from core import contexts
from .lines import IncError, norm, strip_comment
from .doc import Doc, canonical_hash
from .increment import Op
from .apply import apply, apply_all


def footprint(inc, known):
    """writes: {(id, field)} (field '*' = the whole item); reads: ids the increment's new text mentions"""
    writes, reads, adds = set(), set(), set()
    for op in inc.changes:
        if op.kind == 'add':
            writes.add((op.target, '*')); adds.add(op.target)
            text = ' '.join(op.item['lines'])
        elif op.kind == 'retire':
            writes.add((op.target, '*')); text = ''
        elif op.kind == 'set':
            writes.add((op.target, op.field)); text = op.new
        elif op.kind in ('add_in', 'remove_in'):
            writes.add((op.target, op.field + (f':{op.value}' if op.what == 'value' else '')))
            text = op.value if op.kind == 'add_in' and op.what != 'value' else ''
        else:
            writes.add((op.target, f'when:{op.value}')); text = op.value
        for k in known:
            if k != op.target and re.search(r'(?<![\w])' + re.escape(k) + r'(?![\w])', text):
                reads.add(k)
    return writes, reads, adds


def new_text(inc):
    """the words an increment brings into the spec"""
    return ' '.join(norm(' '.join(strip_comment(l) for l in o.item['lines'])) if o.kind == 'add' else
                    o.new if o.kind == 'set' else o.value if o.kind in ('add_part', 'add_in') else '' for o in inc.changes)


_READ = {}


def read_errors(text, incs, path=None):
    """what fllc cannot read in the spec with these increments (no proofs); None when they do not apply"""
    try:
        t = apply_all(text, incs)
    except IncError:
        return None
    key = (t, path, contexts.OTHERS)
    if key not in _READ:
        try:
            r = fllc.check_text(t, light=True, path=path)
            _READ[key] = {fkey(f) for f in (r[0] if isinstance(r, tuple) else r).findings if f[0] == 'error'}
        except fllc.SpecError as e:
            _READ[key] = {('error', 'READ', str(e))}
    return _READ[key]


def says_word(op, words):
    """`kind is big`, `some heavy Box b`: fllc takes a value or a meaning that another field or term has, so its errors do not tell"""
    if op.what == 'meaning' and op.field.startswith('is '):        # `some heavy Box b`, `b is heavy`
        w = re.escape(op.field[3:])
        return re.search(rf'\b(?:{w} {re.escape(op.target)}|is (?:not )?{w})\b', re.sub(r'\w+ is [\w ]+? means ', '', words), re.I)
    return op.what == 'value' and re.search(rf'\b{op.field}\s+(?:is|=|≠|becomes)\s+(?:not\s+)?(?:\w+(?:,| or)\s+)*{op.value}\b', words)


def parts_between(text, me, other, path=None, quick=False):
    """(needs, clashes): `other` uses a part of a term, or a setting, that `me` adds or takes away; quick: by the words alone"""
    ins = [o for o in me.changes if o.kind in ('add_in', 'remove_in')]
    for o in me.changes:                                    # `set book.inputs to …`: an input that comes, or goes
        if o.kind == 'set' and o.field == 'inputs':
            try:
                new, old = ([n for n, _ in fllc.Spec(t, path).commands[o.target]['args']] for t in (apply(text, me)[0], text))
            except (IncError, fllc.SpecError, KeyError):
                continue
            ins += [Op(k, what='input', target=o.target, field=n, value=n)
                    for k, xs, ys in (('add_in', new, old), ('remove_in', old, new)) for n in xs if n not in ys]
    if not ins:
        return [], []
    name = lambda o: f'the {o.what} {o.value if o.what == "value" else o.field}' + \
                     (f' of {o.target}' if o.what not in ('setting', 'use', 'published', 'published field') else '')
    adds, gone = ([o for o in ins if o.kind == k] for k in ('add_in', 'remove_in'))
    words = new_text(other)
    needs = [name(o) for o in adds if says_word(o, words)]
    clashes = [name(o) for o in gone if says_word(o, words)]
    clashes += [name(o) for o in gone if o.what == 'field' and re.search(rf'\.{o.field}\b', words)      # also when `me` alone breaks it
                or o.what == 'setting' and re.search(rf'(?<![\w.]){o.field}\b', words)]
    base, mine, alone, both = (None if quick else read_errors(text, x, path) for x in ([], [me], [other], [me, other]))
    if None not in (base, mine, alone, both):
        about = lambda ops, errs: [name(o) for o in ops if any(re.search(r'(?<!\w)' + re.escape(re.sub(r'^is |\(\)$', '',
                                   o.value if o.what == 'value' else o.field)) + r'(?!\w)', e[2]) for e in errs)] or [name(o) for o in ops]
        if adds and alone - base - both:
            needs += about(adds, alone - base - both)
        if gone and both - mine - alone:
            clashes += about(gone, both - mine - alone)
    return sorted(set(needs)), sorted(set(clashes))


def commute(text, a, b, path=None, quick=False):
    """returns (ok, clashes, needs): clashes = no order works; needs = one only applies after the other. quick: without what fllc
    reads in the four specs, which takes long on a large one"""
    known = Doc(text).keys() | {o.target for i in (a, b) for o in i.changes if o.kind == 'add'}
    wa, ra, aa = footprint(a, known)
    wb, rb, ab = footprint(b, known)
    terms = {it['key'] for it in (Doc(text).section('glossary') or [0, 0, []])[2]}
    wa, wb = ({(x, '.when' if f == 'when' and x in terms else f) for x, f in w} for w in (wa, wb))   # a field called `when`
    clashes, needs = [], []
    ida = {i for i, _ in wa}; idb = {i for i, _ in wb}
    for x in sorted(aa & ab):
        clashes.append(f'both add {x}')
    for (x, f) in sorted(wa & wb):
        if f != '*' and x not in aa:
            clashes.append(f'both change {x}.{f.split(":")[0]}' + (f' (the part "{f[5:]}")' if f.startswith('when:') else ''))
    for (x, f) in sorted(wa):
        for (y, g) in wb:
            if x == y and f != g and x not in aa | ab and {f, g} & {'*', 'when'} and not (f.startswith('when:') and g.startswith('when:')):
                clashes.append(f'both change {x} ({f if f != "*" else "retire"} / {g if g != "*" else "retire"})')
            elif x == y and f != g and x not in aa | ab and f.startswith('when') and g.startswith('when') and 'when' in (f, g):
                clashes.append(f'both change {x}.when (whole condition and one part)')
            elif x == y and x not in aa | ab and (':' in f) != (':' in g) and f.split(':')[0] == g.split(':')[0]:
                clashes.append(f'both change {x}.{f.split(":")[0]} (one its values, the other its type)')
    retired_a = {o.target for o in a.changes if o.kind == 'retire'}
    retired_b = {o.target for o in b.changes if o.kind == 'retire'}
    for x in sorted(retired_a & rb):
        clashes.append(f'{a.name} retires {x}, which {b.name} uses')
    for x in sorted(retired_b & ra):
        clashes.append(f'{b.name} retires {x}, which {a.name} uses')
    for x in sorted(aa & (rb | (idb - ab))):
        needs.append(f'{b.name} needs {x}, which {a.name} adds')
    for x in sorted(ab & (ra | (ida - aa))):
        needs.append(f'{a.name} needs {x}, which {b.name} adds')
    for me, other in ((a, b), (b, a)):
        n, c = parts_between(text, me, other, path, quick)
        needs += [f'{other.name} needs {x}, which {me.name} adds' for x in n]
        clashes += [f'{me.name} removes {x}, which {other.name} uses' for x in c]
    # and check it for real: both orders defined and equal
    res = []
    for first, second in ((a, b), (b, a)):
        try:
            t, _ = apply(text, first)
            t, _ = apply(t, second)
            res.append(canonical_hash(Doc(t)))
        except IncError as e:
            res.append(None)
            msg = f'{first.name} then {second.name} fails: {e}'
            if not any(first.name in n or second.name in n for n in needs) and not clashes:
                needs.append(msg)
    if res[0] and res[1] and res[0] != res[1] and not clashes:
        place = lambda inc: {o.value.split(' ', 1)[1] for o in inc.changes if o.kind == 'add_in' and o.what == 'refusal'}
        clashes += [f'both put a refusal {p}: say in one of them where it stands next to the other one' for p in sorted(place(a) & place(b))] or ['the two orders give different specs']
    return not clashes and not needs, sorted(set(clashes)), sorted(set(needs))


def fkey(f):
    """what a finding is about, without counts and details that change when other statements are added"""
    lv, code, msg = f
    msg = re.sub(r'\([^()]*\)', '', msg.split(': counterexample')[0])
    return lv, code, norm(re.sub(r'\d+', '#', msg))
