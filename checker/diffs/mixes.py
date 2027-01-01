"""Every mix of toggles, one by one, for what the one proof of toggles.py cannot see.

The one proof says that nothing goes wrong, whatever is on. It does not say that something still can happen in every mix: a rule
that can never apply once a toggle is on, a command that then never succeeds. And a mix may not exist at all: two stories that
cannot be applied together, a rule about a word that the other toggle takes away. So here each mix is really made and read, and the
solver looks for one case of each rule and each command in it. Nothing here proves an invariant again, so this stays fast."""
import functools, itertools, re
import z3
import fllc
from core import contexts
from core.proofs import solver
from .lines import IncError
from .doc import Doc, fields_of
from .apply import apply_all
from .commuting import footprint

MOST = 10                                              # toggles that hang together: 1024 mixes


def switch(name):
    return 'toggle_' + re.sub(r'\W', '_', name)


def names_of(incs):
    return sorted({i.toggle for i in incs if i.toggle})


def told(on):
    return ('with ' + ', '.join(sorted(on)) + ' on') if on else 'with every toggle off'


def mistakes(text, incs):
    """what is wrong with the toggles themselves, before anything is proved"""
    out, names = [], names_of(incs)
    for i in incs:
        if len(i.toggles) > 1:
            out.append(f'{i.name} stands behind {len(i.toggles)} toggles ({", ".join(i.toggles)}): a story has one toggle, so cut it in two')
        if i.toggle and not i.changes:
            out.append(f'{i.name} stands behind the toggle {i.toggle} but changes nothing')
    out += [f'two stories are called {n}: each needs a name of its own' for n in sorted({i.name for i in incs if [j.name for j in incs].count(i.name) > 1})]
    for a, b in itertools.combinations(names, 2):
        if switch(a) == switch(b):
            out.append(f'the toggles {a} and {b} would share one switch, {switch(a)}: give one of them another name')
    here = Doc(text)
    own = set(fields_of('settings', here.find('settings')[2])) if here.find('settings') else set()
    own |= {o.field for i in incs for o in i.changes if o.target == 'settings' and o.kind == 'add_in'}
    out += [f'the toggle {n} needs a setting {switch(n)}, but there is one with that name already: give the toggle another name' for n in names if switch(n) in own]
    return out + check_closure(incs)


def check_closure(incs):
    """a toggle holds every increment that depends on one of its increments"""
    by = {i.name: i for i in incs}
    return [f'{i.name} depends on {d} (toggle {by[d].toggle}) but is not in that toggle'
            for i in incs for d in i.depends if d in by and by[d].toggle and i.toggle != by[d].toggle]


def order(incs):
    """dependency order (a linked group is applied as one increment, D4)"""
    by, out, seen = {i.name: i for i in incs}, [], set()

    def visit(i, path=()):
        if i.name in path:
            raise IncError(f'dependency cycle: {" -> ".join(path + (i.name,))}')
        if i.name in seen:
            return
        for d in i.depends:
            if d in by:
                visit(by[d], path + (i.name,))
        seen.add(i.name); out.append(i)
    for i in incs:
        visit(i)
    return out


def together(text, incs):
    """the toggles in groups: what one toggle of a group changes, another one changes, uses or takes away"""
    known = Doc(text).keys() | {o.target for i in incs for o in i.changes if o.kind == 'add'}
    writes, uses, groups = {}, {}, []
    for n in names_of(incs):
        mine = [i for i in incs if i.toggle == n]
        w, r = set(), set()
        for i in mine:
            a, b, _ = footprint(i, known)
            w |= {f if x == 'settings' else x for x, f in a}
            w |= {r_['key'] for o in i.changes if o.kind == 'retire' for r_ in Doc(text).section('rules')[2] if r_['block'] == o.target}
            r |= b | {c for o in i.changes if o.kind == 'add' and o.section == 'rules' for c in o.item['block'].lstrip('+').split(', ')}
            r |= {w_ for o in i.changes for w_ in re.findall(r'\w+', getattr(o, 'value', None) or getattr(o, 'new', None) or ' '.join(o.item['lines']) if o.kind != 'retire' else '')}
        writes[n], uses[n] = w | {p for i in mine for o in i.changes if o.kind in ('add_in', 'remove_in') for p in re.findall(r'\w+', o.field + ' ' + o.value)[:3]}, w | r
    for n in names_of(incs):
        near = [g for g in groups if any(writes[n] & uses[m] or writes[m] & uses[n] for m in g)]
        groups = [g for g in groups if g not in near] + [sum(near, []) + [n]]
    return groups


def mixes(names):
    for bits in itertools.product([False, True], repeat=len(names)):
        yield {n for n, b in zip(names, bits) if b}


@functools.lru_cache(maxsize=4096)
def _unread(text, path, others):
    try:
        return tuple(f'[{c}] {m[:140]}' for lv, c, m in sorted(set(fllc.check_text(text, light=True, path=path).findings)) if lv == 'error')
    except fllc.SpecError as e:
        return (f'[READ] {e}',)


def unread(text, path=None):
    """what the checker cannot read in this spec; it proves nothing here"""
    return list(_unread(text, path, contexts.OTHERS))


