#!/usr/bin/env python3
"""Builds the tutorial game (docs/game/index.html): seven levels on the space station of examples/docking.fll.

The story and the questions are written here; every verdict is computed here by fllc, never typed by hand:
- a ship's verdict = examples.outcome() of its situation on the level's spec;
- "Run the checker" = fllc's findings on every combination of lines a player can choose, plus the approved examples.
`expect` says what a level needs to teach. The build stops when fllc disagrees, so the game cannot go stale."""
import itertools, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'checker'))
import examples as X, increments as I, fllc

PATH = os.path.join(ROOT, 'examples', 'docking.fll')
SPEC = open(PATH).read()
INC = I.load(os.path.join(ROOT, 'examples', 'docking.DOCK-7.fli'))
DOCKS = {'A': 100, 'B': 200}
DAY = 1440 * 20000

# ---------------------------------------------------------------- the spec, line by line
RULE_ID = r'[A-Z]\d+'

def lines(text):
    """id -> its one-line text, for rules and invariants. A rule reads as in the spec (`requires … else too_long [R1]`);
    an invariant is shown the same way, its id and rank at the end."""
    out = {}
    for name, _, its in I.Doc(text).sections:
        for it in its:
            if it['key'] and re.fullmatch(RULE_ID, it['key']):
                t = re.sub(r'\s+', ' ', ' '.join(I.strip_comment(l).strip() for l in it['lines']))
                m = re.match(r'(\w+) (\w+) (.*)$', t) if name == 'invariants' else None
                out[it['key']] = f'{m[3]} [{m[1]}{"" if m[2] == "functional" else " " + m[2]}]' if m else t
    return out

def keep(ids, text=SPEC):
    """the spec with only these rules and invariants (the commands and everything else stay)"""
    doc = I.Doc(text)
    for k in [it['key'] for _, _, its in doc.sections for it in its if it['key'] and re.fullmatch(RULE_ID, it['key'])]:
        if k not in ids:
            I._apply_op(doc, I.Op('retire', target=k))
    return doc.text()

def drop(ids, text=SPEC):
    return keep(set(lines(text)) - set(ids), text)

def swap(rid, new, text=SPEC):
    """the spec with one rule written otherwise"""
    doc = I.Doc(text)
    _, _, it = doc.find(rid)
    tail = [l for l in it['lines'][1:] if not l.strip()]
    it['lines'] = [' ' * it['indent'] + new] + tail
    return doc.text()

def cmd_of(text=SPEC):
    """id -> the command it stands under; an invariant holds always"""
    out = {r['id']: r['cmd'] for r in fllc.Spec(text).rules}
    return out

def errors(text):
    _, fs = I.check_text_raw(text, PATH)
    return sum(1 for f in fs if f[0] == 'ok'), [{'code': c, 'msg': re.sub(r': counterexample.*', '', m)}
                                               for lv, c, m in sorted(fs) if lv == 'error']

# ---------------------------------------------------------------- one situation, judged by fllc
def slot(a, b):
    return [DAY + round(a * 60), DAY + round(b * 60)]

def verdict(text, req, stays=()):
    """the reasons the spec gives; [] = accepted. stays: [{ship, dock, slot, status}]"""
    move = req.get('cmd') == 'move'
    names = list(DOCKS)
    ships = [s['ship'] for s in stays] + ([] if move else [req['ship']])
    el = lambda T, i: {'el': T, 'i': i}
    st = [{'exists': True, 'dock': el('Dock', names.index(s['dock'])), 'ship': el('Ship', i),
           'slot.start': slot(*s['slot'])[0], 'slot.end': slot(*s['slot'])[1],
           'status': {'enum': s.get('status', 'docked')}} for i, s in enumerate(stays)]
    if not move:
        st.append(dict(exists=False, dock=el('Dock', 0), ship=el('Ship', 0), status={'enum': 'left'},
                       **{'slot.start': 0, 'slot.end': 0}))
    P = {'cmd': 'move' if move else 'land', 'state': {
            'Dock': [{'exists': True, 'length': DOCKS[n]} for n in names],
            'Ship': [{'exists': True, 'length': s['length'], 'cargo': {'enum': s['cargo']}} for s in ships],
            'Stay': st},
         'inputs': {'stay': el('Stay', 0), 'dock': el('Dock', names.index(req['dock']))} if move else
                   {'id': el('Stay', len(stays)), 'dock': el('Dock', names.index(req['dock'])),
                    'ship': el('Ship', len(ships) - 1), 'slot': slot(*req['slot'])},
         'sizes': {'Dock': 2, 'Ship': len(ships), 'Stay': len(st), 'Person': 1, 'Text': 1},
         'now': DAY, 'actor': el('Person', 0), 'lists': {}, 'opaque': {}}
    ch = X.concrete(text, P)                        # the reasons part of examples.outcome (no after-state needed here)
    d, reasons = ch.cmd_data[P['cmd']], set()
    pins, _ = X.pin_constraints(ch, P)
    for r, c, _ in d['rejects']:
        holds = X.entails(ch.base() + pins + d['sides'], c)
        assert holds is not None, f'fllc cannot decide {r["id"]} for {req}'
        if holds:
            reasons.add(r['reason'])
    return sorted(reasons)

