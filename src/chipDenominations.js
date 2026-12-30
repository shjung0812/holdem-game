export const DENOMINATIONS = [[500, 'gold'], [100, 'black'], [25, 'green'], [10, 'blue'], [5, 'red'], [1, 'white']];

// Split each payment separately so two 10-chip payments stay as two 10s.
export function chipStacks(payments) {
  const counts = new Map(DENOMINATIONS.map(([value]) => [value, 0]));
  for (const payment of payments) {
    let remaining = Number.isSafeInteger(payment) && payment > 0 ? payment : 0;
    for (const [value] of DENOMINATIONS) {
      counts.set(value, counts.get(value) + Math.floor(remaining / value));
      remaining %= value;
    }
  }
  return DENOMINATIONS.flatMap(([denomination, color]) => counts.get(denomination)
    ? [{ denomination, color, count: counts.get(denomination) }] : []);
}
