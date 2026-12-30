import test from 'node:test';
import assert from 'node:assert/strict';
import { foldFlightPath } from '../src/animations/fold/flight.js';

test('folded card curves and spins while reaching its exact destination', () => {
  const values = [0.9, 0.8, 0.6, 0.7];
  const frames = foldFlightPath({x:10,y:20}, {x:210,y:100}, () => values.shift(), .5);
  assert.match(frames[0].transform, /^translate\(10px, 20px\)/);
  assert.match(frames[2].transform, /^translate\(210px, 100px\)/);
  assert.match(frames[2].transform, /scale\(0.5\)/);
  assert.notEqual(frames[1].transform, frames[0].transform);
  assert.match(frames[2].transform, /rotate\([3-9]\d\d/);
  const opposite = foldFlightPath({x:10,y:20}, {x:210,y:100}, () => 0);
  assert.notEqual(frames[1].transform, opposite[1].transform);
  assert.match(opposite[2].transform, /rotate\(-/);
});
