#!/usr/bin/env python3
"""Which words and limits do the apps of one suite have in common, and do they agree? A report: it changes no spec.

  python3 checker/drift.py FOLDER                          print the report; -o FILE writes it as Markdown
  python3 checker/drift.py FOLDER say "limit code_minutes" ask|meant|share "why" [--by NAME]
                                                           keep what a person or an AI found out about one of them

An app is a folder below FOLDER with the spec of the same name next to it (shop.fll and shop/). Two apps that take a word
from one owner (`Household: Owner`) agree by construction, so such a word is not in the report.

  limit   a setting with the same name in two apps, or a name that says the same in other words (max_tries, tries_max)
          or starts with the same word (disk_alert, disk_attention). A number written inside a rule or an axiom is not seen.
  word    a glossary term with the same name in two apps that looks like the same idea: both are roles, or they share two fields,
          or a field with another type, or half of the words of the shorter definition, or one definition names the other app.
          Of the rest only the names are listed.

The answers stand in FOLDER/drift.json. Each is pinned to what was compared: when a value or a definition changes, the finding is new
again. ask: it is not clear whether the difference is meant, a person decides; meant: two ideas or two needs; share: the same idea
with the same content, one owner could publish it. Exit code 0; with --check 1 when something has no answer yet.
"""
import collections, glob, hashlib, itertools, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc
from core import ends
from core.whole import page as save, put

SAYS = {'ask': 'For a person to decide', 'share': 'The same twice: one place would do', 'meant': 'Different on purpose'}
# words in the name of a limit that say how much or in what unit, not of what
GENERIC = set('max min most least first last second third limit count from to until of an a per at for not own total '
              'days day hours hour minutes minute seconds ms kb mb px cm percent cents'.split())
PLAIN = set('that with from this which when their they them have been only each into what whose person listed setting'.split())


def app_of(path, root):
    first, *rest = os.path.relpath(path, root).split(os.sep)
    return first if rest else first[:-4]


def read(root):
    """[(app, path below root, Spec)] of every spec in the folder; a spec that cannot be read is an error, never left out"""
    out = []
    for f in sorted(glob.glob(os.path.join(root, '**', '*.fll'), recursive=True)):
        with open(f, encoding='utf-8') as h:
            s = fllc.whole(h.read(), f)
        out.append((app_of(f, root), os.path.relpath(f, root), s))
    return out


def subject(name):
    return frozenset(w for w in name.split('_') if w not in GENERIC)


def akin(a, b):
    """do two names of limits speak of the same thing?"""
    x, y, one, two = subject(a), subject(b), a.split('_'), b.split('_')
    return bool(x) and (x == y or one[0] == two[0] and one[0] not in GENERIC and len(one) > 1 and len(two) > 1
                        and not GENERIC & set(one[1:] + two[1:]))


def limits(specs):
    found = collections.defaultdict(list)
    for app, path, s in specs:
        for n, v in s.settings.items():
            rule = next((f'{r["cmd"]}: {r["text"]}' for r in s.rules if re.search(rf'\b{n}\b', r.get('text') or '')), None)
            rule = rule or next((f'{x["id"]}: {x["text"]}' for x in s.invariants if re.search(rf'\b{n}\b', x['text'])), '')
            found[n].append({'app': app, 'in': path, 'name': n, 'value': v['default'], 'clock': v['clock'], 'rule': ' '.join(rule.split())})
    groups = {n: {n} for n in found}
    for a, b in itertools.combinations(sorted(found), 2):
        if akin(a, b) and len({x['app'] for x in found[a] + found[b]}) > 1:
            both = groups[a] | groups[b]
            for n in both:
                groups[n] = both
    for names in sorted({tuple(sorted(g)) for g in groups.values()}):
        rows = [x for n in names for x in found[n]]
        if len({x['app'] for x in rows}) > 1:
            yield {'key': 'limit ' + ' / '.join(names), 'rows': rows, 'pin': [[x['in'], x['name'], x['value']] for x in rows]}


def kind(ft):
    k = {'ref': ft.get('T'), 'enum': ' | '.join(ft.get('vals') or ())}.get(ft['k'], ft.get('word') or ft['k'])
    return ('optional ' if ft.get('opt') else '') + str(k)


def alike(a, b):
    """why two entries with the same name may be the same idea; None when nothing says so"""
    if a['person'] and b['person']:
        return 'both are roles'
    shared = [f for f in a['fields'] if f in b['fields']]
    other = [f for f in shared if kind(a['fields'][f]) != kind(b['fields'][f])]
    if other:
        return 'another type for ' + ', '.join(f'{f} ({kind(a["fields"][f])}; {kind(b["fields"][f])})' for f in other)
    if len(shared) > 1:
        return 'share the fields ' + ', '.join(shared)
    x, y = ({w for w in re.findall(r'[^\W\d_]{4,}', d['def'].lower())} - PLAIN for d in (a, b))
    both = sorted(x & y)
    if len(both) > 1 and 2 * len(both) >= min(len(x), len(y)):
        return 'both definitions say ' + ', '.join(both)
    return None


def names(a, b):
    """does the definition of a name the app of b? (`the bridge` is finance-bridge)"""
    if any(re.search(rf'\b{re.escape(n)}\b', a['d']['def'], re.I) for n in {b['app'], b['app'].split('-')[-1]}):
        return f'the definition in {a["app"]} names {b["app"]}'


