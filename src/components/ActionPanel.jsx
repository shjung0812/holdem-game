import { useState } from 'react';
import { bettingOptions } from '../bettingPresets.js';
import './action-panel.css';

export default function ActionPanel({ snapshot, player, onAction, enabled }) {
  const { owed, presets } = bettingOptions(snapshot, player);
  const [pending, setPending] = useState(false);
  const myTurn = snapshot.turnPlayerId === player.id && !player.folded && !player.allIn;
  const canAct = enabled && myTurn && !pending;
  async function submit(action, extra) {
    if (!canAct) return;
    setPending(true);
    try { await onAction(action, extra); } finally { setPending(false); }
  }

  return (
    <div className="actions betting-actions" aria-label="베팅 행동">
      <button className="action-btn" disabled={!canAct} onClick={() => submit('fold')}>다이 <small>폴드</small></button>
      <button className="action-btn" disabled={!canAct || owed !== 0} onClick={() => submit('check')}>체크</button>
      <button className="action-btn" disabled={!canAct || owed === 0 || player.chips <= 0} onClick={() => submit('call')}>
        콜 {owed > 0 && <small>낼 칩 {Math.min(owed, player.chips).toLocaleString('ko-KR')}</small>}
      </button>
      <button className="action-btn" disabled={!canAct || player.chips <= 0} onClick={() => submit('allin')}>
        올인 <small>낼 칩 {player.chips.toLocaleString('ko-KR')}</small>
      </button>
      {presets.map(option => (
        <button key={option.key} className="action-btn" disabled={!canAct || !option.legal}
          title={option.legal ? `이번 라운드 총 ${option.target.toLocaleString('ko-KR')}칩` : '현재 베팅 조건에서 선택할 수 없습니다'}
          onClick={() => submit('raise', { amount: option.target })}>
          {option.label} {option.legal && <small>총 {option.target.toLocaleString('ko-KR')}</small>}
        </button>
      ))}
      <details className="betting-help">
        <summary>베팅 기준</summary>
        <p>표시된 금액은 이번 라운드의 총 베팅액입니다. 쿼터와 하프는 현재 팟의 25%, 50%를 현재 베팅액에 더합니다. 소수점은 올립니다.</p>
      </details>
    </div>
  );
}
