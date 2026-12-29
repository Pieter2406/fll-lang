export default function (world, inputs) {
  const { now, actor, settings } = world;
  const rooms = world.state.Room ?? {};
  const bookings = world.state.Booking ?? {};
  const id = inputs.room?.ref;
  const room = Object.hasOwn(rooms, id) ? rooms[id] : undefined;
  const reasons = [];

  // by Admin
  if (!(world.lists.admins ?? []).includes(actor)) reasons.push('forbidden');
  if (!room) reasons.push('unknown_room');
  if (room && !room.open) reasons.push('already_closed'); // R20
  if (Object.values(bookings).some((b) => b.room.ref === id && b.status === 'in_use')) reasons.push('in_use_now'); // R50
  if (reasons.length) return reasons;

  // R21
  room.open = false;
  world.emit('room.closed', { room: { ref: id } });

  // R51
  for (const [bookingId, b] of Object.entries(bookings)) {
    if (b.room.ref !== id || b.status !== 'active' || !(b.slot.start > now)) continue;
    b.status = 'cancelled';
    world.emit('booking.cancelled', {
      booking: { ref: bookingId },
      by: { ref: actor },
      late: b.slot.start - now <= settings.late_minutes,
    });
  }
  return [];
}
