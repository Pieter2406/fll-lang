"""Several specs joined by their events, played together by plain calculation (flow.py tells it).

  Flow(path)     reads a flow and holds it next to its specs; Unread for what cannot be so
  .play(deep)    tries every order, with up to `deep` things in between -> Found

A situation is (what is there, what is under way). Under way are the starts that nobody did yet and the messages that are on their way; each of them may be next. What can come in
between is somebody else's action, or a message that is delivered once more."""
import collections, copy, itertools, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'checker')]
import fllc, play, reference, shown
from cause import MONDAY, Unread, minutes, things, timed
from core.hints import meant
from core.patience import over, tell
from core.texts import low

KEYS = {'flow', 'specs', 'settings', 'lists', 'functions', 'now', 'given', 'start', 'reacts', 'others', 'at the end'}
ANSWERS = ('again', 'done')
MOST, WAYS = 20000, 24                                         # situations to look at; ways to try one action of somebody else
Found = collections.namedtuple('Found', 'steps wrong looked ends deep silent never skipped whole')


def once(pairs):
    if twice := [k for i, (k, _) in enumerate(pairs) if k in [x for x, _ in pairs[:i]]]:
        raise Unread(f'"{twice[0]}" stands there twice')
    return dict(pairs)


def shape(d, what, must, may=()):
    if not isinstance(d, dict) or set(must) - set(d) or set(d) - set(must) - set(may):
        raise Unread(f'{what} has {", ".join(f"`{k}`" for k in must)}' + (f' and may have {", ".join(f"`{k}`" for k in may)}' if may else '') + f', and this is: {json.dumps(d, ensure_ascii=False)[:120]}')
    return d


