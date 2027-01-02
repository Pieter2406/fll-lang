"""All that is checked about one spec: the names in it, and then the proofs."""
import os, re
import z3
import reader
from core.hints import like
from reader import SpecError
from core.expr import Expr
from core.reached import Reached
from core.values import V

KINDS = ('text', 'count', 'number', 'money', 'percent', 'date', 'moment', 'period')


class Checker(Reached):
    """everything that is checked about one spec. The layers it stands on, each only using the ones before it: Commands, Effects,
    Facts, Counterexamples, Proofs, Undone, Reached (core/)"""
    def run(self):
        """checks all there is to check. What it finds stands in spec.findings"""
        s = self.s
        if any(c == 'L2' for _, c, _ in s.findings):       # words are missing: what follows from that is not worth saying
            return
        self.check_ids()
        self.check_commands()
        self.check_names()
        self.check_queries()
        self.check_relations()
        for cmd in s.commands:
            try:
                self.prepare(cmd)
            except SpecError as e:
                s.f('error', 'T1', f'{cmd}: {e}')
        self.kind_or_none()
        self.may_be_left_out()
        self.check_unless()
        self.check_others()
        self.prove()
        if os.environ.get('FLL_CROSS'):
            s.f('info', 'X1', f'cross-check: {self.crossed} proofs, and what every command does to counts and '
                              f'sums, tried in small worlds; in {self.undecided} worlds the solver could not tell')
        self.check_values()
        self.left_to_others()

    def check_ids(self):
        """an id is used once. The same rule may stand under several commands, but only once under each"""
        s, texts, pairs = self.s, {}, []
        for r in s.rules + s.undone:
            texts.setdefault(r['id'], set()).add(r.get('text', r['id']))
            pairs.append((r['id'], r['cmd']))
        ids = [i for i, t in texts.items() if len(t) > 1] * 2 + [i for i, c in pairs if pairs.count((i, c)) > 1]
        ids += list(texts)
        ids += [x['id'] for x in s.invariants + s.promises + s.axioms]
        for d in sorted({i for i in ids if ids.count(i) > 1}):
            s.f('error', 'S5', f'id {d} is used twice')

    def check_relations(self):
        """`where minimum ≤ maximum`: it speaks of settings alone, and their own numbers keep to it. One that is wrong is left out"""
        s, own = self.s, [(z, z3.IntVal(self.s.settings[n]['default'])) for n, z in self.w.settings.items()]
        for r in list(s.relations):
            try:
                c = self.relation(r)
                names = {'*' if a is None else a.decl().name() for a in self.parts(c) if a is None or a.decl().kind() == z3.Z3_OP_UNINTERPRETED}
                if not names or names - {z.decl().name() for z, _ in own}:
                    raise SpecError('it speaks of settings that are a number, and of nothing else')
                if not z3.is_true(z3.simplify(z3.substitute(c, *own))):
                    raise SpecError('the settings as they stand here do not keep to it')
            except (SpecError, z3.Z3Exception) as e:
                s.relations.remove(r)
                s.f('error', 'S9', f'where {r}: {e}')

    def kind_or_none(self):
        """`moment | none` is a choice of two words. Whoever writes it wants a moment that may be left out"""
        for T, d in self.s.terms.items():
            for f, ft in d['fields'].items():
                vals = ft['vals'] if ft['k'] == 'enum' else []
                kind = [v for v in vals if v != 'none']
                if len(vals) == 2 and len(kind) == 1 and (kind[0] in KINDS or kind[0] in self.s.terms):
                    self.s.f('warn', 'G5', f'{T}.{f} is the word “{kind[0]}” or the word “none”, and never a {kind[0]} itself. Write `{f} optional {kind[0]}`')

    def may_be_left_out(self):
        """an input without a kind of its own takes that of the field with its name: when that is optional, so is the input"""
        got = {c: [n for n, (ft, _) in kinds.items() if ft.get('opt') and 'src' in ft] for c, kinds in self.input_types.items()}
        if any(got.values()):
            self.s.f('info', 'S8', 'may be left out, because the field of that name is optional: ' +
                     ', '.join(f'{c}({", ".join(ns)})' for c, ns in got.items() if ns) + '. Must it be sent? Write its kind behind it, like `due date`')

    def check_commands(self):
        """the command of a rule exists; who may give a command can be told; an accepted command changes something"""
        s = self.s
        for r in s.rules + s.undone:
            if r['cmd'] not in s.commands:
                s.f('error', 'S6', f'{r["id"]}: unknown command "{r["cmd"]}"')
        for cmd, c in s.commands.items():
            for role in c['roles']:
                if role not in s.roles and role not in s.records:
                    s.f('error', 'W1', f'{cmd}: "{role}" is not a glossary term' + (
                        '. Anybody may do it: leave `by Person` out. Only some may: write `Member is a Person: who may do it.` in the glossary, and `by Member`' if role == 'Person' else like(role, s.records)))
                elif role in s.records and not s.records[role]['person'] and not self.says_who(role):
                    s.f('error', 'W1', f'{cmd}: by {role}: {role} is a thing, not a person: only a person gives a command. If it is one, '
                                       f'write `{role} is a Person: …` in the glossary')
                elif not self.says_who(role):
                    s.f('error', 'W1', f'{cmd}: by {role}: the spec does not say who is one: give {role} a field '
                                       f'(e.g. "since date") or a line "p is a {role} means …"')
        for u in s.undone:
            if u['by'] not in s.commands:
                s.f('error', 'S6', f'{u["id"]}: undone by {u["by"]}, but there is no command {u["by"]}')
        for cmd in s.commands:
            if not any(r['kind'] == 'does' and r['cmd'] == cmd for r in s.rules):
                s.f('warn', 'G3', f'{cmd}: no `then` rule, so an accepted {cmd} changes nothing')

    def check_names(self):
        """what an axiom is about, and the axiom a query refers to, exist"""
        s = self.s
        for a in s.axioms:
            for w in a['about'] or []:
                if w not in s.terms and w not in s.settings and w not in s.list_settings and w not in ('queries', 'commands'):
                    s.f('error', 'W2', f'{a["id"]}: "about {w}" is not a glossary term or setting')
        for q in s.queries:
            axiom = reader.query(q)[3]
            if axiom and axiom not in [a['id'] for a in s.axioms]:
                s.f('error', 'S7', f'query refers to unknown axiom {axiom}')

    def check_values(self):
        """every value of a status is set by some rule"""
        for T, d in self.s.records.items():
            for f, ft in d['fields'].items() if not d.get('from') else ():
                if ft['k'] == 'enum' and (T, f, 'ANY') not in self.set_values:
                    for v in ft['vals']:
                        if (T, f, v) not in self.set_values:
                            self.s.f('warn', 'G5', f'{T}.{f} is never set to {v} by any rule (unreachable value)')

    def left_to_others(self):
        """what this checker does not settle: rules that only examples test, promises, axioms, opaque functions"""
        s = self.s
        rejects = [r['id'] for r in s.rules if r['kind'] == 'reject']
        s.metrics = {'rejects': len(rejects), 'protected': len([r for r in rejects if r in self.protected])}
        s.f('info', 'M1', f'{s.metrics["protected"]} of {len(rejects)} reject rules are relied on by a proof; '
                          f'the others are only tested by examples')
        for p in s.promises:
            s.f('info', 'Q1', f'{p["id"]} (promise): to be model-checked by Quint (not in this checker version)')
        for a in s.axioms:
            s.f('info', 'J1', f'{a["id"]} (axiom, {s.rank_word(a["rank"])}): to be judged by the LLM judge: spec satisfies {a["id"]}?')
        for n in sorted(self.w.notes):
            s.f('info', 'A1', n)

    def check_others(self):
        """a thing of another context can come or change at any moment, and no command here sees it. So an invariant may
        speak of it only through a thing of this context, and only of what never changes (L5)"""
        s = self.s
        if not self.others:
            return
        try:
            st = self.w.state('pre')
        except SpecError:                                            # said by prove()
            return
        for inv in s.invariants:
            try:
                c, side = self.invariant_expr(inv, 'pre')
            except (SpecError, z3.Z3Exception):
                continue                                             # said by prove()
            names = self.reads(z3.And(c, *side))
            for T, d in s.records.items():
                if not d.get('from'):
                    continue
                if st['exists'][T].name() in names or T in s.trees and st['inside'][T].name() in names:
                    s.f('error', 'L5', f'{inv["id"]} speaks of every or some {T}, but {d["from"]} can make one at any moment, so no rule '
                                       f'here keeps it true: speak of a thing of this context that holds a {T}, or ask it in a rule')
                for f in sorted({k[1].split('.')[0].rstrip('?') for k, fn in st['f'].items() if k[0] == T and fn.name() in names}):
                    if not d['fields'][f].get('fixed'):
                        s.f('error', 'L5', f'{inv["id"]} reads {T}.{f}, which {d["from"]} can change at any moment, so no rule here keeps it '
                                           f'true: ask it in a rule, or read a field that is fixed')

    def check_queries(self):
        """a query has a name, inputs and a result in words. Where the result is written as `every <Thing> x with
        <condition>`, the condition is read like any other: its words and types must fit (Q2)."""
        s = self.s
        for q in s.queries:
            query, asks, gives, _ = reader.query(q)
            fm = re.match(r'(?:every|the) ([A-Z]\w*?)s? (\w+) with (.+)$', gives or '')
            if not fm or fm.group(1) not in s.records or not re.match(r'[a-z]\w?$', fm.group(2)):
                continue                                   # a result in plain words
            T, var, cond = fm.group(1), fm.group(2), re.split(r';|,? by |: | \(', fm.group(3))[0]
            inputs = {}
            for name, typ in asks:
                try:
                    ft = s._ftype(typ.split(), q) if typ else {'k': 'ref', 'T': 'Person' if name in ('person', 'actor')
                                                              else name.capitalize()}
                    z = f'q_{query}_{name}'
                    inputs[name] = (V('rec', z3.Const(z, self.w.rsort(ft['T'])), T=ft['T']) if ft['k'] == 'ref' else
                                    V('text', z3.Const(z, self.w.sorts['Text'])) if ft['k'] == 'text' else
                                    V(ft['k'], z3.Bool(z) if ft['k'] == 'bool' else z3.Int(z)))
                except (SpecError, KeyError):
                    inputs = None
                    break
            if inputs is None:
                s.f('warn', 'Q2', f'query {query}: cannot tell the type of its inputs, so its condition is not checked')
                continue
            try:
                Expr(self.w, {var: V('rec', z3.Const(f'q_{query}', self.w.rsort(T)), T=T)}, 'pre', inputs).cond(reader.cond(cond))
                s.f('ok', 'Q2', f'query {query}: its condition reads (words and types fit)')
            except (SpecError, z3.Z3Exception) as x:
                s.f('error', 'Q2', f'query {query}: {x}')

    def check_unless(self):
        for r in self.s.rules:
            u = r.get('unless')
            if not u:
                continue
            same = [x for x in self.s.rules if x['id'] == u]
            t = next((x for x in same if x['cmd'] == r['cmd']), same[0] if same else None)
            if t is None:
                self.s.f('error', 'U1', f'{r["id"]}: unless {u}, but there is no rule {u}')
            elif t['cmd'] != r['cmd']:
                self.s.f('error', 'U2', f'{r["id"]}: unless {u}, but {u} is about another command')
            elif self.rank.get(t['rank'], -1) < self.rank.get(r['rank'], 99):
                self.s.f('error', 'U3', f'{r["id"]} ({self.s.rank_word(r["rank"])}) unless {u} ({self.s.rank_word(t["rank"])}): an exception must have the same or a higher rank')
