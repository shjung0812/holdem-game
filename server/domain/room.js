import { beginShowdown, revealedRank, settleHand } from './showdown.js';
import { createShuffledDeck } from './cards.js';

const livePlayers = room => room.players.filter(player => !player.folded);
const activePlayers = room => room.players.filter(player => !player.folded && !player.allIn);

function nextPlayerIndex(room, fromIndex, predicate) {
  for (let step = 1; step <= room.players.length; step += 1) {
    const index = (fromIndex + step) % room.players.length;
    if (predicate(room.players[index])) return index;
  }
  return -1;
}

export function createRoom(name, id, code) {
  return {
    code,
    hostId: id,
    players: [{ id, name, chips: 1000, holeCards: [], folded: false, allIn: false, streetBet: 0, handContribution: 0 }],
    handNumber: 0,
    dealerIndex: 0,
    phase: 'lobby',
    deck: [],
    board: [],
    pot: 0,
    currentBet: 0,
    minimumRaise: 20,
    turnIndex: null,
    actedPlayerIds: [],
    smallBlind: 10,
    bigBlind: 20,
    message: '호스트가 게임을 시작하면 첫 핸드가 시작됩니다.',
  };
}

function addContribution(room, player, amount) {
  const paid = Math.min(amount, player.chips);
  player.chips -= paid;
  player.streetBet += paid;
  player.handContribution += paid;
  room.pot += paid;
  player.allIn = player.chips === 0;
  return paid;
}

function advanceStreet(room) {
  if (livePlayers(room).length <= 1) return settleHand(room);
  const streets = ['preflop', 'flop', 'turn', 'river'];
  const currentIndex = streets.indexOf(room.phase);
  if (currentIndex >= streets.length - 1 || activePlayers(room).length <= 1) return beginShowdown(room);

  room.phase = streets[currentIndex + 1];
  room.players.forEach(player => { player.streetBet = 0; });
  room.currentBet = 0;
  room.actedPlayerIds = [];
  if (room.phase === 'flop') room.board.push(room.deck.pop(), room.deck.pop(), room.deck.pop());
  else room.board.push(room.deck.pop());

  room.turnIndex = nextPlayerIndex(room, room.dealerIndex, player => !player.folded && !player.allIn);
  room.message = ({ flop: '플롭이 열렸습니다.', turn: '턴 카드가 열렸습니다.', river: '리버 카드가 열렸습니다.' })[room.phase];
}

export function startHand(room) {
  if (room.players.length < 2) throw new Error('게임을 시작하려면 플레이어가 2명 이상 필요합니다.');
  if (room.handNumber > 0) room.dealerIndex = nextPlayerIndex(room, room.dealerIndex, player => player.chips > 0);
  room.result = null;
  room.reveal = null;
  room.nextHandAt = null;
  room.handNumber += 1;
  room.deck = createShuffledDeck();
  room.board = [];
  room.pot = 0;
  room.currentBet = 0;
  room.minimumRaise = room.bigBlind;
  room.actedPlayerIds = [];
  room.players.forEach(player => {
    player.holeCards = [];
    player.folded = player.chips <= 0;
    player.allIn = false;
    player.streetBet = 0;
    player.handContribution = 0;
  });

  const eligibleIndices = room.players.flatMap((player, index) => player.chips > 0 ? [index] : []);
  if (eligibleIndices.length < 2) throw new Error('게임을 계속하려면 칩이 있는 플레이어가 2명 이상 필요합니다.');
  if (!eligibleIndices.includes(room.dealerIndex)) room.dealerIndex = eligibleIndices[0];
  const smallBlindIndex = eligibleIndices.length === 2
    ? room.dealerIndex
    : nextPlayerIndex(room, room.dealerIndex, player => player.chips > 0);
  const bigBlindIndex = nextPlayerIndex(room, smallBlindIndex, player => player.chips > 0);

  room.players.forEach(player => {
    if (!player.folded) player.holeCards = [room.deck.pop(), room.deck.pop()];
  });
  addContribution(room, room.players[smallBlindIndex], room.smallBlind);
  addContribution(room, room.players[bigBlindIndex], room.bigBlind);
  room.currentBet = Math.max(...room.players.map(player => player.streetBet));
  room.turnIndex = nextPlayerIndex(room, bigBlindIndex, player => !player.folded && !player.allIn);
  room.phase = 'preflop';
  room.message = `핸드 ${room.handNumber} 시작 · 블라인드 ${room.smallBlind}/${room.bigBlind}`;
  const remaining = activePlayers(room);
  if (!remaining.length || (remaining.length === 1 && remaining[0].streetBet >= room.currentBet)) advanceStreet(room);
}