def words(specs):
    """(the findings, the names that only happen to be the same)"""
    found, out, chance = collections.defaultdict(list), [], []
    for app, path, s in specs:
        for n, d in s.terms.items():
            if not d.get('from'):
                found[n].append({'app': app, 'in': path, 'd': d})
    for n, rows in sorted(found.items()):
        if len({x['app'] for x in rows}) < 2:
            continue
        why, keep = [], []
        for a, b in itertools.combinations(rows, 2):
            w = (alike(a['d'], b['d']) or names(a, b) or names(b, a)) if a['app'] != b['app'] else None
            if w:
                why.append(w)
                keep += [x for x in (a, b) if x not in keep]
        if not why:
            chance.append(n)
            continue
        keep.sort(key=lambda x: x['in'])
        out.append({'key': f'word {n}', 'rows': keep, 'why': sorted(set(why)), 'pin': [[x['in'], x['d']['def'], {f: kind(t) for f, t in x['d']['fields'].items()}] for x in keep]})
    return out, chance


def pin(x):
    return hashlib.sha256(json.dumps(x['pin'], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def answers(root):
    p = os.path.join(root, 'drift.json')
    if not os.path.exists(p):
        return {}
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def cell(s, n=180):
    s = s.replace('|', '\\|')
    return s if len(s) <= n else s[:s.rfind(' ', 0, n)] + ' …'


def shown(x):
    """one finding as Markdown"""
    out = [f'### {x["key"].split(" ", 1)[1]}']
    a = x.get('answer')
    if a:
        out.append(('**Changed since this answer**, so look again: ' if x['stale'] else '') + f'{a["why"]} _({a["by"]})_')
    if x['key'].startswith('limit'):
        clock = lambda r: f'{r["value"] // 60}:{r["value"] % 60:02}' if r['clock'] else str(r['value'])
        out += ['', '| App | Limit | Where it counts |', '|---|---|---|']
        out += [f'| {r["app"]} | `{r["name"]}` **{clock(r)}** | {cell(r["rule"]) or "in no rule or invariant"} ({r["in"]}) |' for r in x['rows']]
    else:
        out += ['', *(f'- {cell(w, 300)}' for w in x['why']), '', '| App | What it means there |', '|---|---|']
        out += [f'| {r["app"]} | {cell(r["d"]["def"])} ({r["in"]}) |' for r in x['rows']]
    return '\n'.join(out) + '\n'


def look(root):
    specs = read(root)
    ws, chance = words(specs)
    found, said = list(limits(specs)) + ws, answers(root)
    for x in found:
        x['answer'] = said.get(x['key'])
        x['stale'] = bool(x['answer']) and x['answer']['pin'] != pin(x)
    gone = sorted(set(said) - {x['key'] for x in found})
    return specs, found, chance, gone


def report(root):
    specs, found, chance, gone = look(root)
    new = [x for x in found if not x['answer'] or x['stale']]
    by = {s: [x for x in found if x['answer'] and not x['stale'] and x['answer']['say'] == s] for s in SAYS}
    out = [f'# Words and limits that apps of `{os.path.basename(os.path.abspath(root))}` have in common', '',
           f'Made by `checker/drift.py` from {len(specs)} specs of {len({a for a, _, _ in specs})} apps. It changes no spec; the answers stand in '
           '`drift.json`.', '',
           f'**{len(new)} new, {len(by["ask"])} for a person to decide, {len(by["share"])} the same twice, {len(by["meant"])} different on purpose.** '
           f'{len(chance)} more words have the same name, and nothing else that says they are the same idea.', '']
    if new:
        out += ['## New: nobody looked at these yet', '', *map(shown, new)]
    for s in ('ask', 'share'):
        if by[s]:
            out += [f'## {SAYS[s]}', '', *map(shown, by[s])]
    if by['meant']:
        out += [f'## {SAYS["meant"]}', '', '| What | Why | Who says so |', '|---|---|---|']
        out += [f'| {x["key"]} | {x["answer"]["why"].replace("|", chr(92) + "|")} | {x["answer"]["by"]} |' for x in by['meant']] + ['']
    if chance:
        out += ['## Only the name is the same, as far as this script sees', '', ', '.join(chance) + '.', '']
    if gone:
        out += ['## Answers without a finding', '', 'These no longer differ or no longer exist; take them out of `drift.json`: ' + ', '.join(gone) + '.', '']
    return '\n'.join(out), new


def say(root, key, what, why, by):
    if what not in SAYS:
        ends.cannot(f'say one of {", ".join(SAYS)}, not {what}')
    x = next((x for x in look(root)[1] if x['key'] == key), None)
    if x is None:
        ends.cannot(f'there is no finding "{key}"')
    said = answers(root)
    said[key] = {'say': what, 'why': why, 'by': by, 'pin': pin(x)}
    put({os.path.join(root, 'drift.json'): json.dumps(dict(sorted(said.items())), indent=1, ensure_ascii=False) + '\n'})


def main():
    args = sys.argv[1:]
    opt = lambda name: (lambda k: (args.pop(k), args.pop(k))[1])(args.index(name)) if name in args[:-1] else None
    dst, by = opt('-o'), opt('--by') or 'AI'
    check = '--check' in args and not args.remove('--check')
    if not args or not os.path.isdir(args[0]) or len(args) not in (1, 5) or len(args) == 5 and args[1] != 'say':
        ends.usage(__doc__)
    try:
        if len(args) == 5:
            return say(args[0], *args[2:], by)
        if not look(args[0])[0]:
            ends.cannot(f'no spec (a file that ends in .fll) in {args[0]} that can be read, so there is nothing to compare')
        text, new = report(args[0])
    except fllc.SpecError as e:
        ends.stop(e)
    if dst:
        save(dst, text)
    else:
        print(text)
    sys.exit(1 if check and new else 0)


if __name__ == '__main__':
    main()
