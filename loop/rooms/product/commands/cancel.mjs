export default function (world, inputs) {
  const { now, actor, settings } = world;
  const bookings = world.state.Booking ?? {};
  const id = inputs.booking?.ref;
  // Without the booking, R15-R17 need fields of a thing that is not there: they do not apply.
  if (!Object.hasOwn(bookings, id)) return ['unknown_booking'];
  const booking = bookings[id];
  const reasons = [];

  if (!(world.lists.admins ?? []).includes(actor) && booking.user.ref !== actor) reasons.push('forbidden'); // R15
  if (booking.status !== 'active') reasons.push('not_active'); // R16
  if (booking.slot.start <= now) reasons.push('already_started'); // R17
  if (reasons.length) return reasons;

  // R18
  booking.status = 'cancelled';
  world.emit('booking.cancelled', {
    booking: { ref: id },
    by: { ref: actor },
    late: booking.slot.start - now <= settings.late_minutes,
  });
  return [];
}
