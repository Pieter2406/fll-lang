"""One situation with a command in it, as plain data, and what the spec says must come out: a test in the words of README.md."""
import itertools, re
import examples, fllc
from fllc import SpecError, z3

CANNOT = (SpecError, z3.Z3Exception, KeyError, IndexError, StopIteration)      # a spec has no answer in a situation, or none that can be worked out


def readable(ch, P):
    """a situation as plain data: things by name, only what is there"""
    spec, cmd = ch.s, P['cmd']
    names, texts = {}, {i: t.strip('"') for t, i in P.get('texts', {}).items()}
    fi = P['opaque'].get('empty')
    for i in range(P['sizes'].get('Text', 0)) if fi else []:
        if next((v for (x,), v in fi['entries'] if x['i'] == i), fi['else']) is True:
            texts.setdefault(i, '')
    some = 'text' if not any(re.match(r'text\d+$', t.strip('"')) for t in P.get('texts', {}).keys() | set(re.findall(r'"[^"]*"', spec.text))) else 'some text '

    def thing(v, T=None):
        kind = 'Person' if v['el'] == 'Person' else v['el']
        return names.setdefault((v['el'], v['i']), f'{kind.lower()}{v["i"] + 1}')

    def value(v):
        if isinstance(v, dict) and 'el' in v:
            return texts.get(v['i'], f'{some}{v["i"] + 1}') if v['el'] == 'Text' else {'ref': thing(v)}
        return v['enum'] if isinstance(v, dict) else v

    def record(T, rec):
        out = {}
        for f, ft in spec.records[T]['fields'].items():
            if ft.get('opt') and not rec.get(f + '?', False):
                out[f] = None
            elif ft['k'] == 'period':
                out[f] = {'start': rec.get(f + '.start'), 'end': rec.get(f + '.end')}
            else:
                out[f] = value(rec.get(f))
        return out
    sort = lambda T: 'Person' if spec.records[T]['person'] else T
    given = {T: {thing({'el': sort(T), 'i': i}): record(T, rec) for i, rec in enumerate(recs) if rec['exists']}
             for T, recs in P['state'].items() if T in spec.records}
    inputs = {}
    for n, (ft, _) in ch.input_types[cmd].items():
        v = P['inputs'].get(n)
        if ft.get('opt') and not P['inputs'].get(n + '?', False):
            inputs[n] = None
        else:
            inputs[n] = {'start': v[0], 'end': v[1]} if ft['k'] == 'period' else value(v)
    out = {'given': given, 'now': P['now'], 'actor': thing(P['actor']),
           'settings': {n: P.get('settings', {}).get(n, d['default']) for n, d in spec.settings.items()}}
    if P['lists']:
        out['lists'] = {n: [thing({'el': 'Person', 'i': i}) for i, on in enumerate(vs) if on] for n, vs in P['lists'].items()}
    known = {n: fi for n, fi in P['opaque'].items() if n in spec.funcs}
    if known:
        out['functions'] = {n: {'answers': [[[value(x) for x in xs], value(v)] for xs, v in fi['entries']], 'else': value(fi['else'])}
                            for n, fi in known.items()}
    out['when'] = {'command': cmd, 'inputs': inputs}
    return out, thing, value


def inputs_of(text, cmd):
    """{input: (its type, …)} of a command in this spec; None without a spec, or when it has no such command"""
    if not text or cmd not in (spec := fllc.Spec(text)).commands:
        return None
    ck = fllc.Checker(spec)
    ck.prepare(cmd)
    return ck.input_types[cmd]


def of_nothing(ch, reasons):
    """the ids of the refusals that need something of an input that points to a thing that is not there: its field, or what a meaning
    says of it. Such a rule does not apply (loop/CONTRACT.md), also where the rest of the situation leaves it one answer only: nobody
    owns the space of an unknown address when there are no owners at all"""
    gone = '|'.join(re.escape(r[len('unknown_'):]) for r in reasons if r.startswith('unknown_'))
    if not gone:
        return set()
    its = re.compile(rf'(?<![\w.])({gone})(\.\w| is (not )?(an? )?(?!(known|none|given|not|an?)\b)\w)|\w\([^()]*(?<![\w.])({gone})\b[^()]*\)')
    return {r['id'] for r in ch.s.rules if r['kind'] == 'reject' and not r.get('tmpl') and its.search(r['cond'])}


