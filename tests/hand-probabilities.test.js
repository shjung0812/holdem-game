import test from 'node:test';
import assert from 'node:assert/strict';
import { calculateProbabilities } from '../src/handProbabilities.js';

const cards = text => text.split(' ').map(card => ({ rank: card.slice(0, -1), suit: card.slice(-1) }));

test('classifies the highest category including a wheel and two triples', () => {
  const examples = [
    ['A♠ J♥ 9♦ 6♣ 3♠ 4♥ 2♣', 0], ['A♠ A♥ J♦ 7♣ 3♠ 4♥ 2♣', 1],
    ['A♠ A♥ 7♦ 7♣ 3♠ 4♥ 2♣', 2], ['K♠ K♥ K♦ 8♣ 3♠ 4♥ 2♣', 3],
    ['A♠ 2♥ 3♦ 4♣ 5♠ 9♥ J♣', 4], ['A♠ J♠ 9♠ 6♠ 3♠ 4♥ 2♣', 5],
    ['K♠ K♥ K♦ 8♣ 8♠ 8♥ 2♣', 6], ['Q♠ Q♥ Q♦ Q♣ 3♠ 4♥ 2♣', 7],
    ['A♠ K♠ Q♠ J♠ 10♠ 4♥ 2♣', 8],
  ];
  for (const [input, expected] of examples) {
    const hand = cards(input);
    assert.equal(calculateProbabilities(hand.slice(0, 2), hand.slice(2)).current, expected, input);
  }
});

test('exhaustively calculates flop, turn, and river distributions', () => {
  const hole = cards('A♠ K♠');
  const flop = calculateProbabilities(hole, cards('Q♠ J♠ 2♦'));
  assert.equal(flop.total, 1081);
  assert.equal(flop.estimated, false);
  assert.equal(flop.counts.reduce((a,b) => a+b, 0), flop.total);
  assert.ok(flop.counts[8] > 0);
  const turn = calculateProbabilities(hole, cards('Q♠ J♠ 2♦ 10♠'));
  assert.deepEqual([turn.total, turn.current, turn.counts[8]], [46, 8, 46]);
  const river = calculateProbabilities(hole, cards('Q♠ J♠ 2♦ 10♠ 3♣'));
  assert.deepEqual([river.total, river.current, river.counts[8]], [1, 8, 1]);
});

test('four-flush draw matches the independent combination formula', () => {
  const result = calculateProbabilities(cards('A♥ K♥'), cards('Q♥ 2♥ 7♠'));
  // 1 - C(38,2)/C(47,2): 378 boards make a flush or straight flush.
  assert.equal(result.total, 1081);
  assert.equal(result.counts[5] + result.counts[8], 378);
});

test('preflop is exact, deterministic and does not mutate inputs', () => {
  const hole = cards('A♠ K♠');
  const result = calculateProbabilities(hole, []);
  assert.deepEqual([result.total, result.estimated, result.current], [2118760, false, null]);
  assert.deepEqual(result.counts, [386130, 916776, 469092, 92004, 65508, 138296, 47124, 2668, 1162]);
  assert.deepEqual(hole, cards('A♠ K♠'));
});

test('rejects malformed, duplicate, and impossible card counts', () => {
  for (const [hole, board] of [
    [cards('A♠ A♠'), []], [cards('A♠ K♠'), cards('A♠ 2♦ 3♣')],
    [cards('A♠'), []], [cards('A♠ K♠'), cards('2♦')], [[{rank:'1',suit:'♠'}, {rank:'K',suit:'♠'}], []],
  ]) assert.throws(() => calculateProbabilities(hole, board));
});
