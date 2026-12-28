import { useEffect, useState } from 'react';

export default function ActionPanel({ snapshot, player, onAction, enabled }) {
  const amountOwed = Math.max(0, snapshot.currentBet - player.streetBet);
  const canRaise = player.chips > amountOwed;
  const allInTarget = player.streetBet + player.chips;
  const minimumTarget = Math.min(snapshot.currentBet + snapshot.minimumRaise, allInTarget);
  const [raiseAmount, setRaiseAmount] = useState(minimumTarget);

  useEffect(() => setRaiseAmount(minimumTarget), [minimumTarget, snapshot.turnPlayerId]);

  if (snapshot.phase === 'lobby' || snapshot.phase === 'showdown' || snapshot.turnPlayerId !== player.id) return null;

  return (
    <div className="actions">
      <button className="action-btn" disabled={!enabled} onClick={() => onAction('fold')}>폴드</button>
      {amountOwed > 0
        ? <button className="action-btn" disabled={!enabled} onClick={() => onAction('call')}>콜 {Math.min(amountOwed, player.chips)}</button>
        : <button className="action-btn" disabled={!enabled} onClick={() => onAction('check')}>체크</button>}
      {canRaise && (
        <div className="raise-wrap">
          <input
            aria-label="레이즈 금액"
            type="number"
            min={minimumTarget}
            max={allInTarget}
            step="1"
            value={raiseAmount}
            disabled={!enabled}
            onChange={event => setRaiseAmount(Number(event.target.value))}
          />
          <button className="action-btn accent" disabled={!enabled} onClick={() => onAction('raise', { amount: raiseAmount })}>레이즈</button>
        </div>
      )}
      {player.chips <= amountOwed && player.chips > 0 && (
        <button className="action-btn" disabled={!enabled} onClick={() => onAction('allin')}>올인</button>
      )}
    </div>
  );
}
