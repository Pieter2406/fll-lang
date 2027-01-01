#!/usr/bin/env python3
"""The docking desk of a space station, a small app of its own: it keeps everything in one SQLite file and says no with the first reason it meets.

  python3 desk.py desk.db arm A1 120                     a docking arm of 120 metres
  python3 desk.py desk.db ship Aurora 80 medicine
  python3 desk.py desk.db land Aurora A1 480 600         from minute 480 to minute 600
  python3 desk.py desk.db move 1 A2
  python3 desk.py desk.db leave 1
  python3 desk.py desk.db board A1

What it must do stands in ../docking.fll. It was not written to look like that spec: other names, other tables, other ids. So
tests/spec/adapter.py stands between the two, and tests/spec/gate.py says whether this app still keeps the rules.
"""
import sqlite3, sys

TABLES = '''
create table if not exists arms (code text primary key, metres integer not null);
create table if not exists ships (name text primary key, metres integer not null, cargo text not null);
create table if not exists visits (nr integer primary key, arm text not null, ship text not null, start integer not null, stop integer not null, gone integer not null default 0);
'''
DAY = 24 * 60


class No(Exception):
    """the desk refuses; the text says why"""


class Desk:
    def __init__(self, path, opens=6 * 60, call=print):
        self.db, self.opens, self.call = sqlite3.connect(path), opens, call        # call: how the medics are told
        self.db.row_factory = sqlite3.Row
        self.db.executescript(TABLES)

    def one(self, table, key, value, why):
        row = self.db.execute(f'select * from {table} where {key} = ?', (value,)).fetchone()
        if row is None:
            raise No(why)
        return row

    def free(self, arm, start, stop, but=None):
        if self.db.execute('select 1 from visits where arm = ? and not gone and start < ? and ? < stop and nr is not ?', (arm, stop, start, but)).fetchone():
            raise No('arm is taken')

    def add_arm(self, code, metres):
        with self.db:
            if self.db.execute('select 1 from arms where code = ?', (code,)).fetchone():
                raise No('arm exists')
            self.db.execute('insert into arms values (?, ?)', (code, metres))

    def add_ship(self, name, metres, cargo):
        with self.db:
            if self.db.execute('select 1 from ships where name = ?', (name,)).fetchone():
                raise No('ship exists')
            self.db.execute('insert into ships values (?, ?, ?)', (name, metres, cargo))

    def land(self, ship, arm, start, stop, nr=None):
        with self.db:
            if nr is not None and self.db.execute('select 1 from visits where nr = ?', (nr,)).fetchone():
                raise No('visit exists')
            place, vessel = self.one('arms', 'code', arm, 'no such arm'), self.one('ships', 'name', ship, 'no such ship')
            if vessel['cargo'] == 'explosives':
                raise No('no explosives')
            if vessel['metres'] > place['metres']:
                raise No('ship too long')
            if stop <= start:
                raise No('ends before it starts')
            if start % DAY < self.opens and vessel['cargo'] != 'medicine':         # medicine may come at night
                raise No('desk is closed')
            self.free(arm, start, stop)
            nr = self.db.execute('insert into visits (nr, arm, ship, start, stop) values (?, ?, ?, ?, ?)', (nr, arm, ship, start, stop)).lastrowid
        if vessel['cargo'] == 'medicine':
            self.call(f'medics to visit {nr}')
        return nr

    def move(self, nr, arm):
        with self.db:
            visit, place = self.one('visits', 'nr', nr, 'no such visit'), self.one('arms', 'code', arm, 'no such arm')
            if visit['gone']:
                raise No('already gone')
            if self.one('ships', 'name', visit['ship'], 'no such ship')['metres'] > place['metres']:
                raise No('ship too long')
            self.free(arm, visit['start'], visit['stop'], but=nr)
            self.db.execute('update visits set arm = ? where nr = ?', (arm, nr))

    def leave(self, nr):
        with self.db:
            if self.one('visits', 'nr', nr, 'no such visit')['gone']:
                raise No('already gone')
            self.db.execute('update visits set gone = 1 where nr = ?', (nr,))

    def board(self, arm):
        return self.db.execute('select * from visits where arm = ? and not gone order by start', (arm,)).fetchall()


DOES = {'arm': Desk.add_arm, 'ship': Desk.add_ship, 'land': Desk.land, 'move': Desk.move, 'leave': Desk.leave, 'board': Desk.board}        # all that somebody can ask of it


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    desk, what, words = Desk(sys.argv[1]), sys.argv[2], [int(w) if w.isdigit() else w for w in sys.argv[3:]]
    try:
        got = DOES[what](desk, *words)
    except No as no:
        sys.exit(f'No: {no}')
    except (KeyError, TypeError):
        sys.exit(__doc__)
    for line in got if isinstance(got, list) else [got]:
        print(' '.join(str(x) for x in line) if isinstance(line, sqlite3.Row) else f'visit {line}' if line else 'done')


if __name__ == '__main__':
    main()
