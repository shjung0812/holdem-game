import { useState } from 'react';
import AutoStartToggle from './AutoStartToggle.jsx';
import './hand-result.css';

function outcome(player) {
  if (!player.played) return '관전';
  if (player.won) return player.split ? '공동 승리' : '승리';
  return player.folded ? '폴드 · 패배' : '패배';
}

export default function HandResult({ snapshot, me, onNext, onAutoStart }) {
  const [starting, setStarting] = useState(false);
  const { players, foldWin } = snapshot.result;
  const mine = players.find(player => player.id === me.id);
  const seconds = snapshot.nextHandSeconds;
  const final = snapshot.players.filter(player => player.chips > 0).length < 2;
  async function startNow() {
    setStarting(true);
    try { await onNext(); } finally { setStarting(false); }
  }

  return (
    <section className="hand-result" aria-label="핸드 결과">
      <div className="result-summary" role="status">
        <small>{foldWin ? '폴드로 종료' : '쇼다운'} · 핸드 {snapshot.handNumber}</small>
        <h2>내 결과 · {me.waitingNextHand ? '다음 핸드 대기' : mine ? outcome(mine) : '관전'}</h2>
        {snapshot.lastAction && <p>최근 행동 · {snapshot.lastAction.playerId === me.id ? '나' : `${snapshot.lastAction.name}님`} {snapshot.lastAction.action}</p>}
        {mine && <p>{mine.rank && mine.rank + ' · '}이번 핸드 손익 {mine.net > 0 ? '+' : ''}{mine.net.toLocaleString('ko-KR')}칩</p>}
      </div>
      <ul aria-label="팟 획득 내역">
        {players.filter(player => player.won).map(player => (
          <li key={player.id}><strong>{player.name}</strong> · {player.rank || '폴드 승리'} · {player.payout.toLocaleString('ko-KR')}칩 획득</li>
        ))}
      </ul>
      <div className="result-next">
        {!final && !snapshot.closingReason && <AutoStartToggle enabled={snapshot.autoStart} isHost={me.isHost} onChange={onAutoStart} />}
        {snapshot.closingReason ? <strong>마지막 핸드 정산을 마쳤습니다. 방을 종료합니다.</strong> : final ? <strong>테이블 종료 · {snapshot.players.find(player => player.chips > 0)?.name} 최종 승리</strong> : <>
          {me.isHost && <button className="next-hand" disabled={starting} onClick={startNow}>다음 핸드 바로 시작 <span aria-hidden="true">→</span></button>}
          {snapshot.autoStart && seconds !== null ? <span role="timer">{seconds}초 후 자동 시작</span> : <span>호스트의 시작을 기다리는 중</span>}
        </>}
      </div>
    </section>
  );
}
