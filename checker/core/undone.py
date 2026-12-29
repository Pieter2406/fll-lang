"""The proof that an undo puts everything back (P8), for each line `undone by put_back(shelf)` under a command.

Three states: before the command (`pre`), after it (`post`) and after the undo (`back`). Nothing else happens in between, but the undo may
come at any later moment, or within the time that the line gives it. It is given by the one who gave the command, or, when that one may
not give it, by someone who may. What it is sent is worked out before the command: the phone, or whoever sends it, has kept that.

Proved is that the undo is not refused then, and that every thing is as it was in `pre`, but for what stands behind `leaving`.
"""
import re, time
import z3
import reader
from reader import SpecError
from core.counterexample import Told
from core.expr import Expr
from core.proofs import Proofs, solver
from core.texts import sent, shape_words
from core.values import V


class Undone(Proofs):
    """the last proofs of a spec: two commands, one after the other"""
    proved = {}                                            # {(the line, its command): is it proved?}

    def prove(self):
        super().prove()
        self.proved = {}
        if self.light:
            return
        for u in self.s.undone:
            keep, said = dict(vars(self)), len(self.s.findings)
            for name in ('inputs', 'cmd_data', 'assigned', 'changed'):         # what reading a command again would change in place
                setattr(self, name, dict(getattr(self, name)))
            try:
                finding = self.puts_back(u)
            except (SpecError, z3.Z3Exception) as e:
                finding = 'error', 'T5', f'{u["id"]}: {e}'
            vars(self).update(keep)
            del self.s.findings[said:]                                         # (what reading them again finds is said already)
            if finding:
                self.proved[u['id'], u['cmd']] = finding[0] == 'ok'
                self.s.f(*finding)

    def puts_back(self, u):
        """the finding about one line; None when one of its commands cannot be read, which is an error of its own"""
        cmd, by = u['cmd'], u['by']
        for c in (cmd, by):
            refusals = [r for r in self.cmd_rules.get(c, []) if r['kind'] == 'reject']
            if c not in self.cmd_data or len(refusals) > len([r for r, _, _ in self.cmd_data[c]['rejects'] if r['id'] != f'by@{c}']):
                return None
        do = self.command(cmd, self.cmd_data[cmd]['inv_pre'])
        when = self.E(cmd)
        meant = [when.cond(u['when'])] + when.side if u['when'] else []
        told = dict(vars(self))                            # to tell a case, which is about the first command
        sent, needs, undo = self.one_later(u)
        may = [z3.Not(c) for r, c, _ in undo.rejects if r['id'].startswith('by@')]       # it is given by someone who may
        fields, kinds = self.fields(do.changes | undo.changes), set(told['created']) | set(self.created)
        self.left_out(u, fields, kinds)
        stay = {T: self.may_stay(u, T, told['inputs'][cmd]) for T in sorted(kinds)}
        said = [c for k in (do, undo) for c in [c for rid, c in k.eff if rid != 'frame'] + [c for _, c, _ in k.rejects]]
        told['case_reads'] = set().union(*[self.reads(c) for c in said + [c for _, c, _ in stay.values()]])
        known = self.one_empty_text() + do.start           # (these read the texts between quotes, so after all the rest)
        first = meant + known + do.accepted + do.after
        asked = Two(self, first, self.linked(told, do, undo), said + meant + sent, do.before)
        for n, wrong, what in needs:
            if case := asked.case(wrong):
                return self.tell(told, asked, case, u, f'{u["id"]}: {by} {what.format(n)}')
        asked.facts = first = first + sent + may + [x for _, _, side in undo.rejects for x in side]
        tell = lambda case, text, end: self.tell(told, asked, case, u, f'{u["id"]}: {by} {text}', undo=True, end=end)
        if asked.never():
            return 'error', 'P8', f'{u["id"]}: {by} never has anything to undo: {cmd} is never accepted when this line speaks of it'
        for r, c, _ in undo.rejects:
            if case := asked.case([c]):
                return tell(case, f'can be refused right after {cmd}, by {r["id"].split("@")[0]} ({r["reason"]})', None)
        asked.facts = first + [z3.Not(c) for _, c, _ in undo.rejects] + undo.after
        if asked.never():
            return 'error', 'P8', f'{u["id"]}: {by} can never be accepted right after {cmd}'
        left = self.not_back(u, asked, fields, stay)
        return self.all_back(u, do, undo, stay) if not left else self.not_all(u, left, tell)

    def one_empty_text(self):
        """`note is empty` is no riddle here: there is one empty text, and it is `""`"""
        if 'empty' not in self.w.opaque:
            return []
        t, none = z3.Const('a_text', self.w.sorts['Text']), Expr(self.w, {}, 'pre', {}).quoted('""')
        return [z3.ForAll([t], self.w.opaque['empty'](t) == (t == none.z))]

    def linked(self, told, do, undo):
        """what each of the two commands does to every count and sum"""
        now = dict(vars(self))
        vars(self).update(told)
        out = self.link(do.eff, do.changes)
        vars(self).update(now)
        return out + self.link(undo.eff, undo.changes, tags=('post', 'back'))

    def all_back(self, u, do, undo, stay):
        """what is said of a line that is proved, and under what conditions"""
        cmd, by = u['cmd'], u['by']
        if odd := self.sent_otherwise(u):
            return 'warn', 'P8', f'{u["id"]}: {by} puts back all that {cmd} changed, if its text comes through as it was: {odd}'
        space = '; a text that was cut just behind a space loses that space' * bool(self.sent_otherwise(u, exact=True))
        reads = set().union(*[self.reads(c) for c in [c for _, c, _ in [*undo.rejects, *stay.values()]] + undo.after])
        about = lambda n: [t for _, t in self.s.funcs[n]['params']]        # of a thing, or of nothing at all: then it can look at anything
        words = [n for n, fn in self.w.opaque.items() if fn.name() in reads and n in self.s.funcs and (not about(n) or set(about(n)) & set(self.s.records))]
        same = f'; {", ".join(w + "(…)" for w in words)} {"are" if words[1:] else "is"} taken to give the same after {cmd} as before' if words else ''
        but = ', '.join(f'{x[1]}.{x[2]}' if x[0] == 'field' else f'the {x[2]} that was made' for x in u['leaving'])
        return 'ok', 'P8', (f'{u["id"]}: {by} puts back all that {cmd} changed{" but " * bool(but)}{but}'
                            f'{", when the condition of this line holds" * bool(u["when"])} (proved{space}{same})')

    def not_all(self, u, left, tell):
        """what is said when something may not be as it was: what has a case first, and what nothing is known of apart from that"""
        names = lambda some: ', '.join(what for what, *_ in some)
        shown, open_ = ([x for x in left if (x[1][0] is not None) == known] for known in (True, False))
        if not shown:
            return tell(open_[0][1], f'may not put back {names(open_)} after {u["cmd"]}', None)
        more = f' (nor {names(shown[1:])})' * bool(shown[1:]) + f' (not decided: {names(open_)})' * bool(open_)
        return tell(shown[0][1], f'does not put back {shown[0][0]}{more} after {u["cmd"]}', shown[0][2:])

    def left_out(self, u, fields, kinds):
        """what stands behind `leaving` is something that one of the two commands changes or makes"""
        for what, *x in u['leaving']:
            T, f = x if what == 'field' else (x[1], None)
            if T not in self.s.records or f and f not in self.s.records[T]['fields']:
                raise SpecError(f'leaving {T}{"." + f if f else ""}: there is no such {"field" if T in self.s.records else "term"}')
            if (T, f) not in fields if f else T not in kinds:
                raise SpecError(f'leaving {T}{"." + f if f else ""}: neither {u["cmd"]} nor {u["by"]} {"changes" if f else "makes"} it')

    def not_back(self, u, asked, fields, stay):
        """[(what is not as it was, a case, the kind, the thing, its field or None)]"""
        left, there = [], lambda tag, T, x: self.w.state(tag)['exists'][T](x)
        for T, f in sorted(fields - {x[1:] for x in u['leaving'] if x[0] == 'field'}):
            x = z3.Const(f'back_{T}', self.w.rsort(T))
            if case := asked.case([there('pre', T, x), self.differs(T, f, x)]):
                left.append((f'{T}.{f}', case, T, x, f))
        for T, (x, may, side) in stay.items():
            if case := asked.case([z3.Not(there('pre', T, x)), there('back', T, x), z3.Not(may), *side]):
                left.append((f'the {T} that was made', case, T, x, None))
        return left

    # ---- one command later
    def at(self, now, actor, read):
        """read something at another moment, or of another person"""
        w, held = self.w, (self.w.now, self.w.actor)
        w.now, w.actor = now, actor
        try:
            return read()
        finally:
            w.now, w.actor = held

    def one_later(self, u):
        """reads the undo between the states `post` and `back`: (what it is sent and when, what of that has to be so, its Command)"""
        w, by = self.w, u['by']
        given, needs = self.is_sent(u)
        now, actor, run, later, undoer = w.now, w.actor, w.run, z3.Int('later'), z3.Const('undoer', w.sorts['Person'])
        self.before, self.after, w.run = 'post', 'back', f'{run}!'
        try:
            same_may_not = self.at(later, actor, lambda: self.roles_rule(by))
            undo = self.at(later, undoer, lambda: self.command(by, []))
        finally:
            w.run = run
        given += [undoer == actor if same_may_not is None else z3.Or(undoer == actor, same_may_not), later >= now]
        if u['within']:
            n, minutes = u['within']
            if n not in w.settings and not isinstance(n, int):
                raise SpecError(f'within {n}: "{n}" is no setting that is a number')
            given.append(later <= now + (n if isinstance(n, int) else w.settings[n]) * minutes)
        return given, needs, undo

    def is_sent(self, u):
        """gives the undo inputs of its own, also when a command undoes itself: (what each of them is, [(an input, what would be
        wrong with what it is sent, what to say then)])"""
        cmd, by, types, out, needs = u['cmd'], u['by'], self.input_types[u['by']], [], []
        given = dict(u['sent'])
        for n, _ in u['sent']:
            if n not in types:
                raise SpecError(f'{by} has no input {n}')
            if [m for m, _ in u['sent']].count(n) > 1:
                raise SpecError(f'{by}(…) is told twice what {n} is')
        own = {}
        for n, (ft, v) in types.items():
            again = lambda z: z3.Const(f'undo{z.decl().name()}', z.sort())
            own[n] = V(v.k, tuple(again(z) for z in v.z) if isinstance(v.z, tuple) else again(v.z), T=v.T, vals=v.vals, sort=v.sort,
                       present=None if v.present is None else again(v.present))
            what = given.get(n)
            if n not in given or what and what[0] == 'value' and what[3] == 'none':
                if v.present is None:
                    raise SpecError(f'{by} needs {n}: say what it is sent, {by}({n} = …)')
                out.append(z3.Not(own[n].present))
            else:
                value, side = self.value_of(cmd, n, what, ft, own[n], self.s.commands[by]['shapes'].get(n))
                if v.present is None and value.present is not None:
                    needs.append((n, [z3.Not(value.present), *side], 'needs {}, and what this line gives it can be empty'))
                if ft.get('nonneg') and value.k == 'int':
                    needs.append((n, [value.z < 0, *([value.present] if value.present is not None else []), *side],
                                  'takes no {} below 0, and what this line gives it can be'))
                out += self.same(own[n], value, f'{by}({n} = …)') + side
        self.inputs = {**self.inputs, by: own}
        return out, needs

    def value_of(self, cmd, n, what, ft, own, shape):
        """(what an input of the undo is sent, what holds of the words in it)"""
        if what is None:                                   # `put_back(shelf)`: the input that is called so
            return self.E(cmd).path((n,)), []
        if what[0] == 'new':
            keys = [key for _, _, key, _, bound in self.assigns.get((what[1], '__exists'), []) if bound is None]
            if not keys or any(not k.eq(keys[0]) for k in keys):
                raise SpecError(f'new {what[1]}: {cmd} makes {"more than one" if keys or (what[1], "__exists") in self.assigns else "no"} {what[1]}')
            return V('rec', keys[0], T=what[1]), []
        if ft['k'] == 'enum' and what[3] in ft['vals'] and what[3] not in self.inputs[cmd]:
            return V('enum', own.vals[what[3]], vals=own.vals, sort=own.sort), []
        if shape and what[3].startswith('"'):              # `why = "oops "`: what the rules get of it, when that input is trimmed or cut
            what = reader.value(f'"{sent(shape, what[3][1:-1])}"')
        read, value = self.value(cmd, what, ft)
        return value, read.side

    def same(self, a, b, where):
        """[constraint] that an input is this value, also when that is empty"""
        flat = lambda v: list(v.z) if isinstance(v.z, tuple) else [v.z]
        if a.k == b.k == 'enum' and a.sort != b.sort:      # two choices with the same words
            if set(b.vals) - set(a.vals):
                raise SpecError(f'{where}: it can be {", ".join(sorted(set(b.vals) - set(a.vals)))}, which that input does not know')
            eq = z3.Or(*[z3.And(a.z == a.vals[x], b.z == b.vals[x]) for x in b.vals])
        elif len(flat(a)) != len(flat(b)) or any(x.sort() != y.sort() for x, y in zip(flat(a), flat(b))):
            raise SpecError(f'{where}: that input is a {a.T or a.k}, and this is a {b.T or b.k}')
        else:
            eq = z3.And(*[x == y for x, y in zip(flat(a), flat(b))])
        there = z3.BoolVal(True) if b.present is None else b.present
        return [there, eq] if a.present is None else [a.present == there, z3.Implies(there, eq)]

    # ---- a text that is sent again
    def sent_otherwise(self, u, exact=False):
        """an input of the undo that is `trimmed` or `cut at 80`, and the old text that it gets need not be so: the undo would then put
        another text back. None when there is no such input; of a text between quotes it is known what comes through. `exact`: a text that is trimmed and then cut can end with a space too"""
        shapes = self.s.commands[u['by']]['shapes']
        for n, what in u['sent']:
            if n in shapes and not (what and what[3].startswith('"')) and (whose := self.unlike(u['cmd'], shapes[n], what or ('value', None, None, n), set(), exact)):
                return f'{u["by"]} gets {n} {shape_words(shapes[n])}, and {whose} can be a text that is changed by that'
        return None

    def unlike(self, cmd, shape, value, seen, exact, names={}):
        """what may give a text that `shape` changes, among all that this value can be: an input, or what any command puts in a field"""
        text, path = value[3], tuple(value[3].split('.'))
        if text == 'none' or text.startswith('"') and sent(shape, text[1:-1]) == text[1:-1]:
            return None
        if path[0] not in names and len(path) == 1 and text in self.inputs[cmd]:
            was = self.s.commands[cmd]['shapes'].get(text, {})
            cut, limit = was.get('cut'), shape.get('cut')
            fits = (not shape.get('trimmed') or was.get('trimmed') and not (exact and cut)) and (limit is None or cut is not None and cut <= limit)
            return None if fits else f'{text} of {cmd}'
        if len(path) == 1 or not all(p.isidentifier() for p in path):
            return text
        T, f = self.kind(cmd, path[:-1], names), path[-1]
        if (T, f) in seen:
            return None
        seen.add((T, f))
        if T in self.others:
            return f'{T}.{f}'
        for r in self.s.rules:
            for who, value, there in self.puts_in(r, T, f):
                if odd := f'{T}.{f} (by {r["id"]})' if value is None else self.unlike(who, shape, value, seen, exact, there):
                    return f'{T}.{f} (by {r["id"]})' if '.' not in odd else odd
        return None

    def kind(self, cmd, path, names):
        """the kind of thing at this path; `names`: {a name of `for every`: its kind}"""
        return self.E(cmd, env={n: V('rec', z3.Const(f'each_{T}', self.w.rsort(T)), T=T) for n, T in names.items()}).path(path).T

    def filled(self, cmd, T):
        """the fields that a new T gets from this command, by all of its rules together"""
        makes = [e[4] if e[0] == 'forevery' else e for r in self.cmd_rules[cmd] if r['kind'] == 'does' for e in reader.effects(r['then'])[1]]
        return {g for e in makes if e[0] == 'create' and e[1] == T for g, *_ in e[3]}

    def puts_in(self, r, T, f):
        """[(the command, a value that this rule gives field f of a T, or None when the builder may choose it, the names that stand for a
        thing in it)]"""
        out = []
        for eff in reader.effects(r['then'])[1] if r['kind'] == 'does' and r['cmd'] in self.inputs else []:
            names = {}
            if eff[0] == 'forevery':
                names, eff = {eff[2]: eff[1]}, eff[4]
            if eff[0] == 'create' and eff[1] == T:
                out += [(r['cmd'], what if how == 'value' else ('value', None, None, f), names) for g, how, what in eff[3] if g == f and how != 'word']
                out += [(r['cmd'], None, names)] * (f not in self.filled(r['cmd'], T))
            elif eff[0] == 'becomes' and eff[1][-1] == f and self.kind(r['cmd'], eff[1][:-1], names) == T:
                out.append((r['cmd'], eff[2], names))
        return out

    # ---- what must be as it was
    def fields(self, changes):
        """{(kind, field)} that one of the two commands can change, by the names of those parts of the state"""
        return {(T, k.split('.')[0].rstrip('?')) for tag in ('post', 'back') for (T, k), fn in self.w.state(tag)['f'].items() if fn.name() in changes}

    def differs(self, T, f, x):
        """is this field of a thing otherwise than before the command? What is under an empty value counts for nothing"""
        was, now = self.w.field('pre', T, f, x), self.w.field('back', T, f, x)
        flat = lambda v: list(v.z) if isinstance(v.z, tuple) else [v.z]
        other = z3.Or(*[a != b for a, b in zip(flat(was), flat(now))])
        return other if was.present is None else z3.Or(was.present != now.present, z3.And(was.present, other))

    def may_stay(self, u, T, inputs):
        """(a new thing, whether it may stay, what holds of the counts in that): `leaving Line l with l.removed`. It is looked at when the
        undo is done, so `now` is that moment; the inputs and `actor` are those of the command that the line stands under"""
        x, out, side = z3.Const(f'back_{T}', self.w.rsort(T)), [], []
        for _, status, U, name, cond in [l for l in u['leaving'] if l[0] == 'thing' and l[2] == T]:
            e = Expr(self.w, {name: V('rec', x, T=T)} if name else {}, 'back', inputs)
            out.append(self.at(z3.Int('later'), self.w.actor, lambda: z3.And(e.guard(status, T, x), e.cond(cond) if cond else z3.BoolVal(True))))
            side += e.side
        return x, z3.Or(*out), side

    # ---- the answer
    def tell(self, told, asked, case, u, text, undo=False, end=None):
        """the finding for a case: an error when it is a real one, else a warning. `undo`: tell what the undo is sent, and who gives it when
        that is somebody else. `end`: the thing that is not as it was, and its field"""
        model, real = case
        if model is None:
            return 'warn', 'P8', f'{text}: the checker found neither a proof nor a small case (keep it tested)'
        inputs, words = self.inputs[u['by']], Told(self.w, model)
        now = dict(vars(self))
        vars(self).update(told)
        try:
            text += ': ' + self.cex(model, u['cmd'], told=words)
        finally:
            vars(self).update(now)
        if undo:
            who = z3.Const('undoer', self.w.sorts['Person'])
            other = f' by {words.name(who, "Person")}' if not words.ev(who).eq(words.ev(self.w.actor)) else ''
            text += f'; then {u["by"]}({", ".join(f"{n}={words.show(v)}" for n, v in inputs.items())}){other} at {words.ev(z3.Int("later"))}'
        if end:
            T, x, f = end
            text += (f': {words.named(x, T)}.{f} is {words.field("back", x, T, f)}, and was {words.field("pre", x, T, f)}' if f
                     else f': {words.named(x, T)} is still there')
        return ('error' if real else 'warn'), 'P8', text + ('' if real else ' (if the glossary functions in it can answer so)')


