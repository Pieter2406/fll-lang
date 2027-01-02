#!/usr/bin/env python3
"""Tests of gaps.py: does it show what a story forgot? (half a minute)

  python3 test_gaps.py spec.fll [command]   leaves out every rule once, as if its command were a new story that forgot it, and says
                                            whether what gaps.py shows tells it: another example, another word after "also allowed"
"""
import json, multiprocessing, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, gaps
from overlooked import looks, telling, worlds

HERE = os.path.dirname(os.path.abspath(__file__))
OLD = '''context Shelf

glossary
  Admin is a Person: someone listed in setting admins.
    p is an Admin means p in admins
  Member is a Person: someone who is not an Admin.
    p is a Member means not (p in admins)

  Shelf: a place with a number of things on it.
    count count, open yes/no

  Note: something a Person wrote about a Shelf.
    shelf Shelf fixed, writer Person fixed, status sent | read | gone, label red | blue | white

settings
  admins [ann], most 40

commands
  add_shelf(new Shelf id) by Admin
    then create Shelf id with count = 0, open = yes  [A1]

  count_shelf(known shelf, count) by Member, Admin
    then shelf.count becomes count  [A2]

  write(new Note id, known shelf) by Member, Admin
    requires shelf.open else closed  [A3]
    then create Note id with shelf, writer = actor, status sent, label white  [A4]

  read(known note) by Member, Admin
    requires note.status is sent else not_sent  [A5]
    then note.status becomes read  [A6]
'''
FAILED = []


def check(name, ok, more=''):
    print(f'{"ok    " if ok else "FAILED"}  {name}' + (f'\n        {more}' if not ok else ''))
    if not ok:
        FAILED.append(name)


def also_of(c):
    return [a['what'] for a in c['also']]


def look(new, old=OLD):
    g = gaps.Gaps(old, new)
    cases = g.cases()
    return {c['command']: c for c in g.each}, cases, g


def look_each(new, old=OLD):
    """what each command does by itself, as look() has it: without playing the cases of two and three commands"""
    g = gaps.GAPS = gaps.Gaps(old, new)                        # (the workers are forks: they have it already)
    with multiprocessing.get_context('fork').Pool(min(4, os.cpu_count() or 1)) as pool:
        return {c['command']: c for c in pool.map(gaps.play, [('plain', c) for c in g.touched], chunksize=1)}


def rules(text):
    return OLD + '\n' + text


class Told(str):
    """a case in words that still knows its steps"""


def without(text, first, last):
    lines = text.splitlines()
    return '\n'.join(lines[:first] + lines[last + 1:]) + '\n'


def command_lines(text, cmd):
    lines = text.splitlines()
    a = next(i for i, l in enumerate(lines) if re.match(rf'  {cmd}\(', l))
    b = next((i for i in range(a + 1, len(lines)) if re.match(r' {0,2}\S', lines[i])), len(lines))
    return a, b - 1


def noticed(text, cmd, rid):
    """leaves one rule out of a command: 'checker' refuses that spec, 'shown', 'not shown', or None (cannot be tried)"""
    lines = text.splitlines()
    b = next(i for i, l in enumerate(lines) if re.search(rf'\[{re.escape(rid)}\b', l))
    a = b
    while not re.match(r'\s+(requires|refuses|then)\b', lines[a]):
        a -= 1
    try:
        old = without(text, *command_lines(text, cmd))
        full = gaps.Gaps(old, text)
    except gaps.SpecError:
        return None
    tell = telling.tell

    def told(g, P, more, *x, **y):
        out = Told(tell(g, P, more, *x, **y)); out.steps = [P, *more]
        return out
    telling.tell = told
    try:
        bent = gaps.Gaps(old, without(text, a, b))
        cases = bent.cases()
    except gaps.SpecError:
        return 'checker'
    finally:
        telling.tell = tell
    mine, whole = bent.each[0], full.plain(cmd)
    if also_of(mine) != also_of(whole) or bool(mine['does']) != bool(whole['does']):
        return 'shown'
    for case in mine['does'] + [q.get('example') for q in cases[:gaps.SHOWN]]:
        if any(full.world('x').play(P) != bent.world('x').play(P) for P in getattr(case, 'steps', ())):
            return 'shown'                                     # who knows the whole story sees another answer than they want
    return 'not shown'


if len(sys.argv) > 1:
    text, count = fllc.read_spec(sys.argv[1]), {}
    for r in fllc.Spec(text).rules:
        if r.get('tmpl') or not re.fullmatch(r'\w+', r['cmd'] or '') or sys.argv[2:] and r['cmd'] != sys.argv[2]:
            continue
        got = noticed(text, r['cmd'], r['id'])
        count[got] = count.get(got, 0) + 1
        print(f'{got or "cannot be tried":16} {r["cmd"]}: {r["text"][:100]}', flush=True)
    print(count)
    sys.exit()

# ---- one command: examples, and what it lets through
CLOSE = '''  close(known shelf) by Member, Admin
    then shelf.open becomes no  [B1]
'''
each, cases, g = look(rules(CLOSE))
check('only the commands of the story are shown', list(each) == ['close'], list(each))
check('an example says what changes', any('open yes → no' in d for d in each['close']['does']), each['close'])
also = '; '.join(a['what'] for a in each['close']['also'])
check('allowed: a second time, by anybody', 'a second time' in also and 'by anybody' in also, also)
check('allowed: whatever the state', 'with any open of the shelf' in also, also)
check('allowed: things that hang on it stay as they were', 'with a Note of the shelf whose status is gone, read or sent, which stays as it was' in also, also)
check('only commands of the story are looked at in the longer cases', not any(q['commands'][0] == 'write' for q in cases), cases)

each, cases, _ = look(rules('''  close(known shelf) by Admin
    requires shelf.open else closed_already  [B0]
    refuses some Note n: n.shelf = shelf and n.status is sent as unread  [B2]
    then shelf.open becomes no  [B1]
'''))
also = '; '.join(a['what'] for a in each['close']['also'])
check('with the rules written it is no longer said to be allowed', 'second time' not in also and 'any open' not in also and 'sent' not in also and 'anybody' not in also, also)
check('refused after another command', any(q['kind'] == 'refused' and q['commands'][0] == 'close' and 'write' in q['commands'] and 'unread' in q['text'] for q in cases),
      [q['text'] for q in cases])
check('refused the second time is told as that', any(q['kind'] == 'again' and 'closed_already' in q['text'] for q in cases), [q['text'] for q in cases])

