// Work from the server clock, so a reconnect continues an existing animation.
export function animationTime({ startedAt, endsAt, serverTime, receivedAt }, now, clampElapsed = false) {
  if (![startedAt, endsAt, serverTime, receivedAt, now].every(Number.isFinite)) return null;
  const duration = (endsAt - startedAt) * 1000;
  const offset = (serverTime + (now - receivedAt) / 1000 - startedAt) * 1000;
  const elapsed = clampElapsed ? Math.max(0, offset) : offset;
  return duration > 0 && elapsed < duration ? { elapsed, duration } : null;
}

