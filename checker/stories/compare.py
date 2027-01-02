"""The spec after a story next to the one before it: which commands and queries keep their code, by proof, and what becomes of the data."""
import itertools, re
import same
from core.patience import tell
from core.texts import many
from fllc import SpecError, z3
from core.world import World


FIELD = lambda ft: {k: v for k, v in ft.items() if k != 'fixed'}


def signature(spec, name):
    d = spec.funcs[name]
    kinds = [t for _, t in d['params']] + d['body'].split()[:1]
    return kinds, [t in spec.terms and spec.terms[t]['person'] for t in kinds]


def low(text):
    return ' ' + re.sub(r'\W+', ' ', text).lower().strip() + ' '


def speaks_of(text, T):
    """does this text (see `low`) name a T, or more of them?"""
    t = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', T).lower()
    return any(f' {w} ' in text for w in (t, t + 's', t + 'es', re.sub('y$', 'ies', t), re.sub('fe?$', 'ves', t), re.sub('person$', 'people', t),
                                          t.replace(' ', ''), t.replace(' ', '') + 's'))


def unfold(spec, text, terms=False):
    """a text and what the glossary says about the words and functions in it, step by step; terms: also of the terms it names"""
    more = [(low(' '.join(ph)), body) for _, ph, body, _ in spec.preds] + [(low(n), d['body']) for n, d in spec.funcs.items()]
    out, seen = [text], set()
    for part in out:                                           # grows while it is read
        for n, (name, body) in enumerate(more):
            if n not in seen and name in low(part):
                seen.add(n); out.append(body)
        for T, d in spec.terms.items() if terms else ():
            if T not in seen and speaks_of(low(part), T):
                seen.add(T); out.append(d['def'])
    return out


def written(spec, name):
    """all that a spec says about a function that only `gives` a value: how it is worked out is in the words of its term"""
    d = spec.funcs[name]
    return tuple(d['params']), same.squeeze(d['body']), sorted(map(same.squeeze, unfold(spec, spec.terms[d['term']]['def'], terms=True)))


class Beside(same.First):
    """the spec after the story, read next to the one before it: what has the same name and type is the same thing"""
    def __init__(self, spec, first, finite=None):
        super().__init__(spec, finite, light=True)
        w, v = self.w, first.w
        for k, e in v.enums.items():
            if k in w.enums and spec.records[k[0]]['fields'][k[1]]['vals'] == v.spec.records[k[0]]['fields'][k[1]]['vals']:
                w.enums[k] = e
        w.label, w.texts, w.opaque, w.nonneg_fn = 'b', v.texts, v.opaque, v.nonneg_fn
        w.input_enums = v.input_enums                          # `answer nee | open` is the same input when it names the same values
        other = {n for n in set(spec.funcs) & set(v.spec.funcs) if signature(spec, n) != signature(v.spec, n)}
        shared, own = w.opaque_fn, {}

        def opaque_fn(name):                                   # a function with other inputs or another result is another function
            if name not in other:
                return shared(name)
            if name not in own:
                alone = World(spec)
                alone.sorts, alone.enums = w.sorts, w.enums
                own[name] = alone.opaque_fn(name)
                w.nonneg_fn += alone.nonneg_fn
            return own[name]
        w.opaque_fn = opaque_fn
        self.own = own