each, _, _ = look(rules('''  tear(known note) by Member, Admin
    then note.status becomes gone  [B1]
'''))
check('allowed: by another than the writer', 'by someone who is not the writer of the note' in also_of(each['tear']), each['tear'])
each, _, _ = look(rules('''  tear(known note) by Member, Admin
    requires actor = note.writer if actor is a Member else not_yours  [B0]
    then note.status becomes gone  [B1]
'''))
check('... or only for who is in a list', 'by someone in admins who is not the writer of the note' in also_of(each['tear']), each['tear'])

each, _, _ = look(rules('''  fill(known shelf, count, label red | blue, extra optional count) by Member, Admin
    then shelf.count becomes shelf.count + count  [B1]
    then when label is red, shelf.open becomes no  [B2]
'''))
also = '; '.join(a['what'] for a in each['fill']['also'])
check('allowed: nothing, far too much, an input left out', all(x in also for x in ('with count 0', f'with count {worlds.MANY}', 'without extra')), also)
check('an example for each branch', any('open yes → no' in d for d in each['fill']['does']) and any('Shelf A.count' in d or 'Shelf B.count' in d for d in each['fill']['does']), each['fill']['does'])
each, _, _ = look(rules('''  paint(known note, label red | blue) by Member, Admin
    then note.status becomes read  [B1]
'''))
check('an input that does nothing', 'the label of the note stays as it was' in ' '.join(also_of(each['paint'])), each['paint'])
each, _, g = look(rules('''  odd_one(known shelf, number count) by Member, Admin
    refuses number > 900 as far  [B0]
    then when number = 77, shelf.open becomes no  [B1]
    then shelf.count becomes number  [B2]
'''))
does = each['odd_one']['does']
check('with its `when` and without it, whatever the samples show', any('77' in d for d in does) and any('77' not in d for d in does), each['odd_one'])
check('a refusal of a new action is named', each['odd_one']['refuses'] == ['far'] and not each['odd_one']['refused'], each['odd_one'])
g.every = True
each = g.plain('odd_one')
check('... and with --all there is a case of it', 'far' in each['refused'] and not each['refuses'], each)
each, _, _ = look(rules('''  never(known shelf) by Member, Admin
    refuses shelf.count < 7654321 as always  [B0]
    then shelf.open becomes no  [B1]
'''))
check('a rare case is found: how it is let through', '7654321' in ' '.join(each['never']['does']) and not each['never']['stops'], each['never'])
each, _, _ = look(rules('''  never(known shelf) by Member, Admin
    refuses count of (Note n: n.shelf = shelf) < 40 as always  [B0]
    then shelf.open becomes no  [B1]
'''))
check('a command that is never let through says why', not each['never']['does'] and each['never']['stops'] == ['always'], each['never'])

# ---- more commands
_, cases, _ = look(rules('''  add_things(known shelf, extra count) by Member, Admin
    then shelf.count becomes shelf.count + extra  [B1]
'''))
got = [q for q in cases if q['kind'] == 'value' and 'count_shelf' in q['commands']]
check('it changes what another command just set', got and 'count_shelf(' in got[0]['example'] and 'add_things(' in got[0]['example'], cases)

NEW = OLD.replace('count count, open yes/no', 'count count, open yes/no, counted_day optional date')
NEW = NEW.replace('then shelf.count becomes count  [A2]', 'then shelf.count becomes count; shelf.counted_day becomes today  [A2]') + '''
  add_things(known shelf, extra count) by Member, Admin
    then shelf.count becomes shelf.count + extra  [B1]

  stale(known shelf) by Member, Admin
    requires shelf.counted_day < today else fresh  [B2]
    then shelf.open becomes no  [B3]
'''
_, cases, _ = look(NEW)
got = [q for q in cases if q['kind'] == 'along']
check('a field that goes along in one command and not in another', got and 'counted_day' in got[0]['text'] and 'add_things' in got[0]['commands'], cases)
check('... with a case in which it stays', got and 'counted_day stays' in (got[0]['example'] or ''), got)

NEW = OLD.replace('count count, open yes/no', 'count count, open yes/no, seen_at optional moment') + '''
  look(known shelf, at moment) by Member, Admin
    refuses at < shelf.seen_at as older  [B1]
    then shelf.seen_at becomes at; shelf.open becomes yes  [B2]
'''
_, cases, _ = look(NEW)
check('a new field that one command sets and uses alone', any(q['kind'] == 'alone' and 'seen_at' in q['text'] for q in cases), cases)

UNDO = '''  close(known shelf) by Member, Admin
    requires shelf.open else closed_already  [B1]
    then shelf.open becomes no  [B2]

  reopen(known shelf) by Member, Admin
    refuses shelf.open as open_already  [B3]
    then shelf.open becomes yes  [B4]

  force(known shelf) by Admin
    then shelf.open becomes yes; shelf.count becomes 0  [B5]
'''
_, cases, _ = look(rules(UNDO))
got = [q for q in cases if q['kind'] == 'back' and q['commands'][0] == 'reopen']
check('undoing after something came in between', got and 'force' in got[0]['commands'] and got[0]['example'].count('Shelf') >= 3, [q['text'] for q in cases])

# ---- what an independent reader found (23 Dec 2026)
each, _, _ = look(rules("""  tear(known note) by Admin
    then note.status becomes gone  [B1]
"""))
check('a command for some people is not said to be for anybody', not any('anybody' in x for x in also_of(each['tear'])), each['tear'])
LEAD = OLD.replace('settings\n', """  Team: people with one lead.
    lead Person fixed

  Lead is a Person: someone who leads a Team.
    p is a Lead means some Team t: t.lead = p

settings
""", 1)
each, _, _ = look(LEAD + """
  tear(known note) by Lead
    then note.status becomes gone  [B1]
""", LEAD)
check('... nor when a role is not a list, and the case shows what the role rests on', not any('anybody' in x for x in also_of(each['tear']))
      and each['tear']['does'] and all('lead Person' in d for d in each['tear']['does']), each['tear'])
each, _, _ = look(OLD.replace('requires shelf.open else closed  [A3]', """requires shelf.open else closed  [A3]
    refuses count of (Note n: n.shelf = shelf) ≥ 2 as full  [A9]"""))
