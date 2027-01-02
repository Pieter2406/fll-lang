"""The tests of a story, made so that they catch the mistakes a builder can make.

The tests are made in four steps, each cut into pieces that do not need each other: `patience.spread` gives the pieces of a step to four
processes, says how far it is, and with `--minutes` leaves the mistakes that are not tried by then as `not tried`. So one command with hundreds of possible mistakes takes about as long as many small ones.
  1 _made    per command: its examples, the answer to each, and the mistakes a builder can make, by rule and by word it leans on
  2 _search  per rule or word: for each mistake in it an example at hand that shows it, or else a new one
  3 _late    per mistake that is left: all examples of the command, now that all are there
  4 _tests   per command: its examples as tests
"""
import json, re
import examples, fllc, limits, mistakes, reader
from core import patience
from fllc import SpecError
from .situation import CANNOT, _told, as_before, expected, inputs_of
from .texts import before_it, other_text, sendable, shaped
from .turns import AT_ODDS, alone, turns

# what is said behind a mistake that no test shows; with nothing behind it (or AT_ODDS), the solver is sure that no situation shows it
UNTRIED = ' (not tried: what is left is no whole spec)'         # a command that does nothing any more, a word that stands alone
NO_TIME = ' (not tried: the time was up)'
UNSURE = ' (perhaps it makes a difference: this is not sure)'   # the solver gave up, or what it found does not show it


def _answer(spec, P):
    """what a spec answers in a situation; None where it cannot say, also because the checker cannot read one of its rules"""
    try:
        ch = examples.concrete(spec, P)
        return None if any(f[1] in ('T3', 'T4') for f in ch.s.findings) else expected(ch, P)
    except CANNOT:
        return None


def _shows(bent, of):
    """does the spec with a mistake in it answer otherwise in one of these examples [(situation, the answer of the spec, …)]?"""
    for P, want, *_ in of:
        got = want and _answer(bent, P)
        if got and not as_before(got, want, P):
            return True
    return False


def _at_odds(bent, P):
    """is there no outcome in this situation, because the spec with the mistake says two things at once?"""
    try:
        return examples.outcome(examples.concrete(bent, P), P, plain=True, ghosts=False).get('after') == 'contradiction'
    except CANNOT:
        return False


def _can_show(example, refuses_as_before):
    """a mistake that leaves every refusal as it is, gives what the spec refuses the same answer: only what it accepts can show it"""
    return bool(example[1]) and (not refuses_as_before or 'accepted' in example[1])


def _refusals(spec):
    """what the rules of a spec say of refusing: every rule that refuses, with when the rule holds that it gives way to.
    `refuses … unless R2` refuses less where R2 holds, and R2 may be a rule that changes something: a mistake in its `when`
    then changes what is refused, though every rule that refuses reads as before. So does a mistake in a word that such a rule leans on"""
    by = {(r['cmd'], r['id']): r for r in spec.rules}
    way = lambda r: by.get((r['cmd'], r.get('unless')))
    refuse, words = [r for r in spec.rules if r['kind'] == 'reject'], set()
    for cmd in spec.commands:
        lean = mistakes.leans(spec, cmd)
        words |= lean['by'].union(*[lean[x['id']] for r in refuse if r['cmd'] == cmd for x in (r, way(r)) if x])
    return ([(r, reader.effects(way(r)['then'])[0] if way(r) and way(r)['kind'] != 'reject' else None) for r in refuse],
            [c['roles'] for c in spec.commands.values()], [spec.says[n]['text'] for n in sorted(words)])


def _made(piece):
    """(examples of the command, the spec with this command only, [(situation, answer, about, key)],
    {rule or word: [(what, spec)]})"""
    (text, before, cmd), turned = piece
    found = examples.situations(text, only={cmd}, first=turns(text, before) if before else None, rest=not turned)
    made = [{'id': f'{cmd}-{n + 1}', 'about': about, 'situation': P} for n, (_, about, P) in enumerate(found)]
    if turned:
        return made, None, [], {}
    own = alone(text, cmd)
    by = mistakes.of(own, cmd)
    return made, own, [(e['situation'], _answer(own, e['situation']), e['about'], n) for n, e in enumerate(made)], by


