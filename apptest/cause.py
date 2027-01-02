"""What is behind a bug: one case of what went wrong, held next to the spec (bug.py tells it).

  start(checker, command) -> a case of this command to fill in
  Cause(spec text, case)  -> .ask(adapter command); .sort() says which of the five it is; .decide(difference) names the rules; .test() is the case as a test
"""
import datetime, json, os, random, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'checker')]
import fuller, play, shown
import fllc, reader, reference
from core.hints import meant
from core.texts import low
from overlooked.worlds import World
from stories.situation import refused

KEYS = {'says', 'given', 'now', 'actor', 'lists', 'functions', 'settings', 'when', 'expected', 'got'}
SAID = {'accepted', 'refused', 'after', 'events'}
EPOCH = datetime.datetime(1970, 1, 1)
MONDAY = 1440 * 20003 + 600                                    # ten o'clock on a working day: where a case to fill in begins
NEW = '*'                                                      # a thing that got no name in the case


class Unread(Exception):
    """the case cannot be read, or not be worked out"""


# ---------------------------------------------------------------- the case
def minutes(v, day=False):
    """a moment or a day as a number; a date that is written out becomes one"""
    if not isinstance(v, str):
        return v
    try:
        n = int((datetime.datetime.fromisoformat(v).replace(tzinfo=None) - EPOCH).total_seconds()) // 60
    except ValueError:
        raise Unread(f'"{v}" is no {"day" if day else "moment"}: write "2026-12-31{"" if day else " 10:00"}", or a number') from None
    return n // 1440 if day else n


def timed(v, ft):
    if ft['k'] == 'period' and isinstance(v, dict):
        return {k: minutes(x) for k, x in v.items()}
    return minutes(v, ft['word'] == 'date') if ft.get('word') in ('moment', 'date') else v


def date(n, day=False):
    return (EPOCH + datetime.timedelta(minutes=n * (1440 if day else 1))).isoformat(' ', 'minutes')[:10 if day else 16]


def dated(v, ft):
    """the other way: a moment or a day as a person writes it"""
    if v is not None and ft['k'] == 'period':
        return {k: date(n) for k, n in v.items()}
    return date(v, ft['word'] == 'date') if v is not None and ft.get('word') in ('moment', 'date') else v


def things(ch, state):
    """{kind: {name: {field: value}}} with every date as a number"""
    if not isinstance(state, dict) or not all(isinstance(its, dict) and all(isinstance(r, dict) for r in its.values()) for its in state.values()):
        raise Unread('things are written as {"Kind": {"name": {"field": value}}}')
    fields = lambda T: ch.s.records[T]['fields'] if T in ch.s.records else {}
    return {T: {i: {f: timed(v, fields(T)[f]) if f in fields(T) else v for f, v in rec.items()} for i, rec in its.items()} for T, its in state.items()}


def outcome(ch, said, name):
    """what was expected, or what came: {'refused': [reasons] or True} or {'after', 'events'}"""
    if not isinstance(said, dict) or not said or set(said) - SAID or 'refused' in said and len(said) > 1 or not said.get('accepted', True) or 'refused' in said and not said['refused']:
        raise Unread(f'`{name}` is {{"accepted": true}}, {{"refused": true}}, {{"refused": "reason"}}, or {{"after": {{…}}, "events": […]}}')
    if 'refused' in said:
        why = said['refused']
        return {'refused': why if why is True else [why] if isinstance(why, str) else list(why)}
    return {'after': things(ch, said.get('after', {})), **({'events': sorted(said['events'])} if 'events' in said else {})}


