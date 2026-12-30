<?php
// The meeting rooms of an office, once more, now in PHP: the same questions, the same answers and the same file as the server in Go.
//
//   PORT=8080 ROOMS_FILE=rooms.json php -S 127.0.0.1:8080 index.php
//
// Who asks stands in the header X-User: the login in front of this server puts it there. ../README.md has the whole agreement.
declare(strict_types=1);

date_default_timezone_set('Europe/Brussels');

/** A refusal: the status, and the reason in words. */
class No extends Exception
{
}

function no(int $status, string $why): never
{
    throw new No($why, $status);
}

function at(string $text): DateTimeImmutable
{
    return DateTimeImmutable::createFromFormat('!Y-m-d\TH:i', $text) ?: no(400, 'that is no time');
}

/** whole minutes from one moment to another */
function minutes(DateTimeImmutable $from, DateTimeImmutable $to): int
{
    return intdiv($to->getTimestamp() - $from->getTimestamp(), 60);
}

class Office
{
    public function __construct(public array $data)
    {
    }

    private function isKeeper(string $who): bool
    {
        return in_array($who, $this->data['rules']['keepers'], true);
    }

    private function room(string $code): ?array
    {
        return current(array_filter($this->data['rooms'], fn($r) => $r['code'] === $code)) ?: null;
    }

    public function addRoom(string $who, array $sent): array
    {
        if (!$this->isKeeper($who)) no(403, 'only a keeper does this');
        if ($this->room($sent['code'])) no(409, 'that room is there already');
        if ($sent['seats'] < 1) no(422, 'a room has a seat at least');
        $this->data['rooms'][] = ['code' => $sent['code'], 'name' => $sent['name'], 'seats' => $sent['seats']];
        $this->data['mails'][] = ['about' => 'room', 'room' => $sent['code'], 'by' => $who];
        return $sent;
    }

    public function book(string $who, array $sent, DateTimeImmutable $now): array
    {
        $rules = $this->data['rules'];
        $from = at($sent['from']);
        $to = at($sent['to']);
        $room = $this->room($sent['room']) ?? no(404, 'no such room');
        if ((int) $from->format('i') % 15 || (int) $to->format('i') % 15) no(422, 'on the quarter of an hour, please');
        if ($to <= $from) no(422, 'it ends before it starts');
        $weekend = (int) $from->format('N') > 5;
        if ($weekend || $from->format('H:i') < $rules['opens'] || $to->format('Y-m-d') !== $from->format('Y-m-d') || $to->format('H:i') > $rules['closes']) no(422, 'the office is closed then');
        if (minutes($from, $to) > $rules['longest']) no(422, 'that is too long');
        if ($from < $now) no(422, 'that is over');
        if ($from >= $now->modify('midnight')->modify('+' . ($rules['daysAhead'] + 1) . ' days')) no(422, 'that is too far away');
        if ($sent['people'] < 1) no(422, 'for how many?');
        if ($sent['people'] > $room['seats']) no(422, 'not enough seats');
        $stands = array_filter($this->data['bookings'], fn($b) => !$b['cancelled']);
        foreach ($stands as $b) {
            if ($b['room'] === $room['code'] && at($b['from']) < $to && $from < at($b['to'])) no(409, 'the room is taken');
        }
        $mine = array_filter($stands, fn($b) => $b['by'] === $who && at($b['to']) > $now);
        if (!$this->isKeeper($who) && count($mine) >= $rules['perPerson']) no(409, 'you have enough bookings');
        $nr = max([0, ...array_column($this->data['bookings'], 'nr')]) + 1;
        $this->data['bookings'][] = ['nr' => $nr, 'room' => $room['code'], 'by' => $who, 'from' => $sent['from'], 'to' => $sent['to'], 'people' => $sent['people'], 'cancelled' => false];
        $this->data['mails'][] = ['about' => 'booked', 'booking' => $nr, 'by' => $who];
        return ['nr' => $nr];
    }

    public function cancel(string $who, int $nr, DateTimeImmutable $now): array
    {
        $i = array_search($nr, array_column($this->data['bookings'], 'nr'), true);
        if ($i === false) no(404, 'no such booking');
        $b = &$this->data['bookings'][$i];
        if ($b['by'] !== $who && !$this->isKeeper($who)) no(403, 'that is not yours');
        if ($b['cancelled']) no(409, 'it is off already');
        if (at($b['from']) <= $now) no(409, 'it has started');
        $b['cancelled'] = true;
        $late = minutes($now, at($b['from'])) <= $this->data['rules']['lateMinutes'];
        $this->data['mails'][] = ['about' => 'cancelled', 'booking' => $nr, 'by' => $who, 'late' => $late];
        return ['nr' => $nr];
    }

    public function day(string $code, string $day): array
    {
        $out = array_filter($this->data['bookings'], fn($b) => $b['room'] === $code && !$b['cancelled'] && str_starts_with($b['from'], $day));
        usort($out, fn($a, $b) => $a['from'] <=> $b['from']);
        return $out;
    }
}

function answer(Office $office): array
{
    $who = $_SERVER['HTTP_X_USER'] ?? '';
    if ($who === '') no(401, 'who are you?');
    $now = getenv('TEST_CLOCK') === '1' ? at($_SERVER['HTTP_X_CLOCK']) : new DateTimeImmutable();
    $asked = $_SERVER['REQUEST_METHOD'] . ' ' . parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
    $sent = json_decode(file_get_contents('php://input') ?: '[]', true) ?? no(400, 'that is not understood');
    return match (1) {
        preg_match('~^POST /rooms$~', $asked) => [201, $office->addRoom($who, $sent)],
        preg_match('~^POST /bookings$~', $asked) => [201, $office->book($who, $sent, $now)],
        preg_match('~^POST /bookings/(\d+)/cancel$~', $asked, $m) => [200, $office->cancel($who, (int) $m[1], $now)],
        preg_match('~^GET /rooms/([^/]+)/([\d-]+)$~', $asked, $m) => [200, $office->day(rawurldecode($m[1]), $m[2])],
        default => no(404, 'nothing here'),
    };
}

$file = fopen(getenv('ROOMS_FILE'), 'r+');
flock($file, LOCK_EX);                                         // one question at a time
$office = new Office(json_decode(stream_get_contents($file), true));
try {
    [$status, $out] = answer($office);
    if ($_SERVER['REQUEST_METHOD'] !== 'GET') {
        ftruncate($file, 0);
        rewind($file);
        fwrite($file, json_encode($office->data, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_THROW_ON_ERROR));
    }
} catch (No $no) {
    [$status, $out] = [$no->getCode(), ['error' => $no->getMessage()]];
}
http_response_code($status);
header('Content-Type: application/json');
echo json_encode($out);