def _search(piece):
    """what becomes of each mistake in one rule, or in one word of the glossary. None: an example at hand shows it. ('new', example, as in
    `have`): a new example does. ('slip', what to say of it): no example can, among those with a few things of a kind. ('late', what, …): no example yet; to try on all others once they are all there"""
    own, cmd, place, its, have = piece
    spec, have, out = fllc.Spec(own), list(have), []
    reason = {'by': 'forbidden', **{r['id']: r['reason'] for r in spec.rules if r['kind'] == 'reject'}}
    on = [r for r, ns in mistakes.leans(spec, cmd).items() if place in {mistakes.word_of(spec.says[n]) for n in ns}] or [place]      # the rules it is about
    about = rf'\b({"|".join([*on, *[reason[r] for r in on if r in reason]])})\b'

    def tried(what, bent, key):
        """what becomes of this one"""
        wrong, unsure, found = fllc.Spec(bent), [], False
        if any(f[0] == 'error' and f[1] != 'S10' for f in wrong.findings):
            return 'slip', what + UNTRIED
        same_refusals = _refusals(wrong) == _refusals(spec)
        order = sorted(reversed([e for e in have if _can_show(e, same_refusals)]), key=lambda e: not re.search(about, e[2]))
        near = order[:4]                                        # those about this rule first. To look for a new example
        if _shows(bent, near):                                  # is quicker than to try them all
            return None
        for _, goal, P in examples.situations(own, only={cmd}, first=turns(own, bent, slip=True), rest=False, unsure=unsure):
            if goal.endswith(AT_ODDS):                          # these come last
                if found or unsure or not _at_odds(bent, P):
                    continue
                return 'slip', what + AT_ODDS
            found, this = True, (P, _answer(own, P), f'shows {what}', key)
            if _shows(bent, [this]):
                return 'new', {'about': f'shows {what}', 'situation': P}, this
        return ('late', what, bent, same_refusals, about, [e[3] for e in near]) if found or unsure else ('slip', what)
    for what, bent in its:
        try:
            got = ('slip', what + UNTRIED) if bent is None else ('slip', what + NO_TIME) if patience.over() else tried(what, bent, (place, len(out)))
        except SpecError:
            got = 'slip', what + UNTRIED
        out.append(got)
        have += [got[2]] if got and got[0] == 'new' else []
    return out


def _late(piece):
    """a mistake that no example was found for: None when one of the examples shows it after all, else what to say of it"""
    what, bent, of = piece
    if patience.over():
        return what + NO_TIME
    return None if _shows(bent, of) else what + UNSURE


TRAP = 'constructor'          # an id like any other, that in JavaScript is also a name inside every object


def trapped(tests, spec, cmd):
    """for every `known x` and `new X id` of a command one of its tests again, with TRAP for the id that is not there yet. A name means nothing,
    so the answer stays the same; code that looks an id up carelessly finds something that nobody stored"""
    def named(v, old):
        if isinstance(v, dict):
            return {TRAP if k == old else k: TRAP if k == 'ref' and x == old else named(x, old) for k, x in v.items()}
        return [named(x, old) for x in v] if isinstance(v, list) else v

    out = []
    for r in spec.rules:
        if r['cmd'] != cmd or r.get('tmpl') not in ('Exists', 'Unique'):
            continue
        arg, new = r['cond'].split()[0], r['tmpl'] == 'Unique'
        for t in sorted(tests, key=lambda t: len(t['then'].get('rejected', []))):          # the one with the fewest other reasons
            ref = (t['when']['inputs'].get(arg) or {}).get('ref')
            if (ref and ref not in t['given'].get(r['T'], {})
                    and (t['then'].get('accepted') if new else r['reason'] in t['then'].get('rejected', []))):
                same = {k: named(t[k], ref) for k in ('given', 'functions', 'when', 'then') if k in t}
                same['actor'] = TRAP if t['actor'] == ref else t['actor']
                if 'lists' in t:
                    same['lists'] = {n: [TRAP if x == ref else x for x in xs] for n, xs in t['lists'].items()}
                if free := t['then'].get('open'):              # "Box box1.shelf"
                    same['then']['open'] = [re.sub(rf'(?<= ){re.escape(ref)}(?=[.])', TRAP, x) for x in free]
                out.append({**t, **same, 'id': f'{t["id"]}-{arg}', 'about': f'{t["about"]}, and the id of `{arg}` is "{TRAP}"'})
                break
    return out


