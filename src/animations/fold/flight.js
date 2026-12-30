// Keep motion decisions independent of the React lifecycle so variants are easy to replace.
export function foldFlightPath(start, end, random = Math.random, targetScale = .62) {
  const dx = end.x - start.x, dy = end.y - start.y;
  const distance = Math.hypot(dx, dy) || 1;
  const bend = (random() * 2 - 1) * Math.min(75, distance * .22);
  const middle = { x: start.x + dx * .5 - dy / distance * bend,
    y: start.y + dy * .5 + dx / distance * bend - Math.min(28, distance * .08) };
  const turns = (random() < .5 ? -1 : 1) * (1 + random() * 1.25);
  const angle = (random() * 24 - 12);
  const pose = (point, degrees, scale) => `translate(${point.x}px, ${point.y}px) translate(-50%, -50%) rotate(${degrees}deg) scale(${scale})`;
  return [
    { offset: 0, transform: pose(start, angle, 1), opacity: 1 },
    { offset: .5, transform: pose(middle, angle + turns * 180, .92), opacity: 1 },
    { offset: 1, transform: pose(end, angle + turns * 360, targetScale), opacity: 1 },
  ];
}
