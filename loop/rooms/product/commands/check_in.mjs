export default function (world, inputs) {
  const { now, actor, settings } = world;
  const bookings = world.state.Booking ?? {};
  const id = inputs.booking?.ref;
  // Without the booking, R30-R33 need fields of a thing that is not there: they do not apply.
  if (!Object.hasOwn(bookings, id)) return ['unknown_booking'];
  const booking = bookings[id];
  const reasons = [];

  if (booking.user.ref !== actor) reasons.push('forbidden'); // R30
  if (booking.status !== 'active') reasons.push('not_active'); // R31
  if (booking.slot.start - now > settings.early_minutes) reasons.push('too_early'); // R32
  if (now >= booking.slot.end) reasons.push('too_late'); // R33
  if (reasons.length) return reasons;

  // R34
  booking.status = 'in_use';
  world.emit('booking.checked_in', {
    booking: { ref: id },
    by: { ref: actor },
  });
  return [];
}
