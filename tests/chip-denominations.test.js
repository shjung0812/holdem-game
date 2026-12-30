import test from 'node:test';
import assert from 'node:assert/strict';
import { chipStacks } from '../src/chipDenominations.js';

test('the pot keeps denominations of each payment instead of recombining the total', () => {
  assert.deepEqual(chipStacks([10, 10, 25, 6]), [
    {denomination: 25, color: 'green', count: 1},
    {denomination: 10, color: 'blue', count: 2},
    {denomination: 5, color: 'red', count: 1},
    {denomination: 1, color: 'white', count: 1},
  ]);
});