def why(text, cmd):
    """reason -> rule id, for one command"""
    return {r['reason']: r['id'] for r in fllc.Spec(text).rules if r['cmd'] == cmd and r['kind'] == 'reject' and not r.get('tmpl')}

def judge(level, ids, reqs, text=SPEC, board=()):
    """the ships of a level, with fllc's verdict and the stays that lie there when each one asks"""
    spec, stays, out = keep(ids, text), [dict(s) for s in board], []
    for q in reqs:
        q = dict(q)
        q['stays'] = [dict(s) for s in stays]
        if q.get('depart'):
            next(s for s in stays if s['ship']['name'] == q['depart'])['status'] = 'left'
        else:
            got = [why(spec, 'land')[r] for r in verdict(spec, q, stays)]
            assert sorted(got) == sorted(q['expect']), f"{level}: {q['ship']['name']} expects {q['expect']}, fllc says {got}"
            q['rules'] = sorted(got)
            del q['expect']
            if not got and level == 'l3':
                stays.append({'ship': q['ship'], 'dock': q['dock'], 'slot': q['slot'], 'status': 'docked'})
        out.append(q)
    return out

def ship(name, length, cargo):
    return {'name': name, 'length': length, 'cargo': cargo}

def ask(name, length, cargo, dock, a, b, expect, say, tip):
    return {'ship': ship(name, length, cargo), 'dock': dock, 'slot': [a, b], 'expect': expect, 'say': say, 'tip': tip}

# ---------------------------------------------------------------- plain words
PLAIN = {
    'R1': 'The ship is not longer than the dock.',
    'R2': 'No ship with explosives.',
    'R3': 'The dock is free: no docked ship has it during any part of that time.',
    'R4': 'The ship arrives at 06:00 or later, except where law M1 applies.',
    'R6': 'A ship that is let in gets a stay: this dock, this ship, this time, and it counts as docked.',
    'M1': 'By law, a ship with medicine gets in: the medics are called.',
    'L2': 'When a ship departs, its stay is no longer docked. It has left.',
    'V1': 'The ship is not longer than the new dock.',
    'V2': 'The new dock is free: no other docked ship has it at the same time.',
    'V3': 'The ship is still docked.',
    'V4': 'A moved ship lies at the new dock.',
    'V5': 'No ship with explosives.',
    'I1': 'Two docked ships never share a dock at the same time.',
    'I2': 'A docked ship always fits its dock.',
    'I3': 'A docked ship never carries explosives.',
}
R4_PLAIN = 'requires minute(slot.start) ≥ open_from else closed [R4 business]'      # the opening hours before law M1
OTHER = {R4_PLAIN: 'The ship arrives at 06:00 or later, when the station is open.'}  # a rule written otherwise
# the commands, as the spec writes them, and what each is for
HEADS = {'land': 'A ship asks to land. The dock and the ship must exist.', 'move': 'A docked ship asks for another dock.',
         'depart': 'A ship leaves.', 'always': 'The promises of the station.'}

def heads():
    out = {'always': ['always true', HEADS['always']]}
    for it in I.Doc(SPEC).section('commands')[2]:
        if it['key'] in HEADS:
            out[it['key']] = [I.strip_comment(it['lines'][0]).strip(), HEADS[it['key']]]
    return out

CMD = cmd_of()

def rule(i, text, plain=None):
    """one line a player sees: the rule as the spec writes it, plain words, and the command it stands under"""
    return {'id': i, 'text': text, 'plain': plain if plain is not None else OTHER.get(text, PLAIN.get(i, '')),
            'cmd': CMD.get(i, 'move' if i == 'V5' else 'always')}

def show(ids, text=SPEC, plain=PLAIN):
    ls = lines(text)
    return [rule(i, ls[i]) for i in ids]

