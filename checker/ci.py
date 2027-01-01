#!/usr/bin/env python3
"""Checks a whole repository in one command, for a pipeline: every spec, and every story that is not in its spec yet. This is `fll ci`.

Usage: python3 ci.py [folder or file …]        everything from here down, or from the folders that are named
       python3 ci.py --skip PATH …             leaves this folder or file out (may be given more than once)
       python3 ci.py --strict …                ends with 1 also when something is not proved or not known
       python3 ci.py --json …                  the same as data: {ends, files: [{file, kind, result, found: [{kind, code, line, says}]}], passed over}

Of a spec: what `fll check` proves, the examples that a person approved, and its answers when it keeps those. Of a story: does it still fit the
spec as it is now, next to what came since, and is the spec right after it? That is tried in memory, and no file is changed.
It ends with the worst of them all: 0 nothing wrong, 1 something to mend or to decide, 2 when a file could not be read or checked, or there is no
spec at all. One file that fails does not keep it from the others. Each file gets a process of its own, as many at once as there are processors.
"""
import json, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing.pool import ThreadPool
import answers, approved, fllc, grammar, increments, plainly
from core import contexts, ends, patience
from core.hints import told
from stories.files import cut

MARK = {'not read': '✗', 'to mend': '✗', 'not proved': '?', 'not known': '?', 'right': '✓', 'in the spec': '✓'}      # the worst first
ENDS = {'not read': 2, 'to mend': 1}
OPEN = ('not proved', 'not known')                             # no mistake, and no tick either


def n_of(n, one, many=None):
    return f'{n} {one if n == 1 else many or one + "s"}'


def find(places, skip):
    """(the .fll and .fli files from these places down, the folders and files with FLL in it that were passed over, the folders that may not be read)"""
    found, over, closed, skip = [], [], [], {os.path.realpath(s) for s in skip}
    has = lambda d: any(f.lower().endswith(('.fll', '.fli')) for _, _, fs in os.walk(d) for f in fs)

    def put(path):
        over.append(path) if os.path.realpath(path) in skip or not path.endswith(('.fll', '.fli')) else found.append(path)

    for s in skip:
        if not os.path.exists(s):
            ends.cannot(f'--skip {s}: there is no such folder or file, so nothing was checked')

    for place in places:
        if os.path.isfile(place):
            put(place)
            continue
        if not os.path.isdir(place):
            ends.cannot(f'{place}: there is no such folder or file')
        for folder, inside, files in os.walk(place, onerror=lambda e: closed.append(e.filename)):
            for d in sorted(inside):
                path = os.path.normpath(os.path.join(folder, d))
                if os.path.islink(path) or d.startswith('.') or d == 'node_modules' or os.path.realpath(path) in skip:
                    inside.remove(d)
                    if d != '.git' and has(path):
                        over.append(path)
            inside.sort()
            for f in sorted(files):
                if f.lower().endswith(('.fll', '.fli')):
                    put(os.path.normpath(os.path.join(folder, f)))
    return list(dict.fromkeys(found)), sorted(set(over)), [os.path.normpath(c) for c in closed]


# ---- one file, in a process of its own

def finding(kind, code, says, line=None):
    return {'kind': kind, 'code': code, 'line': line, 'says': says}


def spec(path):
    """everything that is to be said of one spec"""
    try:
        text, read = fllc.prove(path)
    except fllc.Unread as e:
        if e.ends == 2:
            return {'result': 'not read', 'found': [finding('not read', 'READ', str(e))]}
        wrong = [finding('to mend', 'SY', m, line) for line, _, m in told(e.wrong, e.text)] or [finding('to mend', 'READ', str(e))]
        return {'result': 'to mend', 'found': wrong}
    report, found = plainly.Report(path, text, read), []
    unsure = report.unsure()
    for kind, those in (('to mend', report.by['error']), ('not proved', unsure), ('worth a look', [f for f in report.by['warn'] if f not in unsure])):
        for _, code, msg in those:
            head = plainly.case_of(msg, read)[0]
            at = report.at.named(head)
            found.append(finding(kind, code, head, at[0][0] if at else None))
    out = {'examples': 0}
    if os.path.exists(path[:-4] + '.examples.json'):
        out['examples'], fails = approved.check(path)
        out['waiting'] = approved.waiting(path)
        found += [finding('to mend', 'example', f'{i}: {why}' if i.endswith('.json') else f'the approved example {i}: {why}') for i, why in fails]
        found += [finding('to mend', 'example', f'the example {i}: {why}') for i, why in approved.refused(path)]
    if odd := damaged(increments.history_path(path)):
        found.append(finding('to mend', 'history', odd))
    if answers.block(text):
        got = answers.answers(None, fllc.read_spec(path), text, path)
        found += [finding('to mend', 'answers', w) for w in got['wrong']]
        found += [finding('to mend', 'answers', f'Q{q["q"]} is open: {q["question"]}') for q in got['questions'] if q['state'] == 'open']
    return {**out, 'result': worst(found), 'found': found}


