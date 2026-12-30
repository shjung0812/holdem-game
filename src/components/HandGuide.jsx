import { useEffect, useRef, useState } from 'react';
import { HAND_RANKS } from '../handRanks.js';
import './hand-guide.css';

export default function HandGuide({ snapshot, player, onClose }) {
  const [outcome, setOutcome] = useState(null);
  const [loading, setLoading] = useState(false);
  const [retry, setRetry] = useState(0);
  const closeButton = useRef(null);
  const touchStart = useRef(null);
  const knownKey = [...player.holeCards, ...snapshot.board].map(card => `${card.rank}${card.suit}`).join(',');
  const canCalculate = snapshot.showHandProbabilities && player.holeCards.length === 2
    && !player.waitingNextHand && !player.folded
    && (!snapshot.result || (!snapshot.result.foldWin && snapshot.board.length === 5));

  useEffect(() => {
    closeButton.current?.focus();
    const escape = event => { if (event.key === 'Escape') onClose(); };
    window.addEventListener('keydown', escape);
    return () => window.removeEventListener('keydown', escape);
  }, [onClose]);

  useEffect(() => {
    setOutcome(null);
    if (!canCalculate) { setLoading(false); return undefined; }
    setLoading(true);
    let worker;
    let active = true;
    try {
      worker = new Worker(new URL('../handProbabilityWorker.js', import.meta.url), { type: 'module' });
      worker.onmessage = event => { if (active) { setOutcome(event.data); setLoading(false); } };
      worker.onerror = () => { if (active) { setOutcome({ error: '확률을 계산할 수 없어요.' }); setLoading(false); } };
      worker.postMessage({ holeCards: player.holeCards, board: snapshot.board });
    } catch {
      setOutcome({ error: '확률을 계산할 수 없어요.' });
      setLoading(false);
    }
    return () => { active = false; worker?.terminate(); };
  }, [snapshot.code, snapshot.handNumber, player.id, knownKey, canCalculate, retry]);

  const result = outcome?.result;
  return <aside id="hand-guide" className="hand-guide" aria-labelledby="hand-guide-title">
    <div className="hand-guide-heading" onTouchStart={event => { touchStart.current = event.touches[0].clientY; }}
      onTouchEnd={event => { if (touchStart.current !== null && event.changedTouches[0].clientY - touchStart.current > 70) onClose(); touchStart.current = null; }}>
      <div><span className="hand-guide-eyebrow">HAND GUIDE</span><h2 id="hand-guide-title">족보 안내{snapshot.showHandProbabilities ? '와 확률' : ''}</h2></div>
      <button ref={closeButton} type="button" className="hand-guide-close" aria-label="족보 안내 닫기" onClick={onClose}>✕</button>
    </div>
    <p className="hand-guide-intro">위에 있을수록 높은 족보예요. 이름을 누르면 카드 예시를 볼 수 있어요.</p>
    {snapshot.showHandProbabilities ? <div className="hand-guide-context" role="status">
      {!canCalculate ? player.folded && !player.waitingNextHand ? '이번 핸드를 폴드해 확률 표시를 마쳤어요.'
        : snapshot.result?.foldWin ? '핸드가 폴드로 끝나 확률 표시를 마쳤어요.'
        : '내 카드를 받고 핸드에 참가하면 확률을 볼 수 있어요.'
        : loading ? '현재 카드로 확률을 계산하고 있어요…'
        : outcome?.error || '알려진 카드 기준 · 가능한 조합 전체 계산'}
      {result && <small>내 카드와 공용 카드만 사용해요. 승리 확률은 아니에요. 로열 플러시는 스트레이트 플러시에 포함돼요. 반올림으로 합계가 100%와 다를 수 있어요.</small>}
      {outcome?.error && canCalculate && <button type="button" className="hand-guide-retry" onClick={() => setRetry(value => value + 1)}>다시 계산</button>}
      {result?.current !== null && result?.current !== undefined && <strong>현재 내 족보 · {result.categories?.[result.current]?.name}</strong>}
    </div> : <div className="hand-guide-context">이 방은 족보 확률 표시가 꺼져 있어요.</div>}
    <div className="hand-guide-label"><span>족보 순위</span>{snapshot.showHandProbabilities && <span>최종 족보 확률</span>}</div>
    <div className="hand-guide-list">
      {[...HAND_RANKS].reverse().map((rank, index) => {
        const count = result?.categories?.find(item => item.key === rank.key)?.count;
        const percentage = result && count > 0 ? count / result.total * 100 : 0;
        const label = !result || count === undefined ? '—' : percentage > 0 && percentage < .01 ? '<0.01%' : `${percentage.toFixed(2)}%`;
        return <details className="hand-guide-rank" key={rank.name}>
          <summary><span><b>{String(index + 1).padStart(2, '0')}</b> {rank.name}</span>{snapshot.showHandProbabilities && <strong>{label}</strong>}</summary>
          <div className="hand-guide-description"><span>{rank.description}</span><span className="hand-guide-example">예: {rank.example}</span>{rank.name === '스트레이트 플러시' && <span>A·K·Q·J·10이 같은 무늬면 로열 플러시라고 불러요.</span>}</div>
        </details>;
      })}
    </div>
  </aside>;
}
