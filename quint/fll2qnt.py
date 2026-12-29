#!/usr/bin/env python3
"""fll2qnt: compile an FLL context to a Quint model and check it with Quint.

Usage:
  python3 quint/fll2qnt.py spec.fll [--opaque fns.json] [--out model.qnt] [--steps 12] [--runs 2000] [--no-run]

What it checks (evidence class "checked by simulation", for one small world, with the default settings):
  Q1 every promise of the form
       <id> <rank> every <value> <Thing> leaves <value> within <N> days|hours|minutes by <command>
     is kept: when the deadline of a <value> Thing comes, <command> is accepted for it (time cannot pass a
     deadline before the system acts), and <command> moves it out of <value>.
     A promise that ends in `about people` holds only if people act: it is reported as *monitored*, with the run
     in which nobody acts. A promise with neither is an error: nothing makes it true.
  Q2 every invariant (and I0, references point to existing things) holds in every simulated run
  Q3 multi-step reachability: every reject reason, every status value and every guarded effect is reached in
     some run (an unreached one is a dead rule, or one that needs a longer story)
The model is plain Quint: run `quint run`, `quint verify` (Apalache) or `quint test` on it yourself.

Encoding: each glossary thing is a map from its key to a record; a person-thing is keyed by the person
(a text), any other thing by a whole number. A command is one Quint action: it computes the set of all reject
reasons; when the set is empty, every does-rule whose `when` holds applies, reading the state before the command
(FLL's meaning); fields not mentioned keep their value. Existence templates (Unique, Exists) are checked first:
when one applies, only those reasons are reported, since other rules cannot be read about a thing that is not
there. Counts and sums are exact. Opaque functions (`gives`) need a Quint body in --opaque, else they are 0.
"""
import json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'checker'))
from fllc import read_spec, Spec, Checker, SpecError, tokenize, split_top   # noqa: E402

CMP = {'=': '==', '≠': '!=', '<': '<', '≤': '<=', '>': '>', '≥': '>='}
UNIT = {'day': 1440, 'days': 1440, 'working': 1440, 'hour': 60, 'hours': 60, 'minute': 1, 'minutes': 1}
PEOPLE = ['p1', 'p2', 'p3']
N_IDS = 3


def ident(s):
    return re.sub(r'\W', '_', s)


class Q:
    """a translated value: kind k (int bool text rec enum period range), Quint text s"""
    def __init__(self, k, s, T=None, vals=None, present=None):
        self.k, self.s, self.T, self.vals, self.present = k, s, T, vals, present


def joint(*vs):
    """presence of a value computed from these values (None: always there), as in fllc"""
    g = [v.present for v in vs if v.present]
    return None if not g else g[0] if len(g) == 1 else f'({" and ".join(g)})'


def holds(c, *vs):
    """a test on values that may be empty: false when one of them is empty (language section 4)"""
    g = joint(*vs)
    return f'({g} and {c})' if g else c