full = each['write']['refused'].get('full', '')
check('a new refusal is shown, with everything it rests on and what happened before', full.split(' write(')[0].count('Note ') == 2 and 'Before this story: Note' in full, each['write'])
each, _, _ = look(rules("""  ring(known note) by Member, Admin
    then emits bell.rang(note)  [B1]
"""))
check('an event is told', 'sends bell.rang' in each['ring']['does'][0] and not any('changes nothing' in x for x in also_of(each['ring'])), each['ring'])
each, _, _ = look(rules("""  plan(known note, due moment) by Member, Admin
    requires due > now else past  [B0]
    then note.status becomes read  [B1]
"""))
check('a moment that has to be in the future comes up', each['plan']['does'], each['plan'])
each, cases, _ = look(OLD.replace('count count, open yes/no', 'count count, open yes/no, colour red | blue') + """
  add_red(new Shelf id) by Admin
    then create Shelf id with count = 0, open = yes  [B1]
""")
check('a new thing shows only what the command gives it', all('colour' not in d for d in each['add_red']['does']), each['add_red'])

EVERY = OLD.replace('label red | blue | white', 'label red | blue | white\n    fine(t text) gives yes/no') + """
  stamp() by Admin
    then for every Shelf s with s.open: create Note new with shelf = s, writer = actor, status sent, label red  [F1]

  stamp_and_write(new Note id, known shelf) by Admin
    requires shelf.open else closed  [F0]
    then for every Shelf s with s.open: create Note new with shelf = s, writer = actor, status read, label red;
      create Note id with shelf, writer = actor, status sent, label white  [F2]

  mark_once(known shelf) by Admin
    then when shelf.open, create Note new with shelf, writer = actor, status sent, label blue; shelf.open becomes no  [F3]

  tag(known note, word optional text) by Admin
    refuses not word is empty and not fine(word) as bad_word  [F4]
    then note.status becomes read  [F5]
"""
each, _, _ = look(EVERY)
check('a thing made for every thing of a kind is shown with what it gets',
      any(re.search(r'Note \w is made \(shelf Shelf \w, writer Person \w, status sent, label red\)', d) for d in each['stamp']['does']), each['stamp'])
both = each['stamp_and_write']['does']                         # the shelf is open, so there is a note for it and the one with a name
check('... and does not take the place of the thing that the command makes by name',
      both and all('status read, label red' in d and 'status sent, label white' in d for d in both), each['stamp_and_write'])
check('the same once more makes another: only when it does',
      'the same once more, which makes another Note' in also_of(each['stamp']) and not any('another' in x for x in also_of(each['mark_once']))
      and 'a second time, just the same' in also_of(each['mark_once']), (also_of(each['stamp']), also_of(each['mark_once'])))
check('a function outside the spec is not asked about a value that is not there, when its answer cannot matter',
      'without word' in also_of(each['tag']) and each['tag']['refuses'] == ['bad_word'], each['tag'])

COPY = """
  copy(known shelf%s) by Admin
    then create Note new with shelf, writer = actor, status read, label blue  [R2]
"""
for more in (', known re optional Note', ', re optional Note'):
    each, _, _ = look(OLD + COPY % more, OLD + COPY % '')
    check(f'an input that points at nothing does not move the new thing ({more[2:]})',
          each['copy']['does'] and not any('Before this story' in d for d in each['copy']['does']), each['copy']['does'])

each, _, _ = look(OLD.replace('label red | blue | white', 'label optional red | blue | white, by_hand yes/no').replace('label white  [A4]', 'by_hand = no  [A4]'))
was = ' '.join(d.split('Before this story: ')[-1] for d in each['write']['does'] if 'Before this story' in d)
check('before the story: only fields that were there, with what it gave them', 'label white' in was and 'by_hand' not in was, each['write'])
each, _, _ = look(OLD.replace('sent | read | gone', 'sent | read | gone | lost').replace('requires note.status is sent else not_sent', 'requires note.status is sent or lost else not_sent'))
check('before the story: nothing about a value that is new', all('Before this story' not in d for d in each['read']['does'] if 'status lost' in d), each['read'])
each, _, _ = look(OLD.replace('then note.status becomes read  [A6]', 'then note.status becomes read; emits note.read(note)  [A6]'))
check('a story that only adds an event', 'sends note.read' in each['read']['does'][0] and 'Before this story' in each['read']['does'][0], each['read'])
each, _, _ = look(OLD.replace('requires note.status is sent else not_sent  [A5]', """requires note.status is sent else not_sent  [A5]
    refuses note.shelf.count > 7654321 as huge  [A9]"""))
check('a rare case is found: a new refusal, and what it did before', 'Before this story: Note' in each['read']['refused'].get('huge', '') and not each['read']['unshown'], each['read'])
each, _, _ = look(OLD.replace('requires note.status is sent else not_sent  [A5]', """requires note.status is sent else not_sent  [A5]
    refuses count of (Note n: n.shelf = note.shelf) > 40 as huge  [A9]"""))
check('a new refusal without a case is named', each['read']['unshown'] == ['huge'], each['read'])
each, _, _ = look(rules("""  close(known shelf) by Admin
    then shelf.open becomes no  [B1]
    then for every Note n with n.shelf = shelf and n.writer = actor: n.status becomes gone; emits note.gone(n)  [B2]
"""))
got = [a for a in each['close']['also'] if a.get('show')]
check('an event for each thing, and none when there is none', any('sends note.gone' in d for d in each['close']['does'])
      and got and 'sends' not in got[0]['example'], each['close'])
check('what only sometimes goes along: a case in which it stays', got and 'Note' in got[0]['example'], each['close'])

# every line that is shown is played again: the state before it can be, the command is let through, and the words are true of it
real = telling.tell


def kept(g, P, more, here, *x, **y):
    out = Told(real(g, P, more, here, *x, **y))
    out.steps, out.here = [P, *more], here
    return out


