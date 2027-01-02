"""What every question about a story starts from: what each command reads and sets, before and after it, and how much a case has to read."""
import re, zlib
import reference, story as st
from fllc import SpecError
from . import telling
from .wording import SHORT
from .looks import gives, unlimited, worked_out
from .worlds import QUIET, World, changed, seen

TRIES = 2500                                                   # samples per command or pair of commands


class Cases:
    say = SHORT                                                # how a case is told: gaps.py tells a person in plain words (wording.PLAIN)

    def __init__(self, old, new, path=None):
        self.story = s = st.Story(old, new, path).run()
        if s.bad and not s.commands:
            raise SpecError('; '.join(s.bad))
        self.a, self.b = s.a, s.b
        foot = lambda ck, c: tuple({x for x in part} for part in s.footprint(ck, c)[:2])
        self.now = {c: foot(s.B, c) for c in s.b.commands}
        self.was = {c: foot(s.A, c) for c in s.a.commands}
        self.touched = [c for c, (d, _) in s.commands.items() if d in ('new', 'rebuild') or c in s.tuned]      # tuned: a setting that it uses is another number
        self.new_fields = {(T, f) for T, d in s.b.records.items() for f in d['fields'] if T in s.a.records and f not in s.a.records[T]['fields']}
        rules = lambda x, c: {r['text'] for r in x.rules if r['cmd'] == c} if x else set()
        self.fresh = {c: [r for r in s.b.rules if r['cmd'] == c and r['text'] not in rules(s.a, c)] for c in s.b.commands}      # new or changed rules
        self.makers = {c: {T for T, f in w if f == 'exists!'} for c, (_, w) in self.now.items()}
        self.types = {c: s.B.input_types[c] for c in s.b.commands}
        self.worked = worked_out(s.b)                          # what the spec works out for one thing
        free = {c: unlimited(s.b, c, self.makers[c], {(T, f) for T, f in self.now[c][1]}) for c in s.b.commands}
        self.free, self.keeps = {c: x for c, (x, _) in free.items()}, {c: x for c, (_, x) in free.items()}
        self.before = World(s.a, {c: s.A.input_types[c] for c in s.a.commands}) if s.a else None
        self.minded = {(T, S, f) for c in s.b.commands for S, f in self.now[c][0] for T in {T for T, _ in self.now[c][1]}      # a command that changes a T
                       if any(re.search(rf'\.{f}\b', r['text']) for r in s.b.rules if r['cmd'] == c and r['kind'] == 'reject')}    # refuses because of this
        self.asked = {r['reason'] for r in s.b.rules if r.get('tmpl')} | {'forbidden'}      # refusals that everybody expects

        rules = [r['text'] for r in s.b.rules if r['kind'] != 'does'] + [body for *_, body, _ in s.b.preds]
        self.weighed = {f for d in s.b.records.values() for f in d['fields']
                        if d['fields'][f].get('fixed') and d['fields'][f].get('T') == 'Person' or any(re.search(rf'\.{f}\b', t) for t in rules)}     # some rule looks at it

        rank = {term: re.findall(r'\bin (\w+)', body) for *_, body, term in s.b.preds if term and not re.search(r'\bnot\b', body)}
        asked = [set.intersection(*[set(rank.get(role, ())) for role in d['roles']]) for d in s.b.commands.values() if d['roles']]
        self.who = any(d['roles'] for d in s.b.commands.values()) or any(re.search(r'\bactor\b', t) for t in rules)
        self.plainly = set.intersection(*asked) if asked else set()    # everybody who does anything is in this list: not worth a word

    def world(self, *names):
        """the same cases for the same commands, every time"""
        self.w = World(self.b, self.types, zlib.crc32(' '.join(names).encode()))
        return self.w

    def kinds(self, *cmds):
        return {T for c in cmds for T, _ in self.now[c][0] | self.now[c][1]}

    def works(self, f, i, P, state):
        """(type, value) of what the spec works out for a thing; no input of the command has a say in it"""
        v, T = self.worked[f][:2]
        return reference.Reading(self.b, dict(P, state=state, inputs={}), {}).run(f'{f}({v})', {v: (reference.ty('ref', T), i)}, 'term')

    def reads(self, f, did):
        """does this worked-out word read something that the step changed?"""
        _, _, kinds, fields, _ = self.worked[f]
        return any(U in kinds or x in fields for U, _, x in did)

    def shifts(self, P, after, did):
        """the worked-out words that get another value for some thing through this step"""
        out = set()
        for f in self.worked:
            for i, rec in enumerate(after[self.worked[f][1]]) if self.reads(f, did) else ():
                try:
                    if rec['exists'] and P['state'][self.worked[f][1]][i]['exists'] and self.works(f, i, P, after)[1] != self.works(f, i, P, P['state'])[1]:
                        out.add(f)
                        break
                except QUIET:
                    pass
        return out

    def earlier(self, P, got):
        """what the command did in this case before the story: (reasons, state, situation, events), or None when that is the same or cannot be said"""
        if P['cmd'] not in self.was:
            return None
        Q = self.before.as_known(P)
        old = Q and self.before.play(Q)
        if not old:
            return None
        if old[0] or got[0]:
            return None if sorted(old[0]) == sorted(got[0]) and self.a.first(old[0])[0] == self.b.first(got[0])[0] else (*old, Q, self.before.events(Q))
        both = lambda spec: gives(spec, P['cmd'])
        mine, common = both(self.a) & both(self.b), {T: set(d['fields']) & set(self.b.records.get(T, {'fields': ()})['fields']) for T, d in self.a.records.items()}
        what = lambda a, b: {(T, i, f, f == 'exists' or seen(b[T][i], f)) for T, i, f in changed(a, b) if f == 'exists' or f in common.get(T, ())} \
            | {(T, i, f, seen(b[T][i], f)) for T, i, f in changed(a, b) if f == 'exists' and b[T][i]['exists'] for S, f in mine if S == T and f in common.get(T, ())}
        other = {(T, f) for T, f in both(self.a) ^ both(self.b) if f in common.get(T, ())} if any(f == 'exists' for *_, f in changed(P['state'], got[1])) else ()
        if not other and what(Q['state'], old[1]) == what(P['state'], got[1]) and self.before.events(Q) == self.w.events(P):
            return None
        return (*old, Q, self.before.events(Q))

    def anew(self, cmd, inputs, state):
        """the same inputs once more; only a new thing gets another place"""
        makes = {r['T'] for r in self.b.rules if r['cmd'] == cmd and r.get('tmpl') == 'Unique'}
        return {n: dict(v, i=next((i for i, rec in enumerate(state[v['el']]) if not rec['exists']), 0)) if n == 'id' and v['el'] in makes else v
                for n, v in inputs.items()}

    def empties(self, cmd, T, f):
        """does this command only ever empty the field?"""
        vals = [m.group(1) for r in self.b.rules if r['cmd'] == cmd and r['kind'] == 'does'
                for m in re.finditer(rf'\.{f}\s*(?:=|becomes)\s*(\w+)', r['body'])]
        return bool(vals) and all(v == 'none' for v in vals)

    def how(self, cmd, f):
        """does this command add to the field, or put something else there?"""
        if f is None:
            return cmd
        texts = [m.group(1) for r in self.b.rules if r['cmd'] == cmd and r['kind'] == 'does' for m in re.finditer(rf'\.{f}\s*=\s*([^;]*)', r['body'])]
        return 'adds' if any(re.search(rf'\.{f}\b', t) for t in texts) else 'sets'

    def given(self, cmd, f):
        """the field simply becomes an input"""
        return any(re.search(rf'\.{f}\s*=\s*(\w+)\s*(?:;|$)', r['body']) and re.search(rf'\.{f}\s*=\s*(\w+)', r['body']).group(1) in self.w.types[cmd]
                   for r in self.b.rules if r['cmd'] == cmd and r['kind'] == 'does')

    def keep(self, best, key, P, more, here):
        cost = self.cost(P, more, here)
        if key not in best or cost < best[key][0]:
            best[key] = cost, telling.tell(self, P, more, here)

    def cost(self, P, more, here):
        """a case reads easily with few things in it, small numbers that differ, and no empty changes"""
        words = telling.tell(self, P, more, here, brief=True)
        nums = [int(n) for n in re.findall(r'(?<![\w.])\d+', words)]
        return len(words) + 6 * (len(nums) - len(set(nums))) + 25 * nums.count(0) + sum(4 for n in nums if n > 20) + 12 * sum(
            rec['exists'] for T in self.kinds(P['cmd'], *[Q['cmd'] for Q in more]) for rec in P['state'][T])