def read(ch, case):
    """the case as a test, which plain calculation and an adapter can both take"""
    if not isinstance(case, dict) or set(case) - KEYS:
        raise Unread(f'a case has {", ".join(sorted(KEYS))}' + (f', and no {", ".join(sorted(set(case) - KEYS))}' if isinstance(case, dict) else ''))
    when = case.get('when')
    if not isinstance(when, dict) or not when.get('command'):
        raise Unread('`when` says what was done: {"command": "…", "inputs": {…}}')
    cmd, types = when['command'], ch.input_types.get(when['command'], {})
    if odd := set(case.get('settings', {})) - set(ch.s.settings):
        raise Unread(f'the spec has no setting {", ".join(sorted(odd))}')
    given = {**{T: {} for T in fuller.kinds(ch)}, **things(ch, case.get('given', {}))}
    whole = lambda T, rec: {**{f: None for f, ft in ch.s.records[T]['fields'].items() if ft.get('opt')}, **rec} if T in ch.s.records else rec
    return {'id': 'bug', 'about': case.get('says') or f'a bug in {low(cmd)}', 'given': {T: {i: whole(T, r) for i, r in its.items()} for T, its in given.items()},
            'now': minutes(case.get('now', 1440 * 20000 + 600)), 'actor': case.get('actor', '(nobody)'),
            'settings': {**{n: d['default'] for n, d in ch.s.settings.items()}, **case.get('settings', {})},
            'lists': case.get('lists', {}), 'functions': case.get('functions', {}),
            'when': {'command': cmd, 'inputs': {n: timed(v, types[n][0]) if n in types else v for n, v in when.get('inputs', {}).items()}}}


def start(ch, cmd):
    """a case of this command to fill in, that the spec lets through when one is soon found"""
    types, best = ch.input_types[cmd], None
    lists = World(ch.s, ch.input_types).lists
    for n in range(400):
        rnd = random.Random(n)
        t = {'id': 'start', 'about': '', 'given': {}, 'now': MONDAY, 'actor': 'ann', 'settings': {k: d['default'] for k, d in ch.s.settings.items()},
             'lists': {k: ['ann'] if rnd.random() < .5 else ['bob'] for k in lists}, 'functions': {}, 'when': {'command': cmd, 'inputs': {}}, 'then': {}}
        filler = fuller.Filler(ch, t, rnd)
        try:
            for f, d in ch.s.funcs.items():
                if d['how'] != 'means':
                    t['functions'][f] = filler.value(ch.s._ftype(d['body'].split()[:1], f))
            for name, (ft, _) in types.items():
                fresh = name == 'id' and ft['k'] == 'ref' and ft['T'] in filler.kinds
                filler.t['when']['inputs'][name] = {'ref': f'new-{low(ft["T"]).replace(" ", "-")}'} if fresh else (
                    {'start': MONDAY + 60, 'end': MONDAY + 120} if ft['k'] == 'period' and n % 2 else filler.value(ft))
        except ValueError:                                     # a thing that needs one of its own kind, without end
            continue
        full = {**filler.t, 'functions': t['functions']}
        try:
            fine = fuller.held(ch, shown.situation(ch, full)[1], types)
            free = fine and 'refused' not in shown.as_app(ch, full)
        except shown.CANNOT:
            continue
        best = full if fine and not best or free else best
        if free:
            break
    if not best:
        raise Unread(f'no small case of {cmd} was found: write one like the example in `fll bug --help --all`')
    for f in list(best['functions']):                          # only what this action asks for
        less = {**best, 'functions': {k: v for k, v in best['functions'].items() if k != f}}
        try:
            shown.as_app(ch, less)
            best = less
        except shown.CANNOT:
            pass
    keep = {k: best[k] for k in ('given', 'now', 'actor', 'lists', 'functions', 'when') if best[k]}
    keep['given'] = {T: its for T, its in best['given'].items() if its}
    keep['given'] = {T: {i: {f: dated(v, ch.s.records[T]['fields'][f]) for f, v in rec.items()} for i, rec in its.items()} for T, its in keep['given'].items()}
    keep['when'] = {'command': cmd, 'inputs': {n: dated(v, types[n][0]) for n, v in best['when']['inputs'].items()}}
    return {'says': 'what went wrong, in a sentence', **keep, 'now': date(best['now']),
            'expected': {'accepted': True}, 'got': {'refused': True}}


