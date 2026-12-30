import { visibleBurnCount } from '../animations/deal/station.js';
import './dealer-station.css';

export function BurnPile({ boardLength, burnedCardCount, serverNow, boardDealStartedAt }) {
  const animate = !document.hidden && !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const count = burnedCardCount ?? [3, 4, 5].filter(size => boardLength >= size).length;
  const burned = visibleBurnCount(count, serverNow, boardDealStartedAt, animate);
  return <div className="dealer-burn-pile" data-burn-pile aria-label={`버린 카드 ${burned}장`}>
      {Array.from({length:burned}, (_, index) => <i key={index} className="pitch-back station-card burn-pile-card" aria-hidden="true" style={{'--burn-index':index}} />)}
  </div>;
}

export default function DealerStation() {
  return <div className="dealer-station" role="group" aria-label="딜러 자리, 카드 덱">
    <div className="dealer-deck" data-dealer-deck aria-label="카드 덱"><i className="pitch-back station-card" aria-hidden="true" /></div>
  </div>;
}