class Story(same.Pair):
    def __init__(self, old, new, path=None):
        self.old, self.new, self.path = old, new, path
        self.commands, self.queries, self.data, self.people, self.asks = {}, {}, [], [], []
        super().__init__(old, new, path)

    def run(self):
        if self.bad:
            return self
        self.pairs, self.uses = {}, {}
        a, b = self.a, self.b
        self.compare_data()
        for n, d in a.settings.items():                        # a time of day before, any number now: no more than 24:00 is not sure
            d['clock'] = d['clock'] and b.settings.get(n, d)['clock']
        self.A = same.First(a, light=True)
        self.B = Beside(b, self.A)
        for ck in (self.A, self.B):
            for cmd in ck.s.commands:
                ck.prepare(cmd)
        self.guarantees()
        for n, cmd in enumerate(both := list(a.commands) + [c for c in b.commands if c not in a.commands]):
            tell(f'comparing {cmd} before and after', n + 1, len(both))
            if cmd not in b.commands:
                self.commands[cmd] = ('gone', [])
            elif cmd not in a.commands:
                self.commands[cmd] = ('new', [])
            else:
                try:
                    why = self.why(cmd)
                except (SpecError, z3.Z3Exception, KeyError) as e:
                    why = [f'it could not be compared ({e})']
                self.commands[cmd] = ('rebuild', why) if why else ('keep', [])
                if why == [] and self.uses.get(cmd, set()) & {p + n for n in self.settings for p in ('set!', 'in!')}:
                    self.tuned.add(cmd)                     # same code, other answers
        self.compare_queries()
        self.bad = []
        self.words()
        self.people = [t for t in self.look if not t.startswith('query')]
        return self

    ranks_count = must_be_sound = False
    may_choose = True                                           # an order that is no longer there makes no old code wrong

    def apart(self, names):
        """only one version has it, or it has another type now. That the command leaves it alone was seen before (`why`)."""
        return any(k in self.moved or (k[0] in self.a.records) != (k[0] in self.b.records) for k in self.state_names(names))

    # ---------------------------------------------------------------- data
    def compare_data(self):
        """what is stored, and the settings; self.moved: the fields whose type is not what it was (or that came or went)"""
        a, b = self.a, self.b
        self.settings, self.tuned = set(), set()
        self.moved, self.more = {}, set()                       # (T, f) -> in words; things that got a field
        for T in sorted(set(a.records) | set(b.records)):
            owner = (b if T in b.records else a).terms.get(T, {}).get('from')   # a word of another context: read here, kept there
            was = a.terms.get(T, {}).get('from') if T in a.records else owner
            if owner != was:                                # the thing goes to another spec file, or comes from one
                self.data.append(f'{T} is no longer kept here: it is read from {owner} now' if owner else
                                 f'{T} is kept here now (it was read from {was})')
            if owner and (T not in a.records or T not in b.records):
                self.data.append(f'{T} of {owner} is {"read here now" if T in b.records else "no longer read here"}'
                                 ' (this spec does not keep it)')
            elif T not in a.records or T not in b.records:
                self.data.append(f'{T} is {"new" if T in b.records else "gone"}')
            x = a.records.get(T, {'fields': {}})['fields']
            y = b.records.get(T, {'fields': {}})['fields']
            for f in sorted(set(x) | set(y)):
                if f in x and f in y and FIELD(x[f]) == FIELD(y[f]):
                    continue
                what = f'{T}.{f} is new' if f not in x else f'{T}.{f} is gone' if f not in y else f'{T}.{f} has another type or other values'
                self.moved[(T, f)] = what
                if T in a.records and T in b.records:
                    self.data.append(what + (f' ({T} is a thing of {owner}: read here, kept there)' if owner else ''))
                    if f not in x:
                        self.more.add(T)
        for (T, f), what in sorted(self.moved.items()):         # what is stored already: the spec does not say, so nobody may guess
            if T in a.records and T in b.records and f in b.records[T]['fields'] and not b.terms.get(T, {}).get('from'):
                now, was = b.records[T]['fields'][f], a.records[T]['fields'].get(f)   # (what another context keeps is its own to answer)
                if was is None and not now.get('opt'):
                    self.asks.append(f'{T}.{f} is new and every {T} must have one: what do the {many(T)} that are there already get?')
                elif was is not None and (was.get('word') != now.get('word') or was['k'] != now['k'] or was.get('T') != now.get('T')):
                    self.asks.append(f'{T}.{f} has another type: what becomes of the values that are there already?')
                elif was is not None and was.get('opt') and not now.get('opt'):
                    self.asks.append(f'{T}.{f} may no longer be empty: what do the {many(T)} get that have none?')
                elif was is not None and set(was.get('vals') or []) - set(now.get('vals') or []):
                    self.asks.append(f'{T}.{f} loses {", ".join(sorted(set(was["vals"]) - set(now["vals"])))}: what do the {many(T)} get that have it?')
        settings = lambda s: s.values
        x, y = settings(a), settings(b)
        for n in sorted(set(x) | set(y)):
            if x.get(n) != y.get(n):
                self.settings.add(n)
                self.data.append(f'setting {n} is {y.get(n, "gone")}' + (f', was {x[n]}' if n in x else ' (new)'))
        self.data += [f'`where {r}` is {"new" if r in b.relations else "gone"}' for r in dict.fromkeys(a.relations + b.relations) if (r in a.relations) != (r in b.relations)]
        gives = lambda s: {n: written(s, n) for n, d in s.funcs.items() if d['how'] == 'gives'}
        x, y = gives(a), gives(b)
        self.functions = {n for n in set(x) | set(y) if x.get(n) != y.get(n)}

    # ---------------------------------------------------------------- commands
    def guarantees(self):
        """what holds after the story in every state that can come up; and the guarantees that no longer do"""
        read = lambda ck, s: [(i, *ck.invariant_expr(i, 'pre')) for i in s.invariants]
        x, y = read(self.A, self.a), read(self.B, self.b)
        new = [(i, p) for i, p, _, _ in self.B.ref_invariants()] if 'new' not in self.shaky else []
        self.always = self.B.base() + [p for _, p in new] + [c for *_, side in y for c in side] \
            + [d for j, d, _ in y if j['id'] not in self.unsure['new']]
        self.lost = []
        self.loose = [r for r in self.a.relations if r not in self.b.relations and self.prove(self.B.base(), self.A.relation(r)) is not True]
        facts = self.A.base() + self.always + self.counts()
        proved = {i['id'] for i in self.a.invariants} - self.unsure['old']
        # code may lean on all the old spec says, also on what fllc could not prove. What the new spec says as well is still
        # there, except when it was proved and no longer is
        old = [(i, p, []) for i, p, _, _ in self.A.ref_invariants()] + x
        said = [same.plain(p) for _, p, _, _ in self.B.ref_invariants()]
        still = [d for j, d, _ in y if j['id'] in self.unsure['new'] and any(
            same.plain(c) == same.plain(d) and i['id'] not in proved for i, c, _ in x)]
        for i, c, side in old:
            if same.plain(c) in said or any(same.plain(d) == same.plain(c) for d in still) or self.prove(facts + side, c) is True:
                continue
            self.lost.append((i['id'], self.state_names(self.A.reads(c))))
        self.once = [z3.Implies(z3.And(*side), c) if side else c for _, c, side in old]
        self.reach = [self.state_names(self.A.reads(c)) for c in self.once]
        self.now_true = facts + still + [p for _, p, _, _ in self.B.ref_invariants()]

    def near(self, fields):
        """these fields and all that the old guarantees tie to them, also in more than one step (x ≤ y and y ≤ 5)"""
        fields = set(fields)
        while any(f & fields and not f <= fields for f in self.reach):
            fields |= set().union(*[f for f in self.reach if f & fields])
        return fields

    def leans(self, reads):
        """the guarantees that no longer hold, and that said something about what a command reads. They said nothing about it
        when all old guarantees still hold after the fields the command does not read get some fixed value: then every
        situation the command can see is one it could see before."""
        if self.loose:                                          # the proofs beside this one still take it for granted
            return [f'`where {r}`' for r in self.loose]
        near = self.near(reads)
        lost = [(i, fields) for i, fields in self.lost if fields & near]
        if not lost:
            return []
        if any(n == '*' or n in self.A.w.total_of or n.startswith('pre!') and n.endswith('!inside!') for c in self.once for n in self.A.reads(c)):
            return [i for i, _ in lost]                         # a count or a tree does not follow when one field is given a value
        unread = sorted(near - reads)
        fns = [(f, fn) for (T, fk), fn in self.A.w.state('pre')['f'].items() for f in unread if f[0] == T and fk.split('.')[0].rstrip('?') == f[1]]
        fns += [(f, self.A.w.state('pre')['exists'][f[0]]) for f in unread if f[1] == 'exists!']
        choices = []
        for f, fn in fns:
            S = fn.range()
            consts = [z3.IntVal(0), z3.IntVal(1), z3.IntVal(10 ** 6)] if S == z3.IntSort() else \
                [z3.BoolVal(False), z3.BoolVal(True)] if S == z3.BoolSort() else \
                [S.constructor(k)() for k in range(S.num_constructors())] if S.kind() == z3.Z3_DATATYPE_SORT else []
            choices.append(consts + [None])                     # None: leave it as it is
        for pick in itertools.islice(itertools.product(*choices), 24 if choices else 0):
            put = [(fn, z) for (_, fn), z in zip(fns, pick) if z is not None]
            if put and self.prove(self.now_true, z3.substitute_funs(z3.And(*self.once), *put)) is True:
                return []
        return [i for i, _ in lost]

    def state_names(self, names):
        """(thing, field) for every part of the state among these names ('exists!' and 'inside!' stand for no field)"""
        out = set()
        for n in names:
            p = n.split('!')
            if p[0] in ('pre', 'post') and len(p) >= 3:
                f = p[2] if not (len(p) == 4 and p[3] == '' and p[2] in ('exists', 'inside')) else p[2] + '!'
                out.add((p[1], self.trees(p[1]) or f) if f == 'inside!' else (p[1], f))
        return out

    def trees(self, T):
        return self.a.trees.get(T) or self.b.trees.get(T)

    def footprint(self, ck, cmd):
        """what a command reads, and what it makes or sets"""
        conds, side = self.refusals(ck, cmd)
        names = set().union(*[ck.reads(c) for cs in conds.values() for _, c in cs], *[ck.reads(c) for c in side])
        ck.names = {}
        ck.effects(cmd)
        for _, c in ck.facts:
            names |= ck.reads(c)
        for lst in ck.assigns.values():
            for _, guard, key, z, _ in lst:
                names |= ck.reads(guard) | ck.reads(key) | ck.reads(z)
        for _, g, _, args, _ in ck.events:
            names |= ck.reads(g)
            for _, v in args:
                for z in ([*v.z] if isinstance(v.z, (tuple, list)) else [v.z]) + ([v.present] if v.present is not None else []):
                    names |= ck.reads(z)
        opaque = {n for n, fn in [*ck.w.opaque.items(), *getattr(ck, 'own', {}).items()] if fn.name() in names}
        self.uses.setdefault(cmd, set()).update(names)
        return self.state_names(names), self.state_names(ck.changes), opaque

    def why(self, cmd):
        """the reasons to build this command again; [] when it is proved to behave the same"""
        A, B = self.A, self.B
        kinds = lambda ck: [(n, {k: v for k, v in ft.items() if k not in ('src', 'fixed', 'tree')}) for n, ft in
                            [(n, ft) for n, (ft, _) in ck.input_types[cmd].items()]]
        if kinds(A) != kinds(B):
            return ['its inputs are not what they were']
        out = []
        (ra, ca, fa), (rb, cb, fb) = self.footprint(A, cmd), self.footprint(B, cmd)
        out += [f'it uses {self.moved[k].split(" ")[0]}: {self.moved[k]}' for k in sorted(self.moved) if k in ra | rb | ca | cb]
        out += [f'it makes a {T}, which got a new field' for T in sorted(self.more) if (T, 'exists!') in ca | cb]
        out += [f'it uses {n}(…), which is not what it was' for n in sorted(self.functions & (fa | fb))]
        if not out:
            out += [f'{iid} no longer holds, and its code may lean on that' for iid in self.leans(ra | rb)]
        if out:
            return sorted(set(out), key=out.index)
        B.inputs[cmd], B.input_types[cmd] = A.inputs[cmd], A.input_types[cmd]
        self.bad = []
        self.command(cmd)
        return [t.split(': ', 1)[1] if t.startswith(cmd + ': ') else t for t in self.bad]

    # ---------------------------------------------------------------- queries
    def compare_queries(self):
        name = lambda q: re.match(r'\w+', q).group(0)
        x, y = {name(q): same.squeeze(q) for q in self.a.queries}, {name(q): same.squeeze(q) for q in self.b.queries}
        self.look = []
        self.definitions()
        words = [re.match(r'"(.+?)" is used', t).group(1) for t in self.look if t.startswith('"')]
        for n in list(x) + [n for n in y if n not in x]:
            if n not in y:
                self.queries[n] = ('gone', [])
            elif n not in x:
                self.queries[n] = ('new', [])
            else:
                why = [] if x[n] == y[n] else ['its text changed']
                text = ' '.join(low(t) for s, q in ((self.a, x[n]), (self.b, y[n])) for t in unfold(s, q))
                why += [f'"{w}" means something else now' for w in words if low(w) in text]
                said = {T for s in (self.a, self.b) for T in s.records if speaks_of(text, T)} or set(self.a.records) | set(self.b.records)
                why += [self.moved[k] for k in sorted(self.moved) if k[0] in said or f' {k[1].lower()} ' in text]
                why += [f'{f}(…) is not what it was' for f in sorted(self.functions) if f' {f.lower()} ' in text]
                why += [f'{iid} no longer holds, and its code may lean on that' for iid, fields in self.lost
                        if fields & self.near({f for fs in self.reach for f in fs if f[0] in said})]
                why += [f'`where {r}` no longer holds, and its code may lean on that' for r in self.loose]
                ax = re.search(r'described by axiom (\w+)', y[n])
                axiom = lambda s: next((i['text'] for i in s.axioms if ax and i['id'] == ax.group(1)), None)
                if ax and axiom(self.a) != axiom(self.b):
                    why.append(f'axiom {ax.group(1)} changed')
                self.queries[n] = ('rebuild', why) if why else ('keep', [])