ROOMS = [open(os.path.join(HERE, '..', 'loop', 'rooms', 'specs', f'{n}.fll'), encoding='utf-8').read() for n in range(6)]
telling.tell, false = kept, []
for old, new in [(OLD, rules(UNDO)), (OLD, rules(CLOSE)), *zip(ROOMS, ROOMS[1:])]:
    each, cases, g = look(new, old)
    w = g.world('again')
    lines = [(d, None) for c in each.values() for d in c['does'] + list(c['refused'].values())] \
        + [(a['example'], a['what']) for c in each.values() for a in c['also']] + [(q['example'], None) for q in cases if hasattr(q.get('example'), 'steps')]
    for case, what in lines:
        P, state = case.steps[0], case.steps[0]['state']
        if bad := w.broken(P):
            false.append(f'cannot be: a {bad} in {case}')
        for Q in case.steps:                                   # each step starts where the one before it ended
            got = w.play(dict(Q, state=state))
            state = got[1] if got else None
        if not got or sorted(got[0]) != sorted(case.here[0]):
            false.append(f'ends otherwise: {case}')
        if what is None:
            continue
        if got[0]:
            false.append(f'{what}: refused')
        if m := re.search(r'who is not the (\w+) of the (\w+)', what):
            it = P['inputs'][m.group(2)]
            if worlds.seen(P['state'][it['el']][it['i']], m.group(1))[1] == P['actor']['i']:
                false.append(f'{what}: {case}')
        if 'second time' in what or 'once more' in what:
            if w.play(dict(P, state=got[1], inputs=g.anew(P['cmd'], P['inputs'], got[1])))[0]:
                false.append(f'{what}: {case}')
        if m := re.search(r'with a (\w+) whose (\w+) is (.*)', what):
            it = P['inputs'][m.group(1)]
            if str(worlds.seen(P['state'][it['el']][it['i']], m.group(2))) not in m.group(3):
                false.append(f'{what}: {case}')
telling.tell = real
check('every line shown is true when it is played again', not false, false[:3])

# ---- what the story works out from what is stored, and how many things there may be
SUMS = OLD.replace('count count, open yes/no', """count count, open yes/no
    on_it(s Shelf) means count of (Note n: n.shelf = s and n.status is sent)
    after_it(s Shelf) means s.count + 1""") + """
  mark(known note) by Admin
    then note.label becomes blue  [S1]

  bump(known shelf) by Admin
    then shelf.count becomes after_it(shelf)  [S2]
"""
REST = '\n  rest(known shelf) by Admin\n    then shelf.open becomes yes  [Z1]\n'
BARE = OLD.split('commands\n')[0] + 'commands' + REST         # every other command is new
each, cases, g = look(SUMS + REST, BARE)
told = [d for c in ('write', 'read', 'mark') for d in each[c]['does']]


def on_it(state, shelf):
    return sum(1 for n in state['Note'] if n['exists'] and worlds.seen(n, 'shelf') == ('Shelf', 'ABCDEFG'.index(shelf)) and worlds.seen(n, 'status') == 'sent')


telling.tell, wrong = kept, []
for c in ('write', 'read', 'mark'):
    for d in g.plain(c)['does']:
        a, b = d.steps[0]['state'], g.w.play(d.steps[0])[1]
        said = {m.group(1): m.group(2) for m in re.finditer(r'on_it\(Shelf (\w)\) ((?:\d+ → \d+)|(?:stays \d+))', d)}
        wrong += [(c, x, v, d) for x, v in said.items() if v != (f'stays {on_it(b, x)}' if on_it(a, x) == on_it(b, x) else f'{on_it(a, x)} → {on_it(b, x)}')]
        wrong += [(c, 'none said', d)] * (not said)
telling.tell = real
check('what the story works out for a thing is told with the step that changes what it reads, and it is true', not wrong and len(told) >= 3, wrong[:2] or told)
check('... also when it stays as it was', any(re.search(r'on_it\(Shelf \w\) stays \d', d) for d in each['mark']['does']), each['mark']['does'])
check('... not with a step that changes nothing it reads, and not what a command stores',
      not any('on_it' in d for c in ('count_shelf', 'bump') for d in each[c]['does']) and not any('after_it' in d for c in each.values() for d in c['does']),
      [d for c in each.values() for d in c['does'] if 'after_it' in d] + each['count_shelf']['does'])
asks = lambda c, T: [x for x in also_of(c) if x.startswith(f'however many {T} there are already')]
check('one more thing of a kind that no rule counts: it says so, also for the thing it belongs to',
      asks(each['write'], 'Note') == ['however many Note there are already, also with the same shelf: no rule counts them']
      and asks(each['add_shelf'], 'Shelf') == ['however many Shelf there are already: no rule counts them'], (also_of(each['write']), also_of(each['add_shelf'])))
case = next((a['example'] for a in each['write']['also'] if a['what'].startswith('however many')), '')
check('... with a case in which there is one already, with the same one', re.search(r'Before: .*Note \w \(shelf Shelf (\w).*write\(Note \w, Shelf \1\)', case), case)