# ---------------------------------------------------------------- what comes out
class Cause:
    """one case, held next to the spec"""
    def __init__(self, text, case):
        self.spec, self.ch = fllc.check_text(text, keep=True, light=True)
        self.cmd = ((case.get('when') or {}) if isinstance(case, dict) else {}).get('command')
        self.t, self.breaks, self.loops = read(self.ch, case), [], []
        self.words, self.one, self.rules = {}, True, [r for r in self.spec.rules if r['cmd'] == self.cmd]
        self.expected = outcome(self.ch, case['expected'], 'expected') if 'expected' in case else None
        self.told = outcome(self.ch, case['got'], 'got') if 'got' in case else None
        if not self.expected:
            raise Unread('what was `expected`? Without that nobody can say what is wrong')
        self.typed_wrong()
        self.result = self.work_out() if self.cmd in self.spec.commands else None

    def typed_wrong(self):
        """a name that is nearly one of the spec is a slip of the pen, and not something that the spec never spoke of"""
        names = [(self.cmd, self.spec.commands)] + [(f, self.spec.records[T]['fields']) if T in self.spec.records else (T, self.spec.records)
                                                    for T, its in self.expected.get('after', {}).items() for rec in its.values() for f in rec]
        for name, there in names:
            if name not in there and 'Did you mean' in (said := meant(name, there)):
                raise Unread(f'the spec has no {name}{said}')

    def work_out(self):
        """what the spec says: {'refused'} or {'after': all that is there then, 'made', 'events'}"""
        try:
            c, P = shown.situation(self.ch, self.t)
            self.place = {(T, i): c.names[c.sort(T), i][1] for T, its in self.t['given'].items() for i in its if T in self.ch.s.records}
            r = self.reading = reference.Reading(self.ch.s, P, self.ch.input_types[self.cmd])
            got = shown.as_app(self.ch, {**self.t, 'then': {}})
            self.breaks = [i for i in self.spec.invariants if not r.run(i['text'], {}, 'cond')]
            self.loops = [T for T in self.ch.s.trees if any(r.inside(T, i, i) for i in range(len(P['state'][T])))]
        except (KeyError, *shown.CANNOT) as e:
            open_ = [f for f, d in self.spec.funcs.items() if d['how'] != 'means' and f not in self.t['functions']]
            if isinstance(e, KeyError) and e.args and e.args[0] in open_:
                raise Unread(f'the spec does not say how “{e.args[0]}” is worked out: say in `functions` what it was, such as {{"{e.args[0]}": …}}') from None
            raise Unread(f'the case cannot be worked out: {e}') from None
        if 'refused' in got:
            return {'refused': got['refused']}
        names = World(self.ch.s, self.ch.input_types).events(P)
        sent = [m[1] for n in names for m in [re.match(r'(\S+)(?: \((\d+) times\))?$', n)] for _ in range(int(m[2] or 1))]
        return {'after': got['state'], 'made': [i for its in got['state'].values() for i in its if i.startswith('made ')], 'events': sorted(sent)}

    def ask(self, command):
        """what the app itself does with it"""
        adapter = play.Adapter(command)
        try:
            if self.cmd not in adapter.hello['commands']:
                raise Unread(f'the adapter does not know the action {self.cmd}')
            self.hear(adapter, adapter.ask({'play': {k: self.t[k] for k in play.SHOWN if k in self.t}}))
        finally:
            adapter.close()

    def hear(self, adapter, answer):
        """the answer of the app, in the words of the case"""
        self.words, self.one = adapter.words, adapter.hello['reasons'] == 'one'
        if 'cannot' in answer:
            raise Unread(f'the app cannot be put in this situation: {answer["cannot"]}')
        if why := answer.get('crashed') or answer.get('wrong'):
            self.told = {'broke': why}
            return
        if 'refused' not in answer and 'state' not in answer:
            raise play.Broken(f'an answer has a state, a refusal, cannot, wrong or crashed: {json.dumps(answer)[:200]}')
        same = play.differences(self.t['given'], {}, answer.get('state', self.t['given']), {})[0]
        if 'refused' in answer:
            self.told = {'refused': answer['refused'], 'whole': True, **({'left': same} if same else {})}
            return
        names = {}
        if self.result and self.result.get('made'):            # what the app called the things that the spec gives no name
            then = {'after': self.result['after'], 'new': self.result['made']}
            names = {app: ours for ours, app in next(play.which(self.t['given'], then, answer['state'])).items()}
        state = {T: its if play.unseen(its) else {names.get(i, i): play.renamed(rec, names) for i, rec in its.items()} for T, its in answer['state'].items()}
        sent = answer.get('events', [])
        self.told = {'after': state, 'whole': True, **({} if play.unseen(sent) else {'events': sorted(e['event'] for e in sent)})}

    # ------------------------------------------------------------ where it differs
    def means(self, why):
        """the reasons of the spec that a refusal stands for: the app may have words of its own"""
        own = {r['reason'] for r in self.rules if r['kind'] == 'reject'} | {'forbidden'}
        return {m for w in why for m in self.words.get(w, [w])} & own if why is not True else set()

    def said(self):
        """the words with which the app itself refuses"""
        return self.told['refused'] if self.told and self.told.get('whole') and 'refused' in self.told else []

    def unlike(self, claim):
        """[(what, kind, name, field, the value of the spec, the value of the claim)] for what somebody says that comes out, or expected"""
        if self.result is None:
            return [('command', None, None, None, None, None)]
        ours, refused = self.result.get('refused'), claim.get('refused')
        if ours and self.one:
            ours = self.spec.first(ours)[0]                    # with an order in the spec only the first one is right
        if 'broke' in claim:
            return [('broke', None, None, None, ours, claim['broke'])]
        if refused and claim.get('left'):
            return [('left', None, None, None, None, claim['left'][0])]
        if ours or refused:
            if bool(ours) != bool(refused):
                return [('refused' if refused else 'accepted', None, None, None, ours, refused)]
            # each reason that is named must be one of the spec. A word that means nothing there is wrong when the app itself says it, and may be a person's own way to tell it
            each = [self.means([w]) for w in refused] if refused is not True else []
            fine = all(m & set(ours) if m or claim.get('whole') or w in self.said() else True for w, m in zip(refused if each else [], each))
            if claim is self.told and fine and not self.one:   # an app that gives all its reasons gives at least those that were expected
                fine = self.means(self.expected.get('refused') or []) & set(ours) <= set().union(*each)
            return [] if fine else [('reason', None, None, None, ours, refused)]
        out = []
        for T, its in claim['after'].items():
            if play.unseen(its):
                continue
            here = self.result['after'].get(T, {})
            for i, rec in its.items():
                made = [r for n, r in here.items() if n not in self.t['given'].get(T, {})]
                if i == NEW:
                    if not any(all(play.same(r.get(f), v) for f, v in rec.items()) for r in made):
                        out.append(('made', T, i, None, made or None, rec))
                elif i not in here:
                    out.append(('made', T, i, None, None, rec))
                else:
                    out += [('field', T, i, f, here[i].get(f), v) for f, v in rec.items() if not play.unseen(v) and not play.same(here[i].get(f), v)]
            if claim.get('whole'):
                out += [('gone' if i in self.t['given'].get(T, {}) else 'not made', T, i, None, rec, None) for i, rec in here.items() if i not in its]
        if 'events' in claim and claim['events'] != self.result['events']:
            out.append(('events', None, None, None, self.result['events'], claim['events']))
        return out

    # ------------------------------------------------------------ which rules decide it
    def holds(self, r):
        """does this rule count in this case?"""
        when = r['cond'] if r['kind'] == 'reject' else (fllc.split_when(r['body']) or ['yes = yes'])[0]
        try:
            return self.reading.run(when, {}, 'cond')
        except (KeyError, *shown.CANNOT):
            return True

    def sets(self, r, T, i, f):
        """does this rule give this field of this thing a value, or make it? 'yes', 'may' (when it is one of those the rule is about), or None"""
        there = i in self.t['given'].get(T, {})

        def one(e, each=False):
            if e[0] == 'forevery':
                return one(e[4], True)
            if e[0] == 'create':
                return 'yes' if e[1] == T and not there else None
            if e[0] != 'becomes' or e[1][-1] != f or not there:
                return None
            if each:
                return 'may' if e[1][-1] == f else None
            try:
                t, at = self.reading.run('.'.join(e[1][:-1]), {}, 'term')
            except (KeyError, *shown.CANNOT):
                return None
            return 'yes' if t.get('T') == T and at == self.place[T, i] else None
        if r['kind'] != 'does' or f not in (None, *self.spec.records.get(T, {'fields': {}})['fields']):
            return None
        return next(filter(None, map(one, reader.effects(r['then'])[1])), None)

    def sends(self, r, names):
        def one(e):
            return e[0] == 'emits' and e[1] in names or e[0] == 'forevery' and one(e[4])
        return r['kind'] == 'does' and any(map(one, reader.effects(r['then'])[1]))

    def decide(self, d):
        """('says', rules) when these rules make it come out so; ('near', rules) when they speak of it, and not in this case; ('silent', [])"""
        what, T, i, f, ours, claim = d
        reject = [r for r in self.rules if r['kind'] == 'reject']
        if what == 'command':
            return 'silent', []
        if ours and what in ('accepted', 'reason', 'broke'):
            return 'says', [r for r in reject if r['reason'] in ours and self.holds(r)]
        if what == 'refused':
            near = [r for r in reject if r['reason'] in self.means(claim)]
        elif what == 'events':
            near = [r for r in self.rules if self.sends(r, set(ours) ^ set(claim) or set(ours))]
        elif what in ('field', 'made', 'not made'):
            how = {r['id']: self.sets(r, T, i, f) for r in self.rules}
            near = [r for r in self.rules if how[r['id']]]
            moved = what != 'field' or not play.same(ours, self.t['given'].get(T, {}).get(i, {}).get(f))
            now = [r for r in near if self.holds(r) and (moved or how[r['id']] == 'yes')]
            return ('says', now) if now else ('near', near) if near else ('silent', [])
        else:
            return 'silent', []
        now = [r for r in near if self.holds(r)] if what != 'refused' else []
        return ('says', now) if now else ('near', near) if near else ('silent', [])

    def sort(self):
        """(which of the five it is, what the app does otherwise, what was expected otherwise)"""
        if self.result is None:
            return 'unsaid', [], self.unlike(self.expected)
        app = self.unlike(self.told) if self.told else []
        want = self.unlike(self.expected)
        if self.breaks or self.loops:
            return 'earlier', app, want
        if app and not (want and self.agree()):
            return 'app', app, want
        if want:
            return 'spec' if any(self.decide(d)[0] != 'silent' for d in want) else 'unsaid', app, want
        return 'right', app, want

    def agree(self):
        """does the app do what was expected, as far as that was said?"""
        a, e = self.told, self.expected
        if 'broke' in a or bool(a.get('refused')) != bool(e.get('refused')):
            return False
        if e.get('refused'):
            wanted, words = self.means(e['refused']), (e['refused'], a['refused'])
            return not wanted or True in words or bool(set(words[0]) & set(words[1]) or wanted & self.means(words[1]))
        has = lambda T, i, rec: any(all(play.same(r.get(f), v) for f, v in rec.items()) for n, r in a['after'].get(T, {}).items()
                                    if n == i or i == NEW and n not in self.t['given'].get(T, {}))
        return all(has(T, i, rec) for T, its in e['after'].items() for i, rec in its.items()) and ('events' not in e or e['events'] == a.get('events'))

    def test(self):
        """the case as a test that `fll play` takes, with what must come out"""
        t = {**self.t, 'id': f'{self.cmd}-bug'}
        if 'refused' in self.result:
            return {**t, 'then': refused(self.spec, self.result['refused'])}
        after = {}
        for T, its in self.result['after'].items():
            for i, rec in its.items():
                was = t['given'].get(T, {}).get(i)
                if new := {f: v for f, v in rec.items() if was is None or not play.same(v, was.get(f))}:
                    after.setdefault(T, {})[i] = new
        return {**t, 'then': {'accepted': True, 'after': after, **({'new': self.result['made']} if self.result['made'] else {})}}
