import ChipBank from './ChipBank.jsx';
import PlayingCard from './PlayingCard.jsx';
import PositionBadges from './PositionBadges.jsx';

export default function PlayerSeat({ player, index, isTurn, turnChanged, phase, maxStack, actionCue }) {
  const status = player.waitingNextHand ? '다음 핸드 대기' : player.folded ? 'FOLDED' : player.allIn ? 'ALL IN' : '';
  const actionLabel = actionCue?.split(' (')[0];
  const actionType = actionLabel?.startsWith('폴드') ? 'fold'
    : actionLabel?.startsWith('체크') ? 'check'
      : actionLabel?.startsWith('콜') ? 'call'
        : actionLabel?.startsWith('레이즈') || actionLabel?.startsWith('올인') ? 'raise' : 'other';
  const cards = player.holeCards.length
    ? player.holeCards.map(card => <PlayingCard card={card} className={phase === 'revealing' ? 'show-card' : ''} key={`${card.rank}${card.suit}`} />)
    : !player.folded && phase !== 'lobby'
      ? [0, 1].map(index => <PlayingCard hidden key={index} />)
      : null;

  return (
    <div data-deal-seat={player.id} className={`seat pos-${index} ${player.won ? 'pot-winner' : ''} ${isTurn ? 'is-turn' : ''} ${turnChanged ? 'turn-arrive' : ''} ${actionCue ? `has-action-cue cue-${actionType}` : ''}`}>
      {actionCue && <div className={`seat-action-cue cue-${actionType}`} aria-hidden="true">{actionLabel}</div>}
      <div className="seat-heading"><span className="monogram" aria-hidden="true">{Array.from(player.name)[0]}</span><div className="seat-name">
        {player.name}{player.isDealer && <em aria-label="딜러">D</em>}
      </div>
      <PositionBadges positions={player.positionNames} />
      </div>
      <div className="seat-stack" role="group" aria-label={`${player.name}님의 남은 칩 ${player.chips.toLocaleString('ko-KR')}`}>
        <span className="stack-display">
          {player.chips > 0 && <ChipBank amount={player.chips} />}
          <span className="opponent-balance">보유 <span className="opponent-mobile-amount">{player.chips.toLocaleString('ko-KR')}</span>{player.chips === 0 && <span className="opponent-empty">없음</span>}</span>
        </span>
        <span className="opponent-stack-meter" title="테이블에서 가장 많은 보유 칩 대비" aria-hidden="true">
          <span style={{ width: `${maxStack > 0 ? player.chips / maxStack * 100 : 0}%` }} />
        </span>
      </div>
      <div className="seat-cards">{cards}</div>
      <span className="show-rank">{player.rankLabel || status}</span>
      <div className="seat-bet">
        {phase !== 'lobby' && phase !== 'showdown' && <>
          {player.streetBet > 0 && <ChipBank amount={player.streetBet} kind="bet-chips" />}
          <span>베팅 {player.streetBet.toLocaleString('ko-KR')}</span>
        </>}
      </div>
    </div>
  );
}
