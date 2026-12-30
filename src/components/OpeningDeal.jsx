import { useDealAnimation } from '../animations/deal/useDealAnimation.js';
import { playOpeningDeal } from '../animations/deal/opening.js';
import './opening-deal.css';

export default function OpeningDeal({ players, dealStartedAt, dealEndsAt, serverTime, receivedAt }) {
  const overlay = useDealAnimation({ players, startedAt:dealStartedAt, endsAt:dealEndsAt, serverTime, receivedAt }, playOpeningDeal, true);
  return <div className="opening-deal" ref={overlay} aria-hidden="true" />;
}
