#!/usr/bin/env python3
"""A board and a story map of a product, for who plans it and follows it up: what waits for a yes, what is ready to build, what is built.

  python3 viz/storymap/board.py app.fll stories/*.fli -o board.html            a page that opens in any browser, without a server
  python3 viz/storymap/board.py app.fll stories/*.fli --plan app.storymap.json -o board.html     with what was planned and exported before
  python3 viz/storymap/board.py app.storymap.json                              what is ready to build, in order

A story is built when it stands in the spec: app.history.json says so, or it can be taken back from the spec. --built ONE,TWO names more of them.
With -o app.storymap.json you get the map alone, to open on a board that is there. --plan also takes a plan that somebody wrote: a file with
{"product", "about", "activities": [name], "slices": [{"name", "about"}], "place": {story: [activity, number of the slice from 0]}, "gives": {story: text}}.
"""
import argparse, datetime, functools, itertools, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'checker'))
import changes, fllc, grammar
from core import ends
from core.whole import page as save
from diffs.apply import apply
from diffs.commuting import commute
from diffs.history import history_path, revert_all, stored
from diffs.increment import Increment
from diffs.lines import IncError
from english import Page

FORMAT = 'fll-story-map 1'
flat = lambda line: ' '.join(line.replace('\u00a0', ' ').split())
whole = functools.lru_cache(4)(fllc.whole)               # a story starts where the one before it ended
number = lambda name: [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', name)]


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def told(page):
    """{(chapter, part, sort, key): line}: every line of the spec in plain English, in the order of `fll read`"""
    out = {}
    for name in page.spec.commands:
        head, rules = page.told(name)
        title = name.replace('_', ' ').capitalize()
        for k, line in head:
            out['What can be done', title, '', k] = flat(line)
        for sort, say in rules:
            for k, line in say:
                out['What can be done', title, sort, str(k)] = flat(line)
    for title, said in page.statements():
        for k, line in said:
            out[title, '', '', k] = flat(line)
    for k, line in page.words():
        out['Words', re.sub(r'\(\)$| is .*', '', k[0]), '', ' '.join(k)] = flat(line)
    for k, line in page.settings():
        out['What can be set', '', '', k] = flat(line)
    for k, line in page.queries():
        out['What can be looked up', '', '', k] = flat(line)
    return out


def said(before, after, path):
    """what changes between two versions of the spec, in plain words"""
    return '\n'.join(changes.Changes(whole(before, path), whole(after, path), path).lines())


def in_order(names, needs):
    """the names, each one after what it needs"""
    out = []
    def put(n, above=()):
        if n in names and n not in out and n not in above:
            for d in needs[n]:
                put(d, (*above, n))
            out.append(n)
    for n in sorted(names, key=number):
        put(n)
    return out


def needed(n, direct):
    """what a story needs, straight and through others"""
    out, todo = set(), [n]
    while todo:
        for d in direct[todo.pop()] - out:
            out.add(d)
            todo.append(d)
    return out - {n}


def clashes(text, todo, by, direct, built, path):
    """pairs of stories that cannot both stand, with why, and what one story needs of another without saying so"""
    found, more = [], {}
    for a, b in itertools.combinations(todo, 2):
        need = {n: {d for d in needed(n, direct) if d not in built} for n in (a.name, b.name)}
        if b.name in need[a.name] or a.name in need[b.name]:
            continue
        try:
            under = text                                     # both on what they need
            for n in in_order(need[a.name] | need[b.name], direct):
                under = apply(under, by[n])[0]
            _, no, needs = commute(under, a, b, path, quick=True)
        except IncError:
            continue                                         # it does not fit today's spec: said on the story itself
        for t in needs:
            m = re.match(r'(\S+) needs .*, which (\S+) adds$', t)
            if m and {m[1], m[2]} == {a.name, b.name}:
                more.setdefault(m[1], set()).add(m[2])
        if no:
            found.append([a.name, b.name, '; '.join(plain_clash(x) for x in no) + '.'])
    return found, more


def plain_clash(t):
    m = re.match(r'both (add|change) (\S+?)(?:\.([\w.]+))?(?: \(.*)?$', t)
    if m:
        part = {'when': 'when it applies', 'does': 'what it does', 'requires': 'what it asks', 'reason': 'its reason', 'rank': 'how strict it is'}.get(m[3] or '', '')
        return f'Both {m[1]} {m[2]}' + (f' ({part})' if part else '')
    m = re.match(r'(\S+) (?:retires|removes) (.*), which (\S+) uses$', t)
    return f'{m[1]} takes away {m[2]}, which {m[3]} uses' if m else 'The two give another product when they are built in another order' if t.startswith('the two orders') else t


def make(spec, files, plan, more_built=(), at=None):
    """the map of a product as the page reads it"""
    text, path = read(spec), at or spec
    names, fli, by = grammar.several(text), {}, {}
    hist = history_path(spec)
    hist = stored(hist) if hist != spec else []
    for h in hist:                                           # a story that was applied is on the map, also when its file is gone
        if h.get('source'):
            fli[h['increment']] = h['source']
    for p in files:
        s = read(p)
        fli[Increment(s, p, names).name] = s
    for n, s in fli.items():
        by[n] = Increment(s, n, names)
    direct = {n: {d for d in i.depends if d in by} for n, i in by.items()}

    # what is built: it stands in the spec already, or somebody says so
    applied = [h['increment'] for h in hist if h['increment'] in by]
    for n in in_order(set(by) - set(applied), direct):
        if by[n].changes:
            try:
                apply(text, by[n])
            except IncError:
                try:
                    revert_all(text, [by[n]], hist)
                    applied.append(n)
                except IncError:
                    pass
    old = {s['id']: s for s in plan.get('stories', []) if isinstance(s, dict)}       # a plan is a map that was exported, or a file with only the plan
    unknown = set(more_built) - set(by)
    if unknown:
        raise IncError(f'--built names {", ".join(sorted(unknown))}, and there is no such story')
    built = set(applied) | set(more_built) | {n for n, s in old.items() if s['status'] == 'built' and n in by}
    for n in list(built):
        built |= needed(n, direct)

    start, back = text, []                                   # the spec before all that stands in it, as far as it can be taken back
    for n in reversed(applied):
        try:
            start = revert_all(start, [by[n]], hist)
            back.insert(0, n)
        except IncError:
            break
    plain, problem, by_line = {}, {}, {}
    now, text = told(Page(whole(start, path), path)), start
    for n in back + in_order(built - set(applied), direct):
        try:
            after = apply(text, by[n])[0]
        except IncError as e:
            raise IncError(f'{n} is called built, but it cannot be put in the spec: {e}')
        plain[n] = said(text, after, path)
        new = told(Page(whole(after, path), path))
        for k, line in new.items():
            if now.get(k) != line:
                by_line.setdefault(k, []).append(n)
        now, text = new, after

    todo = [by[n] for n in in_order(set(by) - built, direct)]
    for inc in todo:
        before = text
        try:
            for n in in_order(needed(inc.name, direct) - built, direct):
                before = apply(before, by[n])[0]
            plain[inc.name] = said(before, apply(before, inc)[0], path)
        except IncError as e:
            problem[inc.name] = flat(str(e))
    found, extra = clashes(text, [i for i in todo if i.name not in problem], by, direct, built, path)

    activities = plan.get('activities') or ['Stories']
    slices = plan.get('slices') or []
    place, gives, yes = plan.get('place', {}), plan.get('gives', {}), set(plan.get('approved', []))
    stories = []
    for n in sorted(by, key=number):
        was, s = old.get(n), fli[n]
        act, row = place.get(n) or (was['activity'], was['slice']) if n in place or was else (activities[0], None)
        ok = n in yes or was and was['status'] == 'approved'
        lapsed = bool(ok and was and was['fli'] != s or was and was.get('lapsed') and was['status'] == 'draft')
        out = {'id': n, 'title': by[n].story, 'gives': gives.get(n) or (was or {}).get('gives', ''),
               'activity': act if act in activities else activities[0], 'slice': row if row is None or row < len(slices) else None,
               'needs': [d for d in by[n].depends if d in by] + sorted(extra.get(n, ())), 'toggle': by[n].toggle,
               'status': 'built' if n in built else 'approved' if ok and not lapsed and n not in problem else 'draft',
               'questions': len(re.findall(r'^\s*#\s+Q\d+ ', s, re.M)), 'assumed': changes.unasked(s), 'plain': plain.get(n, ''), 'fli': s}
        if lapsed and n not in built:
            out['lapsed'] = True
        if n in problem:
            out['problem'] = problem[n]
        stories.append(out)
    why = {frozenset(c[:2]): c for c in plan.get('clashes', []) if not old and {*c[:2]} <= set(by)}      # somebody's own words for a clash go first
    pairs = {frozenset(c[:2]): c for c in found} | why
    m = re.search(r'^context (\S+)', text, re.M)
    return {'format': FORMAT, 'product': plan.get('product') or (m[1] if m else os.path.basename(spec)[:-4]), 'about': plan.get('about', ''),
            'planned': bool(plan), 'made': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), 'activities': activities, 'slices': slices, 'clashes': list(pairs.values()), 'stories': stories,
            'rules': [[*k[:3], line, by_line.get(k, [])] for k, line in now.items()]}