def damaged(hp):
    """what is wrong with the history beside a spec: without it nobody knows which stories are in the spec"""
    try:
        increments.stored(hp)
    except increments.IncError as e:
        return str(e)


def worst(found):
    return next((kind for kind in ('not read', 'to mend', *OPEN) if any(f['kind'] == kind for f in found)), 'right')


def after(path, own, beside=(), first=()):
    """what there is to say of a story when it is tried on its spec. beside: [(spec, story)] the other parts of the same story.
    first: the stories that it says it depends on, which wait too"""
    story = increments.read(path)
    text = increments.read(own)
    names = grammar.several(text)
    if wrong := grammar.check(story, names):
        return [finding('to mend', 'SY', m, line) for line, _, m in told(wrong, story)]
    inc = increments.load(path, text)
    now = increments.spec_hash(text)
    if inc.base != now:
        came = increments.since(own, inc.base, now)
        ok, why = increments.gate(text, inc, came, own) if came else (False, ['its history does not tell what came since'])
        if not ok:
            return [finding('to mend' if came else 'not known', 'FIT', f'no longer fits {own}: {w}') for w in why]
    for f in first:
        text, _ = increments.apply(text, increments.load(f, text))
    with tempfile.TemporaryDirectory() as folder:
        for other, part in beside:
            t = increments.read(other)
            with open(os.path.join(folder, os.path.basename(other)), 'w', encoding='utf-8') as f:
                f.write(increments.apply(t, increments.load(part, t))[0])
        new, _ = increments.apply(text, inc)
        with contexts.beside(folder if beside else None):
            will = [f for f in sorted(increments.findings(new, own)[1]) if f[0] == 'error' or f[0] == 'warn' and plainly.undecided(f[2])]
            had = {(level, cut(m)) for level, _, m in increments.findings(text, own)[1]} if will else ()      # what was wrong before is told of the spec
            brings = [f for f in will if (f[0], cut(f[2])) not in had]
            read = fllc.Spec(new, own) if brings and brings[0][1] != 'READ' else None
        return [finding('to mend' if level == 'error' else 'not proved', code, f'after it, {plainly.case_of(msg, read)[0] if read else msg}') for level, code, msg in brings]


def one(job):
    """one file, looked at. What somebody wrote wrong is a finding; what the tool could not do is one too, and ends with 2"""
    path = job['file']
    try:
        if job['kind'] == 'spec':
            return spec(path)
        found = after(path, job['spec'], job['beside'], job['first'])
        return {'result': worst(found), 'found': found}
    except (increments.IncError, fllc.SpecError) as e:
        return {'result': 'to mend', 'found': [finding('to mend', 'READ', str(e))]}


