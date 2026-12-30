import { DEAL_FLIGHT_MS, DEAL_PITCH_INTERVAL_MS, dealOrder, dealTimeline } from '../../dealMotion.js';
import { addDealerHand, animateHandPoses } from './runtime.js';

function center(element, bounds) {
  const rect = element.getBoundingClientRect();
  return { x:rect.left + rect.width / 2 - bounds.left, y:rect.top + rect.height / 2 - bounds.top, width:rect.width };
}

function pose(x, y, tilt, scale = 1, flip = 0) {
  return `translate(${x}px, ${y}px) translate(-50%, -50%) perspective(520px) rotate(${tilt}deg) rotateY(${flip}deg) scale(${scale})`;
}

// Swap this function to try another private-card presentation; it never changes game state.
export function playOpeningDeal(scene, snapshot, { elapsed }) {
  const { layer, table, animate } = scene;
  const seats = new Map([...table.querySelectorAll('[data-deal-seat]')].map(seat => [seat.dataset.dealSeat, seat]));
  const cardsBySeat = new Map(snapshot.players.map(player => [player.id,
    seats.get(player.id)?.querySelectorAll('.pocket-cards .card, .seat-cards .card')]));
  const hasCards = player => cardsBySeat.get(player.id)?.length === 2;
  if (!dealOrder(snapshot.players, hasCards).length) return null;
  const timeline = dealTimeline(snapshot.players, hasCards);
  const bounds = layer.getBoundingClientRect();
  const felt = table.querySelector('.felt')?.getBoundingClientRect();
  const deck = table.querySelector('[data-dealer-deck]');
  if (!felt || !deck) return null;
  const handWidth = Math.min(260, Math.max(155, bounds.width * .24));
  const origin = center(deck, bounds);
  const lastLanding = timeline[timeline.length - 1].delay + DEAL_FLIGHT_MS;
  const handEnd = timeline[timeline.length - 1].delay + DEAL_PITCH_INTERVAL_MS;
  const hand = addDealerHand(layer, origin, handWidth);
  const handFrames = [{offset:0, transform:'translate(0,0) rotate(0deg)', opacity:0}];
  timeline.forEach(({player, round, delay}, index) => {
    const card = cardsBySeat.get(player.id)[round];
    const target = center(card, bounds);
    const dx = target.x - origin.x, dy = target.y - origin.y;
    const reach = `translate(${dx * .13}px, ${dy * .13}px) rotate(${Math.max(-5, Math.min(5, dx / 70))}deg)`;
    const rest = 'translate(0,0) rotate(0deg)';
    handFrames.push({offset:(delay + 100) / handEnd, transform:rest, opacity:1});
    handFrames.push({offset:(delay + 260) / handEnd, transform:reach, opacity:1});
    handFrames.push({offset:(delay + 500) / handEnd, transform:rest, opacity:1});

    const hero = Boolean(card.closest('.pocket-cards'));
    const tilt = hero ? (round ? 3 : -3) : 0;
    const back = document.createElement('i');
    back.className = 'pitch-back';
    back.dataset.dealSeat = player.id;
    back.dataset.dealRound = String(round + 1);
    back.dataset.dealIndex = String(index);
    layer.append(back);
    const scale = target.width / back.offsetWidth;
    const landed = pose(target.x, target.y, tilt, scale);
    animate(back, [
      {transform:pose(origin.x, origin.y, -14, .8), opacity:0},
      {opacity:1, offset:.08},
      {transform:pose(origin.x + dx * .52, origin.y + dy * .52 - 12, round ? 11 : -11, 1, round ? -12 : 12), offset:.54},
      {transform:landed, opacity:1},
    ], {delay:delay - elapsed, duration:DEAL_FLIGHT_MS, easing:'cubic-bezier(.2,.58,.25,1)', fill:'forwards'});
    animate(back, [{transform:landed, opacity:1}, {transform:pose(target.x, target.y, tilt, scale, 90), opacity:0}],
      {delay:delay + DEAL_FLIGHT_MS - elapsed, duration:hero ? 145 : 55, fill:'forwards'});
    animate(card, hero ? [
      {opacity:0, transform:`perspective(520px) rotate(${tilt}deg) rotateY(-90deg)`},
      {opacity:1, transform:`rotate(${tilt}deg)`},
    ] : [{opacity:0}, {opacity:1}], {
      delay:delay + DEAL_FLIGHT_MS + (hero ? 125 : 0) - elapsed,
      duration:hero ? 180 : 55, fill:'backwards',
    });
  });
  handFrames.push({offset:1, transform:'translate(0,0) rotate(0deg)', opacity:0});
  animate(hand, handFrames, {delay:-elapsed, duration:handEnd, easing:'ease-in-out', fill:'both'});
  animateHandPoses(animate, hand, elapsed, DEAL_PITCH_INTERVAL_MS);
  return lastLanding + 350 - elapsed;
}