def expected(ch, P):
    """the answer and, when accepted, everything the spec fixes about what is there afterwards"""
    got = examples.outcome(ch, P, plain=True, ghosts=False)
    if got.get('error') or got.get('undecided') and not got['reasons']:
        return None
    if got['reasons']:                                        # what an unknown Room has room for, nobody can say
        spec = {r['id']: r['reason'] for r in ch.s.rules if r['kind'] == 'reject'}
        none = of_nothing(ch, got['reasons'])
        sure = {spec.get(i, 'forbidden') for i in got['holds'] if i not in none} or set(got['reasons'])
        may = sorted(({spec.get(i, 'forbidden') for i in got['undecided']} | set(got['reasons'])) - sure)
        return {'rejected': sorted(sure), **({'or_also': may} if may else {})}
    if got.get('after') == 'contradiction':
        return None
    fixed, free = got.get('fixed'), got.get('open', [])
    return {'accepted': True, 'after': fixed, 'events': got.get('events'), 'new': got.get('new', []), 'open': free + unset(ch, P, [*(fixed or {}), *free])}


def field(part):
    """the field that `slot.start`, `slot.end` or `colour?` is a part of"""
    return re.split(r'[?.]', part)[0]


def unset(ch, P, told):
    """[`Box#1.shelf`]: the fields of what the command makes that no rule of it sets: the builder may choose them, as the warning G4 says.
    told: what the answer speaks of, in the same words"""
    said = sorted({(T, int(rest.split('.')[0])) for T, rest in (k.split('#') for k in told)})
    there = lambda T, i: i < len(P['state'].get(T, [])) and P['state'][T][i]['exists']
    ruled = {(T, field(f)) for T, f in ch.assigned[P['cmd']]}
    return [f'{T}#{i}.{f}' for T, i in said if not there(T, i) for f in ch.s.records[T]['fields'] if (T, f) not in ruled]


def as_before(x, y, P):
    """could a product that answers x, as the spec said before the story, pass the test that says y? The names of things made
    with `new` are its own, events have no order, and what is under an empty field nobody can see"""
    if 'rejected' in x or 'rejected' in y:
        if not ('rejected' in x and 'rejected' in y):
            return False
        sure, may = [set(a['rejected']) for a in (x, y)], [set(a['rejected']) | set(a.get('or_also', [])) for a in (x, y)]
        return sure[0] <= may[1] and sure[1] <= may[0]
    kinds = lambda a: sorted(T for T, _ in a['new'])
    if kinds(x) != kinds(y) or (x['events'] is None) != (y['events'] is None):
        return False

    whole = lambda k: (k[0], field(k[1]))

    def told(a, names):
        def put(v):
            if isinstance(v, dict) and 'el' in v:
                return names.get((v['el'], v['i']), (v['el'], v['i']))
            return [put(u) for u in v] if isinstance(v, list) else v
        key = lambda k: (names.get((k.split('#')[0], int(k.split('#')[1].split('.')[0])), k.split('.', 1)[0]), k.split('.', 1)[1])
        after = a['after'] or {}

        def seen(k, v):
            T, i, f = k.split('#')[0], int(k.split('#')[1].split('.')[0]), k.split('.', 1)[1]
            rec = P['state'].get(T, [])[i:i + 1]
            if rec and rec[0]['exists'] and rec[0].get(f) == v:
                return False                                   # it was that already
            return after.get(re.sub(r'([.]start|[.]end)$', '', k) + '?') is not False
        there = lambda k: any(field(f) == field(k.split('.', 1)[1]) for rec in P['state'].get(k.split('#')[0], []) for f in rec)
        free = {whole(key(k)) for k in a['open'] if there(k)}  # not a field that went with the story: nobody can see that
        return ({(key(k), repr(put(v))) for k, v in after.items() if seen(k, v)}, free,
                sorted((n, repr({k: put(v) for k, v in args.items()})) for n, args in a['events'] or []))
    mine = {t: ('new', n) for n, t in enumerate(x['new'])}
    was, was_open, sent = told(x, mine)
    asked = lambda said, free: {(k, v) for k, v in said if whole(k) not in free}
    for order in itertools.permutations(y['new']):
        now, now_open, sends = told(y, {t: ('new', n) for n, t in enumerate(order)})
        if all(p[0] == q[0] for p, q in zip(x['new'], order)) and was_open <= now_open and sent == sends and \
                asked(was, now_open) == asked(now, now_open):
            return True
    return False