# every way in which a rule can count them: a command for each, in one spec
NOTE = 'create Note id with shelf, writer = actor, status sent, label white, nr = 1, re = none'
KEEPS = NOTE + '; shelf.count becomes shelf.count + 1'
WAYS = {                                                       # command: (its rules, does it ask "however many"?)
    'by_count': (f'refuses on_it(shelf) ≥ most as full  [W1]\n    then {NOTE}  [W2]', False),                   # counts them, through the glossary
    'by_sum': (f'refuses weight(shelf) ≥ most as full  [W1]\n    then {NOTE}  [W2]', False),                    # adds them up
    'by_word': (f'refuses shelf is packed as full  [W1]\n    then {NOTE}  [W2]', False),                        # a word of the glossary that counts them
    'kept': (f'refuses shelf.count ≥ most as full  [W1]\n    then {KEEPS}  [W2]', False),                       # keeps the number itself and weighs it
    'kept_equal': (f'refuses shelf.count = most as full  [W1]\n    then {KEEPS}  [W2]', False),
    'kept_brackets': (f'requires (shelf.count + 1) ≤ most else full  [W1]\n    then {KEEPS}  [W2]', False),
    'kept_turned': (f'requires most > shelf.count else full  [W1]\n    then {KEEPS}  [W2]', False),
    'kept_word': (f'refuses shelf is Crowded as full  [W1]\n    then {KEEPS}  [W2]', False),                    # the word written with a capital
    'kept_when': (f'then when shelf.count < most, {KEEPS}  [W2]', False),
    'kept_least': (f'then {NOTE}; shelf.count becomes min(shelf.count + 1, most)  [W2]', False),
    'kept_least_word': (f'then {NOTE}; shelf.count becomes one_more(shelf)  [W2]', False),
    'only_kept': (f'then {KEEPS}  [W2]', True),                                                                  # keeps a number and weighs nothing
    'beside': (f'refuses n > 3 as much  [W1]\n    then {KEEPS.replace("shelf.count + 1", "n")}  [W2]', True),   # weighs something else
    'one_each': (f'refuses some Note n: n.shelf = shelf as one_already  [W1]\n    then {NOTE}  [W2]', True),    # one for each shelf: however many shelves
    'in_a_row': (f'then for every Note n with n.shelf = shelf and n.nr > 1: n.nr becomes n.nr - 1  [W1]\n    then {NOTE}  [W2]', True),     # their own place in a row
    'own_number': ('refuses note.nr ≥ most as far  [W1]\n    then create Note id with shelf = note.shelf, writer = actor, status sent, label white, nr = note.nr + 1, re = none  [W2]', True),
    'kept_elsewhere': (f'refuses desk.count ≥ most as full  [W1]\n    then {NOTE}; desk.count becomes desk.count + 1  [W2]', False),     # a number on a thing that nothing points to
    'least_elsewhere': (f'then {NOTE}; desk.count becomes min(desk.count + 1, most)  [W2]', False),             # the same, held under a most
    'own_least': ('then create Note id with shelf = note.shelf, writer = actor, status sent, label white, nr = min(note.nr + 1, most), re = none  [W2]', True),     # the new note's own number
    'two_kinds': ('refuses some Note x: x.nr = n as taken  [W1]\n    then create Note id with shelf, writer = actor, status sent, label white, nr = n, re = none; '
                  'for every Desk d with d.count ≥ 0: create Slip new with desk = d; '
                  'for every Desk d with d.count ≥ 0: d.count becomes min(d.count + 1, most)  [W2]', True),        # a desk counts its slips, nothing counts the notes
    # what the command keeps is played with the number further on, not read from the rule
    'by_word_not': (f'requires shelf is not packed else full  [W1]\n    then {NOTE}  [W2]', False),
    'by_word_capital': (f'refuses shelf is Packed as full  [W1]\n    then {NOTE}  [W2]', False),                # the same word, written with a capital
    'by_count_when': (f'then when on_it(shelf) < most, {NOTE}  [W2]', False),                                    # counted in a `when`
    'by_count_every': ('then for every Shelf s with s = shelf and on_it(s) < most: create Note new with shelf = s, writer = actor, status sent, '
                       'label white, nr = 1, re = none  [W2]', False),                                            # and in a `for every … with`
    'mark_elsewhere': (f'then when not desk.busy, {NOTE}  [W1]\n    then desk.busy becomes yes  [W2]', True),    # a mark on a thing that no note points to
    'only_one': (f'refuses some Note x: x.nr ≥ 0 as one_already  [W1]\n    then {NOTE}  [W2]', False),          # never let through when there is one: nothing to ask
    'kept_down': (f'refuses shelf.left = 0 as full  [W1]\n    then {NOTE}; shelf.left becomes shelf.left - 1  [W2]', False),     # counts down to nothing
    'kept_mark': (f'refuses shelf.has as one_already  [W1]\n    then {NOTE}; shelf.has becomes yes  [W2]', False),               # a yes or no that stops the second one
    'kept_spaces': (f'refuses shelf.count ≥ most as full  [W1]\n    then {KEEPS.replace("shelf.count becomes", "shelf.count  becomes")}  [W2]', False),
    'kept_floor': (f'refuses shelf.count = 0 as not_started  [W1]\n    then {KEEPS}  [W2]', True),              # looks at the number, stops nothing further on
    'kept_sent': (f'requires n = shelf.count else stale  [W1]\n    then {KEEPS}  [W2]', True),                  # only compared with what was sent
    'other_number': (f'refuses desk.count > 3 as busy  [W1]\n    then {KEEPS}  [W2]', True),                    # the same name on another thing
    # a number that only has to agree with another one stops nothing: with a field, with a second number that it keeps, with what was sent
    'kept_agree': (f'requires note.nr = shelf.count else stale  [W1]\n    then {KEEPS}  [W2]', True),
    'kept_agree_beside': (f'requires note.nr = shelf.count else stale  [W1]\n    refuses shelf.left > 3 as much  [W3]\n    then {KEEPS}  [W2]', True),     # and another number that must stay
    'kept_both': (f'requires shelf.count = shelf.left else behind  [W1]\n    then {KEEPS}; shelf.left becomes shelf.left + 1  [W2]', True),
    'kept_both_sent': (f'requires n = shelf.count else stale  [W1]\n    requires shelf.count = shelf.left else behind  [W3]\n'
                       f'    then {KEEPS}; shelf.left becomes shelf.left + 1  [W2]', True),                       # two that have to agree at once
    'kept_next': (f'requires n = shelf.count + 1 else stale  [W1]\n    then {KEEPS}  [W2]', True),
    'kept_sent_beside': (f'requires n = shelf.count else stale  [W1]\n    refuses m > 3 as much  [W3]\n    then {KEEPS}  [W2]', True),     # and another count that must stay
    'kept_next_dated': (f'requires n = shelf.count + 1 else stale  [W1]\n    refuses day > today as not_yet  [W3]\n    then {KEEPS}  [W2]', True),     # a day is no count: it stays
    # a limit that only shows in some cases, the time after, or in a thing that the shelf names
    'kept_room': (f'refuses shelf.count > shelf.left as full  [W1]\n    then {KEEPS}  [W2]', False),             # the most is a number of the shelf: it stays where it is
    'kept_if_open': (f'refuses shelf.open and shelf.count ≥ most as full  [W1]\n    then {KEEPS}  [W2]', False),
    'kept_if_shut': (f'refuses not shelf.open and shelf.count ≥ most as full  [W1]\n    then {KEEPS}  [W2]', False),
    'own_from_kept': ('refuses some Note x: x.shelf = shelf and x.nr ≥ most as full  [W1]\n    then create Note id with shelf, writer = actor, status sent, '
                      'label white, re = none, nr = shelf.count + 1; shelf.count becomes shelf.count + 1  [W2]', False),     # the limit is on the notes' own numbers
    'kept_equal_sent': (f'requires n = shelf.count else stale  [W1]\n    refuses shelf.count = most as full  [W3]\n    then {KEEPS}  [W2]', False),     # no second time, and full at exactly the most
    'left_split_sent': (f'requires n = shelf.left else stale  [W1]\n    refuses shelf.left = 0 as full  [W3]\n    refuses 100 ÷ shelf.left > 200 as odd  [W4]\n'
                        f'    then {NOTE}; shelf.left becomes shelf.left - 1  [W2]', False),                       # at nothing left it cannot be worked out: in doubt, quiet
    'kept_when_sent': (f'requires n = shelf.count else stale  [W1]\n    then when shelf.count < most, {KEEPS}  [W2]', False),             # no second time, and a most
    'own_from_kept_when': ('then when no Note x: x.shelf = shelf and x.nr ≥ most, create Note id with shelf, writer = actor, status sent, '
                           'label white, re = none, nr = shelf.count + 1; shelf.count becomes shelf.count + 1  [W2]', False),
    'kept_state': (f'requires shelf.open else closed  [W1]\n    then {NOTE}; shelf.open becomes no  [W2]', True),           # a mark that another command sets back: a state, no count
    'kept_top': (f'refuses shelf.top is not none as one_already  [W1]\n    then {NOTE}; shelf.top becomes id  [W2]', False),               # the shelf names its one note
    'last_named': (f'then {NOTE}; shelf.top becomes id  [W2]', True),                                                                      # it names the last one: no limit
    'numbered': ('then create Note id with shelf, writer = actor, status sent, label white, re = none, '
                 'nr = count of (Note x: x.shelf = shelf) + 1  [W2]', True),                                      # counts them to number them: no limit
    'reply': ('refuses re is not none and (some Note x: x.re = re) as answered  [W1]\n'
              '    then create Note id with shelf, writer = actor, status sent, label white, nr = 1, re  [W2]', True),     # one answer to a note at most
}
TAKES = {'beside': 'known shelf, n count', 'own_number': 'known note', 'kept_elsewhere': 'known shelf, known desk', 'two_kinds': 'known shelf, n count',
         'least_elsewhere': 'known shelf, known desk', 'own_least': 'known note',
         'kept_sent': 'known shelf, n count', 'other_number': 'known shelf, known desk', 'reply': 'known shelf, known re optional Note',
         'mark_elsewhere': 'known shelf, known desk', 'kept_agree': 'known shelf, known note', 'kept_next': 'known shelf, n count',
         'kept_next_dated': 'known shelf, n count, day date', 'kept_sent_beside': 'known shelf, n count, m count', 'kept_when_sent': 'known shelf, n count',
         'kept_equal_sent': 'known shelf, n count', 'left_split_sent': 'known shelf, n count', 'kept_both_sent': 'known shelf, n count',
         'kept_agree_beside': 'known shelf, known note'}
