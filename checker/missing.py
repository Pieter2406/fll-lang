#!/usr/bin/env python3
"""What does a new spec leave out of the app it replaces? Every rule of the old app's specs is held against the new spec.

  python3 checker/missing.py new.fll old.fll [more.fll | folder …]    the subjects of the old app, and what of each the new spec never speaks of
  --list [NAME]     every point that is open, or those whose name starts with NAME (Shop.Shelf.B), each with the statement that comes nearest
  --pin             writes behind each decision what it was about, so that a later change opens it again
  --json            all of it as data

A point is one rule of the old app with all its parts: B7, B7a and B7b are one. A query is a point too. What only stands in a
glossary, or in a setting that no rule names, is not looked at.

No program can tell that two sentences mean the same, so this one compares words and says which of two it is:
  not mentioned   no statement of the new spec shares enough of the words of the point. It is almost surely not there, or under other words.
  look            a statement shares words with it. It may say the same, or only speak of the same thing.
Both are open until somebody decides. Comments and the Answers block say nothing: only statements count. A sentence that sends the reader
to the old app ("as today", "whatever today's Shop does") says nothing either: it hides how much there is, so it is named.

Decisions stand in <new>.old.txt next to the new spec, one per line; `*` at the end stands for every name that starts so, and the longest
name wins:
  Shop.Shelf.B7 | said     | V54, K3                      these statements of the new spec say it
  Shop.Shelf.R* | kept     | cooking stays as it is       to be built as the old rule says: these are counted, since they are work
  Shop.Gifts.G9     | left out | no drawing of names any more
  Shop.Mail.B*      | open     | which of the two briefs stay?

Ends with 1 while a point is open or a decision is wrong, so a spec is not finished before this ends with 0."""
import collections, glob, hashlib, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, grammar
from core.plain import sentences
from rulebook.reading import parts, spaced

FEW = 6            # fewer points than this with one beginning of their id are no subject of their own
ENOUGH = 0.3        # held against the spec of a quite other app, about 1 rule in 15 shares this much of its words by chance
KINDS = ('rule', 'invariant', 'promise', 'axiom', 'query')
HOW = ('said', 'kept', 'left out', 'open')
COMMON = set('''a an the of to and or is are be it its in on at for with by as that this then when what who whom which whose not no none given
yes every each some all any one two three only never always from out so but if does do did has have had can cannot may must was were will than
there here their they them he she him her his also other others another else into after before same different new known optional requires refuses
becomes create means count text date number sum about over under between within without while where how why until again own more most less least
first last next per both such just still even too very much many few get gets go goes come comes stay stays set sets put puts take takes give
gives keep keeps kept show shows shown say says said see sees make makes made way thing things used use uses once twice
mandatory integrity functional business technical max min left right'''.split())


def stem(w):
    """`tickets`, `ticked` and `ticking` as one word: crude, and the same for both specs"""
    w = w.lower()
    if w.endswith('ies') and len(w) > 5:
        return w[:-3] + 'y'
    for end in ('ings', 'ing', 'ed', 'es', 's'):
        if w.endswith(end) and len(w) - len(end) >= 3 and not w.endswith('ss'):
            w = w[:-len(end)]
            break
    if len(w) > 3 and w[-1] == w[-2] and w[-1] not in 'aeiouls':        # planning, plan
        w = w[:-1]
    return w.rstrip('e') if len(w) > 3 else w


def words(text):
    """{stem: a word as it was written} of a text, without the words that every spec is full of"""
    out = {}
    for w in re.findall(r'[^\W\d_]{3,}', spaced(text)):
        if w.lower() not in COMMON:
            out.setdefault(stem(w), w.lower())
    return out


def statements(text):
    """[(name, kind, text without id, rank and comments, its comment)] of what a spec states; a rule carries the name of its command"""
    out = []
    for kind, name, raw, _, command in parts(text):
        if kind not in KINDS or '@' in name:                  # `apply Exists(todo)`: a template, not a rule of this app
            continue
        bare = re.sub(r'\s+', ' ', fllc.uncomment(raw)).strip()
        note = ' '.join(c.strip() for c in re.findall(r'(?m)\s#\s?(.*)$', raw))
        if kind == 'rule':
            bare = command.lstrip('+') + ': ' + re.sub(r'\s*\[[^\[\]]*\]$', '', bare)
        elif kind != 'query':
            bare = re.sub(rf'^{re.escape(name)}\s+(?:(?:mandatory|integrity|functional|business|technical)\s+)?', '', bare)
        out.append((name, kind, bare, note))
    return out


