#!/usr/bin/env python3
"""Stands between the tests of ../../../room-booking.fll and a running server, in whatever language that was written:

  python3 adapter.py ../../go/roomdesk                             the server in Go, after `go build -o roomdesk .` there
  python3 adapter.py php -S 127.0.0.1:{port} ../../php/index.php   the one in PHP

It starts the server once, on a free port and with a file of its own. For every test it writes the situation in that file, asks what a person would ask, over HTTP, and
reads the file again. It calls no code of the app and never sees what must come out. The agreement: ../../../../apptest/README.md."""
import atexit, datetime, http.client, json, os, socket, subprocess, sys, tempfile, time, zoneinfo

BRUSSELS, EPOCH = zoneinfo.ZoneInfo('Europe/Brussels'), datetime.datetime(1970, 1, 1)
WORDS = {'only a keeper does this': ['forbidden'], 'that room is there already': ['duplicate_room'], 'a room has a seat at least': ['invalid_capacity'],
         'no such room': ['unknown_room'], 'on the quarter of an hour, please': ['off_grid'], 'it ends before it starts': ['invalid_range'],
         'the office is closed then': ['outside_hours'], 'that is too long': ['too_long'], 'that is over': ['in_past'], 'that is too far away': ['too_far'],
         'for how many?': ['invalid_attendees'], 'not enough seats': ['over_capacity'], 'the room is taken': ['conflict'], 'you have enough bookings': ['limit_reached'],
         'no such booking': ['unknown_booking'], 'that is not yours': ['forbidden'], 'it is off already': ['not_active'], 'it has started': ['already_started']}


class Cannot(Exception):
    """this situation cannot be made in the app"""


def said(m):
    """a moment of the spec, minutes on the clock of the office, as the app writes it"""
    t = EPOCH + datetime.timedelta(minutes=m)
    if t.replace(tzinfo=BRUSSELS).astimezone(datetime.timezone.utc).astimezone(BRUSSELS).replace(tzinfo=None) != t:
        raise Cannot('an hour that summer time skips')
    return t.strftime('%Y-%m-%dT%H:%M')


def heard(s):
    return (datetime.datetime.strptime(s, '%Y-%m-%dT%H:%M') - EPOCH) // datetime.timedelta(minutes=1)


hour = lambda m: f'{m // 60:02}:{m % 60:02}'


class Server:
    def __init__(self, command):
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            self.port = s.getsockname()[1]
        folder = tempfile.TemporaryDirectory()
        self.file = os.path.join(folder.name, 'rooms.json')
        self.runs = subprocess.Popen([c.replace('{port}', str(self.port)) for c in command], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     env={**os.environ, 'PORT': str(self.port), 'ROOMS_FILE': self.file, 'TEST_CLOCK': '1'})
        atexit.register(lambda: (self.runs.kill(), self.runs.wait(), folder.cleanup()))
        for _ in range(100):
            try:
                socket.create_connection(('127.0.0.1', self.port)).close()
                return
            except OSError:
                time.sleep(0.05)
        sys.exit('the server does not start')

    def ask(self, path, who, now, body):
        line = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        line.request('POST', path, json.dumps(body), {'X-User': who, 'X-Clock': now, 'Content-Type': 'application/json'})
        answer = line.getresponse()
        text = answer.read()
        line.close()
        if answer.status >= 500:
            raise RuntimeError(f'the server says {answer.status}')
        return json.loads(text)


def play(server, t):
    given, sent, to_do, s = t['given'], t['when']['inputs'], t['when']['command'], t['settings']
    numbers = {name: n for n, name in enumerate(given.get('Booking', {}), 1)}           # the app numbers its bookings, the spec only names them
    ref = lambda n: sent[n]['ref']
    if to_do == 'book' and ref('id') in numbers:
        raise Cannot('the app gives a booking its number itself, so one that is taken cannot be sent')
    office = {'rules': {'keepers': t['lists']['admins'], 'opens': hour(s['open_from']), 'closes': hour(s['open_until']), 'longest': s['max_minutes'], 'daysAhead': s['max_days_ahead'],
                        'perPerson': s['max_active'], 'lateMinutes': s['late_minutes']},
              'rooms': [{'code': code, 'name': r['name'], 'seats': r['capacity']} for code, r in given.get('Room', {}).items()],
              'bookings': [{'nr': numbers[name], 'room': b['room']['ref'], 'by': b['user']['ref'], 'from': said(b['slot']['start']), 'to': said(b['slot']['end']),
                            'people': b['attendees'], 'cancelled': b['status'] == 'cancelled'} for name, b in given.get('Booking', {}).items()],
              'mails': []}
    path, body = {
        'add_room': lambda: ('/rooms', {'code': ref('id'), 'name': sent['name'], 'seats': sent['capacity']}),
        'book': lambda: ('/bookings', {'room': ref('room'), 'from': said(sent['slot']['start']), 'to': said(sent['slot']['end']), 'people': sent['attendees']}),
        'cancel': lambda: (f'/bookings/{numbers.get(ref("booking"), 9999)}/cancel', {})}[to_do]()
    with open(server.file, 'w', encoding='utf-8') as f:
        json.dump(office, f)
    answer = server.ask(path, t['actor'], said(t['now']), body)
    with open(server.file, encoding='utf-8') as f:
        office = json.load(f)
    if to_do == 'book' and 'nr' in answer:
        numbers[ref('id')] = answer['nr']
    names, rooms = {n: name for name, n in numbers.items()}, {r['code']: r for r in office['rooms']}
    bookings = {names.get(b['nr'], f'number {b["nr"]}'): {'room': {'ref': b['room']}, 'user': {'ref': b['by']}, 'slot': {'start': heard(b['from']), 'end': heard(b['to'])},
                'attendees': b['people'], 'status': 'cancelled' if b['cancelled'] else 'active'} for b in office['bookings']}

    def event(m):
        """a mail that goes out, as the event of the spec: what a mail does not say, stands with what it is about"""
        by = {'by': {'ref': m['by']}}
        if m['about'] == 'room':
            r = rooms[m['room']]
            return {'event': 'room.added', 'with': {'id': {'ref': m['room']}, 'name': r['name'], 'capacity': r['seats']}}
        name = names.get(m['booking'], 'another')
        if m['about'] == 'booked':
            return {'event': 'booking.created', 'with': {'id': {'ref': name}, **{f: bookings[name][f] for f in ('room', 'slot', 'attendees')}, 'user': by['by']}}
        return {'event': 'booking.cancelled', 'with': {'booking': {'ref': name}, **by, 'late': m.get('late', False)}}
    return {**({'refused': [answer['error']]} if 'error' in answer else {}), 'events': [event(m) for m in office['mails']],
            'state': {'Room': {c: {'name': r['name'], 'capacity': r['seats']} for c, r in rooms.items()}, 'Booking': bookings}}


if __name__ == '__main__':
    server = Server(sys.argv[1:])
    for line in sys.stdin:
        asked = json.loads(line)
        try:
            answer = {'commands': ['add_room', 'book', 'cancel'], 'reasons': 'one', 'words': WORDS} if 'hello' in asked else play(server, asked['play'])
        except Cannot as why:
            answer = {'cannot': str(why)}
        except Exception as e:                                 # what the app does not expect is a crash of the app, and a test must see it
            answer = {'crashed': f'{type(e).__name__}: {e}'}
        print(json.dumps(answer), flush=True)
