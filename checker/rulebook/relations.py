"""The relations that stand beside the specs (beside.py): are they right, what belongs to these rules, and which ones may be missing?"""
import os, re
import fllc
from . import beside
from .beside import END                                         # noqa: F401
from .reading import below, parts


def wrong(db):
    """[(file, what is wrong)]"""
    return db.execute('select file, says from wrong order by file, rowid').fetchall()


def told(db):
    """(how many of each kind)"""
    return db.execute('select kind, count(*) from relation group by kind order by kind').fetchall()


def of(db, item, show):
    """the lines on the relations of one item. show: what to write of an item"""
    out = []
    for src, dst, article, kind, why in db.execute('select src, dst, article, kind, why from relation where src = ? or dst = ? order by kind, rowid', (item, item)):
        far = article if dst is None else show(dst if src == item else src)
        out.append((kind if src == item else beside.KINDS[kind]) + f' {far}' + (f'\n      {why}' if why else ''))
    return out


def around(root, contexts, ids=None):
    """[a line for each relation between rules of these contexts and of others]. It reads only the files that it needs, so it may be used on a large folder"""
    files = [f for f in below(root, beside.END)] + ([p] if os.path.isfile(p := beside.path_of(os.path.normpath(root))) else [])
    ends, specs = [], {}
    for f in files:
        rs = [r for r in beside.load(f)['relations'] if r['kind'] in beside.KINDS]
        own = rs and os.path.isfile(f[:-len(beside.END)] + '.fll') and context_of(f[:-len(beside.END)] + '.fll')
        if own:
            specs[own] = f[:-len(beside.END)] + '.fll'
            ends += [(own, r) for r in rs]
    out, far = [], None
    for own, r in ends:
        if own in contexts and (ids is None or r['from'] in ids):
            to, _, name = r['to'].rpartition('.')
            far = far or {context_of(f): f for f in below(root)}
            out.append((f'{own}.{r["from"]}', r['kind'], r['to'], text_of(far.get(to), name), r.get('why')))
        elif own not in contexts and (near := next((c for c in contexts if r['to'] == c or r['to'].rpartition('.')[0] == c), None)):
            if ids is None or r['to'] == near or r['to'].rpartition('.')[2] in ids:
                out.append((r['to'], beside.KINDS[r['kind']], f'{own}.{r["from"]}', text_of(specs[own], r['from']), r.get('why')))
    return [f'- {a} {kind} {b}' + (f', because {why}' if why else '') + (f': {text}' if text else '') for a, kind, b, text, why in out]


def context_of(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        m = re.search(r'(?m)^context +(\S+)', f.read(2000))
    return m and m[1]


def text_of(path, name):
    """what a rule says, on one line"""
    if path:
        for _, n, body, _, _ in parts(fllc.read_spec(path)):
            if n == name or fllc.one_word(n) == name:
                return '`' + ' '.join(' '.join(l.split('#')[0] for l in body.split('\n')).split()) + '`'


def may_be(read):
    """[(file, what the text says that looks like a relation)]: another spec named in a remark, an event of another spec. Somebody decides"""
    out, have = [], set()
    sent = {}
    for _, f, s, _ in read:
        for r in s.rules:
            for e in re.findall(r'\bemits (\w+)\(', r.get('text') or ''):
                sent.setdefault(e, set()).add((s.context, r['cmd']))
        have |= {(s.context, r['to'].rpartition('.')[0] or r['to']) for r in beside.of(f)['relations']}
    for _, f, s, text in read:
        uses = {s.context, *s.uses, *(d.get('from') for d in s.terms.values())}
        others = {os.path.basename(g): o.context for _, g, o, _ in read if o.context not in uses}
        for n, line in enumerate(text.split('\n'), 1):
            remark = line.partition('#')[2]
            for c in sorted({c for b, c in others.items() if re.search(rf'(?<![\w/-]){re.escape(b)}\b', remark)} | {c for c in others.values() if '.' in c and re.search(rf'\b{re.escape(c)}\b', remark)}):
                if (s.context, c) not in have:
                    out.append((f'{f}:{n}', f'{s.context} names {c}: {remark.strip()[:140]}'))
        for e, who in sent.items():
            for c, cmd in sorted(who):
                if c in others.values() and (s.context, c) not in have and re.search(rf'\b{e}\b', text):
                    out.append((f, f'{s.context} speaks of {e}, which {c}.{cmd} sends'))
    return out
