"""What stands beside a story: a field that other commands leave alone (`along`), or that one command sets and uses (`alone`)."""
import collections
from core.texts import says
from . import telling
from .cases import TRIES, Cases
from .telling import name, show
from .worlds import changed, seen


class Beside(Cases):
    def along(self):
        word, of, out = self.say.word, self.say.field_of, collections.defaultdict(lambda: ([], set(), set()))
        fresh = {}                                             # a field -> the commands of the story that set it since this story
        for c in self.touched:
            for G in sorted(self.now[c][1] - self.was.get(c, (set(), set()))[1]):
                if G[1] != 'exists!' and (G in self.new_fields or c in self.was) and G[0] not in self.makers[c]:
                    fresh.setdefault(G, []).append(c)
        lonely = {tuple(g['field']) for g in self.alone()}
        for G, cmds in fresh.items():
            setters = [c for c in self.b.commands if G in self.now[c][1] and G[0] not in self.makers[c]]
            if G in lonely:
                continue
            rows = []
            with_ = set.intersection(*[self.now[c][1] for c in setters]) - {G} - self.new_fields - {F for F in fresh}
            for F in sorted(with_):
                if F[1] == 'exists!' or {c for c in self.b.commands if F in self.now[c][1]} == set(setters):
                    continue                                   # it comes with the field as well, it does not tell when
                others = [c for c in self.b.commands if c not in setters and F in self.now[c][1] and F[0] not in self.makers[c]
                          and not (self.empties(c, *F) and not any(self.empties(x, *F) for x in setters))]
                rows.append((F, tuple(others)))
            if rows and all(o for _, o in rows):               # (a field that it always goes with explains it)
                row = out[min(rows, key=lambda r: len(r[1]))]
                row[0].extend(c for c in setters if c not in row[0])
                row[1].add('.'.join(G))
        return [{'kind': 'along', 'commands': others, 'example': self.left(others[0], F, G),
                 'text': f'{says(map(word, setters))} change{"s" * (len(setters) == 1)} {of(*F)} and with it {says(of(*x.split(".")) for x in sorted(G))}. '
                         f'{says(map(word, others))} change{"s" * (len(others) == 1)} {of(*F)} as well, and leave{"s" * (len(others) == 1)} {says(of(*x.split(".")) for x in sorted(G))} as it was.'}
                for (F, others), (setters, G, _) in out.items()]

    def left(self, cmd, F, names):
        """a case in which this command changes F and leaves these fields"""
        best, w, fields = None, self.world(cmd, *F), sorted(n.split('.')[1] for n in names if n.split('.')[0] == F[0])
        for _ in range(TRIES):
            state = w.some_state(self.kinds(cmd))
            if state is None:
                continue
            P = w.situation(state, cmd, w.inputs(cmd, state), w.r.randrange(2))
            got = w.play(P)
            if got and not got[0] and any((T, f) == F and state[T][i]['exists'] and all(seen(state[T][i], n) for n in fields)
                                          for T, i, f in changed(state, got[1])):
                T, i = next((T, i) for T, i, f in changed(state, got[1]) if (T, f) == F)
                kept = [self.say.stays(name(T, i), n, show(self, seen(state[T][i], n), self.b.records[T]["fields"][n], self.say)) for n in fields]
                case = self.cost(P, [], got), self.say.more(telling.tell(self, P, [], got), kept)
                best = min(best or case, case)
        return best[1] if best else None

    def alone(self):
        word, of, out = self.say.word, self.say.field_of, []
        for G in sorted(self.new_fields):
            setters = [c for c in self.b.commands if G in self.now[c][1]]
            users = [c for c in self.b.commands if G in self.now[c][0]]
            if any(G[0] in self.makers[c] for c in setters) or not users:
                continue
            if not setters:
                out.append({'kind': 'alone', 'commands': users, 'field': G, 'text': f'{of(*G)} is used by {says(map(word, users))}, and no command sets it.'})
            elif len(setters) == 1 and setters == users:
                out.append({'kind': 'alone', 'commands': users, 'field': G, 'text': f'{of(*G)} is set by {word(setters[0])} alone, the command that uses it. '
                            f'What happens in between is not noted in it.'})
        return out