class QExpr:
    """FLL condition and term grammar (as in fllc.Expr), translated to Quint text."""
    def __init__(self, m, toks, env, inputs):
        self.m, self.t, self.i, self.env, self.inputs = m, toks, 0, env, inputs

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else None

    def take(self, want=None):
        t = self.peek()
        if t is None or (want is not None and t != want):
            raise SpecError(f'expected "{want}" but found "{t}" in: {" ".join(self.t)}')
        self.i += 1
        return t

    def done(self):
        if self.peek() is not None:
            raise SpecError(f'unexpected "{self.peek()}" in: {" ".join(self.t)}')

    def sub(self, text, env):
        return QExpr(self.m, tokenize(text), env, self.inputs)

    # ---- conditions
    def cond(self):
        a = self.andx()
        while self.peek() == 'or':
            self.take(); a = f'({a} or {self.andx()})'
        return a

    def andx(self):
        a = self.notx()
        while self.peek() == 'and':
            self.take(); a = f'({a} and {self.notx()})'
        return a

    def notx(self):
        if self.peek() == 'not':
            self.take(); return f'not({self.notx()})'
        if self.peek() in ('some', 'no', 'every'):
            return self.quant()
        return self.atom()

    def binder(self):
        status = None
        if self.peek() and self.peek()[0].islower() and self.peek(1) and self.peek(1)[0].isupper():
            status = self.take()
        T = self.take()
        if T not in self.m.spec.records:
            raise SpecError(f'"{T}" is not a glossary record')
        vs = [self.take()]
        while self.peek() == ',':
            self.take(); vs.append(self.take())
        return status, T, vs

    def guard(self, status, T, x):
        if not status:
            return 'true'
        for f, ft in self.m.spec.records[T]['fields'].items():
            if ft['k'] == 'enum' and status in ft['vals']:
                v = self.m.field(T, x, f)
                return holds(f'{v.s} == "{status}"', v)
        for param, phrase, body, term in self.m.spec.preds:
            if phrase == [status.lower()]:
                e = self.sub(body, {param: Q('rec', x, T=T)}); c = e.cond(); e.done()
                return c
        raise SpecError(f'"{status}" is not a status value or glossary adjective of {T}')

    def bind(self, vs, T):
        xs = [self.m.fresh('v_' + v) for v in vs]
        saved = dict(self.env)
        for v, x in zip(vs, xs):
            self.env[v] = Q('rec', x, T=T)
        return xs, saved

    def quant(self):
        q = self.take()
        two = False
        if q == 'no' and self.peek() == 'two':
            self.take(); two = True
        status, T, vs = self.binder()
        self.take(':')
        xs, saved = self.bind(vs, T)
        body = self.cond()
        gs = [self.guard(status, T, x) for x in xs]
        self.env = saved
        keys = f'{self.m.var(T)}.keys()'
        if two:
            a, b = xs
            return (f'{keys}.forall({a} => {keys}.forall({b} => '
                    f'not({a} != {b} and {gs[0]} and {gs[1]} and {body})))')
        g = " and ".join(gs)
        if q == 'some':
            inner = f'({g} and {body})'
        elif q == 'no':
            inner = f'not({g} and {body})'
        else:
            inner = f'(({g}) implies ({body}))'
        for x in reversed(xs):
            inner = f'{keys}.{"exists" if q == "some" else "forall"}({x} => {inner})'
        return inner

    def atom(self):
        if self.peek() == '(':
            save = self.i
            try:
                self.take('('); c = self.cond(); self.take(')')
                if self.peek() not in CMP and self.peek() not in ('+', '-', '×', '÷', 'mod'):
                    return f'({c})'
            except SpecError:
                pass
            self.i = save
        left = self.term()
        op = self.peek()
        if op in CMP:
            self.take(); right = self.term()
            return self.compare(left, op, right)
        if op == 'overlaps':
            self.take(); right = self.term()
            (a, b), (c, d) = left.s, right.s
            if left.k == 'range':
                return holds(f'({a} <= {d} and {c} <= {b})', left, right)
            return holds(f'({a} < {d} and {c} < {b})', left, right)
        if op == 'in':
            self.take(); n = self.take()
            return holds(f'c_{n}.contains({left.s})', left)
        if op == 'is':
            self.take()
            neg = False
            if self.peek() == 'not':
                self.take(); neg = True
            c = self.is_rest(left)
            return f'not({c})' if neg else c
        if left.k == 'bool':
            return holds(left.s, left)
        raise SpecError(f'expected a comparison after "{" ".join(self.t[:self.i])}"')

    def is_rest(self, left):
        best = None
        for param, phrase, body, term in self.m.spec.preds:
            n = len(phrase)
            if [x.lower() for x in self.t[self.i:self.i + n]] == phrase and (best is None or n > len(best[1])):
                best = (param, phrase, body, term)
        if best:
            self.i += len(best[1])
            e = self.sub(best[2], {best[0]: left}); c = e.cond(); e.done()
            return f'({c})'
        t = self.peek()
        if left.k == 'enum' and t in left.vals:
            self.take(); opts = [f'{left.s} == "{t}"']
            while self.peek() == 'or' and self.peek(1) in left.vals and self.peek(2) not in ('.', 'is', '=', '≠', '..'):
                self.take(); opts.append(f'{left.s} == "{self.take()}"')
            return holds(f'({" or ".join(opts)})', left)
        if t == 'none':
            self.take()
            if left.present is None:
                raise SpecError('"is none" on something that is not optional')
            return f'not({left.present})'
        if t == 'inside':
            raise SpecError('"is inside" (a tree) is not translated to Quint yet; fllc proves it')
        if t == 'known' and left.k == 'rec':
            self.take()
            if left.T not in self.m.spec.records:              # a Person is always known, when there is one
                return left.present or 'true'
            return holds(f'{self.m.var(left.T)}.keys().contains({left.s})', left)
        if t == 'empty' and left.k == 'text':
            self.take()                                        # a text that is not there is empty too
            return f'(not({left.present}) or {left.s} == "")' if left.present else f'({left.s} == "")'
        if t in ('a', 'an') and self.peek(1) in self.m.spec.records and self.m.spec.records[self.peek(1)]['person']:
            self.take(); T = self.take()
            return holds(f'{self.m.var(T)}.keys().contains({left.s})', left)
        right = self.term()
        return self.compare(left, '=', right)

    def compare(self, a, op, b):
        """as in fllc: an empty value equals nothing, and `≠` is always the opposite of `=`"""
        if op == '≠':
            return f'not({self.compare(a, "=", b)})'
        return holds(self.same_kind(a, op, b), a, b)

    def same_kind(self, a, op, b):
        if a.k == 'period' and b.k == 'period':
            return f'({a.s[0]} == {b.s[0]} and {a.s[1]} == {b.s[1]})'
        return f'({a.s} {CMP[op]} {b.s})'

    # ---- terms
    def term(self):
        a = self.sum_()
        if self.peek() == '..':
            self.take(); b = self.sum_()
            return Q('range', (a.s, b.s), present=joint(a, b))
        return a

    def sum_(self):
        a = self.mul()
        while self.peek() in ('+', '-'):
            op = self.take(); b = self.mul()
            a = Q('int', f'({a.s} {op} {b.s})', present=joint(a, b))
        return a

    def mul(self):
        a = self.unary()
        while self.peek() in ('×', '÷', 'mod'):
            op = self.take(); b = self.unary()
            qop = {'×': '*', '÷': '/', 'mod': '%'}[op]
            a = Q('int', f'({a.s} {qop} {b.s})', present=joint(a, b))
        return a

    def unary(self):
        if self.peek() == '-':
            self.take(); a = self.unary(); return Q('int', f'(0 - {a.s})', present=a.present)
        return self.primary()

    def over(self):
        """(binder: condition) -> keys expression filtered, var"""
        self.take('(')
        status, T, vs = self.binder(); self.take(':')
        xs, saved = self.bind(vs[:1], T)
        c = self.cond(); g = self.guard(status, T, xs[0])
        self.env = saved
        self.take(')')
        return f'{self.m.var(T)}.keys().filter({xs[0]} => {g} and {c})', xs[0], (vs[0], T)

    def primary(self):
        t = self.peek()
        if t is None:
            raise SpecError(f'condition ends too early: {" ".join(self.t)}')
        if t.isdigit():
            self.take(); return Q('int', t)
        if t in ('yes', 'no') and t not in self.env and t not in self.inputs:
            self.take(); return Q('bool', 'true' if t == 'yes' else 'false')
        if t == '(':
            self.take(); a = self.term(); self.take(')')
            return Q(a.k, f'({a.s})' if isinstance(a.s, str) else a.s, a.T, a.vals, a.present)
        if t == 'count' and self.peek(1) == 'of':
            self.take(); self.take()
            keys, _, _ = self.over()
            return Q('int', f'{keys}.size()')
        if t.startswith('"'):
            self.take(); return Q('text', t)
        if t == 'sum' and self.peek(1) == 'of':
            self.take(); self.take()
            i0, depth = self.i, 0
            while not (self.peek() == 'over' and depth == 0):
                if self.peek() is None:
                    raise SpecError('"sum of" needs "over (Thing x: condition)"')
                depth += {'(': 1, ')': -1}.get(self.peek(), 0); self.i += 1
            self.take('over')
            keys, x, (v, T) = self.over()
            end = self.i
            saved = dict(self.env); self.env[v] = Q('rec', x, T=T)
            self.i = i0; val = self.term(); self.take('over')
            self.env = saved; self.i = end
            acc = self.m.fresh('acc')
            add = f'(if ({val.present}) {val.s} else 0)' if val.present else val.s      # an empty value adds nothing
            return Q('int', f'{keys}.fold(0, ({acc}, {x}) => {acc} + {add})')
        if t in ('min', 'max') and self.peek(1) == '(':
            self.take(); self.take('('); a = self.term(); self.take(','); b = self.term(); self.take(')')
            op = '<=' if t == 'min' else '>='
            return Q('int', f'(if ({a.s} {op} {b.s}) {a.s} else {b.s})', present=joint(a, b))
        if t in self.m.spec.funcs and self.peek(1) == '(':
            d = self.m.spec.funcs[t]
            self.take(); self.take('(')
            args = []
            while True:
                args.append(self.term())
                if self.peek() == ',':
                    self.take(); continue
                break
            self.take(')')
            if d['how'] == 'means':
                env = {p[0]: a for p, a in zip(d['params'], args)}
                e = self.sub(d['body'], env)
                try:
                    v = e.term(); e.done()
                except SpecError:
                    e = self.sub(d['body'], env); v = Q('bool', e.cond()); e.done()
                return v
            self.m.opaque_used.add(t)
            ret = self.m.spec._ftype(d['body'].split()[:1], t)
            return self.m.typed(ret, f'f_{t}({", ".join(a.s for a in args)})')
        if t in ('date', 'minute', 'weekday') and self.peek(1) == '(':
            self.take(); self.take('('); a = self.term(); self.take(')')
            return Q('int', {'date': f'({a.s} / 1440)', 'minute': f'({a.s} % 1440)',
                             'weekday': f'(({a.s} / 1440 + 3) % 7)'}[t], present=a.present)
        return self.path()

    def path(self):
        n = self.take()
        if n in self.env:
            v = self.env[n]
        elif n in self.inputs:
            v = self.inputs[n]
        elif n == 'actor':
            v = Q('rec', 'actor', T='Person')
        elif n == 'now':
            v = Q('int', 'now')
        elif n == 'today':
            v = Q('int', '(now / 1440)')
        elif n in self.m.spec.settings:
            v = Q('int', f'c_{n}')
        else:
            raise SpecError(f'unknown word "{n}"')
        while self.peek() == '.':
            self.take(); f = self.take()
            if v.k == 'period' and f in ('start', 'end'):
                v = Q('int', v.s[0] if f == 'start' else v.s[1], present=v.present)
            elif v.k == 'rec':
                owner, v = v, self.m.field(v.T, v.s, f)
                v.present = joint(owner, v)            # a field of nothing is empty too
            else:
                raise SpecError(f'".{f}" on a {v.k}')
        return v


