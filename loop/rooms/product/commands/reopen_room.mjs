export default function (world, inputs) {
  const rooms = world.state.Room ?? {};
  const id = inputs.room?.ref;
  const room = Object.hasOwn(rooms, id) ? rooms[id] : undefined;
  const reasons = [];

  // by Admin
  if (!(world.lists.admins ?? []).includes(world.actor)) reasons.push('forbidden');
  if (!room) reasons.push('unknown_room');
  // A room stored before Room.open existed has no value: it counts as open.
  if (room && room.open !== false) reasons.push('already_open'); // R22
  if (reasons.length) return reasons;

  // R23
  room.open = true;
  world.emit('room.reopened', { room: { ref: id } });
  return [];
}