WHOLE = {'by_count_every': 'known shelf'}                      # a command that makes its thing without a name
LIMITS = (SUMS.replace('count count, open yes/no', """count count, open yes/no, left count, has yes/no, top optional Note
    weight(s Shelf) means sum of n.nr over (Note n: n.shelf = s)
    one_more(s Shelf) means min(s.count + 1, most)
    s is packed means on_it(s) ≥ most
    s is Crowded means s.count ≥ most""").replace('label red | blue | white', '''label red | blue | white, nr count, re optional Note

  Desk: where notes are handed in.
    count count, busy yes/no

  Slip: a slip of the desk.
    desk Desk fixed''').replace('label white  [A4]', 'label white, nr = 1, re = none  [A4]')
          .replace('count = 0, open = yes', 'count = 0, open = yes, left = 3, has = no, top = none')
          + ''.join(f'\n  {c}({WHOLE.get(c) or "new Note id, " + TAKES.get(c, "known shelf")}) by Admin\n    {rules.replace("[W", f"[W{k}_")}\n'
                    for k, (c, (rules, _)) in enumerate(WAYS.items())) + REST)
each = look_each(LIMITS, BARE)
wrong = {c: also_of(each[c]) for c, (_, free) in WAYS.items() if bool(asks(each[c], 'Note')) != free}
check('... not when a rule counts them or adds them up, also through a word of the glossary, nor when it keeps a number, a mark or a name that stops it '
      'further on; a number that it only sets or that only has to agree with another one, a rule that weighs something else, the place of the things '
      'in a row and a number of their own count nothing', not wrong, wrong)
check('... and a number that counts one kind says nothing of another kind that the command makes', not asks(each['two_kinds'], 'Slip'), also_of(each['two_kinds']))
check('... two things that point to nothing are not of the same thing',
      asks(each['reply'], 'Note') == asks(each['write'], 'Note') == ['however many Note there are already, also with the same shelf: no rule counts them'],
      (also_of(each['reply']), also_of(each['write'])))
ABOUT = OLD.replace('    p is a Member means not (p in admins)', '    p is a Member means not (p in admins)\n    badge count').replace(
    'label red | blue | white', 'label red | blue | white, about optional Member').replace('label white  [A4]', 'label white, about = none  [A4]') + """
  write_about(new Note id, known shelf, known member) by Admin
    then create Note id with shelf, writer = actor, status sent, label white, about = member  [P1]
"""
about = gaps.Gaps(OLD, ABOUT).plain('write_about')
check('... and a person that a thing names is not what it belongs to',
      asks(about, 'Note') == ['however many Note there are already, also with the same shelf: no rule counts them'], also_of(about))
KEPT = OLD.replace('count count, open yes/no', """count count, open yes/no
    on_it(s Shelf) means count of (Note n: n.shelf = s)
    after_it(s Shelf) means s.count + 1
    first_nr(s Shelf) means s.count + 2
    twice(s Shelf) means s.count + s.count""").replace('label red | blue | white', '''label red | blue | white, nr count
    place(n Note) means n.nr + 1
    rank(n Note) means n.nr + 2''').replace('label white  [A4]', 'label white, nr = first_nr(shelf)  [A4]') + """
  bump(known shelf) by Admin
    then when shelf.count = twice(shelf), shelf.count becomes after_it(shelf)  [K1]
    then for every Note n with n.shelf = shelf and n.nr = rank(n): n.nr becomes place(n)  [K2]
    then shelf.open becomes on_it(shelf) + 1 > 3  [K3]
"""
check('a word counts as stored when a command keeps its value just as it is: in a field, in a new thing, for every thing; not when it is only compared or added to',
      looks.stored(fllc.Spec(KEPT)) == {'after_it', 'first_nr', 'place'}, looks.stored(fllc.Spec(KEPT)))
one = next((a for a in each['one_each']['also'] if a['what'].startswith('however many')), {'what': '', 'example': ''})
check('... "also with the same shelf" only when a case with the same shelf was let through',
      one['what'] == 'however many Note there are already: no rule counts them' and re.search(r'Before: .*Note \w \(shelf Shelf (\w)', one['example'])
      and not re.search(r'Note \w \(shelf Shelf (\w).*one_each\(Note \w, Shelf \1\)', one['example'])
      and asks(each['only_kept'], 'Note') == ['however many Note there are already, also with the same shelf: no rule counts them'], (one, also_of(each['only_kept'])))