function completeAction(room, player, raised) {
  if (livePlayers(room).length === 1) return settleHand(room);
  if (raised) room.actedPlayerIds = [player.id];
  else if (!room.actedPlayerIds.includes(player.id)) room.actedPlayerIds.push(player.id);

  const active = activePlayers(room);
  const bettingComplete = active.every(candidate =>
    room.actedPlayerIds.includes(candidate.id) && candidate.streetBet === room.currentBet,
  );
  const noMoreBets = active.length === 1 && active[0].streetBet >= room.currentBet;
  if (noMoreBets || bettingComplete) return advanceStreet(room);
  room.turnIndex = nextPlayerIndex(room, room.players.indexOf(player), candidate => !candidate.folded && !candidate.allIn);
  if (room.turnIndex < 0) advanceStreet(room);
}

export function act(room, playerId, action, amount) {
  const player = room.players.find(candidate => candidate.id === playerId);
  if (!player || room.turnIndex === null || room.players[room.turnIndex]?.id !== playerId || player.folded || player.allIn) {
    throw new Error('현재 차례가 아닙니다.');
  }

  const amountOwed = room.currentBet - player.streetBet;
  let raised = false;
  if (action === 'fold') {
    player.folded = true;
    room.message = `${player.name}님 폴드`;
  } else if (action === 'check') {
    if (amountOwed > 0) throw new Error('콜 또는 폴드를 선택해 주세요.');
    room.message = `${player.name}님 체크`;
  } else if (action === 'call' || (action === 'allin' && player.chips <= amountOwed)) {
    if (amountOwed <= 0) throw new Error('체크할 수 있습니다.');
    const paid = addContribution(room, player, amountOwed);
    room.message = `${player.name}님 콜 ${paid}`;
  } else if (action === 'raise' || action === 'allin') {
    const target = action === 'allin' ? player.streetBet + player.chips : amount;
    if (!Number.isInteger(target) || target <= room.currentBet || target > player.streetBet + player.chips) {
      throw new Error('베팅 금액이 올바르지 않습니다.');
    }
    const raiseBy = target - room.currentBet;
    if (raiseBy < room.minimumRaise && target < player.streetBet + player.chips) {
      throw new Error(`최소 레이즈는 ${room.minimumRaise}칩입니다.`);
    }
    addContribution(room, player, target - player.streetBet);
    if (raiseBy >= room.minimumRaise) room.minimumRaise = raiseBy;
    room.currentBet = target;
    room.message = `${player.name}님 ${player.allIn ? '올인' : '레이즈'} ${target}`;
    raised = true;
  } else {
    throw new Error('지원하지 않는 액션입니다.');
  }

  completeAction(room, player, raised);
}

export function toPlayerView(room, playerId) {
  return {
    code: room.code,
    phase: room.phase,
    handNumber: room.handNumber,
    board: room.board,
    pot: room.pot,
    currentBet: room.currentBet,
    minimumRaise: room.minimumRaise,
    turnPlayerId: room.turnIndex === null ? null : room.players[room.turnIndex]?.id,
    players: room.players.map((player, index) => ({
      id: player.id,
      name: player.name,
      chips: player.chips,
      streetBet: player.streetBet,
      folded: player.folded,
      allIn: player.allIn,
      isDealer: index === room.dealerIndex,
      isHost: player.id === room.hostId,
      rankLabel: revealedRank(room, player),
      won: room.result?.players.some(entry => entry.id === player.id && entry.won) ?? false,
      holeCards: player.id === playerId || room.reveal?.shown.includes(player.id) || (room.phase === 'showdown' && !room.result?.foldWin && !player.folded) ? player.holeCards : [],
    })),
    result: room.result ?? null,
    nextHandSeconds: room.nextHandAt ? Math.max(0, Math.ceil((room.nextHandAt - Date.now()) / 1000)) : null,
    message: room.message,
    smallBlind: room.smallBlind,
    bigBlind: room.bigBlind,
  };
}
