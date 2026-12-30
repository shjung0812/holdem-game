// Approximate a brisk live dealer: one card every 650 ms, in two circuits.
export const DEAL_PITCH_INTERVAL_MS = 650;
export const DEAL_FLIGHT_MS = 420;

export function dealOrder(players, hasCards) {
  const button = players.findIndex(player => player.isDealer);
  if (button < 0) return [];
  return [...players.slice(button + 1), ...players.slice(0, button + 1)]
    .filter(player => hasCards(player));
}

export function dealTimeline(players, hasCards) {
  const order = dealOrder(players, hasCards);
  return [0, 1].flatMap(round => order.map((player, index) => ({
    player, round, delay: (round * order.length + index) * DEAL_PITCH_INTERVAL_MS,
  })));
}