def cannot_exist(text, incs, path=None):
    """[(the toggles that are on, what is wrong)]: mixes that cannot be made or read. Toggles that have nothing to do with each
    other are not tried together: one of them cannot stop the other"""
    always, out = [i for i in incs if not i.toggle], []
    groups = together(text, incs) or [[]]
    for group in groups:
        if len(group) > MOST:
            raise IncError(f'{len(group)} toggles hang together ({", ".join(sorted(group))}): that is too many to try every mix. '
                           f'Finish some of them first: apply their stories, or drop them')
    todo = [on for group in groups for on in mixes(group)]
    if len(groups) > 1:                                         # a second opinion on what hangs together: every two, and all of them
        todo += [{a, b} for a, b in itertools.combinations(names_of(incs), 2)] + [set(names_of(incs))]
    for on in todo:
        chosen = order(always + [i for i in incs if i.toggle in on])
        try:
            errs = unread(apply_all(text, chosen), path)
        except IncError as e:
            errs = [f'does not apply: {e}']
        if errs:
            out.append((on, errs))
    return smallest(out)


def smallest(found):
    """each mistake once, with the fewest toggles that make it"""
    out, head = [], lambda says: says.partition('counterexample')[0]
    for on, bad in sorted(found, key=lambda x: (len(x[0]), sorted(x[0]))):
        new = [b for b in bad if not any(o <= on and head(b) in map(head, c) for o, c in out)]
        if new:
            out.append((on, new))
    return out


class Alive:
    """looks for one case of each rule and of each command, in every mix; `ch`: the checker after the one proof"""
    def __init__(self, incs, ch, guarded):
        self.ch, self.names, self.comes, self.goes = ch, names_of(incs), guarded.comes, guarded.goes
        self.sw = {n: ch.w.settings[switch(n)] for n in self.names}
        self.said, self.held, self.keep = {}, {}, []            # what `about` and `whatever_is_on` found for a fact (kept, so that its number stays its own)

    def there(self, key, on):
        return self.comes.get(key, set()) <= on and not self.goes.get(key, set()) & on

    def about(self, facts):
        """the toggles that these facts speak of"""
        out = set()
        for f in facts:
            if f.get_id() not in self.said:
                self.keep.append(f)
                text = f.sexpr() if self.names else ''
                self.said[f.get_id()] = {n for n in self.names if re.search(rf'\b{re.escape(self.sw[n].decl().name())}\b', text)}
            out |= self.said[f.get_id()]
        return sorted(out)

    def put(self, facts, on, names):
        """these facts with the switches of `names` in place"""
        return [z3.substitute(f, *[(self.sw[n], z3.IntVal(int(n in on))) for n in names]) for f in facts]

    def whatever_is_on(self, facts):
        """facts that say each of these for every value of its own switches: one case that keeps to them is a case in every mix"""
        out = []
        for f in facts:
            if f.get_id() not in self.held:
                names = self.about([f])
                self.held[f.get_id()] = None if len(names) > MOST // 2 else [g for on in mixes(names) for g in self.put([f], on, names)]
            if self.held[f.get_id()] is None:
                return None
            out += self.held[f.get_id()]
        return out

    def asks(self, cmd, d):
        """[(the rule or None, what must be possible before the command, the state after it, what to say when it is not)]"""
        known = [z3.Not(c) for r, c, _ in d['rejects'] if str(r.get('tmpl')).startswith('Exists')]
        out = [(r['id'], known * (not str(r.get('tmpl')).startswith('Exists')) + [c], [], f'[P2] {r["id"]}: can never apply (dead rule): its condition is impossible')
               for r, c, _ in d['rejects'] if not r['id'].startswith(('by@', 'TG_'))]
        accepted = [z3.Not(c) for r, c, _ in d['rejects'] if not r['id'].startswith('TG_')]
        return out + [(None, accepted, [], f'[P1] {cmd}: can never be accepted (the reject rules cover every case)'),
                      (None, accepted, [c for _, c in d['eff']], f'[P1] {cmd}: its `then` rules contradict each other')]

    def dead(self):
        """([(on, what is wrong)], [(on, what the solver could not decide)])"""
        bad, unsure, base = [], [], self.ch.base()
        for cmd, d in self.ch.cmd_data.items():
            never = []
            for key, before, after, says in self.asks(cmd, d):
                if not after or not never:                      # (a command that never succeeds has no effects to look at)
                    b, u = self.one(cmd, key, base, d['inv_pre'] + d['sides'] + before, after, says)
                    bad += b; unsure += u
                    never = [] if key else b
        return smallest(bad), unsure

    def one(self, cmd, key, base, before, after, says):
        """the mixes in which this can never be. base: what holds in every world, whatever is on"""
        own = {n for marks in (self.comes, self.goes) for k in (key, cmd) for n in marks.get(k, ())}
        names = sorted(set(self.about(before + after)) | own)
        if not names:
            return [], []                                       # the one proof has said it
        few = sorted(set(self.about(after)) | own | (set(self.about(before[-1:])) if key else set()))
        robust = self.whatever_is_on(before[:-1] if key else before)
        if robust is not None and len(few) <= MOST:
            robust = solver(base + robust + (before[-1:] if key else []) + after, 5000)
            if all(robust.check(self.at(on, few)) == z3.sat for on in mixes(few) if self.there(cmd, on) and (not key or self.there(key, on))):
                return [], []
        if len(names) > MOST:
            return [], [(set(names), f'{says.split(":")[0]}: {len(names)} toggles touch it, too many to try every mix')]
        bad, unsure, sol = [], [], solver(base + before + after, 20000)
        for on in mixes(names):
            if self.there(cmd, on) and (not key or self.there(key, on)):
                res = sol.check(self.at(on, names))
                if res == z3.unsat:
                    bad.append((on, [says]))
                elif res == z3.unknown:
                    unsure.append((on, f'{says.split(":")[0]}: the solver could not decide whether it can happen'))
        return bad, unsure

    def at(self, on, names):
        return [self.sw[n] == int(n in on) for n in names]