class Model:
    def __init__(self, spec, opaque=None):
        self.spec, self.opaque = spec, opaque or {}
        self.n = 0
        self.opaque_used = set()
        self.notes = []
        self.ch = Checker(spec)
        for T, d in spec.records.items():
            if d.get('from'):                              # no command here makes one, so every promise would hold for nothing
                raise SpecError(f'{T} is a thing of {d["from"]}: a spec that takes a thing of another context cannot be simulated yet')
        for cmd in spec.commands:
            self.ch.prepare(cmd)

    def fresh(self, base):
        self.n += 1
        return f'{ident(base)}_{self.n}'

    # ---- types and state
    def person_keyed(self, T):
        # stricter than fllc's 'person' test, which also matches "An Employee's request ..."
        return T == 'Person' or (T in self.spec.terms and
                                 re.match(r'(?i)(a|any other) person\b', self.spec.terms[T]['def'].strip()) is not None)

    def keytype(self, T):
        return 'str' if self.person_keyed(T) else 'int'

    def var(self, T):
        return f's_{ident(T)}'

    def get(self, T, k):
        return f'{self.var(T)}.get({k})'

    def field(self, T, k, f):
        d = self.spec.records.get(T)
        if not d or f not in d['fields']:
            raise SpecError(f'"{T}" has no field "{f}"')
        ft = d['fields'][f]
        r = self.get(T, k)
        v = Q('period', (f'{r}.{f}_start', f'{r}.{f}_end')) if ft['k'] == 'period' else self.typed(ft, f'{r}.{f}')
        if ft.get('opt'):
            v.present = f'{r}.{f}_set'
        return v

    def typed(self, ft, s):
        k = ft['k']
        if k == 'ref':
            return Q('rec', s, T=ft['T'])
        if k == 'enum':
            return Q('enum', s, vals=ft['vals'])
        return Q({'int': 'int', 'bool': 'bool', 'text': 'text'}.get(k, k), s)

    def qtype(self, ft):
        return {'int': 'int', 'bool': 'bool', 'text': 'str', 'enum': 'str'}.get(ft['k']) or \
            (self.keytype(ft['T']) if ft['k'] == 'ref' else 'int')

    def rec_fields(self, T):
        out = []
        for f, ft in self.spec.records[T]['fields'].items():
            if ft['k'] == 'period':
                out += [(f + '_start', 'int', '0'), (f + '_end', 'int', '0')]
            else:
                t = self.qtype(ft)
                dflt = {'int': '0', 'bool': 'false', 'str': '""'}[t]
                if ft['k'] == 'enum':
                    dflt = f'"{ft["vals"][0]}"'
                out.append((f, t, dflt))
            if ft.get('opt'):
                out.append((f + '_set', 'bool', 'false'))
            if ft['k'] == 'enum':
                out.append((f + '_since', 'int', '0'))       # ghost: when the value last changed (promises)
        return out

    def X(self, cmd, text, env=None):
        return QExpr(self, tokenize(text), dict(env or {}), self.inputs[cmd])

    # ---- commands
    def cmd_inputs(self, cmd):
        out = {}
        for name, (ft, _) in self.ch.input_types[cmd].items():
            p = 'i_' + name
            if ft['k'] == 'period':
                q = Q('period', (p + '_start', p + '_end'))
            else:
                q = self.typed(ft, p)
            if ft.get('opt'):
                q.present = p + '_given'
            out[name] = q
        return out

    def params(self, cmd):
        ps = []
        for name, (ft, _) in self.ch.input_types[cmd].items():
            p = 'i_' + name
            if ft['k'] == 'period':
                ps += [(p + '_start', 'int', ('int', None)), (p + '_end', 'int', ('end', p + '_start'))]
            else:
                ps.append((p, self.qtype(ft), self.domain_of(ft)))
            if ft.get('opt'):
                ps.append((p + '_given', 'bool', ('bool', None)))
        ps.append(('actor', 'str', ('person', None)))
        return ps

    def domain_of(self, ft):
        k = ft['k']
        if k == 'ref':
            return ('person', None) if self.person_keyed(ft['T']) else ('id', None)
        if k == 'enum':
            return ('enum', ft['vals'])
        if k == 'bool':
            return ('bool', None)
        if k == 'text':
            return ('text', None)
        return ('int', None)

    def domain_text(self, dom):
        k, extra = dom
        return {'person': 'PEOPLE', 'id': 'IDS', 'bool': 'Set(true, false)', 'text': 'Set("", "x")',
                'int': 'INTS', 'enum': 'Set(' + ', '.join(f'"{v}"' for v in (extra or [])) + ')',
                'end': f'DELTAS.map(d => {extra} + d)'}[k]

    def role_cond(self, cmd):
        roles = self.spec.commands[cmd]['roles']
        if not roles:
            return None
        opts = []
        for role in roles:
            for toks in (['actor', 'is'] + tokenize(('an ' if role[0] in 'AEIOU' else 'a ') + role),
                         ['actor', 'is'] + tokenize(role)):
                try:
                    e = QExpr(self, toks, {}, self.inputs[cmd]); opts.append(e.cond()); e.done(); break
                except SpecError:
                    continue
        return f'not({" or ".join(opts)})' if opts else None

    def reject_conds(self, cmd):
        """[(tier, rule id, reason, quint condition)]; tier 0 = existence templates"""
        out = []
        ins = self.inputs[cmd]
        for r in [r for r in self.spec.rules if r['cmd'] == cmd and r['kind'] == 'reject']:
            tm = r.get('tmpl')
            if tm == 'Unique':
                out.append((0, r['id'], r['reason'], f'{self.var(r["T"])}.keys().contains(i_id)'))
            elif tm == 'Exists':
                out.append((0, r['id'], r['reason'], f'not({self.var(r["T"])}.keys().contains(i_{r["T"].lower()}))'))
            elif tm == 'ExistsInput':
                v = ins[r['arg']]
                c = f'not({self.var(v.T)}.keys().contains({v.s}))'
                out.append((0, r['id'], r['reason'], f'({v.present} and {c})' if v.present else c))
            else:
                e = self.X(cmd, r['cond']); c = e.cond(); e.done()
                if r.get('unless'):
                    t = next((x for x in self.spec.rules if x['id'] == r['unless'] and x['cmd'] == cmd), None)
                    if t is not None:
                        c = f'({c} and not({self.does_guard(t) if t["kind"] == "does" else self.reject_cond_text(t)}))'
                out.append((1, r['id'], r['reason'], c))
        rc = self.role_cond(cmd)
        if rc:
            out.append((1, f'by@{cmd}', 'forbidden', rc))
        return out

    def reject_cond_text(self, r):
        e = self.X(r['cmd'], r['cond']); c = e.cond(); e.done()
        return c

    def does_guard(self, r):
        m = re.match(r'when (.*?),\s*(.*)$', r['body'])
        if not m:
            return 'true'
        e = self.X(r['cmd'], m.group(1)); c = e.cond(); e.done()
        return c

    def effects(self, cmd):
        """returns ({T: [lines building the new map]}, final map name per T, events, fired)"""
        chains = {}
        cur = {T: self.var(T) for T in self.spec.records}
        events, fired = [], []

        def step(T, expr):
            n = self.fresh(f'n_{T}')
            chains.setdefault(T, []).append(f'val {n} = {expr}')
            cur[T] = n

        for r in [r for r in self.spec.rules if r['cmd'] == cmd and r['kind'] == 'does']:
            body = r['body']
            g = self.does_guard(r)
            m = re.match(r'when (.*?),\s*(.*)$', body)
            if m:
                body = m.group(2)
                fired.append((r['id'], g))
            for clause in split_top(body, ';'):
                if clause.startswith('emits'):
                    em = re.match(r'emits\s+([\w.]+)', clause)
                    events.append((em.group(1), g))
                    continue
                nm = re.match(r'for every ([A-Z]\w*) (\w+)(?: with (.*?))?:\s*([A-Z]\w*) new exists with (.*)$', clause)
                if nm:
                    T, v, U = nm.group(1), nm.group(2), nm.group(4)
                    x = self.fresh('v_' + v)
                    env = {v: Q('rec', x, T=T)}
                    c = 'true'
                    if nm.group(3):
                        e = self.X(cmd, nm.group(3), env); c = e.cond(); e.done()
                    sets = self.field_sets(cmd, U, nm.group(5), env)
                    idx = f'PIDX.get({x})' if self.person_keyed(T) else x
                    acc = self.fresh('acc')
                    rec = '{ ...' + f'DEFAULT_{ident(U)}' + (', ' + sets if sets else '') + ' }'
                    step(U, f'if ({g}) {self.var(T)}.keys().filter({x} => {c}).fold({cur[U]}, ({acc}, {x}) => '
                            f'{acc}.put(nextKey({self.var(U)}) + {idx}, {rec})) else {cur[U]}')
                    continue
                fm = re.match(r'for every ([A-Z]\w*) (\w+)(?: with (.*?))?:\s*([\w.]+)\s*=\s*(.*)$', clause)
                if fm:
                    T, v = fm.group(1), fm.group(2)
                    x = self.fresh('v_' + v)
                    env = {v: Q('rec', x, T=T)}
                    c = 'true'
                    if fm.group(3):
                        e = self.X(cmd, fm.group(3), env); c = e.cond(); e.done()
                    f = fm.group(4).split('.')[1]
                    val = self.value(cmd, T, f, fm.group(5).strip(), env)
                    prev = cur[T]
                    step(T, f'if ({g}) {prev}.keys().mapBy({x} => if ({self.var(T)}.keys().contains({x}) and {c}) '
                            f'{{ ...{prev}.get({x}), {self.assign(T, f, val)} }} else {prev}.get({x})) else {prev}')
                    continue
                cm = re.match(r'([A-Z]\w*) (\w+) exists with (.*)$', clause)
                if cm:
                    T, key = cm.group(1), cm.group(2)
                    k = f'nextKey({self.var(T)})' if key == 'new' else self.X(cmd, key).path().s
                    sets = self.field_sets(cmd, T, cm.group(3), {})
                    prev = cur[T]
                    base = f'(if ({prev}.keys().contains({k})) {prev}.get({k}) else DEFAULT_{ident(T)})'
                    step(T, f'if ({g}) {prev}.put({k}, {{ ...{base}, {sets} }}) else {prev}')
                    continue
                am = re.match(r'([\w.]+)\s*=\s*(.*)$', clause)
                if am:
                    parts = am.group(1).split('.')
                    tgt = self.X(cmd, '.'.join(parts[:-1])).path()
                    T, f = tgt.T, parts[-1]
                    val = self.value(cmd, T, f, am.group(2).strip(), {})
                    prev = cur[T]
                    step(T, f'if ({g}) {prev}.put({tgt.s}, {{ ...{prev}.get({tgt.s}), {self.assign(T, f, val)} }}) else {prev}')
                    continue
                raise SpecError(f'{r["id"]}: cannot read the effect "{clause}"')
        return chains, cur, events, fired

    def value(self, cmd, T, f, text, env):
        ft = self.spec.records[T]['fields'][f]
        if ft['k'] == 'enum' and text in ft['vals']:
            return Q('enum', f'"{text}"')
        if text == 'none' and ft.get('opt'):                 # empty: the type's default value, not set
            dflt = dict((n, d) for n, _, d in self.rec_fields(T))
            if ft['k'] == 'period':
                return Q('period', (dflt[f + '_start'], dflt[f + '_end']), present='false')
            return Q(ft['k'], dflt[f], present='false')
        try:
            e = self.X(cmd, text, env); v = e.term(); e.done()
        except SpecError:                                    # a yes/no field may get a condition
            if ft['k'] != 'bool' or not (text.strip().startswith('(') and text.strip().endswith(')')):
                raise
            e = self.X(cmd, text, env); v = Q('bool', e.cond()); e.done()
        return v

    def assign(self, T, f, val):
        ft = self.spec.records[T]['fields'][f]
        if ft['k'] == 'period':
            out = f'{f}_start: {val.s[0]}, {f}_end: {val.s[1]}'
        else:
            out = f'{f}: {val.s}'
        if ft.get('opt'):
            out += f', {f}_set: {val.present or "true"}'
        if ft['k'] == 'enum':
            out += f', {f}_since: now'
        return out

    def field_sets(self, cmd, T, text, env):
        parts = []
        for item in split_top(text):
            im = re.match(r'(\w+)\s*=\s*(.*)$', item) or re.match(r'(\w+)\s+(\w+)$', item) or re.match(r'(\w+)$', item)
            f = im.group(1)
            if im.lastindex == 1:
                val = self.X(cmd, f, env).path()
            else:
                val = self.value(cmd, T, f, im.group(2).strip(), env)
            parts.append(self.assign(T, f, val))
        for f, ft in self.spec.records[T]['fields'].items():     # a new thing's status starts now
            if ft['k'] == 'enum' and not any(p.startswith(f + ':') for p in parts):
                parts.append(f'{f}_since: now')
        return ', '.join(parts)

    # ---- promises
    PROMISE = re.compile(r'every (\w+) ([A-Z]\w*) leaves (\w+) within (\d+) (\w+)(?: working days?)?'
                         r'(?:\s+(?:by (\w+)|(about people)))?\s*$')

    def promise(self, p):
        m = self.PROMISE.match(p['text'].strip())
        if not m:
            return {'id': p['id'], 'kind': 'unsupported', 'text': p['text']}
        status, T, status2, n, unit, by, people = m.groups()
        if status != status2:
            raise SpecError(f'{p["id"]}: "every {status} {T} leaves {status2}" names two different values')
        f = next((f for f, ft in self.spec.records.get(T, {'fields': {}})['fields'].items()
                  if ft['k'] == 'enum' and status in ft['vals']), None)
        if f is None:
            raise SpecError(f'{p["id"]}: "{status}" is not a status value of {T}')
        span = int(n) * UNIT.get(unit, 1440)
        return {'id': p['id'], 'kind': 'by' if by else ('people' if people else 'none'), 'T': T, 'f': f,
                'value': status, 'span': span, 'by': by, 'text': p['text']}

    # ---- the module
    def build(self):
        s = self.spec
        self.inputs = {cmd: self.cmd_inputs(cmd) for cmd in s.commands}
        L = [f'// Generated by quint/fll2qnt.py from FLL context {s.context}. Do not edit: change the .fll file.',
             f'module {ident(s.context)} {{']
        # constants
        nums = {0, 1, 2, 3, 4}
        for txt in [r.get('cond', '') + ' ' + r.get('body', '') for r in s.rules] + [p[2] for p in s.preds]:
            nums |= {int(x) for x in re.findall(r'\b\d+\b', txt)}
        nums |= {v['default'] for v in s.settings.values()}
        days = {(v['default'] + 1) * 1440 for v in s.settings.values() if not v.get('clock')}   # settings in days
        deltas = sorted({max(0, v + d) for v in nums for d in (-1, 0, 1)})
        L += ['  pure val PEOPLE = Set(' + ', '.join(f'"{p}"' for p in PEOPLE) + ')',
              '  pure val PIDX = Map(' + ', '.join(f'"{p}" -> {i + 1}' for i, p in enumerate(PEOPLE)) + ')',
              f'  pure val IDS = 1.to({N_IDS})',
              '  pure val DELTAS = Set(' + ', '.join(map(str, deltas)) + ')',
              '  pure val FAR = Set(' + ', '.join(map(str, sorted(days) or [1440])) + ')',
              '  pure def nextKey(m: int -> a): int = m.keys().fold(0, (x, y) => if (x >= y) x else y) + 1']
        for n, v in s.settings.items():
            L.append(f'  pure val c_{n} = {v["default"]}')
        for n in sorted(s.list_settings):
            L.append(f'  pure val c_{n} = Set("{PEOPLE[0]}")')
        # opaque functions
        for fn, d in s.funcs.items():
            if d['how'] != 'gives':
                continue
            ps = ', '.join(f'{p[0]}: {self.qtype(s._ftype([p[1]], fn))}' for p in d['params'])
            ret = self.qtype(s._ftype(d['body'].split()[:1], fn))
            body = self.opaque.get(fn)
            if body is None:
                body = {'int': '0', 'bool': 'false', 'str': '""'}[ret]
                self.notes.append(f'{fn}() is opaque and has no Quint body in --opaque: it is {body} in this model')
            L.append(f'  pure def f_{fn}({ps}): {ret} = {body}')
        # records and state
        for T in s.records:
            fs = self.rec_fields(T)
            L.append(f'  type {ident(T)}_ = {{ ' + ', '.join(f'{f}: {t}' for f, t, _ in fs) + ' }')
            L.append(f'  pure val DEFAULT_{ident(T)}: {ident(T)}_ = {{ ' + ', '.join(f'{f}: {d}' for f, _, d in fs) + ' }')
        for T in s.records:
            L.append(f'  var {self.var(T)}: {self.keytype(T)} -> {ident(T)}_')
        L += ['  var now: int', '  var last_cmd: str', '  var last_reasons: Set[str]', '  var last_events: Set[str]',
              '  var last_fired: Set[str]', '  val INTS = DELTAS.union(DELTAS.map(d => now + d)).union(FAR.map(d => now + d))']
        allvars = [self.var(T) for T in s.records] + ['now', 'last_cmd', 'last_reasons', 'last_events', 'last_fired']

        # promises and the clock
        self.proms = []
        for p in s.promises:
            try:
                self.proms.append(self.promise(p))
            except SpecError as e:
                self.proms.append({'id': p['id'], 'kind': 'error', 'text': str(e)})
        timed = [p for p in self.proms if p['kind'] == 'by']
        dl = []
        for p in timed:
            x = self.fresh('v')
            dl.append(f'{self.var(p["T"])}.keys().filter({x} => {self.get(p["T"], x)}.{p["f"]} == "{p["value"]}")'
                      f'.map({x} => {self.get(p["T"], x)}.{p["f"]}_since + {p["span"]})')
        if dl:
            L.append('  val DEADLINES: Set[int] = ' + '.union('.join(dl) + ')' * (len(dl) - 1))
            L.append('  val NEXT_DEADLINE = DEADLINES.fold(now + 1000000, (a, b) => if (a <= b) a else b)')
        # commands
        reasons_defs, actions, steps = [], [], []
        for cmd in s.commands:
            ps = self.params(cmd)
            sig = ', '.join(f'{p}: {t}' for p, t, _ in ps)
            args = ', '.join(p for p, _, _ in ps)
            rc = self.reject_conds(cmd)
            t0 = [f'if ({c}) Set("{reason}") else Set()' for tier, _, reason, c in rc if tier == 0]
            t1 = [f'if ({c}) Set("{reason}") else Set()' for tier, _, reason, c in rc if tier == 1]
            setx = lambda xs: ('Set(' + ', '.join(xs) + ').flatten()') if xs else 'Set()'
            reasons_defs.append(f'  def reasons_{cmd}({sig}): Set[str] = {{\n    val t0 = {setx(t0)}\n'
                                f'    if (t0 != Set()) t0 else {setx(t1)}\n  }}')
            chains, cur, events, fired = self.effects(cmd)
            body = [f'    val reasons = reasons_{cmd}({args})', '    val ok = reasons == Set()']
            for T in s.records:
                body += ['    ' + c for c in chains.get(T, [])]
            ev = setx([f'if ({g}) Set("{e}") else Set()' for e, g in events])
            fi = setx([f'if ({g}) Set("{rid}") else Set()' for rid, g in fired])
            assigns = [f'{self.var(T)}\' = if (ok) {cur[T]} else {self.var(T)}' for T in s.records]
            assigns += ["now' = now", f"last_cmd' = \"{cmd}\"", "last_reasons' = reasons",
                        f"last_events' = if (ok) {ev} else Set()", f"last_fired' = if (ok) {fi} else Set()"]
            body.append('    all {\n      ' + ',\n      '.join(assigns) + '\n    }')
            actions.append(f'  action {cmd}({sig}): bool = {{\n' + '\n'.join(body) + '\n  }')
            nd = []
            for p, t, dom in ps:
                nd.append(f'      nondet {p} = {self.domain_text(dom)}.oneOf()')
            steps.append('    all {\n' + '\n'.join(nd) + f'\n      {cmd}({args}),\n    }}' if nd else f'    {cmd}({args})')
        L += reasons_defs + actions
        if timed:   # time may not pass a promise's deadline before the system acts
            tick = ("  action tick(d: int): bool = all { now < NEXT_DEADLINE, now' = if (now + d <= NEXT_DEADLINE) "
                    "now + d else NEXT_DEADLINE,")
        else:
            tick = "  action tick(d: int): bool = all { now' = now + d,"
        L.append(tick + ' ' + ', '.join(f"{v}' = {v}" for v in allvars if v not in ('now', 'last_cmd', 'last_reasons', 'last_events', 'last_fired'))
                 + (', ' if len(s.records) else '') + "last_cmd' = \"tick\", last_reasons' = Set(), last_events' = Set(), last_fired' = Set() }")
        L.append('  action init = all { ' + ', '.join(f"{self.var(T)}' = Map()" for T in s.records) +
                 ", now' = 0, last_cmd' = \"init\", last_reasons' = Set(), last_events' = Set(), last_fired' = Set() }")
        ticks = sorted({60, 1440} | days)
        L.append('  action step = any {\n' + ',\n'.join(steps) + ',\n    nondet d = Set(' + ', '.join(map(str, ticks)) + ').oneOf()\n    tick(d),\n  }')

        # invariants
        self.invs = []
        for inv in s.invariants:
            e = QExpr(self, tokenize(inv['text']), {}, {}); c = e.cond(); e.done()
            self.invs.append(f'inv_{inv["id"]}')
            L.append(f'  val inv_{inv["id"]} = {c}')
        refs = []
        for T, d in s.records.items():
            for f, ft in d['fields'].items():
                if ft['k'] == 'ref' and ft['T'] in s.records:
                    x = self.fresh('v')
                    c = f'{self.var(ft["T"])}.keys().contains({self.get(T, x)}.{f})'
                    if ft.get('opt'):
                        c = f'(not({self.get(T, x)}.{f}_set) or {c})'
                    refs.append(f'{self.var(T)}.keys().forall({x} => {c})')
        if refs:
            self.invs.append('inv_I0')
            L.append('  val inv_I0 = ' + ' and '.join(refs))

        # promises
        for p in self.proms:
            if p['kind'] in ('by', 'people'):
                x = self.fresh('v')
                g = self.get(p['T'], x)
                L.append(f'  val prom_{p["id"]} = {self.var(p["T"])}.keys().forall({x} => '
                         f'{g}.{p["f"]} != "{p["value"]}" or now - {g}.{p["f"]}_since <= {p["span"]})')
            if p['kind'] == 'by':
                if p['by'] not in s.commands:
                    p['kind'], p['text'] = 'error', f'{p["id"]}: "by {p["by"]}" is not a command'
                    continue
                ps = self.params(p['by'])
                tin = [q for q, (ft, _) in self.ch.input_types[p['by']].items() if ft['k'] == 'ref' and ft['T'] == p['T']]
                if not tin:
                    p['kind'], p['text'] = 'error', f'{p["id"]}: {p["by"]} has no input that names a {p["T"]}'
                    continue
                moves = [r for r in s.rules if r['cmd'] == p['by'] and r['kind'] == 'does' and
                         re.search(rf'\b{tin[0]}\.{p["f"]}\s*=\s*(\w+)', r['body']) and
                         re.search(rf'\b{tin[0]}\.{p["f"]}\s*=\s*(\w+)', r['body']).group(1) != p['value']]
                p['moves'] = [r['id'] for r in moves]
                x = self.fresh('v')
                inner = f'reasons_{p["by"]}({", ".join(q for q, _, _ in ps)}) == Set()'
                for q, t, dom in reversed(ps):
                    if q == f'i_{tin[0]}':
                        continue
                    inner = f'{self.domain_text(dom)}.exists({q} => {inner})'
                L.append(f'  val fires_{p["id"]} = {self.var(p["T"])}.keys().forall({x} => '
                         f'not({self.get(p["T"], x)}.{p["f"]} == "{p["value"]}" and now >= '
                         f'{self.get(p["T"], x)}.{p["f"]}_since + {p["span"]}) or {{ val i_{tin[0]} = {x}\n    {inner} }})')

        # observations: deadlines reached (so a promise check is not empty), reasons, statuses, guarded effects
        self.obs = []
        for p in self.proms:
            if p['kind'] == 'by':
                x = self.fresh('v')
                g = self.get(p['T'], x)
                n = f'obs_deadline_{p["id"]}'
                self.obs.append(n)
                L.append(f'  observation {n} = {self.var(p["T"])}.keys().exists({x} => {g}.{p["f"]} == "{p["value"]}" '
                         f'and now >= {g}.{p["f"]}_since + {p["span"]})')
        for cmd in s.commands:
            for _, rid, reason, _ in self.reject_conds(cmd):
                if rid.startswith('by@'):          # roles: fllc's P2 says whether anybody is left out
                    continue
                n = f'obs_{cmd}_{ident(rid)}'
                if n not in self.obs:
                    self.obs.append(n)
                    L.append(f'  observation {n} = last_cmd == "{cmd}" and last_reasons.contains("{reason}")')
            for r in [r for r in s.rules if r['cmd'] == cmd and r['kind'] == 'does' and r['body'].startswith('when ')]:
                n = f'obs_fired_{ident(r["id"])}'
                self.obs.append(n)
                L.append(f'  observation {n} = last_fired.contains("{r["id"]}")')
        for T, d in s.records.items():
            for f, ft in d['fields'].items():
                if ft['k'] == 'enum':
                    for v in ft['vals']:
                        n = f'obs_{ident(T)}_{f}_{v}'
                        x = self.fresh('v')
                        self.obs.append(n)
                        L.append(f'  observation {n} = {self.var(T)}.keys().exists({x} => {self.get(T, x)}.{f} == "{v}")')
        L.append('}')
        return '\n'.join(L) + '\n'


