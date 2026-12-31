"""What an accepted command changes, as formulas about the state after it."""
import itertools, re
import z3
import reader
from core.hints import TRUTH, meant
from core.texts import many
from reader import SpecError
from core.expr import KINDS
from core.values import V
from core.commands import Commands


class Effects(Commands):
    """the `then` rules of a command: what gets a new value, and that all else stays as it was (frame rule)"""
    def effects(self, cmd):
        """what is true after an accepted command: [(rule id or 'frame', constraint)], from its `then` rules and the frame rule"""
        self.assigns = {}                 # (T, field key or '__exists') -> [(rule id, guard, key, value, bound var or None)]
        self.facts = []                   # what the rules say besides: [(rule id, constraint)]
        self.created = {}                 # kind -> the fields that a new thing of it gets
        self.sets = []                    # every plain `x.field becomes …`: (T, field, the thing)
        self.each = set()                 # (T, field) that a `for every …` sets
        self.makes = []                   # things made under a name: (rule id, guard, key, T); the name must be free (P7)
        self.through = []                 # fields set through a value that may be empty: (rule id, guard, is there, text) (P7)
        self.moves = []                   # changes of a tree field: (T, rule id, guard, key, new parent, has one, bound variable or None)
        self.news, self.events = [], []   # things made with `new`: (T, rule id, one per which kind, guard, bound); events
        for r in self.cmd_rules[cmd]:
            if r['kind'] == 'does':
                try:
                    self.rule_effects(cmd, r)
                except SpecError as e:                    # which of the rules it is about
                    raise e if str(e).startswith(f'{r["id"]}: ') else SpecError(f'{r["id"]}: {e}')
        self.can_change(cmd)
        self.facts += self.all_different(self.assigns)
        for (T, _), lst in self.assigns.items():
            if T in self.others:
                raise SpecError(f'{lst[0][0]}: a {T} is a thing of {self.others[T]}: only that context makes or changes one (send it a command)')
        after = self.post_state(self.assigns)
        return self.facts + after + self.tree_effects(cmd, self.placed_nowhere())

    def rule_effects(self, cmd, r):
        """reads one `then` rule into self.assigns, self.facts and the rest"""
        rid = r['id']
        guard, side = self.does_guard(r)
        self.say(rid, side)
        env, loop = {}, None                              # after `for every …`: its variable, for the events behind it
        made = 0
        for eff in reader.effects(r['then'])[1]:
            nid = f'{rid}!{made}'                         # each `new` of a rule is a thing of its own, called after its place among them
            made += eff[0] == 'create' or eff[0] == 'forevery' and eff[4][0] == 'create'
            if eff[0] == 'emits':
                self.say(rid, self.check_emit(cmd, eff, rid, env, guard, loop))
            elif eff[0] == 'forevery':
                env, loop = self.for_every(cmd, rid, nid, guard, eff)
            elif eff[0] == 'create':
                self.create(cmd, rid, nid, guard, eff)
            else:
                self.set_field(cmd, rid, guard, eff)

    def say(self, rid, constraints):
        self.facts += [(rid, c) for c in constraints]

    def record(self, T, rid):
        if T not in self.s.records:
            raise SpecError(f'{rid}: "{T}" is not a glossary record' + meant(T, self.s.records))

    def field(self, T, f, rid):
        if f not in self.s.records[T]['fields']:
            raise SpecError(f'{rid}: "{T}" has no field "{f}"' + meant(f, self.s.records[T]['fields']))
        return self.s.records[T]['fields'][f]

    def for_every(self, cmd, rid, nid, guard, eff):
        """`for every open Box b with …: b.size becomes 1` or `…: create Note new with …`. Returns its variable, for the events"""
        _, T, var, cond, what = eff
        self.record(T, rid)
        if what[0] == 'create':
            self.record(what[1], rid)
        x = z3.Const(f'fe_{var}_{rid}', self.w.rsort(T))
        env, c = {var: V('rec', x, T=T)}, z3.BoolVal(True)
        if cond:
            e = self.E(cmd, env=env); c = e.cond(cond)
            self.say(rid, e.side)
        there = self.w.state(self.before)['exists']
        g = z3.And(guard, there[T](x), c)
        if what[0] == 'becomes':
            _, target, val = what
            if target[0] != var or len(target) != 2:
                raise SpecError(f'{rid}: "for every … {var}" can only set a field of {var}')
            f = target[1]; ft = self.field(T, f, rid)
            self.add_assign(self.assigns, T, f, ft, rid, g, x, self.gets(cmd, T, f, ft, rid, 'value', val, env), bound=x)
            self.each.add((T, f))
        else:                                             # one new thing per existing thing
            _, U, name, fields = what
            if name != 'new':
                raise SpecError(f'{rid}: "for every … {var}" makes a new thing for each: write "create {U} new with …"')
            self.news.append((U, nid, T, g, x))
            new = z3.Function(f'new!{U}!{self.mark(U, nid)}', self.w.rsort(T), self.w.rsort(U))
            inv = z3.Function(f'inv!{U}!{self.mark(U, nid)}', self.w.rsort(U), self.w.rsort(T))
            self.say(rid, [z3.ForAll([x], z3.And(inv(new(x)) == x, z3.Implies(g, z3.Not(there[U](new(x))))))])
            self.comes(cmd, U, rid, g, new(x), fields, ('new', x, inv), env)
        return env, (var, x, g)

    def create(self, cmd, rid, nid, guard, eff):
        """`create Box id with …` or `create Box new with …`"""
        _, T, name, fields = eff
        self.record(T, rid)
        if name == 'new':
            key = z3.Const(f'new!{T}!{self.mark(T, nid)}', self.w.rsort(T))
            self.news.append((T, nid, None, guard, None))
            self.say(rid, [z3.Not(self.w.state(self.before)['exists'][T](key))])
        else:
            key = self.E(cmd).path((name,)).z
            if not z3.is_expr(key) or key.sort() != self.w.rsort(T):
                raise SpecError(f'{rid}: "{name}" does not name a {T} here; write "create {T} new with …"')
            self.makes.append((rid, guard, key, T))
        self.comes(cmd, T, rid, guard, key, fields)

    def comes(self, cmd, T, rid, guard, key, fields, bound=None, env=None):
        """a new thing is there, with these fields"""
        self.assigns.setdefault((T, '__exists'), []).append((rid, guard, key, z3.BoolVal(True), bound))
        self.created.setdefault(T, set())
        for f, how, what in fields:
            ft = self.field(T, f, rid)
            self.created[T].add(f)
            self.add_assign(self.assigns, T, f, ft, rid, guard, key, self.gets(cmd, T, f, ft, rid, how, what, env), bound=bound)

    def set_field(self, cmd, rid, guard, eff):
        """`box.size becomes 1`"""
        _, target, val = eff
        thing = self.E(cmd).path(target[:-1])
        if thing.k != 'rec':
            raise SpecError(f'{rid}: can only set a field of a record: {".".join(target)}')
        f, T = target[-1], thing.T
        if thing.present is not None:
            self.through.append((rid, guard, thing.present, '.'.join(target[:-1])))
        ft = self.field(T, f, rid)
        self.add_assign(self.assigns, T, f, ft, rid, guard, thing.z, self.gets(cmd, T, f, ft, rid, 'value', val))
        self.sets.append((T, f, thing.z))

    def gets(self, cmd, T, f, ft, rid, how, what, env=None):
        """what a field gets: a value, the word of a status, or the input or name that is called like it"""
        if how == 'same':
            self.set_values.add((T, f, 'ANY'))
            return self.E(cmd).path((f,))
        word = what if how == 'word' else what[3]
        if ft['k'] == 'enum' and word in ft['vals']:
            self.set_values.add((T, f, word))
            sort, cons = self.w.enums[(T, f)]
            return V('enum', dict(zip(ft['vals'], cons))[word], sort=sort)
        if how == 'word':
            if ft['k'] != 'enum':
                raise SpecError(f'{rid}: only a value of a choice stands behind its field like that: write `{f} = {TRUTH.get(word.lower(), word)}`')
            raise SpecError(f'{rid}: "{word}" is not a value of {T}.{f}' + meant(word, ft['vals']))
        self.set_values.add((T, f, 'ANY'))
        if word == 'none':
            return 'NONE'
        e, val = self.value(cmd, what, ft, env)
        if ft['k'] == 'enum' and (val.k != 'enum' or val.sort != self.w.enums[(T, f)][0]):
            raise SpecError(f'{rid}: "{word}" is not a value of {T}.{f}')
        self.say(rid, e.side)
        return val

    def can_change(self, cmd):
        """what this command can change: every other part of the state is the same afterwards (frame rule). By the name of its
        function in self.changes; the single things in self.touched; by field in self.written, self.assigned and self.changed"""
        s, post, plain = self.s, self.w.state(self.after), {k: v for k, v in self.assigns.items() if k[1] != '__exists'}
        self.changes = {post['f'][k].name() for k in plain}
        self.touched = {}                                 # the single things this command makes or sets a field of
        for (T, _), lst in self.assigns.items():
            self.touched.setdefault(T, []).extend(key for _, _, key, _, bound in lst if bound is None)
        self.changes |= {post['exists'][T].name() for T in self.created}
        self.changes |= {post['inside'][T].name() for T in s.trees if T in self.created or any(m[0] == T for m in self.moves)}
        self.written = plain
        self.assigned[cmd] = set(plain) | {(T, '__exists') for T in self.created}
        self.changed[cmd] = self.each | {(T, f) for T, f, key in self.sets if not any(key.eq(new) for _, _, new, _ in self.makes)}
        for T, fields in self.created.items():
            for f in s.records[T]['fields']:
                if f not in fields:
                    s.f('warn', 'G4', f'{cmd}: a new {T} gets no {f} (the builder may choose it)')

    def placed_nowhere(self):
        """{T: [(rule id, guard, key)]}: the new things of a tree of which the spec does not say where they stand"""
        out = {}
        for T, f in self.s.trees.items():
            if T in self.created and f not in self.created[T]:
                made = self.assigns[(T, '__exists')]
                if any(bound is not None for *_, bound in made):
                    rid = next(rid for rid, *_, bound in made if bound is not None)
                    raise SpecError(f'{rid}: say where the new {many(T)} stand: {f} = none, or one {T} they all stand in')
                out[T] = [(rid, g, key) for rid, g, key, _, _ in made]
        return out

    def add_assign(self, assigns, T, f, ft, rid, guard, key, val, bound=None):
        want = {'ref': self.w.rsort(ft['T']) if ft['k'] == 'ref' else None, 'int': z3.IntSort(), 'bool': z3.BoolSort(),
                'text': self.w.sorts['Text']}.get(ft['k'])
        if val != 'NONE' and want is not None and (not z3.is_expr(val.z) or val.z.sort() != want):
            raise SpecError(f'{rid}: {T}.{f} cannot be set to {val.T or KINDS.get(val.k, val.k)}')
        if val != 'NONE' and ft['k'] == 'enum' and (val.k != 'enum' or val.sort != self.w.enums[(T, f)][0]):
            raise SpecError(f'{rid}: {T}.{f} is a choice of its own ({" | ".join(ft["vals"])}): give the input the type of the field, '
                            f'write only its name')
        if self.s.trees.get(T) == f:
            self.moves.append((T, rid, guard, key, None if val == 'NONE' else val.z, False if val == 'NONE' else
                               (val.present if val.present is not None else z3.BoolVal(True)), bound))
        if val == 'NONE':                                   # `x.f = none`: an optional field is cleared
            if not ft.get('opt'):
                raise SpecError(f'{rid}: {T}.{f} is not optional, so it cannot be none')
            assigns.setdefault((T, f + '?'), []).append((rid, guard, key, z3.BoolVal(False), bound))
            return
        if ft.get('opt'):
            assigns.setdefault((T, f + '?'), []).append((rid, guard, key, val.present if val.present is not None else z3.BoolVal(True), bound))
        if ft['k'] == 'period':
            if val.k != 'period':
                raise SpecError(f'{rid}: {T}.{f} needs a period')
            assigns.setdefault((T, f + '.start'), []).append((rid, guard, key, val.z[0], bound))
            assigns.setdefault((T, f + '.end'), []).append((rid, guard, key, val.z[1], bound))
        else:
            assigns.setdefault((T, f), []).append((rid, guard, key, val.z, bound))

    def check_emit(self, cmd, event, rid, env=None, guard=None, loop=None):
        """reads an event and keeps it in self.events: its name, when it is sent, the thing it is sent for each of (after
        `for every …`, when it names that thing), and its arguments. Returns the side constraints."""
        args, side = [], []
        for name, val in event[2]:
            e = self.E(cmd, env=env)
            args.append((name or val[3], e.value(val, asked=True), bool(name))); side += e.side
        each = loop if loop and any(loop[0] in re.findall(r'\w+', val[3]) for _, val in event[2]) else None
        # `b` of `for every Box b` is no name anyone sees: the argument is called `box`. The name before `=` is one
        args = [(re.sub(rf'^{each[0]}\b', env[each[0]].T.lower(), n) if each and not own else n, v) for n, v, own in args]
        self.events.append((event[1], each[2] if each else guard, each[1] if each else None, args, rid))
        return side

    def mark(self, T, rid):
        """the name of what a rule makes with `new`"""
        return f'{rid}_{self.w.run}'

    def all_different(self, assigns):
        """every `new` makes a thing of its own: two that are both made are two things (also a `new` and a thing made as `id`)"""
        out = []
        for (T, f), lst in assigns.items():
            if f != '__exists':
                continue
            for (r1, g, k, _, b), (r2, h, j, _, c) in itertools.combinations(lst, 2):
                if not any(z3.is_app(e) and e.decl().name().startswith('new!') for e in (k, j)):
                    continue                               # two names given from outside may name one thing: P1 and P7
                xs = []
                for tag, which in ((b, 0), (c, 1)):
                    if tag is not None:
                        x = z3.Const(f'made!{which}', tag[1].sort()); xs.append(x)
                        if which:
                            h, j = z3.substitute(h, (tag[1], x)), z3.substitute(j, (tag[1], x))
                        else:
                            g, k = z3.substitute(g, (tag[1], x)), z3.substitute(k, (tag[1], x))
                fact = z3.Implies(z3.And(g, h), k != j)
                out.append((r1, z3.ForAll(xs, fact) if xs else fact))
        return out

    def post_state(self, assigns, seen=lambda T, fk, x, c: c):
        """the state after a command: assigned where a guard holds, unchanged elsewhere (frame rule). `seen` may weaken what
        is said about one field of one thing (same.py: an old value nobody can see does not count)."""
        w, s, out = self.w, self.s, []
        pre, post = w.state(self.before), w.state(self.after)
        for T, d in s.records.items():
            S = w.rsort(T)
            x = z3.Const(f'x_{T}', S)
            keys = [(T, '__exists', pre['exists'][T], post['exists'][T])]
            for (TT, fk), fn in pre['f'].items():
                if TT == T:
                    keys.append((T, fk, fn, post['f'][(T, fk)]))
            for _, fk, fpre, fpost in keys:
                lst = assigns.get((T, fk), [])
                hit = []
                for rid, g, key, val, bound in lst:
                    if bound is None:
                        out.append((rid, z3.Implies(g, seen(T, fk, key, fpost(key) == val))))
                        hit.append(z3.And(g, x == key))
                    elif isinstance(bound, tuple):           # one new thing per existing thing
                        _, b, inv = bound
                        out.append((rid, z3.ForAll([b], z3.Implies(g, seen(T, fk, key, fpost(key) == val)))))
                        hit.append(z3.And(z3.substitute(g, (b, inv(x))), z3.substitute(key, (b, inv(x))) == x))
                    else:
                        out.append((rid, z3.ForAll([bound], z3.Implies(g, seen(T, fk, bound, fpost(bound) == val)))))
                        hit.append(z3.substitute(g, (bound, x)))
                out.append(('frame', z3.ForAll([x], z3.Implies(z3.Not(z3.Or(*hit)) if hit else z3.BoolVal(True),
                                                                   seen(T, fk, x, fpost(x) == fpre(x))))))
        return out

    def tree_effects(self, cmd, created):
        """how "inside" changes: exactly, without recursion. First every thing that moves is cut loose, with all that is
        inside it; then each is hung under its new parent, so all of it is inside that parent and all that this one is inside.
        Cutting is exact because there was no circle before (T0); hanging is exact for any graph, so a new circle always shows.
        Many things hung in one place at once is one step: any way on from that place passes it again, so it adds nothing."""
        w, out = self.w, []
        pre, post = w.state(self.before), w.state(self.after)
        for T, f in self.s.trees.items():
            S = w.rsort(T)
            x, y, c = z3.Consts(f'mx_{T} my_{T} mc_{T}', S)
            R = pre['inside'][T]
            moves = [m for m in self.moves if m[0] == T]
            for rid, g, key in created.get(T, []):       # created without its tree field: the builder may choose it
                moves.append((T, rid, g, key, post['f'][(T, f)](key), post['f'][(T, f + '?')](key), None))
            cuts, steps = [], []                           # cut: x hung below a thing that moves, y above it
            for _, rid, g, k, q, has, bound in moves:
                if isinstance(bound, tuple):               # `for every …: T new exists with …`: new things, nothing to cut
                    many, fresh = bound[1], z3.Const(f'mb_{T}', bound[1].sort())
                else:
                    many, fresh = bound, c
                if many is not None:                       # `for every … x: x.parent = to`: all of them to one place, or to none
                    if has is not False and not (z3.substitute(q, (many, fresh)).eq(q) and z3.substitute(has, (many, fresh)).eq(has)):
                        raise SpecError(f'{rid}: "for every …" can set the tree field {T}.{f} to none or to one {T} that is the '
                                        f'same for all of them; move one {T} per command otherwise (all that is inside it moves along)')
                    g, k = z3.substitute(g, (many, fresh)), z3.substitute(k, (many, fresh))
                some = (lambda e, v=fresh: z3.Exists([v], e)) if many is not None else (lambda e: e)
                if not isinstance(bound, tuple):
                    cuts.append(some(z3.And(g, z3.Or(x == k, R(x, k)), R(k, y))))
                if has is not False:
                    steps.append((rid, some, g, k, q, has))
            if cuts:
                N = z3.Function(f'inside_{T}_{cmd}_cut_{w.run}', S, S, z3.BoolSort())
                out.append((moves[0][1], z3.ForAll([x, y], N(x, y) == z3.And(R(x, y), z3.Not(z3.Or(*cuts))), patterns=[N(x, y)])))
                R = N
            for n, (rid, some, g, k, q, has) in enumerate(steps):
                N = z3.Function(f'inside_{T}_{cmd}_{n}_{w.run}', S, S, z3.BoolSort())
                hung = z3.And(has, some(z3.And(g, z3.Or(x == k, R(x, k)))), z3.Or(q == y, R(q, y)))
                out.append((rid, z3.ForAll([x, y], N(x, y) == z3.Or(R(x, y), hung), patterns=[N(x, y)])))
                R = N
            out.append(('frame', z3.ForAll([x, y], post['inside'][T](x, y) == R(x, y), patterns=[post['inside'][T](x, y)])))
        return out
