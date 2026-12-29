export default function (world, inputs) {
  const id = inputs.id?.ref ?? inputs.id;
  const { name, capacity } = inputs;
  const rooms = world.state.Room ?? {};
  const reasons = [];

  // by Admin
  if (!(world.lists.admins ?? []).includes(world.actor)) reasons.push('forbidden');
  if (Object.hasOwn(rooms, id)) reasons.push('duplicate_room');
  if (capacity < 1) reasons.push('invalid_capacity'); // R1
  if (reasons.length) return reasons;

  // R2
  (world.state.Room ??= {})[id] = { name, capacity, open: true };
  world.emit('room.added', { id: { ref: id }, name, capacity });
  return [];
}