# ---------------------------------------------------------------- running Quint
def quint(args, timeout=600):
    p = subprocess.Popen(['quint'] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         start_new_session=True)
    try:
        out, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, 9)            # quint and the Apalache it started
        p.communicate()
        raise
    return p.returncode, out


def simulate(path, main, inv=None, invs=None, obs=None, steps=12, runs=2000, seed='0x1', verbosity=1, itf=None):
    a = ['run', '--backend=typescript', f'--main={main}', f'--max-steps={steps}', f'--max-samples={runs}',
         f'--seed={seed}', f'--verbosity={verbosity}', path]
    if itf:
        a += ['--mbt', f'--out-itf={itf}']
    if inv:
        a += ['--invariant', inv]
    elif invs:
        a += ['--invariants'] + invs
    else:
        a += ['--no-invariant']
    if obs:
        a += ['--observation', obs]
    code, out = quint(a)
    return code, out


def check(spec, model, path, steps, runs, apalache=4, budget=300):
    rows = []
    main = ident(spec.context)
    code, out = quint(['typecheck', path])
    if code != 0:
        return [('error', 'QT', 'the generated model does not typecheck:\n' + out[-3000:])]
    rows.append(('ok', 'QT', 'generated model typechecks'))
    # Q1 promises
    for p in model.proms:
        if p['kind'] == 'unsupported':
            rows.append(('warn', 'Q1', f'{p["id"]}: not compiled; write it as "every <value> <Thing> leaves <value> '
                                       f'within <N> days by <command>" or "... about people"'))
        elif p['kind'] == 'error':
            rows.append(('error', 'Q1', p['text']))
        elif p['kind'] == 'none':
            rows.append(('error', 'Q1', f'{p["id"]}: nothing makes this promise true: add "by <command>" (a rule the '
                                        f'system runs at the deadline) or "about people" (then it is only monitored)'))
        elif p['kind'] == 'people':
            itf = path + f'.{p["id"]}.itf.json'
            c, out = simulate(path, main, inv=f'prom_{p["id"]}', steps=steps, runs=runs, itf=itf)
            if c == 0:
                rows.append(('info', 'Q1', f'{p["id"]} (about people): held in {runs} runs of {steps} steps'))
            else:
                rows.append(('info', 'Q1', f'{p["id"]} (about people): monitored, not checked. Quint found a run where '
                                           f'nobody acts in time:\n' + story(itf)))
        else:
            if not p.get('moves'):
                rows.append(('error', 'Q1', f'{p["id"]}: {p["by"]} never sets {p["T"]}.{p["f"]} to another value than '
                                            f'{p["value"]}, so it cannot keep the promise'))
            itf = path + f'.{p["id"]}.itf.json'
            c, out = simulate(path, main, invs=[f'fires_{p["id"]}', f'prom_{p["id"]}'], steps=steps, runs=runs, itf=itf)
            if c == 0:
                rows.append(('ok', 'Q1', f'{p["id"]}: checked in {runs} runs of {steps} steps: at every deadline '
                                         f'{p["by"]} is accepted'))
            else:
                rows.append(('error', 'Q1', f'{p["id"]}: at a deadline {p["by"]} is rejected, so the promise breaks. '
                                            f'The run (a deadline comes at the last time shown):\n' + story(itf)))
    # Q2 invariants
    if model.invs:
        itf = path + '.invariants.itf.json'
        c, out = simulate(path, main, invs=model.invs, steps=steps, runs=runs, itf=itf)
        if c == 0:
            rows.append(('ok', 'Q2', f'{len(model.invs)} invariants hold in {runs} runs of {steps} steps: '
                                     + ', '.join(i[4:] for i in model.invs)))
        else:
            bad = re.findall(r'❌ (\w+)', out) or ['?']
            rows.append(('error', 'Q2', f'invariant {", ".join(b[4:] for b in bad)} broken:\n' + story(itf)))
    # Q3 observations: counted in one simulation; the ones not reached are searched for by Apalache (symbolic)
    c, out = simulate(path, main, steps=steps, runs=runs, verbosity=2)
    seen = set(re.findall(r'(obs_\w+) was observed in [1-9]', out))
    missing, deep = [o for o in model.obs if o not in seen], []
    unsearched = []
    if apalache:
        import time
        t_end = time.time() + budget
        for o in list(missing):
            left = t_end - time.time()
            if left < 20:
                unsearched.append(o); continue
            try:
                c, out = quint(['verify', f'--main={main}', f'--observation={o}', f'--max-steps={apalache}',
                                '--no-invariant', path], timeout=left)
            except subprocess.TimeoutExpired:
                unsearched.append(o); continue
            if 'violated' in out or '[observed]' in out:
                missing.remove(o); deep.append(o)
    missing = [m for m in missing if m not in unsearched]
    rows.append(('ok' if not (missing or unsearched) else 'warn', 'Q3',
                 f'{len(model.obs) - len(missing) - len(unsearched)} of {len(model.obs)} reasons, statuses and guarded effects reached'
                 + (f' ({len(deep)} only by Apalache within {apalache} steps: rare for random runs)' if deep else '')
                 + ((f'; not reached within {apalache} steps: ' if apalache else '; not reached in simulation: ') + ', '.join(m[4:] for m in missing) if missing else '')
                 + (f'; not reached in simulation and not searched (Apalache budget of {budget} s used up): '
                    + ', '.join(m[4:] for m in unsearched) if unsearched else '')))
    for n in model.notes:
        rows.append(('info', 'A1', n))
    return rows


