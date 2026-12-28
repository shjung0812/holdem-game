import { compareScores, scoreHand } from './cards.js';

const ranks = ['하이 카드', '원 페어', '투 페어', '트리플', '스트레이트', '플러시', '풀 하우스', '포카드', '스트레이트 플러시'];

// Each step exposes only the cards that have reached the table.
export function beginShowdown(room) {
  const afterDealer = [...room.players.slice(room.dealerIndex + 1), ...room.players.slice(0, room.dealerIndex + 1)];
  room.reveal = {
    pending: afterDealer.filter(player => !player.folded).map(player => player.id),
    shown: [],
    delay: 1000,
  };
  room.phase = 'revealing';
  room.turnIndex = null;
  room.message = '쇼다운 합니다';
}

export function advanceShowdown(room) {
  const reveal = room.reveal;
  if (reveal.pending.length) {
    reveal.shown.push(reveal.pending.shift());
    room.message = '플레이어 패 공개';
    reveal.delay = reveal.pending.length ? 150 : room.board.length === 5 ? 500 : 700;
  } else if (room.board.length < 5) {
    const count = room.board.length === 0 ? 3 : 1;
    for (let i = 0; i < count; i++) room.board.push(room.deck.pop());
    room.message = ({ 3: '플롭 공개', 4: '턴 공개', 5: '리버 공개' })[room.board.length];
    reveal.delay = room.board.length === 5 ? 500 : 700;
  } else {
    room.reveal = null;
    settleHand(room);
  }
}

export function revealedRank(room, player) {
  if (room.reveal?.shown.includes(player.id) && room.board.length >= 3) {
    return ranks[scoreHand([...player.holeCards, ...room.board])[0]];
  }
  return room.result?.players.find(entry => entry.id === player.id)?.rank || '';
}

export function settleHand(room) {
  const live = room.players.filter(player => !player.folded);
  const foldWin = live.length === 1;
  const scores = new Map();
  if (!foldWin) {
    for (const player of live) scores.set(player.id, scoreHand([...room.board, ...player.holeCards]));
  }

  const results = room.players.map(player => ({
    id: player.id, name: player.name, payout: 0, refund: 0, won: false, split: false,
    rank: scores.has(player.id) ? ranks[scores.get(player.id)[0]] : '',
    played: player.holeCards.length > 0, folded: player.folded,
  }));
  const entries = new Map(results.map(result => [result.id, result]));
  const levels = [...new Set(room.players.map(p => p.handContribution).filter(Boolean))].sort((a, b) => a - b);
  let previous = 0;

  for (const level of levels) {
    const contributors = room.players.filter(player => player.handContribution >= level);
    const amount = (level - previous) * contributors.length;
    previous = level;
    if (contributors.length === 1 && !foldWin) {
      entries.get(contributors[0].id).refund += amount;
      continue;
    }
    const eligible = foldWin ? live : contributors.filter(player => !player.folded);
    const winners = foldWin ? live : eligible.filter(player =>
      eligible.every(other => compareScores(scores.get(player.id), scores.get(other.id)) >= 0));
    winners.forEach((player, index) => {
      const result = entries.get(player.id);
      result.payout += Math.floor(amount / winners.length) + Number(index < amount % winners.length);
      result.won = true;
      if (winners.length > 1) result.split = true;
    });
  }

  for (const player of room.players) {
    const result = entries.get(player.id);
    player.chips += result.payout + result.refund;
    result.net = result.payout + result.refund - player.handContribution;
  }
  room.result = { foldWin, players: results };
  room.phase = 'showdown';
  room.turnIndex = null;
  room.message = results.filter(result => result.won).map(result =>
    `${result.name} · ${foldWin ? '폴드 승리' : result.rank} · ${result.payout.toLocaleString('ko-KR')}칩 획득`
  ).join(' / ');
}
