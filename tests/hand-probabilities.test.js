import test from 'node:test';
import assert from 'node:assert/strict';
import { category, calculateProbabilities } from '../src/handProbabilities.js';

const cards = text => text.split(' ').map(card => ({ rank: card.slice(0, -1), suit: card.slice(-1) }));

test('classifies the best category, including ace-low straights and two triples', () => {
  const examples = [
    ['A♠ J♥ 9♦ 6♣ 3♠ 4♥ 2♣', 0],
    ['A♠ A♥ J♦ 7♣ 3♠ 4♥ 2♣', 1],
    ['A♠ A♥ 7♦ 7♣ 3♠ 4♥ 2♣', 2],
    ['K♠ K♥ K♦ 8♣ 3♠ 4♥ 2♣', 3],
    ['A♠ 2♥ 3♦ 4♣ 5♠ 9♥ J♣', 4],
    ['A♠ J♠ 9♠ 6♠ 3♠ 4♥ 2♣', 5],
    ['K♠ K♥ K♦ 8♣ 8♠ 8♥ 2♣', 6],
    ['Q♠ Q♥ Q♦ Q♣ 3♠ 4♥ 2♣', 7],
    ['A♠ K♠ Q♠ J♠ 10♠ 4♥ 2♣', 8],
  ];
  for (const [input, expected] of examples) assert.equal(category(cards(input)), expected, input);
});

test('enumerates all possible future cards without counting a final hand twice', () => {
  const hole = cards('A♠ K♠');
  const flop = calculateProbabilities(hole, cards('Q♠ J♠ 2♦'));
  assert.equal(flop.estimated, false);
  assert.equal(flop.total, 1081);
  assert.equal(flop.counts.reduce((a, b) => a + b, 0), 1081);
  assert.ok(flop.counts[8] > 0);
  const turn = calculateProbabilities(hole, cards('Q♠ J♠ 2♦ 10♠'));
  assert.equal(turn.total, 46);
  assert.equal(turn.current, 8);
  assert.equal(turn.counts[8], 46);
  const river = calculateProbabilities(hole, cards('Q♠ J♠ 2♦ 10♠ 3♣'));
  assert.equal(river.total, 1);
  assert.equal(river.counts[8], 1);
});

test('preflop uses a labelled sample and rejects duplicate cards', () => {
  const result = calculateProbabilities(cards('A♠ K♠'), [], 500);
  assert.equal(result.estimated, true);
  assert.equal(result.total, 500);
  assert.equal(result.counts.reduce((a, b) => a + b, 0), 500);
  assert.equal(result.current, null);
  assert.throws(() => calculateProbabilities(cards('A♠ A♠'), []));
});