# what is worked out through another thing, for a new thing, from a date, from nothing; an input with the name of a setting
WORKS = (SUMS.replace('count count, open yes/no', """count count, open yes/no, due optional date, grams count
    left(shelf Shelf) means most - shelf.count
    days_left(s Shelf) means s.due - today
    day_after(s Shelf) means s.due + 1
    heavy(s Shelf) means s.grams + 1
    vast(s Shelf) means s.grams + 30000000
    opens(s Shelf) means today + s.count
    rings(s Shelf) means now + s.count
    span(s Shelf) means rings(s) - now + 20000
    per(s Shelf) means 100 ÷ s.count""")
         .replace('label red | blue | white', """label red | blue | white, due optional moment
    room(n Note) means n.shelf.count + 1
    ring(n Note) means n.due + 1
    home(n Note) means n.shelf""").replace('count = 0, open = yes', 'count = 0, open = yes, due = none, grams = 20450')
         .replace('label white  [A4]', 'label white, due = none  [A4]')                    # (a note's `due` is a moment, a shelf's a day)
         .replace('then note.label becomes blue  [S1]', 'then when note.shelf.count = on_it(note.shelf), note.label becomes blue  [S1]') + """
  fill(known shelf, most count) by Admin
    then shelf.count becomes most  [F1]

  plan(known shelf, due optional date) by Admin
    then shelf.due becomes due  [F2]

  chime(known note, due optional moment) by Admin
    then note.due becomes due  [F3]
""" + REST)
each, cases, g = look(WORKS, BARE)
does = lambda c: ' | '.join(each[c]['does'])
m = re.search(r'Before: .*Note (\w) \(shelf Shelf (\w)\).*Shelf \2 \(count (\d+)\)\. count_shelf\(Shelf \2, count (\d+)\).*room\(Note \1\) (\d+) → (\d+)', does('count_shelf'))
check('a value worked out through another thing is told when that thing changes, with what it is worked out from',
      m and int(m.group(5)) == int(m.group(3)) + 1 and int(m.group(6)) == int(m.group(4)) + 1, does('count_shelf'))
m = re.search(r'Shelf (\w) \(count (\d+).*write\(Note (\w), Shelf \1\).*room\(Note \3\) is (\d+)', does('write'))
check('... and for a new thing, as what it is from then on', m and int(m.group(4)) == int(m.group(2)) + 1 and re.search(r'on_it\(Shelf \w\) is 0', does('add_shelf')),
      (does('write'), does('add_shelf')))
check('... a value that can be empty is told as none', re.search(r'days_left\(Shelf \w\) is none', does('add_shelf'))
      and re.search(r'days_left\(Shelf \w\) (none → -?\d+|-?\d+ → none|-?\d+ → -?\d+)[,.]', does('plan')), (does('add_shelf'), does('plan')))
check('... a day reads as a day when it is worked out from one (the word alone does not say: a note has a moment of that name), and a plain number stays a number',
      re.search(r'day_after\(Shelf \w\) (none|today[^,→]*) → (none|today)', does('plan')) and re.search(r'heavy\(Shelf \w\) is 20451[,.]', does('add_shelf')), (does('plan'), does('add_shelf')))
check('... and the moment of that name reads as a moment', re.search(r'ring\(Note \w\) (none|now[^,→]*) → (none|now)', does('chime')), does('chime'))
check('... so does what is worked out from today or from now; a large plain number is no moment, and the minutes between two moments are no day',
      re.search(r'opens\(Shelf \w\) is today, rings\(Shelf \w\) is now[,.]', does('add_shelf')) and re.search(r'vast\(Shelf \w\) is 30020450[,.]', does('add_shelf'))
      and re.search(r'span\(Shelf \w\) is 20000[,.]', does('add_shelf')), does('add_shelf'))
m = re.search(r'Shelf (\w)\.count ([1-9]\d*) → ([1-9]\d*)\b[^|]*?per\(Shelf \1\) (\d+) → (\d+)', does('count_shelf') + ' | ' + does('fill'))
w, late = g.world('fill', 'count_shelf'), ''
for _ in range(4000):                                          # a shelf with nothing on it is filled, then counted: only the second step can tell
    state = w.some_state({'Shelf', 'Note'})
    P = state and w.situation(state, 'fill', w.inputs('fill', state), 1)
    got = P and w.play(P)
    if not got or got[0] or worlds.seen(state['Shelf'][P['inputs']['shelf']['i']], 'count') != 0 or not P['inputs']['most']:
        continue
    Q = w.situation(got[1], 'count_shelf', w.inputs('count_shelf', got[1]), 1)
    then = w.play(Q)
    if then and not then[0] and Q['inputs']['shelf'] == P['inputs']['shelf'] and Q['inputs']['count'] not in (0, P['inputs']['most']):
        late = telling.tell(g, P, [Q], then, True)
        break