class Spec:
    """one of the specs, and what it does in a situation"""
    def __init__(self, path):
        self.path = path
        self.s, self.ch = fllc.check_text(fllc.read_spec(path), keep=True, light=True, path=path)
        if wrong := [m for level, _, m in self.s.findings if level == 'error']:
            raise Unread(f'{path} is not right yet, so first: fll check {path}\n  {wrong[0]}')
        self.name, self.kept = self.s.context, {}
        self.own = [T for T in self.s.records if not self.s.terms[T].get('from')]
        self.around = {'settings': {}, 'lists': {}, 'functions': {}, 'now': MONDAY}
        self.late = set()                                      # the names of things that the flow itself makes
        self.emits = {}                                        # event -> what it carries, over all that send it
        for r in self.s.rules:
            for event, args in self.sends(r):
                self.emits.setdefault(event, set()).update(args)
        self.done = [c for c in self.s.commands if c not in self.emits]
        self.emits.update({c: set(self.ch.input_types.get(c, {})) for c in self.done})         # that an action was done may be heard too, as with a direct call

    @staticmethod
    def sends(r):
        """[(event, {name: how it is worked out})] of one rule"""
        out = []
        for m in re.finditer(r'\bemits (\w+(?:\.\w+)*)', r.get('text', '')):
            rest, depth, end = r['text'][m.end():], 0, 0
            if rest.startswith('('):
                for end, x in enumerate(rest):
                    depth += (x == '(') - (x == ')')
                    if not depth:
                        break
            args = {}
            for a in fllc.split_top(rest[1:end]) if end > 1 else []:
                n, eq, how = a.partition(' = ')
                args[n.strip()] = how.strip() if eq else n.strip()
            out.append((m[1], args))
        return out

    def types(self, cmd):
        return {n: ft for n, (ft, _) in self.ch.input_types.get(cmd, {}).items()}

    def test(self, there, actor, cmd, inputs):
        return {'id': 'flow', 'about': '', 'given': there, 'actor': actor, **self.around, 'when': {'command': cmd, 'inputs': inputs}, 'then': {}}

    def does(self, there, actor, cmd, inputs):
        """({'refused': reasons}) or ({'state', 'events'}): what comes of it, by the rules. there: all that this spec sees"""
        key = json.dumps([there, actor, cmd, inputs], sort_keys=True)
        if key not in self.kept:
            try:
                self.kept[key] = self.work_out(self.test(there, actor, cmd, inputs))
            except shown.CANNOT as e:
                raise Unread(f'{self.name}.{cmd} cannot be worked out here: {e}{self.functions_open(str(e))}') from None
        return self.kept[key]

    def functions_open(self, said):
        """when it is for want of what a function gives: how to say that"""
        return next((f'. Nobody can work out what that gives, so say it: "functions": {{"{self.name}.{f}": …}}' for f, d in self.s.funcs.items() if d['how'] != 'means' and re.search(rf'\b{f}\b', said)), '')

    def work_out(self, t):
        c, P = shown.situation(self.ch, t)
        types = self.ch.input_types[P['cmd']]
        if why := reference.reasons(self.s, types, P):
            return {'refused': why}
        c.state = reference.after(self.s, types, P)
        name, new = {(kind, i): n for (kind, n), (_, i) in c.names.items()}, {}
        for T, recs in c.state.items():
            for i, rec in enumerate(recs):
                if rec['exists'] and (c.sort(T), i) not in name:     # a thing that got no name: the first that is free
                    n = next(n for n in (f'{low(T)} {k}' for k in itertools.count(1)) if (c.sort(T), n) not in c.names and n not in new.values())
                    new[f'{c.sort(T).lower()}{i}'] = name[c.sort(T), i] = n
        state = {T: {name[c.sort(T), i]: {f: play.renamed(c.seen(T, rec, f), new) for f in self.s.records[T]['fields']} for i, rec in enumerate(recs) if rec['exists']} for T, recs in c.state.items()}
        return {'state': state, 'events': self.sent(c, P, name)}

    def sent(self, c, P, name):
        """[(event, {name: value})] that go out, worked out in the situation before"""
        out, r = [], reference.Reading(self.s, P, self.ch.input_types[P['cmd']])

        def worth(how, env):
            try:
                t, v = r.run(how, env, 'term')
            except reference.Wrong:
                return r.run(how[1:-1] if how.startswith('(') and how.endswith(')') else how, env, 'cond')
            if v is None:
                return None
            if t['k'] == 'ref':
                return {'ref': name.get((c.sort(t['T']), v), f'{t["T"]} {v}')}
            if t['k'] == 'text':
                return next((x for x, i in c.texts.items() if i == v), f'text{v}')
            return {'start': v[0], 'end': v[1]} if t['k'] == 'period' else v
        for x in self.s.rules:
            if x['cmd'] != P['cmd'] or x['kind'] != 'does' or 'emits' not in x['text']:
                continue
            when = fllc.split_when(x['body'])
            if when and not r.run(when[0], {}, 'cond'):
                continue
            for clause in fllc.split_top(when[1] if when else x['body'], ';'):
                if sends := self.sends({'text': clause}):
                    m = re.match(r'\s*for every ([A-Z]\w*) (\w+)(?: with (.*?))?:', clause)
                    envs = [{m[2]: (reference.ty('ref', m[1]), i)} for i in range(len(P['state'][m[1]])) if r.exists(m[1], i)] if m else [{}]
                    for env in envs:
                        if not m or not m[3] or r.run(m[3], env, 'cond'):
                            out.append((sends[0][0], {n: worth(how, env) for n, how in sends[0][1].items()}))
        return out

    def asks(self, there, text, want):
        """what a sentence (`cond`) or a number (`term`) of the end comes to"""
        try:
            c, P = shown.situation(self.ch, self.test(there, '(nobody)', next(iter(self.s.commands)), {}), asks=False)
            by_name = {n: (reference.ty('ref', T), c.names[c.sort(T), n][1]) for T, its in there.items() for n in its}
            if any(re.search(rf'(?<![.\w]){re.escape(n)}\b', re.sub(r'"[^"]*"', '', text)) for n in self.late - set(by_name)):
                return False if want == 'cond' else 0          # it speaks of a thing that was never made
            got = reference.Reading(self.s, P, {}).run(text, by_name, want)
            return got if want == 'cond' else got[1]
        except shown.CANNOT as e:
            raise Unread(f'{self.name}: “{text}” cannot be worked out: {e}') from None


