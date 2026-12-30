import ChipBank from './ChipBank.jsx';
import PlayingCard from './PlayingCard.jsx';
import PositionBadges from './PositionBadges.jsx';
import './player-hand.css';

export default function PlayerHand({ player, handNumber, isTurn }) {
  return (
    <section data-deal-seat={player.id} className={`player-hand ${player.won ? 'pot-winner' : ''} ${isTurn ? 'on-turn' : ''}`} aria-label="내 패와 보유 칩">
      <div>
        <h2>내 패 {player.isDealer && <small>딜러</small>} <PositionBadges positions={player.positionNames} /></h2>
        {player.holeCards.length ? (
          <div className={`pocket-cards${player.folded ? ' folded-cards' : ''}`} key={handNumber}>
            {player.holeCards.map(card => (
              <PlayingCard card={card} key={card.rank + card.suit} />
            ))}
          </div>
        ) : <p className="hand-waiting">{player.waitingNextHand ? '다음 핸드부터 참가합니다' : '카드 대기 중'}</p>}
      </div>
      <div className="player-balance">
        <div className="hero-name">{player.name}</div>
        {player.rankLabel && <span className="show-rank">{player.rankLabel}</span>}
        <h2>내 보유 칩</h2>
        <p className="balance-amount"><strong>{player.chips.toLocaleString('ko-KR')}</strong> 칩</p>
        {player.chips > 0 ? <ChipBank amount={player.chips} /> : <span className="no-chips">없음</span>}
        <div className="my-bet">
          {player.streetBet > 0 && <ChipBank amount={player.streetBet} kind="bet-chips" />}
          <span>베팅 <strong>{player.streetBet.toLocaleString('ko-KR')}</strong></span>
        </div>
        <div className="hero-status">{player.waitingNextHand ? '다음 핸드 대기' : player.folded ? '폴드' : player.allIn ? '올인' : ''}</div>
      </div>
    </section>
  );
}
