import ChipBank from './ChipBank.jsx';
import PlayingCard from './PlayingCard.jsx';
import PositionBadges from './PositionBadges.jsx';

export default function PlayerSeat({ player, index, isTurn, turnChanged, phase, actionCue, foldedWithCards }) {
  const status = player.waitingNextHand ? '다음 핸드 대기' : player.folded ? '폴드' : player.allIn ? '올인' : '';
  const actionLabel = actionCue?.split(' (')[0];
  const actionType = actionLabel?.startsWith('폴드') ? 'fold'
    : actionLabel?.startsWith('체크') ? 'check'
      : actionLabel?.startsWith('콜') ? 'call' : 'raise';
  const cards = player.holeCards.length
    ? player.holeCards.map(card => <PlayingCard card={card} className={phase === 'revealing' ? 'show-card' : ''} key={`${card.rank}${card.suit}`} />)
    : (!player.folded || foldedWithCards) && phase !== 'lobby'
      ? [0, 1].map(index => <PlayingCard hidden key={index} />)
      : null;

  return <>
    <div data-player-info={player.id} className={`seat-identity info-${index}${isTurn ? ' is-turn' : ''}${player.won ? ' is-winner' : ''}`}>
      <div className="seat-heading">
        <span className="seat-name" title={player.name}>{player.name}</span>
        <PositionBadges positions={player.positionNames} />
      </div>
      {actionLabel ? <span className={`opponent-action cue-${actionType}`}>{actionLabel}</span>
        : (player.rankLabel || status) && <span className="seat-state">{player.rankLabel || status}</span>}
    </div>
    <div data-deal-seat={player.id} className={`seat pos-${index} ${player.won ? 'pot-winner' : ''} ${isTurn ? 'is-turn' : ''} ${turnChanged ? 'turn-arrive' : ''}`}>
      <div className={`seat-cards${player.folded && foldedWithCards ? ' folded-cards' : ''}`}>{cards}</div>
      <div className="seat-stack" role="group" aria-label={`${player.name}님의 남은 칩 ${player.chips.toLocaleString('ko-KR')}`}>
        {player.chips > 0 ? <ChipBank amount={player.chips} /> : <span className="no-chips">0칩</span>}
        {player.chips > 0 && <span className="opponent-mobile-amount" aria-hidden="true">{player.chips.toLocaleString('ko-KR')}</span>}
      </div>
      {phase !== 'lobby' && phase !== 'showdown' && player.streetBet > 0 && <div className="seat-bet">
        <span>베팅 {player.streetBet.toLocaleString('ko-KR')}</span>
      </div>}
    </div>
  </>;
}
