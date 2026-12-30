import { visibleBurnCount } from '../animations/deal/station.js';
import './dealer-station.css';

export function BurnPile({ boardLength, burnedCardCount, serverNow, boardDealStartedAt, foldedCardCount = 0 }) {
  const animate = !document.hidden && !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const count = burnedCardCount ?? [3, 4, 5].filter(size => boardLength >= size).length;
  const burned = visibleBurnCount(count, serverNow, boardDealStartedAt, animate);
  const total = burned + foldedCardCount;
  return <div className="dealer-burn-pile" data-burn-pile aria-label={`버린 카드 ${total}장`}>
      {Array.from({length:total}, (_, index) => <i key={index} className="pitch-back station-card burn-pile-card" aria-hidden="true" style={{'--burn-index':index, '--spread-x': `${(index % 4) * 2}px`, '--spread-y': `${(index % 3) * -1}px`, '--spread-angle': `${-22 + (index % 5) * 8}deg`}} />)}
  </div>;
}

export default function DealerStation() {
  return <div className="dealer-station" role="group" aria-label="딜러 자리, 카드 덱">
    <div className="dealer-deck" data-dealer-deck aria-label="카드 덱"><i className="pitch-back station-card" aria-hidden="true" /></div>
  </div>;
}
