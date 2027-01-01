#!/usr/bin/env python3
"""Stands between the tests of ../../../docking.fll and the app (../../desk.py): it lays a situation down in the tables of the app, calls
the app's own code, and tells what the app then holds. It never sees what must come out. The agreement: ../../../../apptest/README.md."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
from desk import DOES, Desk, No

WORDS = {'arm exists': ['duplicate_dock'], 'ship exists': ['duplicate_ship'], 'visit exists': ['duplicate_stay'], 'no such arm': ['unknown_dock'],
         'no such ship': ['unknown_ship'], 'no such visit': ['unknown_stay'], 'no explosives': ['explosives'], 'ship too long': ['too_long'],
         'ends before it starts': ['no_time'], 'desk is closed': ['closed'], 'arm is taken': ['dock_taken'], 'already gone': ['not_docked']}

CALLED = {'arm': 'add_dock', 'ship': 'register', 'land': 'land', 'move': 'move', 'leave': 'depart', 'board': 'board'}      # what the app can do, as the spec calls it
DOORS = {door: CALLED.get(door) for door in DOES}              # read from the app itself: what is new there and has no name here is told as unknown


def play(t):
    called, given, sent = [], t['given'], t['when']['inputs']
    desk = Desk(':memory:', opens=t['settings']['open_from'], call=called.append)
    numbers = {}                                               # the app numbers its visits, the spec only names them

    def nr(name):
        return numbers.setdefault(name, len(numbers) + 1)
    with desk.db:
        for name, d in given.get('Dock', {}).items():
            desk.db.execute('insert into arms values (?, ?)', (name, d['length']))
        for name, s in given.get('Ship', {}).items():
            desk.db.execute('insert into ships values (?, ?, ?)', (name, s['length'], s['cargo']))
        for name, s in given.get('Stay', {}).items():
            desk.db.execute('insert into visits values (?, ?, ?, ?, ?, ?)', (nr(name), s['dock']['ref'], s['ship']['ref'], s['slot']['start'], s['slot']['end'], s['status'] == 'left'))
    ref = lambda n: (sent[n] or {}).get('ref')
    do = {'add_dock': lambda: desk.add_arm(ref('id'), sent['length']),
          'register': lambda: desk.add_ship(ref('id'), sent['length'], sent['cargo']),
          'land': lambda: desk.land(ref('ship'), ref('dock'), sent['slot']['start'], sent['slot']['end'], nr(ref('id'))),
          'move': lambda: desk.move(nr(ref('stay')), ref('dock')),
          'depart': lambda: desk.leave(nr(ref('stay')))}[t['when']['command']]
    try:
        do()
        said = {}
    except No as no:
        said = {'refused': [str(no)]}
    names = {n: name for name, n in numbers.items()}
    rows = lambda table: desk.db.execute(f'select * from {table}')
    return {**said, 'state': {
        'Dock': {r['code']: {'length': r['metres']} for r in rows('arms')},
        'Ship': {r['name']: {'length': r['metres'], 'cargo': r['cargo']} for r in rows('ships')},
        'Stay': {names[r['nr']]: {'dock': {'ref': r['arm']}, 'ship': {'ref': r['ship']}, 'slot': {'start': r['start'], 'end': r['stop']},
                                  'status': 'left' if r['gone'] else 'docked'} for r in rows('visits')}},
        'events': [{'event': 'medics.called', 'with': {'id': {'ref': names[int(c.split()[-1])]}}} for c in called]}


for line in sys.stdin:
    ask = json.loads(line)
    if 'hello' in ask:
        answer = {'commands': ['add_dock', 'register', 'land', 'move', 'depart'], 'reasons': 'one', 'words': WORDS, 'doors': DOORS}
    else:
        try:
            answer = play(ask['play'])
        except Exception as e:                                 # what the app does not expect is a crash of the app, and a test must see it
            answer = {'crashed': f'{type(e).__name__}: {e}'}
    print(json.dumps(answer), flush=True)
