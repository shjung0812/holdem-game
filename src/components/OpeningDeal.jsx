import { useLayoutEffect, useRef } from 'react';
import './opening-deal.css';

const pitchInterval = 88;
const flightTime = 480;

function center(element, bounds) {
  const rect = element.getBoundingClientRect();
  return {
    x: rect.left + rect.width / 2 - bounds.left,
    y: rect.top + rect.height / 2 - bounds.top,
    width: rect.width,
    height: rect.height,
  };
}

function pose(x, y, tilt, scale = 1, flip = 0) {
  return `translate(${x}px, ${y}px) translate(-50%, -50%) perspective(520px) rotate(${tilt}deg) rotateY(${flip}deg) scale(${scale})`;
}

export default function OpeningDeal({ players }) {
  const overlay = useRef(null);
  // Capture the deal order once. Polling and subsequent folds aren't new deals.
  const initialPlayers = useRef(players);

  useLayoutEffect(() => {
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (motion.matches || document.hidden) return;

    const layer = overlay.current;
    const table = layer.parentElement;
    const seats = new Map([...table.querySelectorAll('[data-deal-seat]')].map(seat => [seat.dataset.dealSeat, seat]));
    const lineup = initialPlayers.current;
    const dealerIndex = lineup.findIndex(player => player.isDealer);
    const dealer = seats.get(lineup[dealerIndex]?.id);
    if (!dealer) return;

    const order = [...lineup.slice(dealerIndex + 1), ...lineup.slice(0, dealerIndex + 1)];
    const recipients = order.map(player => seats.get(player.id))
      .map(seat => seat?.querySelectorAll('.pocket-cards .card, .seat-cards .card'))
      .filter(cards => cards?.length === 2);
    if (!recipients.length) return;

    const bounds = layer.getBoundingClientRect();
    const button = center(dealer.querySelector('em, small') || dealer, bounds);
    const origin = {
      x: button.x * 0.78 + bounds.width * 0.11,
      y: button.y * 0.78 + bounds.height * 0.11,
    };
    const animations = [];
    const lastLanding = (recipients.length * 2 - 1) * pitchInterval + flightTime;
    function animate(element, frames, timing) {
      animations.push(element.animate(frames, timing));
    }

    const pack = document.createElement('i');
    pack.className = 'pitch-back pitch-pack';
    pack.style.left = origin.x + 'px';
    pack.style.top = origin.y + 'px';
    layer.append(pack);
    animate(pack, [{ opacity: 0 }, { opacity: 1, offset: .1 }, { opacity: 1, offset: .85 }, { opacity: 0 }], lastLanding);

    for (let round = 0; round < 2; round += 1) {
      recipients.forEach((cards, index) => {
        const card = cards[round];
        const target = center(card, bounds);
        const hero = Boolean(card.closest('.pocket-cards'));
        const delay = (round * recipients.length + index) * pitchInterval;
        const reveal = hero ? lastLanding + round * 75 : delay + flightTime;
        const tilt = hero ? (round ? 3 : -3) : 0;
        const back = document.createElement('i');
        back.className = 'pitch-back';
        layer.append(back);
        const scale = target.width / back.offsetWidth;
        const landed = pose(target.x, target.y, tilt, scale);
        animate(back, [
          { transform: pose(origin.x, origin.y, -18, .8), backgroundPosition: '100% center', opacity: 0 },
          { opacity: 1, offset: .08 },
          { transform: pose((origin.x + target.x) / 2, (origin.y + target.y) / 2 - 26, round ? 24 : -28, 1, round ? -32 : 32), backgroundPosition: '48% center', offset: .5 },
          { transform: landed, backgroundPosition: '15% center', opacity: 1 },
        ], { delay, duration: flightTime, easing: 'cubic-bezier(.19,.65,.24,1)', fill: 'forwards' });
        animate(back, [{ transform: landed, opacity: 1 }, { transform: pose(target.x, target.y, tilt, scale, 90), opacity: 0 }],
          { delay: reveal, duration: hero ? 145 : 55, fill: 'forwards' });
        if (hero) {
          animate(card.querySelector('.card-glint'), [
            { backgroundPosition: '100% center' }, { backgroundPosition: '18% center' },
          ], { delay: reveal + 130, duration: 335, easing: 'ease-out' });
        }
        animate(card, hero ? [
          { opacity: 0, transform: `perspective(520px) rotate(${tilt}deg) rotateY(-90deg)` },
          { opacity: 1, transform: `rotate(${tilt}deg)` },
        ] : [{ opacity: 0 }, { opacity: 1 }], {
          delay: reveal + (hero ? 130 : 0), duration: hero ? 235 : 55, fill: 'backwards',
        });
      });
    }

    function finish() {
      animations.forEach(animation => animation.cancel());
      layer.replaceChildren();
    }
    const timeout = window.setTimeout(finish, lastLanding + 580);
    window.addEventListener('resize', finish, { once: true });
    motion.addEventListener('change', finish);
    return () => {
      window.clearTimeout(timeout);
      window.removeEventListener('resize', finish);
      motion.removeEventListener('change', finish);
      finish();
    };
  }, []);

  return <div className="opening-deal" ref={overlay} aria-hidden="true" />;
}