def queue(m):
    """(what is ready to build in the order of the plan, what waits for another story)"""
    by = {s['id']: s for s in m['stories']}
    last = len(m['slices'])
    yes = sorted((s for s in m['stories'] if s['status'] == 'approved'),
                 key=lambda s: (last if s['slice'] is None else s['slice'], m['activities'].index(s['activity'])))
    waits = lambda s: [n for n in s['needs'] if n in by and by[n]['status'] != 'built']
    return [s for s in yes if not waits(s)], [(s, waits(s)) for s in yes if waits(s)]


def page(maps):
    """the page with these maps in it"""
    data = json.dumps(maps, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    return read(os.path.join(HERE, 'index.html')).replace('/*MAPS*/null', data, 1)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('spec', help='the spec of the product, or a map file to see what is ready to build')
    ap.add_argument('stories', nargs='*')
    ap.add_argument('--plan', help='a map that was exported before, or a plan')
    ap.add_argument('--built', default='', help='stories that are built although the spec does not have them yet: ONE,TWO')
    ap.add_argument('--at', help='where the spec would stand, when it leans on specs beside it')
    ap.add_argument('-o', '--out')
    a = ap.parse_args(argv)
    try:
        if a.spec.endswith('.json'):
            m = json.loads(read(a.spec))
            if m.get('format') != FORMAT:
                raise IncError(f'{a.spec} is not a map file of this tool')
            ready, waiting = queue(m)
            for n, s in enumerate(ready, 1):
                print(f'{n}. {s["id"]}  {s["title"]}')
            print('\n'.join(f'   waits: {s["id"]}  {s["title"]} (needs {", ".join(w)})' for s, w in waiting) if waiting else '' if ready else 'Nothing is ready to build.')
            return 0
        if not a.out:
            ends.cannot('say where the board goes: -o board.html')
        m = make(a.spec, a.stories, json.loads(read(a.plan)) if a.plan else {}, [x for x in a.built.split(',') if x], a.at)
        text = json.dumps(m, ensure_ascii=False, separators=(',', ':')) if a.out.endswith('.json') else page([m])
        save(a.out, text)
    except (OSError, UnicodeDecodeError) as e:
        ends.stop(e)
    except (IncError, ValueError, fllc.SpecError) as e:
        ends.stop(e)
    n = lambda st: sum(s['status'] == st for s in m['stories'])
    print(f'{a.out}: {len(m["stories"])} stories, {n("built")} built, {n("approved")} approved, {n("draft")} to approve, {len(m["clashes"])} clashes')
    for s in m['stories']:
        if s.get('problem'):
            print(f'  {s["id"]} does not fit the spec as it is now: {s["problem"][:200]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
