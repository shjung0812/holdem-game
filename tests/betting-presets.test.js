import test from 'node:test';
import assert from 'node:assert/strict';
import { bettingOptions } from '../src/bettingPresets.js';

function options({ currentBet = 20, minimumRaise = 20, pot = 100, bigBlind = 20, streetBet = 10, chips = 1000 } = {}) {
  return bettingOptions({ currentBet, minimumRaise, pot, bigBlind }, { streetBet, chips });
}

test('presets calculate round totals from the current pot and table bet', () => {
  const result = options();
  assert.equal(result.owed, 10);
  assert.deepEqual(result.presets.map(p => [p.label, p.target, p.legal]), [
    ['뻥', 20, false], ['따당', 40, true], ['쿼터', 45, true], ['하프', 70, true],
  ]);
});

test('opening bet is one big blind and fractional chips round up', () => {
  const result = options({ currentBet: 0, pot: 101, streetBet: 0 });
  assert.deepEqual(result.presets.map(p => [p.label, p.target, p.legal]), [
    ['뻥', 20, true], ['따당', 0, false], ['쿼터', 26, true], ['하프', 51, true],
  ]);
});

test('amounts below minimum or above stack are disabled without changing their meaning', () => {
  const result = options({ pot: 30, streetBet: 10, chips: 35 });
  assert.deepEqual(result.presets.map(p => [p.label, p.target, p.legal]), [
    ['뻥', 20, false], ['따당', 40, true], ['쿼터', 28, false], ['하프', 35, false],
  ]);
});

test('a preset may be a short all-in but a player who can only call cannot raise', () => {
  const short = options({ currentBet: 20, minimumRaise: 30, pot: 40, streetBet: 10, chips: 30 });
  assert.equal(short.presets.find(p => p.key === 'double').legal, true);
  const callOnly = options({ chips: 8 });
  assert.ok(callOnly.presets.every(p => !p.legal));
});

test('unsafe target values are not offered', () => {
  const result = options({ currentBet: Number.MAX_SAFE_INTEGER, pot: 100 });
  assert.ok(result.presets.every(p => !p.legal));
});
