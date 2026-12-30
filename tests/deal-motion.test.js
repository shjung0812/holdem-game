import test from 'node:test';
import assert from 'node:assert/strict';
import { dealOrder, dealTimeline, DEAL_FLIGHT_MS, DEAL_PITCH_INTERVAL_MS } from '../src/dealMotion.js';

const seats = count => Array.from({ length: count }, (_, i) => ({ id:`p${i}`, isDealer:i===0 }));
const all = () => true;

test('heads-up deals the big blind first and then the button in both rounds', () => {
  const plan = dealTimeline(seats(2), all);
  assert.deepEqual(plan.map(x => [x.player.id, x.round]), [['p1',0], ['p0',0], ['p1',1], ['p0',1]]);
  assert.deepEqual(plan.map(x => x.delay), [0,650,1300,1950]);
  assert.ok(plan.every((card, index) => index === 0 || card.delay >= plan[index-1].delay + DEAL_FLIGHT_MS));
});

test('three or nine players receive one card each before the second circuit', () => {
  for (const count of [3,9]) {
    const plan = dealTimeline(seats(count), all);
    const order = [...Array.from({length:count-1}, (_, i) => `p${i+1}`), 'p0'];
    assert.deepEqual(plan.slice(0,count).map(x => x.player.id), order);
    assert.deepEqual(plan.slice(count).map(x => x.player.id), order);
    assert.ok(plan.slice(0,count).every(x => x.round===0));
    assert.ok(plan.slice(count).every(x => x.round===1));
    // The server's initial delay and per-seat extension cover the last reveal.
    const serverWindow = 3600 * (1 + .36 * (count - 2));
    assert.ok(plan.at(-1).delay + DEAL_FLIGHT_MS + 125 + 180 <= serverWindow);
  }
});

test('skips seats without cards and handles a missing button', () => {
  const players = seats(6);
  assert.deepEqual(dealOrder(players, p => !['p1','p3'].includes(p.id)).map(p=>p.id), ['p2','p4','p5','p0']);
  assert.deepEqual(dealTimeline(players.map(p=>({...p,isDealer:false})), all), []);
  assert.equal(DEAL_PITCH_INTERVAL_MS, 650);
});

test('burned cards remain visible after they reach the pile', async () => {
  const { visibleBurnCount } = await import('../src/animations/deal/station.js');
  assert.equal(visibleBurnCount(0, 100, null), 0);
  assert.equal(visibleBurnCount(1, 100.2, 100), 0);
  assert.equal(visibleBurnCount(1, 100.6, 100), 1);
  assert.equal(visibleBurnCount(2, 100.2, 100), 1);
  assert.equal(visibleBurnCount(3, 101, 100), 3);
  assert.equal(visibleBurnCount(3, 100, 100, false), 3);
  assert.equal(visibleBurnCount(3, 100, null), 3);
});

test('uses server time to resume, wait for a future start, or skip an expired deal', async () => {
  const { animationTime } = await import('../src/animations/deal/timing.js');
  const snapshot = { startedAt:100, endsAt:102, serverTime:100.5, receivedAt:1000 };
  assert.deepEqual(animationTime(snapshot, 1250), { elapsed:750, duration:2000 });
  assert.deepEqual(animationTime({ ...snapshot, startedAt:101 }, 1250), { elapsed:-250, duration:1000 });
  assert.deepEqual(animationTime({ ...snapshot, startedAt:101 }, 1250, true), { elapsed:0, duration:1000 });
  assert.equal(animationTime(snapshot, 2500), null);
  assert.equal(animationTime({ ...snapshot, startedAt:null }, 1250), null);
  assert.equal(animationTime({ ...snapshot, endsAt:100 }, 1250), null);
});