def apart(job):
    """one file in a process of its own, so that one that breaks down takes no other with it"""
    r = subprocess.run([sys.executable, os.path.abspath(__file__), '--one', json.dumps(job)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    try:
        return json.loads(r.stdout.split('\n')[-2]) if r.returncode == 0 else {}
    except (ValueError, IndexError):
        return {}
    finally:
        job['said'] = ' '.join(l.strip(' ✗') for l in r.stderr.split('\n') if l.strip() and not l.startswith('  …')) or 'it was stopped before it was done'


# ---- the whole

def homes(specs):
    """of each spec: (its file, the hash of now, the stories in its history that still count, every version that was there, its context)"""
    out = []
    for path in specs:
        try:
            now, hp, h = increments.spec_hash(increments.read(path)), increments.history_path(path), []
            if os.path.exists(hp):
                h = increments.stored(hp)
            inside = {}
            for x in h:
                if x['increment'].startswith('revert '):
                    inside.pop(x['increment'][7:], None)
                else:
                    inside[x['increment']] = x.get('source')
            out.append((path, now, inside, {x['before'] for x in h}, next(iter(re.findall(r'(?m)^context +(\S+)', increments.read(path))), None)))
        except (OSError, ValueError, KeyError, TypeError, increments.IncError, fllc.SpecError):
            pass                                               # its own check says what is wrong with it
    return out


def place(stories, specs):
    """a job for each story, or what there is to say of it without one: {file: job or result}"""
    at, out, parts, needs = homes(specs), {}, {}, {}
    near = lambda path: lambda h: (-len(os.path.commonpath([os.path.abspath(h[0]), os.path.abspath(path)])), h[0])
    for path in stories:
        try:
            inc = increments.load(path)
        except (OSError, UnicodeDecodeError) as e:
            out[path] = {'result': 'not read', 'found': [finding('not read', 'READ', ends.said(e) if isinstance(e, OSError) else 'it is no text (or not saved as UTF-8)')]}
            continue
        except (increments.IncError, fllc.SpecError) as e:
            inc = None
            base = next((m for l in increments.read(path).split('\n')[:5] for m in [l.partition('based on ')[2].strip()] if m), None)
        name, base = (inc.name, inc.base) if inc else (None, base)
        holds = lambda h: name in h[2] and (base in h[3] or not base)
        mine = sorted((h for h in at if holds(h) or base and (base == h[1] or base in h[3])), key=lambda h: (near(path)(h), base != h[1]))
        if mine and holds(mine[0]):
            own, *_, context = mine[0]
            twin = next((h[0] for h in at if h[4] == context and not holds(h) and near(path)(h)[0] <= near(path)(mine[0])[0]), None)
            same = (mine[0][2][name] or '').split() in ([], increments.read(path).split())
            odd = f'{own} holds this story, and {twin}, which has the same context, does not' if twin else '' if same else f'{own} holds this story, and with other words than stand here'
            out[path] = {'spec': own, 'result': 'not known' if odd else 'in the spec', 'found': [finding('not known', 'FIT', odd)] if odd else []}
            continue
        if mine:
            out[path] = {'kind': 'story', 'file': path, 'spec': mine[0][0], 'beside': [], 'first': []}
            parts.setdefault((name, os.path.dirname(path)), []).append(path)
            needs[path] = (name, inc.depends if inc else [])
            continue
        try:
            wrong = told(grammar.check(increments.read(path)), increments.read(path)) if not inc else []
        except (increments.IncError, fllc.SpecError):
            wrong = []
        out[path] = {'result': 'not known', 'found': [finding('to mend', 'SY', m, line) for line, _, m in wrong] or [
            finding('not known', 'FIT', f'based on {base}, and no spec here is or was that version' if base else 'it does not say on which version of a spec it is based')]}
        if wrong:
            out[path]['result'] = 'to mend'
    for together in parts.values():                            # one story over several spec files: each part is looked at with the others in place
        for path in together:
            out[path]['beside'] = [(out[p]['spec'], p) for p in together if out[p]['spec'] != out[path]['spec']]
    inside, tried = {h[0]: h[2] for h in at}, {}
    for path in needs:
        lacks, circle = order(path, needs, out, inside, first := [], (needs[path][0],))
        out[path]['first'] = first
        if circle:
            tried[path] = {'spec': out[path]['spec'], 'result': 'to mend', 'found': [finding('to mend', 'FIT', f'{" and ".join(circle)} wait for each other (`depends on`), so none of them can go first')]}
        elif lacks:
            tried[path] = {'spec': out[path]['spec'], 'result': 'not known', 'found': [finding('not known', 'FIT', f'it depends on {", ".join(lacks)}, and no such story is here')]}
    out.update(tried)
    return out


def order(path, needs, jobs, inside, first, on=()):
    """puts in `first` the waiting stories that this one leans on, in the order in which they go in the spec. Gives the names of those
    that are nowhere, and of those that wait for each other"""
    lacks, circle, own = [], [], jobs[path]['spec']
    for name in needs[path][1]:
        if name in on:
            circle = [*on[on.index(name):]]
        if name in inside[own] or name in on:
            continue
        other = next((p for p in needs if needs[p][0] == name and jobs[p]['spec'] == own), None)
        if other is None:
            lacks.append(name)
        elif other not in first:
            more, round_ = order(other, needs, jobs, inside, first, (*on, name))
            lacks, circle = lacks + more, circle or round_
            first.append(other)
    return lacks, circle


def look(files):
    """[what there is to say of each file]"""
    specs = [f for f in files if f.endswith('.fll')]
    todo = {**{f: {'kind': 'spec', 'file': f} for f in specs}, **place([f for f in files if f.endswith('.fli')], specs)}
    jobs = sorted((j for j in todo.values() if 'kind' in j), key=lambda j: -os.path.getsize(j.get('spec', j['file'])) if os.path.exists(j['file']) else 0)
    out = {f: j for f, j in todo.items() if 'kind' not in j}
    with ThreadPool(os.cpu_count() or 2) as pool:
        waits = [(j, pool.apply_async(apart, (j,))) for j in jobs]
        for done, (j, w) in enumerate(waits):
            while not w.ready():
                patience.tell(j['file'], done, len(jobs))
                w.wait(1)
            out[j['file']] = w.get() or {'result': 'not read', 'found': [finding('not read', 'FAULT', j['said'])]}
            if 'spec' in j:
                out[j['file']]['spec'] = j['spec']
    return [{'file': f, 'kind': 'spec' if f.endswith('.fll') else 'story', **out[f]} for f in files]


def tell(got):
    """the lines for a person: the outcome, then each file that asks for something, then the others in short"""
    files = got['files']
    many = lambda *results: [f for f in files if f['result'] in results]
    bad, unsure = many('not read', 'to mend'), many(*OPEN)
    specs, stories = [f for f in files if f['kind'] == 'spec'], [f for f in files if f['kind'] == 'story']
    whole = n_of(len(specs), 'spec') + (f' and {n_of(len(stories), "story", "stories")}' if stories else '')
    if bad:
        yield f'✗ {len(bad)} of {n_of(len(files), "file")} to mend' + f', and {len(unsure)} not sure' * bool(unsure) + f' ({whole})'
    elif unsure:
        yield f'? no mistakes found in {whole}, but {n_of(len(unsure), "file is", "files are")} not sure'
    else:
        yield f'✓ no mistakes found in {whole}'
    for f in sorted(bad + unsure, key=lambda f: list(MARK).index(f['result'])):
        those = [x for x in f['found'] if x['kind'] != 'worth a look']
        yield ''
        yield f'{MARK[f["result"]]} {f["file"]}' + (f', on {f["spec"]}' if 'spec' in f else '')
        for x in those[:5]:
            yield plainly.fold(f'{x["says"]}  ({x["code"]})', f'    line {x["line"]}: ' if x['line'] else '    ', '      ')
        if len(those) > 5:
            yield f'    and {len(those) - 5} more'
        if f['kind'] == 'spec' and f['result'] != 'not read':
            yield f'    More: fll check {f["file"]}'
    good = many('right')
    held = sum(f.get('examples', 0) for f in files)
    if (bad or unsure) and good:
        yield ''
        yield plainly.fold(f'✓ nothing to mend in {plainly.names(f["file"] for f in good)}', '', '  ')
    wait = sum(f.get('waiting', 0) for f in files)
    notes = [f'{n_of(held, "approved example")} checked' if held else '', f'{n_of(wait, "example waits", "examples wait")} for somebody to approve or reject' if wait else '', f'{n_of(len(many("in the spec")), "story", "stories")} already in the spec' if many('in the spec') else '',
             f'passed over: {plainly.names(got["passed over"])}' if got['passed over'] else '']
    if any(notes):
        yield ''
        yield plainly.fold('; '.join(n for n in notes if n), '', '  ')


def options(argv):
    """(the places, what to skip)"""
    places, skip, argv = [], [], list(argv)
    while argv:
        a = argv.pop(0)
        if a == '--skip' and argv and not argv[0].startswith('--'):
            skip.append(argv.pop(0))
        elif a not in ('--strict', '--json'):
            if a.startswith('-'):
                ends.usage(__doc__)
            places.append(a)
    return places, skip


def main(argv):
    if argv[:1] == ['--one']:
        print('\n' + json.dumps(one(json.loads(argv[1]))))
        return 0
    places, skip = options(argv)
    files, over, closed = find(places or ['.'], skip)
    if not any(f.endswith('.fll') for f in files):
        ends.cannot(f'no spec (a file that ends in .fll) in {", ".join(places) or "this folder"}, so nothing was checked' + (f'. Passed over: {", ".join(over)}' if over else ''))
    got = look(files) + [{'file': c, 'kind': 'folder', 'result': 'not read', 'found': [finding('not read', 'READ', 'this folder may not be read, so nobody knows what is in it')]} for c in closed]
    end = max(ENDS.get(f['result'], 1 if '--strict' in argv and f['result'] in OPEN else 0) for f in got)
    got = {'ends': end, 'files': got, 'passed over': over}
    print(json.dumps(got, indent=1, ensure_ascii=False) if '--json' in argv else '\n'.join(tell(got)))
    return end


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
