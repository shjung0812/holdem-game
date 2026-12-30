import { useDealAnimation } from '../animations/deal/useDealAnimation.js';
import { playBoardDeal } from '../animations/deal/board.js';
import './opening-deal.css';

export default function BoardDeal({ count, startedAt, endsAt, serverTime, receivedAt }) {
  const overlay = useDealAnimation({ count, startedAt, endsAt, serverTime, receivedAt }, playBoardDeal);
  return <div className="opening-deal board-deal" ref={overlay} aria-hidden="true" />;
}
