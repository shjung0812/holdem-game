// Amounts sent to the server are total chips committed in this betting round.
export function bettingOptions(snapshot, player) {
  const owed = Math.max(0, snapshot.currentBet - player.streetBet);
  const allInTarget = player.streetBet + player.chips;
  const minimumTarget = snapshot.currentBet + snapshot.minimumRaise;
  const canRaise = player.chips > owed;
  const isLegalTarget = target => Number.isSafeInteger(target) && target > snapshot.currentBet &&
    target <= allInTarget && (target >= minimumTarget || target === allInTarget);
  const quarter = snapshot.currentBet + Math.ceil(snapshot.pot / 4);
  const half = snapshot.currentBet + Math.ceil(snapshot.pot / 2);
  return {
    owed,
    presets: [
      { key: 'basic', label: '뻥', target: snapshot.bigBlind, available: snapshot.currentBet === 0 },
      { key: 'double', label: '따당', target: snapshot.currentBet * 2, available: snapshot.currentBet > 0 },
      { key: 'quarter', label: '쿼터', target: quarter, available: true },
      { key: 'half', label: '하프', target: half, available: true },
    ].map(option => ({ ...option, legal: canRaise && option.available && isLegalTarget(option.target) })),
  };
}
