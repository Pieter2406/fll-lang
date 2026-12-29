export default function (world, inputs) {
  const { slot } = inputs;
  const { now, actor, settings } = world;
  const bookings = world.state.Booking ?? {};
  const id = inputs.booking?.ref;
  const booking = Object.hasOwn(bookings, id) ? bookings[id] : undefined;
  const date = (m) => Math.floor(m / 1440);
  const minute = (m) => m - date(m) * 1440;
  const weekday = (m) => (((date(m) + 3) % 7) + 7) % 7;
  const reasons = [];

  // by Admin, Member: everyone is one of the two, so it refuses nobody.
  // Without the booking, R40-R42 and R48 need fields of a thing that is not there: they do not apply.
  // The rules about the new slot still do.
  if (!booking) reasons.push('unknown_booking');
  if (booking && !(world.lists.admins ?? []).includes(actor) && booking.user.ref !== actor) reasons.push('forbidden'); // R40
  if (booking && booking.status !== 'active') reasons.push('not_active'); // R41
  if (booking && booking.slot.start <= now) reasons.push('already_started'); // R42
  if (!(slot.start % 15 === 0 && slot.end % 15 === 0)) reasons.push('off_grid'); // R43
  if (slot.end <= slot.start) reasons.push('invalid_range'); // R44
  if (!(weekday(slot.start) <= 4 && minute(slot.start) >= settings.open_from
    && slot.end <= date(slot.start) * 1440 + settings.open_until)) reasons.push('outside_hours'); // R45
  if (slot.end - slot.start > settings.max_minutes) reasons.push('too_long'); // R46
  if (slot.start < now) reasons.push('in_past'); // R47
  // live: not cancelled, so active or in_use
  if (booking && Object.entries(bookings).some(([otherId, b]) => otherId !== id
    && b.status !== 'cancelled'
    && b.room.ref === booking.room.ref
    && b.slot.start < slot.end && slot.start < b.slot.end)) reasons.push('conflict'); // R48
  if (reasons.length) return reasons;

  // R49
  booking.slot = { start: slot.start, end: slot.end };
  world.emit('booking.moved', {
    booking: { ref: id },
    slot: { start: slot.start, end: slot.end },
    by: { ref: actor },
  });
  return [];
}
