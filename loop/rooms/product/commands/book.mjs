export default function (world, inputs) {
  const id = inputs.id?.ref ?? inputs.id;
  const { slot, attendees } = inputs;
  const { now, actor, settings } = world;
  const rooms = world.state.Room ?? {};
  const bookings = world.state.Booking ?? {};
  const roomId = inputs.room?.ref;
  const room = Object.hasOwn(rooms, roomId) ? rooms[roomId] : undefined;
  const date = (m) => Math.floor(m / 1440);
  const minute = (m) => m - date(m) * 1440;
  const weekday = (m) => (((date(m) + 3) % 7) + 7) % 7;
  const reasons = [];

  if (!room) reasons.push('unknown_room');
  if (Object.hasOwn(bookings, id)) reasons.push('duplicate_booking');
  // A room stored before Room.open existed has no value: it counts as open.
  if (room && room.open === false) reasons.push('room_closed'); // R24
  if (!(slot.start % 15 === 0 && slot.end % 15 === 0)) reasons.push('off_grid'); // R3
  if (slot.end <= slot.start) reasons.push('invalid_range'); // R4
  if (!(weekday(slot.start) <= 4 && minute(slot.start) >= settings.open_from
    && slot.end <= date(slot.start) * 1440 + settings.open_until)) reasons.push('outside_hours'); // R6
  if (slot.end - slot.start > settings.max_minutes) reasons.push('too_long'); // R7
  if (slot.start < now) reasons.push('in_past'); // R8
  if (date(slot.start) - date(now) > settings.max_days_ahead) reasons.push('too_far'); // R9
  if (attendees < 1) reasons.push('invalid_attendees'); // R10
  if (room && room.capacity >= 10 && attendees * 2 < room.capacity) reasons.push('room_too_big'); // R25
  if (room && attendees > room.capacity) reasons.push('over_capacity'); // R11
  // live: not cancelled, so active or in_use
  const live = Object.values(bookings).filter((b) => b.status !== 'cancelled');
  if (room && live.some((b) => b.room.ref === roomId
    && b.slot.start < slot.end && slot.start < b.slot.end)) reasons.push('conflict'); // R12
  if (!(world.lists.admins ?? []).includes(actor)
    && live.filter((b) => b.status === 'active' && b.user.ref === actor && b.slot.end > now).length >= settings.max_active) {
    reasons.push('limit_reached'); // R13
  }
  if (reasons.length) return reasons;

  // R14
  (world.state.Booking ??= bookings)[id] = {
    room: { ref: roomId },
    user: { ref: actor },
    slot: { start: slot.start, end: slot.end },
    attendees,
    status: 'active',
  };
  world.emit('booking.created', {
    id: { ref: id },
    room: { ref: roomId },
    user: { ref: actor },
    slot: { start: slot.start, end: slot.end },
    attendees,
  });
  return [];
}