class Flow:
    def __init__(self, path):
        with open(path, encoding='utf-8') as f:
            d = json.load(f, object_pairs_hook=once)
        shape(d, 'a flow', ('specs', 'start', 'reacts', 'at the end'), sorted(KEYS - {'specs', 'start', 'reacts', 'at the end'}))
        self.d, self.name = d, d.get('flow') or os.path.basename(path).removesuffix('.flow.json')
        specs = [Spec(os.path.join(os.path.dirname(path), f)) for f in self.listed('specs')]
        self.specs = {s.name: s for s in specs}
        if len(self.specs) < len(specs):
            raise Unread('two of these specs have the same context')
        self.surroundings()
        self.world = self.first()
        self.starts = [self.action(a, 'a start', start=True) for a in (d['start'] if isinstance(d['start'], list) else [d['start']])]
        if not self.starts:
            raise Unread('`start` says what sets it off: {"do": "Context.action", "by": "ann", "with": {…}}')
        for a in self.starts:
            if name := self.makes(a):
                a['spec'].late.add(name)
        self.reacts = [self.reaction(r) for r in self.listed('reacts')]
        self.ends = self.the_end()
        self.others = [self.action(a, 'an action of `others`') for a in self.listed('others')] if 'others' in d else None
        no = [self.act(self.world, a['spec'], a['do'], a['by'], a['with']) for a in self.starts]
        if not any(after for after, _ in no):
            a, why = self.starts[0], no[0][1]
            forbidden = f'. Who may do it: {", ".join(a["spec"].s.commands[a["do"]]["roles"])}' * ('forbidden' in why)
            lists = f'; the lists of {a["spec"].name}: {", ".join(a["spec"].around["lists"]) or "none"}' * bool(forbidden)
            raise Unread(f'nothing begins: with what is given, {a["spec"].name}.{a["do"]} by {a["by"]} is refused as {", ".join(why)}{forbidden}{lists}')
        self.silent, self.ran, self.skipped = collections.defaultdict(set), set(), set()

    def listed(self, key):
        if not isinstance(self.d[key], list):
            raise Unread(f'`{key}` is a list: […]')
        return self.d[key]

    # ------------------------------------------------------------ reading
    def spec(self, name):
        if name not in self.specs:
            raise Unread(f'there is no spec of {name} here{meant(name, self.specs, many=30)}')
        return self.specs[name]

    def split(self, full, what):
        """(spec, name) of `Context.name`; a context may have a dot in its name"""
        ctx = next((c for c in sorted(self.specs, key=len, reverse=True) if isinstance(full, str) and full.startswith(c + '.')), None)
        if not ctx:
            raise Unread(f'{what} is written as Context.name, with one of {", ".join(self.specs)}; this is: {json.dumps(full, ensure_ascii=False)}')
        return self.specs[ctx], full[len(ctx) + 1:]

    def surroundings(self):
        for key, of in (('settings', lambda s: s.s.settings), ('lists', lambda s: s.s.list_settings), ('functions', lambda s: s.s.funcs)):
            for full, v in self.d.get(key, {}).items():
                s, n = self.split(full, f'what stands in `{key}`')
                if n not in of(s):
                    raise Unread(f'{s.name} has no {n} for `{key}`{meant(n, of(s), many=30)}')
                if key == 'lists' and not (isinstance(v, list) and all(isinstance(p, str) for p in v)):
                    raise Unread(f'{full} is a list of names: ["ann"]')
                if key == 'settings' and (isinstance(v, bool) or not isinstance(v, int)):
                    raise Unread(f'{full} is a whole number (money in cents, a time of day in minutes)')
                s.around[key][n] = v
        for s in self.specs.values():
            s.around['now'] = minutes(self.d.get('now', MONDAY))
            for n in s.s.list_settings - set(s.around['lists']):   # who the spec itself puts in it
                s.around['lists'][n] = re.findall(r'\w+', s.s.values.get(n, ''))

    def first(self):
        """what is there before: {context: {kind: {name: fields}}}, whole, and by the rules"""
        given, out = self.d.get('given', {}), {c: {T: {} for T in s.own} for c, s in self.specs.items()}
        if not isinstance(given, dict):
            raise Unread('`given` is written as {"Context": {"Kind": {"name": {"field": value}}}}')
        for ctx, kinds in given.items():
            s = self.spec(ctx)
            for T, its in things(s.ch, kinds).items():
                if T not in s.own:
                    raise Unread(f'{ctx} has no {T} of its own{meant(T, s.own, many=30)}')
                fields = s.s.records[T]['fields']
                if odd := [f for rec in its.values() for f in rec if f not in fields]:
                    raise Unread(f'a {T} has no field {odd[0]}{meant(odd[0], fields, many=30)}')
                out[ctx][T] = {i: {f: self.plain(v, fields[f]) for f, v in rec.items()} for i, rec in its.items()}
        for s in self.specs.values():
            try:
                c, P = shown.situation(s.ch, s.test(self.sees(s, out), '(nobody)', next(iter(s.s.commands)), {}), asks=False)
            except shown.CANNOT as e:
                raise Unread(f'what is given of {s.name}: {e}') from None
            whole = {n: {T: {name: {f: c.seen(T, c.state[T][c.names[c.sort(T), name][1]], f) for f in s.s.records[T]['fields']} for name in out[s.name][T]} for T in s.own} for n in [s.name]}
            out.update(whole)
            for i in s.s.invariants:
                try:
                    if not reference.Reading(s.s, P, {}).run(i['text'], {}, 'cond'):
                        raise Unread(f'what is given can never be there: {i["id"]} of {s.name} does not hold in it ({i["text"]})')
                except shown.CANNOT:
                    pass
        return out

    def sees(self, s, world):
        """all that this spec sees: its own things, and the published fields of those that it takes from another spec here"""
        out = {}
        for T, rec in s.s.records.items():
            owner = s.s.terms[T].get('from') or s.name
            out[T] = {i: {f: r.get(f) for f in rec['fields']} for i, r in world.get(owner, {}).get(T, {}).items()}
        return out

    def action(self, a, what, start=False):
        shape(a, what, ('do',), ('by', 'with'))
        s, cmd = self.split(a['do'], f'`do` of {what}')
        if cmd not in s.s.commands:
            raise Unread(f'{s.name} has no action {cmd}{meant(cmd, s.s.commands, many=30)}')
        if 'with' not in a and not start:
            return {'spec': s, 'do': cmd, 'by': a.get('by'), 'with': None}     # every way there is
        types, sent = s.types(cmd), a.get('with', {})
        self.fits(s, cmd, sent)
        return {'spec': s, 'do': cmd, 'by': a.get('by', '(nobody)'), 'with': {n: self.plain(v, types[n]) for n, v in sent.items()}}

    def fits(self, s, cmd, sent):
        types = s.types(cmd)
        if not isinstance(sent, dict):
            raise Unread(f'`with` of {s.name}.{cmd} is written as {{"input": value}}')
        if odd := [n for n in sent if n not in types]:
            raise Unread(f'{s.name}.{cmd} has no input {odd[0]}{meant(odd[0], types, many=30)}')
        if gone := [n for n, ft in types.items() if n not in sent and not ft.get('opt')]:
            raise Unread(f'{s.name}.{cmd} needs {", ".join(gone)}')

    @staticmethod
    def plain(v, ft):
        """a value that is written out: a thing may be given by its bare name"""
        return {'ref': v} if ft['k'] == 'ref' and isinstance(v, str) else timed(v, ft)

    def reaction(self, r):
        shape(r, 'a reaction', ('on', 'do', 'with'), ('by', 'if refused'))
        s, event = self.split(r['on'], '`on` of a reaction')
        if event not in s.emits:
            raise Unread(f'{s.name} never sends {event}, and has no such action{meant(event, s.emits, many=30)}')
        return {'on': (s.name, event), **self.answer(r, s.emits[event], f'on {r["on"]}', False)}

    def answer(self, r, carries, where, refused):
        """what is done on an event, and what then when that is refused"""
        s, cmd = self.split(r['do'], f'`do` {where}')
        if cmd not in s.s.commands:
            raise Unread(f'{s.name} has no action {cmd}{meant(cmd, s.s.commands, many=30)}')
        self.fits(s, cmd, r['with'])
        for v in r['with'].values():
            of, dot, n = v.partition('.') if isinstance(v, str) else ('', '', '')
            if of == 'event' and dot and n not in carries:
                raise Unread(f'{where}: the event does not carry {n}{meant(n, carries, many=30)}')
            if of == 'start' and dot and not any(n in a['with'] for a in self.starts):
                raise Unread(f'{where}: no start is sent {n}{meant(n, {k for a in self.starts for k in a["with"]}, many=30)}')
            if v == 'reason' and not refused:
                raise Unread(f'{where}: `reason` is only there in `if refused`')
        out = {'spec': s, 'do': cmd, 'by': r.get('by', '(the flow)'), 'with': r['with'], 'id': f'{where}: {s.name}.{cmd}'}
        then = r.get('if refused', {})
        reasons = {x['reason'] for x in s.s.rules if x['cmd'] == cmd and x['kind'] == 'reject'} | ({'forbidden'} if s.s.commands[cmd]['roles'] else set())
        then = {'else': then} if isinstance(then, str) or 'do' in then else then
        for why, a in then.items():
            if why != 'else' and why not in reasons:
                raise Unread(f'{s.name}.{cmd} is never refused as {why}{meant(why, reasons, many=30)}')
            if a not in ANSWERS if isinstance(a, str) else not isinstance(a, dict):
                raise Unread(f'{where}: `if refused` is an action, "again" (it is tried later) or "done" (nothing more is needed), or one of these for each reason')
        out['then'] = {why: a if isinstance(a, str) else self.answer(shape(a, 'what follows on a refusal', ('do', 'with'), ('by', 'if refused')), carries, f'{where}, {cmd} refused', True) for why, a in then.items()}
        return out

    def the_end(self):
        out = []
        for e in self.listed('at the end'):
            if isinstance(e, dict) and set(e) == {'same'} and isinstance(e['same'], dict) and e['same']:
                out.append(('same', [(self.spec(c), self.total(self.spec(c), t)) for c, t in e['same'].items()]))
            elif isinstance(e, dict) and len(e) == 1 and 'same' not in e and all(isinstance(t, str) for t in e.values()):
                (c, t), = e.items()
                out.append(('holds', [(self.spec(c), t)]))
            else:
                raise Unread('`at the end` holds {"Context": "a sentence as under invariants"}, or {"same": {"Context": "sum of …"}}: together as much as before')
        if not out:
            raise Unread('`at the end` is empty: what must be so when nothing is under way any more?')
        for kind, parts in out:
            for s, t in parts:
                s.asks(self.sees(s, self.world), t, 'cond' if kind == 'holds' else 'term')
        return out

    @staticmethod
    def total(s, text):
        """`Account.balance`: that field of every Account together. Anything else is a number as FLL writes it"""
        T, _, f = text.partition('.') if isinstance(text, str) else ('', '', '')
        if T in s.s.records and re.fullmatch(r'\w+', f):
            if f not in (fields := s.s.records[T]['fields']):
                raise Unread(f'a {T} has no field {f}{meant(f, fields, many=30)}')
            return f'sum of x.{f} over ({T} x: x.{f} = x.{f})'
        return text

    # ------------------------------------------------------------ playing
    def sums(self, world):
        return [sum(s.asks(self.sees(s, world), t, 'term') for s, t in parts) for kind, parts in self.ends if kind == 'same']

    def wrong(self, world, want):
        """what does not hold now that nothing is under way any more"""
        have, out = iter(zip(self.sums(world), want)), []
        for kind, parts in self.ends:
            if kind == 'same':
                now, was = next(have)
                out += [('same', parts, now, was)] * (now != was)
            elif not parts[0][0].asks(self.sees(parts[0][0], world), parts[0][1], 'cond'):
                out.append(('holds', parts, None, None))
        return out

    def act(self, world, s, cmd, by, inputs):
        """(the world after it, its events) or (None, the reasons)"""
        got = s.does(self.sees(s, world), by, cmd, inputs)
        if 'refused' in got:
            return None, got['refused']
        return {**world, s.name: {T: got['state'][T] for T in s.own}}, got['events'] + [(cmd, inputs)] * (cmd in s.done)

    def messages(self, s, events, chain):
        """what goes under way: [('message', place of the reaction, what the event carries, the start that it goes back to, no reason yet)]"""
        out = []
        for event, carries in events:
            for k, r in enumerate(self.reacts):
                if r['on'] == (s.name, event):
                    out.append(['message', [k], carries, self.chain_of(carries) if chain is None else chain, None])
        return out

    @staticmethod
    def makes(a):
        """the name of the new thing of a start, or of the one thing that it is about by that name"""
        v = a['with'].get('id')
        return v['ref'] if isinstance(v, dict) and 'ref' in v else None

    def chain_of(self, carries):
        """which start an event of somebody else belongs to: the one whose new thing it names"""
        names = {v['ref'] for v in carries.values() if isinstance(v, dict) and 'ref' in v}
        return next((i for i, a in enumerate(self.starts) if self.makes(a) in names), None)

    def at(self, place):
        r = self.reacts[place[0]]
        for why in place[1:]:
            r = r['then'][why]
        return r

    def filled(self, r, carries, chain, reason):
        """the inputs of a reaction; None when it needs a start that is not known"""
        out, types = {}, r['spec'].types(r['do'])
        for n, v in r['with'].items():
            of, dot, name = v.partition('.') if isinstance(v, str) else ('', '', '')
            if of == 'event' and dot:
                out[n] = carries.get(name)
            elif of == 'start' and dot or isinstance(v, str) and v.startswith('new ') and types[n]['k'] == 'ref':
                if chain is None:
                    return None
                start = self.starts[chain]['with']
                out[n] = start.get(name) if dot else {'ref': f'{self.makes(self.starts[chain]) or f"flow {chain + 1}"} {v[4:]}'}
            else:
                out[n] = reason if v == 'reason' else self.plain(v, types[n])
        return out

    def next(self, world, under_way, k):
        """[(world, under way, the step)] after the k-th of what is under way"""
        it, rest = under_way[k], under_way[:k] + under_way[k + 1:]
        if it[0] == 'start':
            a = self.starts[it[1]]
            after, out = self.act(world, a['spec'], a['do'], a['by'], a['with'])
            step = {'by': a['by'], 'what': (a['spec'], a['do'], a['with']), 'refused': None if after else out}
            return [(after or world, rest + (self.messages(a['spec'], out, it[1]) if after else []), step)]
        _, place, carries, chain, reason = it
        r = self.at(place)
        inputs = self.filled(r, carries, chain, reason)
        if inputs is None:
            self.skipped.add(f'{r["id"]} needs to know which start it goes back to, and what somebody else did set it off: that was not tried')
            return []
        after, out = self.act(world, r['spec'], r['do'], r['by'], inputs)
        step = {'on': f'{".".join(self.reacts[place[0]]["on"])}' + ' refused' * (len(place) > 1), 'what': (r['spec'], r['do'], inputs), 'refused': None if after else out}
        if after:
            self.ran.add(r['id'])
            return [(after, rest + self.messages(r['spec'], out, chain), step)]
        said = {why if why in r['then'] else 'else' for why in out if why in r['then'] or 'else' in r['then']}
        done = [w for w in said if r['then'][w] == 'done']
        if done or not said:
            if not said:
                self.silent[r['id']] |= set(out)
            return [(world, rest, {**step, 'then': 'done' if done else None})]
        return [(world, rest + [it] if r['then'][w] == 'again' else rest + [['message', place + [w], carries, chain, next((x for x in out if x == w), out[0])]],
                 {**step, 'then': 'again' if r['then'][w] == 'again' else 'follows'}) for w in sorted(said)]

    def play(self, deep=2, most=MOST):
        """Breadth first, so what it finds is short. What was seen with fewer things in between is not looked at again"""
        key = lambda w, u, b: json.dumps([w, sorted(u, key=lambda x: json.dumps(x, sort_keys=True)), b], sort_keys=True)
        level, seen, ends, looked = [(self.world, [['start', i] for i in range(len(self.starts))], self.sums(self.world), ())], set(), 0, 0
        for n in range(deep + 1):
            queue, level = collections.deque(level), []
            while queue:
                world, under_way, want, steps = queue.popleft()
                if (k := key(world, under_way, want)) in seen:
                    continue
                if looked >= most or over():
                    return self.found((), (), looked, ends, n, False)
                seen.add(k)
                looked += 1
                tell('trying what can happen', looked)
                rest = True
                for i, it in enumerate(under_way):
                    if it in under_way[:i]:
                        continue
                    for after, left, step in self.next(world, under_way, i):
                        rest = rest and step.get('then') == 'again'
                        queue.append((after, left, want, (*steps, step)))
                        if n < deep and it[0] == 'message' and step.get('then') != 'again':
                            level.append((after, left + [it], want, (*steps, {**step, 'twice': True})))
                if rest:                                       # nothing is under way, or only what is refused each time
                    ends += 1
                    if w := self.wrong(world, want):
                        return self.found(steps, w, looked, ends, n, True)
                if n < deep and steps:
                    level += self.between(world, under_way, want, steps)
        return self.found((), (), looked, ends, deep, True)

    def found(self, steps, wrong, looked, ends, deep, whole):
        every = lambda rs: [x for r in rs for x in [r['id'], *every(a for a in r['then'].values() if not isinstance(a, str))]]
        return Found(steps, wrong, looked, ends, deep, {k: sorted(v) for k, v in self.silent.items()}, [] if wrong or not whole else [i for i in every(self.reacts) if i not in self.ran], sorted(self.skipped), whole)

    # ------------------------------------------------------------ what others do
    def between(self, world, under_way, want, steps):
        """what somebody else may do now. What that changes itself in a sum that must stay the same is right"""
        out, was = [], self.sums(world)
        for s, cmd, by, inputs in self.ways(world):
            try:
                after, events = self.act(world, s, cmd, by, inputs)
            except Unread as e:
                self.skipped.add(f'Somebody else did not get to do everything: {e}')
                continue
            if after and (after != world or events):
                moved = [w + b - a for w, a, b in zip(want, was, self.sums(after))]
                out.append((after, under_way + self.messages(s, events, None), moved, (*steps, {'by': by, 'what': (s, cmd, inputs), 'refused': None, 'between': True})))
        return out

    def ways(self, world):
        """[(spec, action, who, inputs)]. Without `others`: every action that is not one of the flow itself"""
        todo = self.others
        if todo is None:
            own = {(a['spec'].name, a['do']) for a in self.starts} | {(r['spec'].name, r['do']) for r in self.all_answers(self.reacts)}
            todo = [{'spec': s, 'do': c, 'by': None, 'with': None} for s in self.specs.values() for c in s.s.commands if (s.name, c) not in own]
        for a in todo:
            s, cmd = a['spec'], a['do']
            if a['with'] is not None:
                yield s, cmd, a['by'], a['with']
                continue
            types, see = s.types(cmd), self.sees(s, world)
            matters = s.s.commands[cmd]['roles'] or any(re.search(r'\bactor\b', r['text']) for r in s.s.rules if r['cmd'] == cmd)
            who = [a['by']] if a['by'] else self.people() if matters else ['somebody']
            ways = list(itertools.islice(itertools.product(who, *(self.values(s, n, ft, see) for n, ft in types.items())), WAYS + 1))
            if len(ways) > WAYS:
                self.skipped.add(f'{s.name}.{cmd} can be done by somebody else in many ways: {WAYS} of them were tried. Name the ones that matter in `others`')
            for by, *vs in ways[:WAYS]:
                yield s, cmd, by, {n: v for n, v in zip(types, vs) if v is not None}

    def all_answers(self, rs):
        return [x for r in rs for x in [r, *self.all_answers(a for a in r['then'].values() if not isinstance(a, str))]]

    def people(self):
        named = [p for s in self.specs.values() for ps in s.around['lists'].values() for p in ps] + [a['by'] for a in self.starts]
        return sorted(set(named)) or ['somebody']

    def values(self, s, name, ft, see):
        """what an input of somebody else's action may be: the things that are there, each choice, the numbers that the flow itself starts with"""
        word, now = ft.get('word', ''), s.around['now']
        sent = [v for a in self.starts for n, v in a['with'].items() if a['spec'].types(a['do'])[n].get('word') == word and isinstance(v, int)]
        if ft['k'] == 'ref' and name == 'id' and ft['T'] in see:
            out = [{'ref': next(n for n in (f'other {low(ft["T"])} {k}' for k in itertools.count(1)) if n not in see[ft['T']])}]
        elif ft['k'] == 'ref':
            out = [{'ref': n} for n in (see[ft['T']] if ft['T'] in see else self.people())]
        elif ft['k'] == 'period':
            out = [{'start': now + 60, 'end': now + 120}]
        else:
            out = {'enum': ft.get('vals'), 'bool': [True, False], 'text': ['a text']}.get(ft['k']) or sorted(set(sent)) or [{'moment': now, 'date': now // 1440}.get(word, 1)]
        return [None, *out] if ft.get('opt') else copy.copy(out)
