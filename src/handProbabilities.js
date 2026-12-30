// Independent browser implementation of the Python final-category contract.
import { HAND_RANKS } from './handRanks.js';

const RANKS = ['2','3','4','5','6','7','8','9','10','J','Q','K','A'];
const SUITS = ['♠','♥','♦','♣'];
const DECK = SUITS.flatMap(suit => RANKS.map(rank => ({ rank, suit })));

function straight(mask) {
  if (mask & (1 << 14)) mask |= 1 << 1;
  for (let high = 14; high >= 5; high--) {
    const run = 31 << (high - 4);
    if ((mask & run) === run) return true;
  }
  return false;
}

// Highest category only; the winner's tie-breaking ranks are not needed.
function category(cards) {
  const counts = new Uint8Array(15);
  const suitCounts = new Uint8Array(4);
  const suitMasks = new Uint32Array(4);
  let mask = 0;
  for (const card of cards) {
    const value = RANKS.indexOf(card.rank) + 2;
    const suit = SUITS.indexOf(card.suit);
    counts[value]++; suitCounts[suit]++; suitMasks[suit] |= 1 << value; mask |= 1 << value;
  }
  const flush = suitCounts.findIndex(n => n >= 5);
  if (flush !== -1 && straight(suitMasks[flush])) return 8;
  let triples = 0, pairs = 0;
  for (const count of counts) {
    if (count >= 4) return 7;
    if (count >= 3) triples++;
    else if (count >= 2) pairs++;
  }
  if (triples && (pairs || triples > 1)) return 6;
  if (flush !== -1) return 5;
  if (straight(mask)) return 4;
  if (triples) return 3;
  if (pairs >= 2) return 2;
  if (pairs) return 1;
  return 0;
}

export function calculateProbabilities(holeCards, board) {
  if (!Array.isArray(holeCards) || holeCards.length !== 2 || !Array.isArray(board) || ![0, 3, 4, 5].includes(board.length)) {
    throw new Error('개인 카드와 공용 카드를 확인해 주세요.');
  }
  const known = [...holeCards, ...board];
  if (known.some(c => !c || typeof c.rank !== 'string' || typeof c.suit !== 'string' || !RANKS.includes(c.rank) || !SUITS.includes(c.suit))) {
    throw new Error('유효하지 않은 카드입니다.');
  }
  const keys = new Set(known.map(c => `${c.rank}${c.suit}`));
  if (keys.size !== known.length) throw new Error('같은 카드를 중복할 수 없습니다.');
  const remaining = DECK.filter(c => !keys.has(`${c.rank}${c.suit}`));
  const missing = 5 - board.length;
  const counts = Array(HAND_RANKS.length).fill(0);
  const hand = [...known, ...Array(missing)];
  let total = 0;
  function enumerate(start, depth) {
    if (depth === missing) { counts[category(hand)]++; total++; return; }
    for (let i = start; i <= remaining.length - (missing - depth); i++) {
      hand[known.length + depth] = remaining[i];
      enumerate(i + 1, depth + 1);
    }
  }
  enumerate(0, 0);
  return {
    counts, total, estimated: false, current: known.length >= 5 ? category(known) : null,
    categories: HAND_RANKS.map((rank, i) => ({key: rank.key, name: rank.name, count: counts[i], probability: counts[i] / total})),
  };
}