def _tests(piece):
    """the examples of a command as tests, and what they do not show of a text that is trimmed or cut"""
    (text, before, cmd), made, turned = piece
    out, told, notes, quoted = [], [], [], set(re.findall(r'"([^"]*)"', text))
    types = old = None
    one_of = limits.same_setting(fllc.Spec(text).settings, fllc.Spec(before).settings) if before else {}
    for e in made:
        P = e['situation']
        if lower := P.get('settings'):                         # the spec from before has it under its old name
            P = dict(P, settings={**lower, **{m: lower[n] for m, n in one_of.items() if n in lower}})
        got = _told(text, before, cmd, e['id'], e['about'], P)
        if got is None:
            continue
        t, ch, want = got
        if types is None:
            types, old = ch.input_types[cmd], inputs_of(before, cmd)
        u = sendable(t, types, quoted)
        if u is None:
            for n, (ft, _) in types.items():
                if isinstance(v := t['when']['inputs'].get(n), str) and ft['k'] == 'text' and fllc.sent(ft, v) != v:
                    notes.append(f'{t["id"]} ({t["about"]}) is left out: it sends {json.dumps(v, ensure_ascii=False)}, '
                                 f'and `{n} {fllc.shape_words(ft)}` is never read as that')
                    break
            continue
        told.append((before_it(u, P, want, before, cmd, types, old, quoted), P, want))
    if turned or not told:
        return [t for t, _, _ in told], notes
    for n, (ft, _) in types.items():                           # a text that may be left out, and that no test gives: one that does
        if ft['k'] == 'text' and (ft.get('trimmed') or ft.get('cut')) and not any(isinstance(t['when']['inputs'].get(n), str) for t, _, _ in told):
            for t, P, want in sorted(told, key=lambda x: not x[0]['then'].get('accepted')):
                try:
                    Q = other_text(P, n)
                    got = _told(text, before, cmd, f'{t["id"]}-{n}-given', f'{t["about"]}, and `{n}` is given', Q)
                except CANNOT:
                    continue
                if got and (u := sendable(got[0], types, quoted)):
                    told.append((before_it(u, Q, got[2], before, cmd, types, old, quoted), Q, got[2]))
                    break
    out = [t for t, _, _ in told]
    twins, more = shaped(told, text, before, cmd)
    return out + trapped(out, fllc.Spec(text), cmd) + twins, notes + more


def tests_for(jobs, turned=False):
    """[(command, its tests in the spec after the story, the mistakes that they do not show)], one for each job (the spec after
    the story, the spec before it or None, a command). turned: only the tests that look for another answer than before.
    A mistake counts as shown when ANY test of the command shows it, also one that was made for a later mistake"""
    first = patience.spread('finding situations, by command', _made, [(job, turned) for job in jobs])
    places = [(k, place) for k, (_, _, _, by) in enumerate(first) for place in by]
    found = patience.spread('trying mistakes, by rule', _search, [(first[k][1], jobs[k][2], place, first[k][3][place], first[k][2]) for k, place in places])
    more, slip, late = [[] for _ in jobs], [[] for _ in jobs], []
    for (k, _), got in zip(places, found):                      # in the order of the rules and words, and of the mistakes in each
        for res in got:
            if res and res[0] == 'new':
                more[k].append(res[1:])
            elif res:
                slip[k].append(res[1] if res[0] == 'slip' else None)
                late += [(k, len(slip[k]) - 1) + res[1:]] if res[0] == 'late' else []
    pieces = []
    for k, _, what, bent, same_refusals, about, tried in late:
        of = [e for e in first[k][2] + [this for _, this in more[k]] if e[3] not in tried and _can_show(e, same_refusals)]
        pieces.append((what, bent, sorted(reversed(of), key=lambda e: not re.search(about, e[2]))))
    for (k, at, *_), said in zip(late, patience.spread('trying the mistakes that are left', _late, pieces)):
        slip[k][at] = said
    made = [first[k][0] + [dict(e, id=f'{job[2]}-{len(first[k][0]) + n + 1}') for n, (e, _) in enumerate(more[k])] for k, job in enumerate(jobs)]
    tests = patience.spread('writing the tests, by command', _tests, [(job, made[k], turned) for k, job in enumerate(jobs)])
    return [(job[2], tests[k][0], [said for said in slip[k] if said] + tests[k][1]) for k, job in enumerate(jobs)]


def tests_of(job, turned=False):
    """(command, its tests, the mistakes that they do not show) for one job: see tests_for"""
    return tests_for([job], turned)[0]
