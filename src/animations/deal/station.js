// The current street's burn reaches the pile after the visible motion finishes.
export const BURN_FLIGHT_MS = 550;
export function visibleBurnCount(total, serverNow, startedAt, animate = true) {
  if (total && animate && Number.isFinite(startedAt) && Number.isFinite(serverNow)
      && serverNow < startedAt + BURN_FLIGHT_MS / 1000) return total - 1;
  return total;
}
