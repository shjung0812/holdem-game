// Categories match backend/domain/cards.py, from weakest to strongest.
export const HAND_RANKS = [
  { name: '하이 카드', description: '아래 족보가 없을 때 가장 높은 카드', example: 'A♠ J♥ 9♦ 6♣ 3♠' },
  { name: '원 페어', description: '같은 숫자 카드 두 장', example: 'A♠ A♥ J♦ 7♣ 3♠' },
  { name: '투 페어', description: '서로 다른 숫자의 페어 두 쌍', example: 'A♠ A♥ 7♦ 7♣ 3♠' },
  { name: '트리플', description: '같은 숫자 카드 세 장', example: 'K♠ K♥ K♦ 8♣ 3♠' },
  { name: '스트레이트', description: '숫자가 연속된 카드 다섯 장', example: '9♠ 8♥ 7♦ 6♣ 5♠' },
  { name: '플러시', description: '같은 무늬 카드 다섯 장', example: 'A♠ J♠ 9♠ 6♠ 3♠' },
  { name: '풀 하우스', description: '트리플 한 개와 다른 숫자의 페어 한 개', example: 'K♠ K♥ K♦ 8♣ 8♠' },
  { name: '포카드', description: '같은 숫자 카드 네 장', example: 'Q♠ Q♥ Q♦ Q♣ 3♠' },
  { name: '스트레이트 플러시', description: '같은 무늬로 이어지는 숫자 다섯 장', example: '9♠ 8♠ 7♠ 6♠ 5♠' },
];

const RANKS = ['2','3','4','5','6','7','8','9','10','J','Q','K','A'];
const SUITS = ['♠','♥','♦','♣'];
const DECK = SUITS.flatMap(suit => RANKS.map((rank, i) => ({ rank, suit, value: i + 2 })));

function straight(mask) {
  if (mask & (1 << 14)) mask |= 1 << 1;
  for (let high = 14; high >= 5; high--) {
    const run = 31 << (high - 4);
    if ((mask & run) === run) return true;
  }
  return false;
}

// Determine only the highest category; five-card tie breakers are not needed.
export function category(cards) {
  const counts = new Uint8Array(15);
  const suitCounts = new Uint8Array(4);
  const suitMasks = new Uint32Array(4);
  let mask = 0;
  for (const card of cards) {
    const value = RANKS.indexOf(String(card.rank)) + 2;
    const suit = SUITS.indexOf(card.suit);
    if (value < 2 || suit < 0) throw new Error('알 수 없는 카드입니다.');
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

export function calculateProbabilities(holeCards, board, sampleCount = 30000, random = Math.random) {
  if (holeCards.length !== 2 || ![0, 3, 4, 5].includes(board.length)) throw new Error('카드가 준비되지 않았어요.');
  const known = [...holeCards, ...board];
  const keys = new Set(known.map(c => `${c.rank}${c.suit}`));
  if (keys.size !== known.length || known.some(c => !RANKS.includes(String(c.rank)) || !SUITS.includes(c.suit))) throw new Error('카드를 확인해 주세요.');
  const remaining = DECK.filter(c => !keys.has(`${c.rank}${c.suit}`));
  const missing = 5 - board.length;
  const counts = Array(HAND_RANKS.length).fill(0);
  let total = 0;
  if (missing <= 2) {
    const added = [];
    function enumerate(start) {
      if (added.length === missing) { counts[category([...known, ...added])]++; total++; return; }
      for (let i = start; i <= remaining.length - (missing - added.length); i++) {
        added.push(remaining[i]); enumerate(i + 1); added.pop();
      }
    }
    enumerate(0);
  } else {
    // Uniformly sample ordered draws without replacement; each board has equal probability.
    for (let trial = 0; trial < sampleCount; trial++) {
      const chosen = [];
      while (chosen.length < missing) {
        const index = Math.floor(random() * remaining.length);
        if (!chosen.includes(index)) chosen.push(index);
      }
      counts[category([...known, ...chosen.map(i => remaining[i])])]++;
    }
    total = sampleCount;
  }
  return { counts, total, estimated: missing > 2, current: known.length >= 5 ? category(known) : null };
}