def after_in_words(ch, P, fixed, value, thing):
    """the fields an accepted command fixes: {kind: {name: {field: value}}}, only of things it makes or changes"""
    spec, new = ch.s, {}
    for key, v in fixed.items():                              # "Box#1.shelf"
        T, rest = key.split('#')
        i, fk = rest.split('.', 1)
        new.setdefault((T, int(i)), {})[fk] = v
    words = {}
    for (T, i), fks in new.items():
        recs = P['state'].get(T, [])
        was = recs[i] if i < len(recs) else {'exists': False}
        fields = {}
        for f, ft in spec.records[T]['fields'].items():
            empty = ft.get('opt') and fks.get(f + '?') is False
            keys = [f + '.start', f + '.end'] if ft['k'] == 'period' else [f]
            if ft.get('opt') and f + '?' not in fks or not empty and any(k not in fks for k in keys):
                continue                                      # the spec does not say what it is
            now = None if empty else {'start': fks[keys[0]], 'end': fks[keys[1]]} if ft['k'] == 'period' else value(fks[f])
            before = None if ft.get('opt') and not was.get(f + '?') else \
                {'start': was.get(keys[0]), 'end': was.get(keys[1])} if ft['k'] == 'period' else value(was[f]) if f in was else None
            if not was['exists'] or now != before:
                fields[f] = now
        if not was['exists'] or fields:
            sort = 'Person' if spec.records[T]['person'] else T
            words.setdefault(T, {})[thing({'el': sort, 'i': i})] = fields
    return words


def _told(text, before, cmd, ident, about, P):
    """one situation as a test: (the test, the checker's reading of the spec in it, what must come out), or None"""
    ch = examples.concrete(text, P)
    want = expected(ch, P)
    if want is None:
        return None
    t, thing, value = readable(ch, P)
    lower = ', '.join(f'{n} {v}' for n, v in P.get('settings', {}).items() if n in ch.s.settings)        # a limit on how many (limits.py)
    t = {'id': ident, 'about': about + (f', with {lower}' if lower else ''), **t}
    if want.get('accepted'):
        t['then'] = {'accepted': True, 'after': after_in_words(ch, P, want['after'] or {}, value, thing)}
        person = lambda T: 'Person' if ch.s.records[T]['person'] else T
        if want['new']:
            t['then']['new'] = [thing({'el': person(T), 'i': i}) for T, i in want['new']]
        free = [(k.split('#')[0], int(k.split('#')[1].split('.')[0]), k.split('.', 1)[1]) for k in want['open']]
        free = sorted({f'{T} {thing({"el": person(T), "i": i})}.{field(f)}' for T, i, f in free})       # one person may be of two kinds
        if free:
            t['then']['open'] = free
        if want['events'] is not None:
            say = lambda v: {'start': v[0], 'end': v[1]} if isinstance(v, list) else value(v)
            t['then']['events'] = [{'event': n, **{'with': {a: say(v) for a, v in args.items()}}} for n, args in want['events']]
    else:
        t['then'] = want
    return t, ch, want