def context(text):
    return (re.search(r'(?m)^context\s+([\w.]+)', text) or [None, '?'])[1]


def points(texts):
    """{name: {'says', 'text'}} of the old specs, one per rule with all its parts, in the order of the files"""
    out = {}
    for text in texts:
        c = context(text)
        for name, kind, bare, note in statements(text):
            p = out.setdefault(f'{c}.{re.sub(r"(?<=[0-9])[a-z]+$", "", name)}', {'kind': kind, 'says': '', 'all': []})
            p['all'].append(bare)
            if kind in ('axiom', 'promise', 'query') and p['kind'] == 'rule' or not p['says']:       # a sentence tells more than a rule
                p['kind'], p['says'] = kind, bare if kind != 'rule' or not note else f'{bare}  ({note})'
    for p in out.values():
        p['text'] = '\n'.join(p.pop('all'))
    return out


def subjects(pts):
    """{subject: its points}: Shop.Shelf.B7 stands under Shop.Shelf.B, as ids are given per subject. Few with one beginning
    stand under their spec: Shop.Shelf"""
    out = collections.defaultdict(list)
    for name in pts:
        c, _, n = name.rpartition('.')
        m = re.match(r'([A-Z][A-Z_]*)\d', n)
        out[c, m[1] if m else ''].append(name)
    few = {k for k, names in out.items() if len(names) < FEW or k[1] in ('', 'I', 'INV')}
    joined = collections.defaultdict(list)
    for (c, pre), names in out.items():
        joined[c if (c, pre) in few else f'{c}.{pre}'] += names
    return joined


def compare(new, olds):
    """(the points, each with the nearest statement and how much of its words that shares; the statements that lean on the old app)"""
    pts, said = points(olds), [s for s in statements(new) if s[1] in KINDS]
    lean = [(n, hidden) for n, _, bare, _ in said if (hidden := sentences(bare)[1])]
    said = [(n, words(sentences(bare)[0])) for n, _, bare, _ in said]
    for p in pts.values():
        p['words'] = words(p['text'])
    seen = collections.Counter(w for _, ws in said for w in ws) + collections.Counter(w for p in pts.values() for w in p['words'])
    total = len(said) + len(pts)
    weight = {w: math.log(total / n) for w, n in seen.items()}                 # a rare word tells more
    everywhere = {w for _, ws in said for w in ws}
    for p in pts.values():
        whole = sum(weight[w] for w in p['words']) or 1
        p['near'], p['share'] = max(((n, sum(weight[w] for w in p['words'] if w in ws) / whole) for n, ws in said),
                                    key=lambda x: x[1], default=(None, 0))
        p['unsaid'] = [shown for w, shown in p['words'].items() if w not in everywhere]
        p['state'] = 'look' if p['share'] >= ENOUGH else 'not mentioned'
    return pts, lean


# ---------------------------------------------------------------- decisions
def pin(names, where, pts, new):
    says = collections.defaultdict(str)
    for n, _, bare, _ in new:
        says[n] += bare
    return hashlib.sha256('\n'.join([pts[n]['text'] for n in names] + [says[w] for w in where]).encode()).hexdigest()[:8]


def decide(text, pts, new):
    """puts each decision on its points. -> (what is wrong with them, the lines with their pin)"""
    wrong, lines, rules = [], [], []
    ids = {s[0] for s in new}
    for raw in text.split('\n'):
        cells = [c.strip() for c in raw.split('|')]
        if not raw.strip() or raw.lstrip().startswith('#'):
            lines.append(raw)
            continue
        name, how, why, was = (cells + [''] * 4)[:4]
        hit = [n for n in pts if (n.startswith(name[:-1]) if name.endswith('*') else n == name)]
        where = [w for w in re.split(r'[,\s]+', why) if w] if how == 'said' else []
        bad = [w for w in where if w not in ids]
        if len(cells) not in (3, 4) or how not in HOW:
            wrong.append(f'"{raw.strip()}" is no decision (name | {" or ".join(HOW)} | where or why)')
        elif not hit:
            wrong.append(f'{name}: the old app has no such rule')
        elif not why:
            wrong.append(f'{name} is {how}: {"which statements say it?" if how == "said" else "why?"}')
        elif bad:
            wrong.append(f'{name} is said by {", ".join(bad)}, and the new spec has no such statement')
        else:
            now = pin(hit, where, pts, new)
            rules.append((len(name), name, hit, how, why, was not in ('', now)))
            raw = ' | '.join([name, how, why, now])
        lines.append(raw)
    for _, name, hit, how, why, stale in sorted(rules, key=lambda r: r[0]):       # the longest name last, so it wins
        for n in hit:
            pts[n].update(decided=how, why=why, stale=stale)
        if stale:
            wrong.append(f'{name} was decided about another text: look again, then --pin')
    return wrong, lines