def itf_val(v):
    if isinstance(v, dict):
        if '#bigint' in v:
            return v['#bigint']
        if '#set' in v:
            return '{' + ', '.join(itf_val(x) for x in v['#set']) + '}'
        if '#map' in v:
            return '{' + ', '.join(f'{itf_val(k)}: {itf_val(x)}' for k, x in v['#map']) + '}'
        if 'tag' in v:
            return itf_val(v.get('value')) if v['tag'] == 'Some' else 'none'
        return '{' + ', '.join(f'{k}: {itf_val(x)}' for k, x in v.items()) + '}'
    return str(v).lower() if isinstance(v, bool) else str(v)


def story(itf):
    """the run that broke a check, one command per line: inputs, answer, time"""
    try:
        states = json.load(open(itf))['states']
    except (OSError, ValueError, KeyError):
        return '      (no trace written)'
    out, ticks = [], 0
    for st in states[1:]:
        act = st.get('mbt::actionTaken', '?')
        picks = {k: itf_val(v) for k, v in st.get('mbt::nondetPicks', {}).items() if itf_val(v) != 'none'}
        if act == 'tick':
            ticks += 1; continue
        if ticks:
            out.append(f'      … time passes ({ticks} ticks)'); ticks = 0
        args = ', '.join(f'{k[2:] if k.startswith("i_") else k} = {v}' for k, v in picks.items())
        rs = itf_val(st.get('last_reasons', {'#set': []}))
        out.append(f'      {act}({args}) at {itf_val(st["now"])} → ' + ('accepted' if rs == '{}' else f'rejected {rs}'))
    if ticks:
        out.append(f'      … time passes ({ticks} ticks) to {itf_val(states[-1]["now"])}')
    return '\n'.join(out)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('spec')
    ap.add_argument('--opaque')
    ap.add_argument('--out')
    ap.add_argument('--steps', type=int, default=15)
    ap.add_argument('--runs', type=int, default=3000)
    ap.add_argument('--no-run', action='store_true')
    ap.add_argument('--apalache', type=int, default=4, help='steps for the Apalache search of unreached observations; 0 = off')
    ap.add_argument('--budget', type=int, default=300, help='seconds for all Apalache searches together')
    a = ap.parse_args()
    spec = Spec(read_spec(a.spec))
    opaque = json.load(open(a.opaque)) if a.opaque else {}
    model = Model(spec, opaque)
    text = model.build()
    path = a.out or os.path.join(tempfile.mkdtemp(), ident(spec.context) + '.qnt')
    open(path, 'w').write(text)
    print(f'fll2qnt {a.spec} -> {path}')
    if a.no_run:
        return 0
    rows = check(spec, model, path, a.steps, a.runs, a.apalache, a.budget)
    for lvl, code, msg in rows:
        print(f'{lvl:5} {code:3} {msg}')
    return 1 if any(r[0] == 'error' for r in rows) else 0


if __name__ == '__main__':
    sys.exit(main())
