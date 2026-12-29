"""Commands one after the other: the second is refused or changes something because of the first, or no longer takes it back."""
import re
from core.patience import over
from .cases import TRIES
from .beside import Beside
from .worlds import changed, seen

ENOUGH = 250                                                   # so many samples of a pair are played to the end


class Sequences(Beside):
    def pairs(self):
        """(first, then): `then` is new, or uses or sets something it did not before this story, and `first` changes just that"""
        out = []
        for z in self.touched:
            reads, sets = self.now[z]
            was = self.was.get(z, (set(), set()))
            mine = (reads - was[0]) | (sets - was[1]) | (reads | sets) & self.new_fields if z in self.was else reads | sets
            words = ' '.join(r['text'] for r in self.fresh[z])
            mine |= {(T, f) for T, f in reads | sets if re.search(rf'\.{f}\b|\bsame {f}\b', words) or f == 'exists!' and re.search(rf'\b{T} \w+:', words)}
            out += [(c, z) for c in self.b.commands if self.now[c][1] & mine]
        return out

    def after(self, job):
        """one command after another: ({what: (cost, case)}, does the second one take back what the first one did, samples played)"""
        first, then = job
        best, w, undoes, tried, played = {}, self.world(*job), 0, 0, 0
        for _ in range(TRIES):
            if played >= ENOUGH or over():
                break
            actor, state = w.r.randrange(2), w.some_state(self.kinds(*job))
            if state is None:
                continue
            P = w.situation(state, first, w.inputs(first, state), actor)
            if not (got := w.play(P)) or got[0]:
                continue
            mid = got[1]
            did = changed(state, mid)
            near = {(T, i) for T, i, _ in did} | {(v['el'], v['i']) for v in P['inputs'].values() if isinstance(v, dict) and 'el' in v}
            Q = w.situation(mid, then, w.inputs(then, mid, near), w.r.choice([actor, actor, 1 - actor]))
            here = w.play(Q)
            if not here:
                continue
            played += 1
            if here[0]:
                alone = w.play(dict(Q, state=state))           # the second one without the first
                if alone and not alone[0] and len(here[0]) == 1 and here[0][0] not in self.asked \
                        and (then not in self.was or here[0][0] in {r.get('reason') for r in self.fresh[then]}):
                    things = [[Q_['inputs'][n] for n, (ft, _) in self.types[c].items() if ft['k'] == 'ref'] for c, Q_ in ((first, P), (then, Q))]
                    self.keep(best, ('again' if first == then and things[0] == things[1] else 'refused', then, here[0][0]), P, [Q], here)
                continue
            mine = [x for x in did if state[x[0]][x[1]]['exists'] and x[2] != 'exists']
            tried += bool(mine)
            undoes += bool(mine) and then not in self.was and first != then and all(
                seen(state[T][i], f) == seen(here[1][T][i], f) and not self.given(then, f) and self.how(then, f) == 'sets' for T, i, f in mine)
            for T, i, f in changed(mid, here[1]):
                if f == 'exists' or not mid[T][i]['exists'] or not state[T][i]['exists'] or first == then or (T, f) in self.new_fields:
                    continue
                v0, v1, v2 = (seen(x[T][i], f) for x in (state, mid, here[1]))
                if v0 != v1 and v0 != v2 and not self.given(then, f):
                    self.keep(best, ('value', then, f'{T}.{f}', self.how(first, f)), P, [Q], here)
        return {k: v[:2] for k, v in best.items()}, undoes >= 3 and undoes * 4 >= tried, played

    def back(self, job):
        """a command that undoes another one, with a third in between: {what: (cost, case)}"""
        first, _, then = job
        best, w = {}, self.world(*job)
        for _ in range(TRIES):
            if over():
                break
            actor, states, steps, near = w.r.randrange(2), [w.some_state(self.kinds(*job))], [], set()
            if states[0] is None:
                continue
            for c in job:
                Q = w.situation(states[-1], c, w.inputs(c, states[-1], near), w.r.choice([actor, actor, 1 - actor]))
                got = w.play(Q)
                if not got or got[0] and c != then:
                    break
                near |= {(v['el'], v['i']) for v in Q['inputs'].values() if isinstance(v, dict) and 'el' in v}
                steps.append(Q)
                states.append(got[1])
            if len(steps) < 3:
                continue
            did = [x for x in changed(states[0], states[1]) if states[0][x[0]][x[1]]['exists'] and x[2] != 'exists']
            alike = w.play(dict(steps[2], state=states[1]))    # without the one in between it is undone
            if not did or not alike or alike[0] or any(seen(states[0][T][i], f) != seen(alike[1][T][i], f) for T, i, f in did):
                continue
            if got[0]:
                if len(got[0]) == 1 and got[0][0] not in self.asked:
                    self.keep(best, ('back', then, first, got[0][0]), steps[0], steps[1:], got)
            else:
                for T, i, f in did:
                    if seen(states[0][T][i], f) != seen(got[1][T][i], f):
                        self.keep(best, ('back', then, first, f'{T}.{f}'), steps[0], steps[1:], got)
        return {k: v[:2] for k, v in best.items()}