check('... what cannot be worked out is left out and stops nothing, also at the start of a case with more commands',
      'per(' not in does('add_shelf') and m and (int(m.group(4)), int(m.group(5))) == (100 // int(m.group(2)), 100 // int(m.group(3)))
      and re.search(r'count_shelf\(.*per\(Shelf \w\) \d+ → \d+', late), (does('add_shelf'), does('count_shelf'), does('fill'), late))
m = re.search(r'fill\(Shelf (\w), most (\d+)\).*Shelf \1\.count (\d+) → \2, left\(Shelf \1\) (\d+) → (\d+)', does('fill'))
check('... an input of the command with the name of a setting has no say in it', m and (int(m.group(4)), int(m.group(5))) == (40 - int(m.group(3)), 40 - int(m.group(2))), does('fill'))
check('... a rule that only compares with it does not hide it, and what is a thing and no number is not told',
      re.search(r'on_it\(Shelf \w\) \d+ → \d+', does('read')) and not any('home(' in d for c in each.values() for d in c['does']), does('read'))
def find(cmd, fits):
    """a case of this command that the examples do not show: (in words, the shelf of its note)"""
    w = g.world(cmd)
    for _ in range(4000):
        state = w.some_state({'Shelf', 'Note'})
        P = state and w.situation(state, cmd, w.inputs(cmd, state), 1)
        got = P and w.play(P)
        if got and not got[0] and worlds.changed(state, got[1]):
            mine = 'ABCDEFG'[worlds.seen(state['Note'][P['inputs']['note']['i']], 'shelf')[1]]
            if fits(state, mine):
                return telling.tell(g, P, [], got, True), mine
    return '', ''


lone, mine = find('mark', lambda state, mine: sum(r['exists'] for r in state['Shelf']) > 1)     # a second shelf that has nothing to do with it
check('... what stays is told for the things of the case only', lone and re.findall(r'on_it\(Shelf (\w)\) stays', lone) == [mine], lone)
both, mine = find('read', lambda state, mine: on_it(state, mine) == 2)                        # a second note that counts, and that the step leaves alone
check('... and the case names the other things that the value is worked out from',
      len(re.findall(rf'Note \w \(shelf Shelf {mine}, status sent', both.split('. read(')[0])) == 2 and f'on_it(Shelf {mine}) 2 → 1' in both, both)

# ---- persons of two kinds, one that a command makes without a name and one that no command makes
CLUB = '''context Club
uses Kernel.Person

glossary
  Member is a Person: someone who may borrow.
    name text
  Guest is a Person: someone who only looks.
    nick text
  Slip: a slip.
    nr count

commands
  slip(new Slip id)
    then create Slip id with nr = 0   [S1]
'''
ENROL = '''
  enrol(name)
    then create Member new with name  [E1]
'''
JOIN = '''
  join(new Member id, name)
    then create Member id with name   [J1]
'''
for name, more in (('is shown', ''), ('is shown beside one that is made under a name', JOIN)):
    each, _, g = look(CLUB + more + ENROL, CLUB + more)
    check(f'a person that is made without a name {name}', each['enrol']['does'] == ['Before: nothing. enrol(name ""): Member A is made (name "").'] and not g.unseen, (each['enrol'], g.unseen))

# ---- a text between quotes
NAMES = '''context Names

glossary
  Box: a box.
    label text, colour text

commands
  add_box(new Box id, label, colour)
    refuses label = "" as blank  [B1]
    then create Box id with label, colour  [B2]
'''
PAINT = '''
  paint(known box, colour)
    refuses box.label is "heavy glass" as is_heavy  [B3]
    refuses colour is empty as no_colour  [B4]
    then box.colour becomes colour  [B5]
'''
each, _, g = look(NAMES + PAINT, NAMES)
check('a command of a spec with a text between quotes is played', len(each['paint']['does']) == 1 and '.colour "' in each['paint']['does'][0], each['paint'])
check('... and a text that a rule names comes up', 'is_heavy' in each['paint']['refuses'], each['paint'])
each = look_each(NAMES + PAINT.replace('is empty', 'is "heavy glass"').replace('as no_colour', 'as too_dull'), NAMES)
check('... as an input too', 'too_dull' in each['paint']['refuses'], each['paint'])
told = ''
w = g.world('paint')
for _ in range(4000):
    state = w.some_state({'Box'})
    P = state and w.situation(state, 'paint', w.inputs('paint', state), 1)
    got = P and w.play(P)
    if got and got[0] == ['is_heavy']:
        told = telling.tell(g, P, [], got, True)
        break
check('... and is told by its words', '(label "heavy glass"' in told and 'refused' in told, told)

# ---- a limit of the spec is looked at again only when its things changed, and that gives the same worlds
class Every(worlds.World):
    """looks at every limit every time"""
    def broken(self, P, holds=None):
        return super().broken(P)


made, other, looks_of = 0, [], []
for name in ('docking', 'leave', 'room-booking'):
    path = os.path.join(HERE, '..', 'examples', f'{name}.fll')
    spec, ch = fllc.check_text(fllc.read_spec(path), keep=True, path=path)
    for seed in range(12):
        got, asked = [], [0]
        for kind in (worlds.World, Every):
            w, before = kind(spec, ch.input_types, seed), worlds.reference.Reading.run
            def counted(self, text, env, want, before=before):
                asked[0] += 1
                return before(self, text, env, want)
            worlds.reference.Reading.run, asked[0] = counted, 0
            try:
                got.append((w.state(set(spec.records)), asked[0]))
            finally:
                worlds.reference.Reading.run = before
        made += got[0][0] is not None
        other += [(name, seed)] * (got[0][0] != got[1][0])
        looks_of.append((got[0][1], got[1][1]))
check('the same worlds, one by one', made > 12 and not other, (made, other))
few, many_ = (sum(x[k] for x in looks_of) for k in (0, 1))
check('... with fewer looks', few < many_, (few, many_))

# ---- the same every time; nothing to say; the command line
each, cases, _ = look(OLD.replace('spec shelf v1', 'spec shelf v2'))
check('a story that changes nothing: nothing to show', not each and not cases, (each, cases))
with tempfile.TemporaryDirectory() as d:
    a, b = os.path.join(d, 'a.fll'), os.path.join(d, 'b.fll')
    open(a, 'w', encoding='utf-8').write(OLD); open(b, 'w', encoding='utf-8').write(rules(CLOSE))
    run = lambda *x: subprocess.run([sys.executable, os.path.join(HERE, 'gaps.py'), *x], capture_output=True, text=True)
    out = run('--from', a, b)
    check('command line, in words', out.returncode == 0 and 'It also lets through, in at least one case:' in out.stdout, out.stdout + out.stderr[-300:])
    code = 'import sys; sys.argv = sys.argv[1:]; sys.path.insert(0, %r); import gaps; gaps.main()' % HERE
    two = [subprocess.run([sys.executable, '-c', code, 'gaps.py', '--from', a, b, '--all'], capture_output=True, text=True, env={**os.environ, 'PYTHONHASHSEED': n}).stdout
           for n in '15']
    check('... the same in another run', two[0] == two[1] and len(two[0]) > 100, two)
    out = run('--from', a, b, '--json')
    check('command line, as data', out.returncode == 0 and {'commands', 'cases', 'not_tried'} == set(json.loads(out.stdout)), out.stderr[-300:])
    open(b, 'w', encoding='utf-8').write(rules('  close(known shelf) by Admin\n    then shelf.nothing becomes no  [B1]\n'))
    for args in (('--from', a, b), (a, 'none.fli'), (a,)):
        out = run(*args)
        check(f'a mistake is said, not thrown ({len(args)} arguments, {os.path.basename(args[-1])})', out.returncode != 0 and 'Traceback' not in out.stderr, out.stderr[-300:])

print(f'\n{len(FAILED)} failed' if FAILED else '\nall ok')
sys.exit(1 if FAILED else 0)
