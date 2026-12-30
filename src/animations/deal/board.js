import { addDealerHand, animateHandPoses } from './runtime.js';
import { BURN_FLIGHT_MS } from './station.js';

function pose(x, y, angle = 0, scale = 1) {
  return `translate(${x}px,${y}px) translate(-50%,-50%) rotate(${angle}deg) scale(${scale})`;
}

// Present one burn followed by the cards of the current street.
export function playBoardDeal(scene, snapshot, { elapsed, duration }) {
  const { layer, table, animate } = scene;
  const felt = table.querySelector('.felt')?.getBoundingClientRect();
  const cards = [...table.querySelectorAll('.board .card')];
  const deck = table.querySelector('[data-dealer-deck]')?.getBoundingClientRect();
  const pile = table.querySelector('[data-burn-pile]')?.getBoundingClientRect();
  if (!felt || !deck || !pile || cards.length < snapshot.count) return null;
  const bounds = layer.getBoundingClientRect();
  const x = deck.left + deck.width / 2 - bounds.left;
  const y = deck.top + deck.height / 2 - bounds.top;
  const burnX = pile.left + pile.width / 2 - bounds.left;
  const burnY = pile.top + pile.height / 2 - bounds.top;
  const width = Math.min(260, Math.max(155, bounds.width * .24));
  const hand = addDealerHand(layer, {x,y}, width);
  const moves = [{offset:0,opacity:0,transform:'translate(0,0)'}, {offset:.06,opacity:1,transform:'translate(0,0)'},
    {offset:.19,opacity:1,transform:'translate(-20px,15px)'}, {offset:.33,opacity:1,transform:'translate(0,0)'},
    {offset:.72,opacity:1,transform:'translate(0,12px)'}, {offset:.9,opacity:1,transform:'translate(0,0)'}, {offset:1,opacity:0,transform:'translate(0,0)'}];
  animate(hand, moves, {delay:-elapsed,duration,fill:'both',easing:'ease-in-out'});
  animateHandPoses(animate, hand, elapsed, 650);
  const burn = document.createElement('i'); burn.className = 'pitch-back burn-card'; layer.append(burn);
  animate(burn, [{transform:pose(x,y,-12,.8),opacity:0}, {opacity:1,offset:.12},
    {transform:pose(burnX,burnY,-24,pile.width / 40),opacity:1}],
    {delay:-elapsed,duration:BURN_FLIGHT_MS,fill:'forwards',easing:'ease-out'});
  animate(burn, [{opacity:1},{opacity:0}], {delay:BURN_FLIGHT_MS-elapsed,duration:80,fill:'forwards'});
  const first = snapshot.count === 3 ? 0 : snapshot.count - 1;
  cards.slice(first, snapshot.count).forEach((card, i) => {
    const rect = card.getBoundingClientRect();
    const tx = rect.left + rect.width/2 - bounds.left, ty = rect.top + rect.height/2 - bounds.top;
    const delay = 650 + i * 380, flight = 400;
    const back = document.createElement('i'); back.className = 'pitch-back board-flight';
    back.dataset.boardIndex = String(first+i); layer.append(back);
    animate(back, [{transform:pose(x,y,-12,.8),opacity:0}, {opacity:1,offset:.12},
      {transform:pose(tx,ty,0,rect.width/40),opacity:1}], {delay:delay-elapsed,duration:flight,fill:'forwards',easing:'ease-out'});
    animate(back, [{opacity:1},{opacity:0}], {delay:delay+flight-elapsed,duration:90,fill:'forwards'});
    animate(card, [{opacity:0,transform:'perspective(520px) rotateY(-90deg)'},{opacity:1,transform:'rotateY(0deg)'}],
      {delay:delay+flight-elapsed,duration:180,fill:'backwards'});
  });
  return duration - elapsed;
}