# ---------------------------------------------------------------- choices: every combination, run through fllc
def combos(ids, apply, tests):
    """{'R1+V1': {proved, errors, tests, blocked}} for every subset of ids"""
    out = {}
    for k in range(len(ids) + 1):
        for c in itertools.combinations(ids, k):
            try:
                text = apply(c)
            except I.IncError as e:
                out['+'.join(c)] = {'blocked': str(e)}
                continue
            out['+'.join(c)] = report(text, tests)
    return out

def report(text, tests):
    p, e = errors(text)
    return {'proved': p, 'errors': e,
            'tests': [{'say': t['say'], 'want': t['want'], 'got': verdict(text, t['req'], t.get('stays', []))} for t in tests]}

def clean(r):
    return not r.get('blocked') and not r['errors'] and all(t['got'] == t['want'] for t in r['tests'])

def test(say, want, length, cargo, dock, a, b, stays=()):
    return {'say': say, 'want': want, 'req': {'ship': ship('x', length, cargo), 'dock': dock, 'slot': [a, b]}, 'stays': list(stays)}

# ---------------------------------------------------------------- the levels
def build():
    lv = []
    # 1 ------------------------------------------------------------
    lv.append({'id': 'l1', 'title': 'Read a rule', 'idea': 'What a command requires',
        'intro': 'You run the docking desk of a space station. Ships ask to land, and the spec decides. The line says what a ship needs. Tap it if this ship breaks it. Tap nothing if the ship may land.',
        'learn': 'A command must meet every “requires” line. What no line asks for is free.',
        'steps': [{'kind': 'judge', 'show': show(['R1']), 'asks': judge('l1', {'R1', 'R6'}, [
            ask('Marigold', 80, 'food', 'A', 10, 12, [], 'Fresh tomatoes for the canteen.', 'It is 80 m and dock A is 100 m. 80 ≤ 100, so it has what it needs.'),
            ask('Big Bertha', 140, 'food', 'A', 10, 12, ['R1'], 'We will squeeze in, promise.', 'It is 140 m and dock A is only 100 m. 140 is not ≤ 100, so the ship is turned away, with the reason after “else”.'),
            ask('Exacto', 100, 'passengers', 'A', 10, 12, [], 'We measured twice.', 'The sign ≤ means at most. Exactly 100 m is fine.'),
            ask('Boomtown', 60, 'explosives', 'A', 10, 12, [], 'Do not mind the ticking.', 'It looks dangerous, but no rule mentions cargo yet. What a spec does not say is free. That is why the next level has more rules.')])}]})
    # 2 ------------------------------------------------------------
    lv.append({'id': 'l2', 'title': 'Give every reason', 'idea': 'All reasons at once',
        'intro': 'The station added two rules. “Refuses” is the opposite of “requires”: it names what is not welcome. Rules have no order, and a rejected ship hears every reason. Tap all the lines this ship breaks.',
        'learn': 'Rules have no order. Every rule that is broken is reported.',
        'steps': [{'kind': 'judge', 'show': show(['R1', 'R2', 'R4'], swap('R4', R4_PLAIN)),
            'asks': judge('l2', {'R1', 'R2', 'R4', 'R6'}, [
            ask('Early Bird', 70, 'food', 'A', 5.5, 7, ['R4'], 'Breakfast is on board.', 'It arrives at 05:30 and the station opens at 06:00. The other two lines are fine.'),
            ask('Kaboom Deluxe', 150, 'explosives', 'A', 10, 12, ['R1', 'R2'], 'Only one small thing wrong with us.', 'Two lines are broken: 150 m is longer than 100 m, and the cargo is explosives. The captain hears both.'),
            ask('Sunrise Express', 100, 'passengers', 'A', 6, 8, [], 'Right on time.', 'It arrives at 06:00 sharp, which is not before 06:00. And 100 m fits in 100 m.'),
            ask('Midnight Mistake', 180, 'explosives', 'A', 2, 3, ['R1', 'R2', 'R4'], 'What could go wrong?', 'Everything. All three lines are broken, so there are three reasons.')],
            swap('R4', R4_PLAIN))}]})
    # 3 ------------------------------------------------------------
    lv.append({'id': 'l3', 'title': 'Watch what changes', 'idea': 'Effects',
        'intro': 'A “then” line says what changes after a ship is let in. The station remembers it, and other rules can look at it. Watch the dock board.',
        'learn': 'A “then” line changes what the station knows. What it does not mention stays the same.',
        'steps': [{'kind': 'judge', 'board': True, 'show': show(['R1', 'R3', 'R6', 'L2']), 'asks': judge('l3', {'R1', 'R3', 'R6', 'L1', 'L2'}, [
            ask('Marigold', 80, 'food', 'A', 10, 12, [], 'More tomatoes.', 'It meets every line, so R6 creates a stay: Marigold at dock A from 10:00 to 12:00, status docked.'),
            ask('Copycat', 60, 'passengers', 'A', 11, 13, ['R3'], 'That dock looks nice.', 'Marigold is docked at A until 12:00, and 11:00 to 13:00 overlaps that.'),
            ask('Patience', 90, 'food', 'A', 12, 14, [], 'We can wait.', 'Marigold’s stay ends at 12:00 and Patience starts at 12:00. They touch but do not overlap.'),
            {'depart': 'Marigold', 'dock': 'A', 'say': 'Out of tomatoes. Leaving early!', 'tip': 'L2 sets the status of Marigold’s stay to left. The stay still exists, but it is no longer docked.'},
            ask('Copycat', 60, 'passengers', 'A', 10, 12, [], 'Now can we?', 'R3 only looks at docked stays. Marigold’s stay has left, so the dock is free again.')])}]})
    # 4 ------------------------------------------------------------
    first = {'ship': ship('Marigold', 80, 'food'), 'dock': 'A', 'slot': [10, 12], 'status': 'docked'}
    gap = drop(['R3'])
    grid = {}
    for d in DOCKS:
        for h in range(6, 17):
            r = verdict(gap, {'ship': ship('Trouble', 60, 'food'), 'dock': d, 'slot': [h, h + 2]}, [first])
            assert r == []
            real = verdict(SPEC, {'ship': ship('Trouble', 60, 'food'), 'dock': d, 'slot': [h, h + 2]}, [first])
            grid[f'{d}{h}'] = real == ['dock_taken']                 # with R3 back, exactly these are refused
    holes = {
        'start': 'requires no docked Stay s: s has same dock and s.slot.start = slot.start else dock_taken [R3 integrity]',
        'overlap': lines(SPEC)['R3'],
        'any': 'requires no docked Stay s: s has same dock else dock_taken [R3 integrity]'}
    tests = [test('A ship asks for dock A from 11:00 to 13:00', ['dock_taken'], 60, 'food', 'A', 11, 13, [first]),
             test('A ship asks for dock A from 12:00 to 14:00', [], 60, 'food', 'A', 12, 14, [first])]
    res = {k: report(swap('R3', t), tests) for k, t in holes.items()}
    assert [k for k in res if clean(res[k])] == ['overlap'] and res['start']['errors'] and not res['any']['errors']
    lv.append({'id': 'l4', 'title': 'Find the hole', 'idea': 'Invariants',
        'intro': 'Someone deleted a rule. The spec still makes a promise, called an invariant: something that must always be true. Can you break it?',
        'learn': 'An invariant must always hold. The checker proves it for every possible ship, and examples check that good ships still get in.',
        'steps': [
            {'kind': 'crash', 'board': True, 'show': show(['R1', 'R6', 'I1']), 'stay': first, 'ship': ship('Trouble', 60, 'food'),
             'ask': 'Marigold is at dock A from 10:00 to 12:00. Pick a dock and a time for Trouble (2 hours), so that they crash.', 'grid': grid},
            {'kind': 'pick', 'board': True, 'show': show(['R1', 'R6', 'I1']), 'stay': first, 'ask': 'Which rule closes the hole? Pick one and run the checker.',
             'options': [
                {'key': 'start', 'cmd': 'land', 'text': holes['start'], 'plain': 'No docked ship at that dock starts at the same time.', 'result': res['start'],
                 'tip': 'Not enough. A ship that arrives at 11:00 starts at another time, so the rule lets it in and the ships still crash.'},
                {'key': 'overlap', 'cmd': 'land', 'text': holes['overlap'], 'plain': PLAIN['R3'], 'result': res['overlap'],
                 'tip': 'That is the rule. The promise is now proved for every ship, dock and time, not just the ones you tried.'},
                {'key': 'any', 'cmd': 'land', 'text': holes['any'], 'plain': 'No docked ship has that dock, at any time.', 'result': res['any'],
                 'tip': 'Too strict. The promise is safe, but a ship that comes after Marigold leaves is turned away too. The proof cannot see that. The example can.'}]}]})
    # 5 ------------------------------------------------------------
    before = swap('R4', R4_PLAIN)
    med = [test('Medicine arrives at 03:00', [], 90, 'medicine', 'A', 3, 5),
           test('Food arrives at 03:00', ['closed'], 90, 'food', 'A', 3, 5)]
    opts = {'unless': SPEC, 'retire': drop(['R4']), 'low': swap('M1', lines(SPEC)['M1'].replace('mandatory', 'technical'))}
    res5 = {k: report(t, med) for k, t in opts.items()}
    assert [k for k in res5 if clean(res5[k])] == ['unless'] and res5['low']['errors'][0]['code'] == 'U3'
    assert verdict(before, med[0]['req']) == ['closed']
    lv.append({'id': 'l5', 'title': 'Let the law win', 'idea': 'Ranks and exceptions',
        'intro': 'It is 03:00 and a medicine ship is turned away: closed. But by law medicine must get in. Every rule has a rank, and a law outranks an opening hour.',
        'learn': 'An exception is written down with “unless”, and it may only point to a rule of the same or a higher rank.',
        'steps': [
            {'kind': 'pick', 'ranks': True, 'show': show(['R4', 'M1'], before), 'scene': {'ship': ship('Aspirina', 90, 'medicine'), 'dock': 'A', 'slot': [3, 5]},
             'ask': 'How do you let medicine in at night?',
             'options': [
                {'key': 'retire', 'text': 'retire R4', 'plain': 'Delete the opening hours.', 'result': res5['retire'],
                 'tip': 'Medicine gets in, but so does everybody else at 03:00. The food example catches it.'},
                {'key': 'unless', 'cmd': 'land', 'text': lines(SPEC)['R4'], 'plain': PLAIN['R4'], 'result': res5['unless'],
                 'tip': 'One named exception. A higher rank (mandatory) limits a lower one (business), and everyone can see it in the rule itself.'},
                {'key': 'low', 'cmd': 'land', 'text': lines(opts['low'])['M1'], 'plain': 'Add “unless M1” to R4, and make M1 a technical rule so it is easy to change.', 'result': res5['low'],
                 'tip': 'A technical rule is the lowest rank. It may not switch off a business rule, so the checker refuses.'}]},
            {'kind': 'judge', 'ranks': True, 'show': show(['R1', 'R2', 'R4', 'M1']), 'asks': judge('l5', {'R1', 'R2', 'R4', 'R6', 'M1'}, [
                ask('Aspirina', 90, 'medicine', 'A', 3, 5, [], 'Bandages and cough syrup.', 'It is before 06:00, but M1 applies, so R4 steps aside.'),
                ask('Night Snack', 90, 'food', 'A', 3, 5, ['R4'], 'Pizza is medicine too, right?', 'M1 is only about medicine. For food, R4 still asks for 06:00 or later.'),
                ask('Jumbo Pharma', 160, 'medicine', 'A', 3, 5, ['R1'], 'The biggest pharmacy in space.', 'The exception is only in R4. A ship of 160 m still does not fit in 100 m.')])}]})
    # 6 ------------------------------------------------------------
    V = lines(SPEC)
    V5 = 'refuses stay.ship.cargo is explosives as explosives [V5 mandatory]'
    base6 = drop(['V1', 'V2'])
    _, e6 = errors(base6)
    broken = sorted({m.group(1) for e in e6 if (m := re.match(r'(I\d) can be broken by move', e['msg']))})
    assert broken == ['I1', 'I2'], e6
    def with6(c):
        t = drop([i for i in ('V1', 'V2') if i not in c])
        return I.apply(t, I.Increment('increment V5\n  add rule to move: ' + V5))[0] if 'V5' in c else t
    assert 'V5' in lines(with6(('V5',)))
    r6 = combos(['V1', 'V2', 'V5'], with6, [])
    assert [k for k in r6 if clean(r6[k])] == ['V1+V2', 'V1+V2+V5']
    lv.append({'id': 'l6', 'title': 'Prove every command', 'idea': 'Proof',
        'intro': 'A new command: move a docked ship to another dock. The rules for landing do not apply to it. The promises do, because they hold for every command.',
        'learn': 'Every command must keep every promise. The checker tries them all, so you do not have to.',
        'steps': [
            {'kind': 'predict', 'show': show(['V3', 'V4']), 'ask': 'With only these two rules, which promises can “move” break? Tap them.',
             'options': show(['I1', 'I2', 'I3']), 'answer': broken,
             'tips': {'I1': 'A ship can move to a dock that is taken.', 'I2': 'A long ship can move from dock B (200 m) to dock A (100 m).',
                      'I3': 'I3 is safe. Moving does not change the cargo, and no ship with explosives could land in the first place.'}},
            {'kind': 'build', 'show': show(['V3', 'V4', 'I1', 'I2', 'I3']), 'ask': 'Add only the rules that “move” needs. Then run the checker.',
             'options': [rule('V5', V5), rule('V1', V['V1']), rule('V2', V['V2'])],
             'results': r6, 'best': 'V1+V2',
             'extra': 'Everything is proved, but V5 is one rule too many. I3 was already safe without it. A spec is as short as the proof allows: take V5 out.',
             'tip': 'Two rules, and every promise is proved for every command.'}]})
    # 7 ------------------------------------------------------------
    sets = {o.target: o for o in INC.changes}
    text_of = {l.split()[1].split('.')[0]: l.strip() for l in open(INC.path).read().split('\n')[1:] if l.strip()}
    assert set(sets) == {'R1', 'V1', 'I2'} and INC.base == I.spec_hash(SPEC), (list(sets), INC.base, I.spec_hash(SPEC))
    body = dict({k: v for k, v in text_of.items()}, retire='retire R1')
    def with7(c):
        if not c:
            return SPEC
        return I.apply(SPEC, I.Increment(f'increment DOCK-7\n' + '\n'.join('  ' + body[k] for k in c)))[0]
    long = {'ship': ship('Limo', 110, 'passengers'), 'dock': 'B', 'slot': [10, 12], 'status': 'docked'}
    t7 = [test('A ship of 110 m lands at dock A (100 m)', [], 110, 'food', 'A', 10, 12),
          {'say': 'A docked ship of 110 m moves to dock A', 'want': [], 'req': {'cmd': 'move', 'dock': 'A'}, 'stays': [long]},
          test('A ship of 111 m asks for dock A', ['too_long'], 111, 'food', 'A', 10, 12)]
    r7 = combos(['R1', 'V1', 'I2', 'retire'], with7, t7)
    assert [k for k in r7 if clean(r7[k])] == ['R1+V1+I2'], [k for k in r7 if clean(r7[k])]
    final = with7(('R1', 'V1', 'I2'))
    lv.append({'id': 'l7', 'title': 'Change it with a story', 'idea': 'Increments',
        'intro': 'The station grows, and so does the spec. A user story carries an increment: a small, exact change to the spec. The checker proves that nothing else breaks.',
        'learn': 'A story changes the spec through an increment. Old promises are proved again before any code is built.',
        'steps': [{'kind': 'build', 'increment': True, 'show': show(['R1', 'V1', 'I2']) , 'story': INC.story,
            'ask': 'Pick the lines that belong in the increment for this story. Then run the checker.',
            'options': [{'id': 'R1', 'text': body['R1'], 'plain': 'Landing: allow 10 metres extra.'},
                        {'id': 'retire', 'text': body['retire'], 'plain': 'Landing: drop the length rule.'},
                        {'id': 'V1', 'text': body['V1'], 'plain': 'Moving: allow 10 metres extra.'},
                        {'id': 'I2', 'text': body['I2'], 'plain': 'The promise: a docked ship sticks out 10 metres at most.'}],
            'order': ['R1', 'V1', 'I2', 'retire'], 'results': r7, 'best': 'R1+V1+I2',
            'tip': 'Three lines, one story. Both commands and the promise now agree, and every other promise still holds.'}]})
    for s in [s for l in lv for s in l['steps'] if s['kind'] == 'build']:
        s.setdefault('order', ['V1', 'V2', 'V5'])
    p, e = errors(final)
    assert not e
    return {'levels': lv, 'docks': DOCKS, 'heads': heads(), 'inc': open(INC.path).read().rstrip(), 'proved': errors(SPEC)[0], 'provedAfter': p}

def main():
    data = build()
    tpl = open(os.path.join(ROOT, 'site', 'game.html')).read()
    assert '/*DATA*/null' in tpl
    out = os.path.join(ROOT, 'docs', 'game', 'index.html')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w').write(tpl.replace('/*DATA*/null', json.dumps(data, ensure_ascii=False).replace('</', '<\\/')))
    asks = sum(len(s.get('asks', [])) for l in data['levels'] for s in l['steps'])
    print(f'wrote {os.path.relpath(out, ROOT)} ({len(data["levels"])} levels, {asks} ships and events, all judged by fllc)')

if __name__ == '__main__':
    main()
