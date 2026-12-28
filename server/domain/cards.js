const SUITS = ['♠', '♥', '♦', '♣'];
const RANKS = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A'];

export function createShuffledDeck(random = Math.random) {
  const cards = SUITS.flatMap(suit =>
    RANKS.map((rank, index) => ({ suit, rank, value: index + 2 })),
  );

  for (let index = cards.length - 1; index > 0; index -= 1) {
    const swapIndex = Math.floor(random() * (index + 1));
    [cards[index], cards[swapIndex]] = [cards[swapIndex], cards[index]];
  }

  return cards;
}

function combinations(cards, size) {
  const result = [];
  function visit(start, selected) {
    if (selected.length === size) {
      result.push(selected);
      return;
    }
    for (let index = start; index <= cards.length - (size - selected.length); index += 1) {
      visit(index + 1, [...selected, cards[index]]);
    }
  }
  visit(0, []);
  return result;
}

function scoreFive(cards) {
  const values = cards.map(card => card.value).sort((a, b) => b - a);
  const counts = new Map();
  values.forEach(value => counts.set(value, (counts.get(value) ?? 0) + 1));
  const groups = [...counts].sort((a, b) => b[1] - a[1] || b[0] - a[0]);
  const flush = cards.every(card => card.suit === cards[0].suit);
  const unique = [...new Set(values)];
  if (unique.includes(14)) unique.push(1);

  let straightHigh = 0;
  for (let index = 0; index <= unique.length - 5; index += 1) {
    if (unique[index] - unique[index + 4] === 4) {
      straightHigh = unique[index];
      break;
    }
  }

  if (flush && straightHigh) return [8, straightHigh];
  if (groups[0][1] === 4) return [7, groups[0][0], groups[1][0]];
  if (groups[0][1] === 3 && groups[1][1] === 2) return [6, groups[0][0], groups[1][0]];
  if (flush) return [5, ...values];
  if (straightHigh) return [4, straightHigh];
  if (groups[0][1] === 3) {
    return [3, groups[0][0], ...groups.slice(1).map(([value]) => value).sort((a, b) => b - a)];
  }
  const pairs = groups.filter(([, count]) => count === 2).map(([value]) => value).sort((a, b) => b - a);
  if (pairs.length >= 2) return [2, pairs[0], pairs[1], groups.find(([, count]) => count === 1)[0]];
  if (pairs.length === 1) {
    return [1, pairs[0], ...groups.filter(([, count]) => count === 1).map(([value]) => value).sort((a, b) => b - a)];
  }
  return [0, ...values];
}

export function compareScores(first, second) {
  for (let index = 0; index < Math.max(first.length, second.length); index += 1) {
    const difference = (first[index] ?? 0) - (second[index] ?? 0);
    if (difference) return difference;
  }
  return 0;
}

export function scoreHand(cards) {
  return combinations(cards, 5)
    .map(scoreFive)
    .reduce((best, score) => (!best || compareScores(score, best) > 0 ? score : best), null);
}