def is_open(p):
    return p.get('decided', 'open') == 'open' or p['stale']


# ---------------------------------------------------------------- telling
def short(text, n=150):
    return text if len(text) <= n else text[:n].rsplit(' ', 1)[0] + ' …'


def tell(pts, lean, wrong, start=None):
    if start is not None:
        if not any(n.startswith(start) for n in pts):
            print(f'✗ the old app has no rule that starts with {start}')
        for n, p in pts.items():
            if n.startswith(start) and is_open(p):
                near = f'nearest: {p["near"]}' if p['state'] == 'look' else 'not mentioned'
                print(f'{n}  [{near}{"; asked: " + p["why"] if p.get("decided") == "open" else ""}]\n    {short(p["says"], 300)}')
    else:
        print('of the old app             open  not mentioned   words that the new spec never uses')
        for g, names in subjects(pts).items():
            ps = [pts[n] for n in names]
            left = [p for p in ps if is_open(p)]
            if left:
                shown = {stem(w): w for p in left for w in p['unsaid']}
                count = collections.Counter(w for p in left for w in {stem(w) for w in p['unsaid']})
                print(f'  {g:24} {len(left):3}  {sum(p["state"] == "not mentioned" for p in left):3} of {len(ps):3}      '
                      f'{", ".join(shown[w] for w, _ in count.most_common(7))}')
    for n, says in lean:
        print(f'! {n} leans on the old app, and that says nothing by itself: {short(says)}')
    for w in wrong:
        print(f'✗ {w}')
    have = collections.Counter(p['decided'] for p in pts.values() if not is_open(p))
    left = [p for p in pts.values() if is_open(p)]
    print(f'= {len(pts)} points of the old app: {have["said"]} said, {have["kept"]} kept as they are, {have["left out"]} left out, {len(left)} open '
          f'({sum(p["state"] == "not mentioned" for p in left)} not mentioned, {sum(p["state"] == "look" for p in left)} to look at)')


def read(path):
    with open(path, encoding='utf-8') as f:
        text = f.read()
    if wrong := grammar.check(text):
        raise fllc.SpecError(f'{path} line {wrong[0][0]}: {wrong[0][2]}')
    return text


def main():
    args, start = sys.argv[1:], None
    if '--list' in args:
        i = args.index('--list')
        start = args.pop(i + 1) if i + 1 < len(args) and not args[i + 1].startswith('-') and not os.path.exists(args[i + 1]) else ''
    paths = [a for a in args if a not in ('--list', '--pin', '--json')]
    if len(paths) < 2 or any(p.startswith('-') for p in paths):
        sys.exit(__doc__)
    olds = [f for p in paths[1:] for f in (sorted(glob.glob(os.path.join(p, '**', '*.fll'), recursive=True)) if os.path.isdir(p) else [p])]
    try:
        new, old = read(paths[0]), [read(f) for f in olds]
    except (OSError, UnicodeDecodeError, fllc.SpecError) as e:
        sys.exit(f'✗ {e}')
    pts, lean = compare(new, old)
    if not pts:
        sys.exit('✗ there is no rule in the old specs')
    keep, wrong = re.sub(r'\.fll$', '', paths[0]) + '.old.txt', []
    if os.path.exists(keep):
        with open(keep, encoding='utf-8') as f:
            wrong, lines = decide(f.read(), pts, statements(new))
        if '--pin' in args:
            with open(keep, 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines))
            wrong, _ = decide('\n'.join(lines), pts, statements(new))
    if '--json' in args:
        print(json.dumps({'points': {n: {k: v for k, v in p.items() if k != 'words'} | {'open': is_open(p)} for n, p in pts.items()},
                          'leans': dict(lean), 'wrong': wrong}, indent=1, ensure_ascii=False))
    else:
        tell(pts, lean, wrong, start)
    sys.exit(1 if wrong or any(is_open(p) for p in pts.values()) else 0)


if __name__ == '__main__':
    main()