OPAQUE = r'opaque_(?!empty_\d+\b)'            # a function that the glossary only names; `is empty` is known: one_empty_text


class Two:
    """what is known of two commands, one after the other, and the questions about it"""
    def __init__(self, ck, facts, linked, rules, before, most=90):
        """`rules`: what the two commands and the line say; `before`: the invariants and the inputs; `most`: seconds for all questions"""
        self.ck, self.facts, self.linked, self.until = ck, facts, linked, time.monotonic() + most
        self.counts, self.opaque = self.told('abstract_', rules + before), self.told(OPAQUE, rules)

    @staticmethod
    def told(word, facts):
        return any(re.search(word, c.sexpr()) for c in facts)

    def never(self):
        """surely no situation at all? First quickly, then in a world of a few things, which tells a possible one much sooner"""
        res = solver(self.facts, 2000).check()
        if res == z3.unknown:
            res = z3.sat if self.ck.small_case(self.facts, sizes=(2, 3)) else solver(self.facts, 20000).check()
        return res == z3.unsat

    def case(self, bad):
        """None when it cannot be (proved), else (a case or None, is it a real one?). When the time is up it is not known"""
        if time.monotonic() > self.until:
            return None, False
        counts, opaque = self.counts or self.told('abstract_', bad), self.opaque or self.told(OPAQUE, bad)
        for more in ([], self.linked) if counts else ([],):
            sol = solver(self.facts + more + bad, 10000)
            res = sol.check()
            if res == z3.unsat:
                return None
        model = self.ck.small_case(self.facts + bad)       # few things, and every count and sum added up
        if model is None and res == z3.sat and not counts:
            model = sol.model()
        return model, model is not None and not opaque
