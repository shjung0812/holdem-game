import { useLayoutEffect, useRef } from 'react';

// Take positions after the result panel has laid out the table, including on phones.
export default function PotAward({ results }) {
  const overlay = useRef(null);
  useLayoutEffect(() => {
    const layer = overlay.current;
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (motion.matches) return;
    const table = layer.parentElement;
    const pot = table.querySelector('[data-pot-pile] .chip-bank').getBoundingClientRect();
    const bounds = layer.getBoundingClientRect();
    const x = pot.left + pot.width / 2 - bounds.left;
    const y = pot.top + pot.height / 2 - bounds.top;
    const flights = [];
    for (const seat of table.querySelectorAll('[data-deal-seat]')) {
      if (!results.some(result => result.id === seat.dataset.dealSeat && result.won)) continue;
      const target = seat.getBoundingClientRect();
      const dx = target.left + target.width / 2 - pot.left - pot.width / 2;
      const dy = target.top + target.height / 2 - pot.top - pot.height / 2;
      for (let i = 0; i < 3; i++) {
        const chip = document.createElement('i');
        chip.className = 'award-chip';
        chip.style.left = x + 'px';
        chip.style.top = y + 'px';
        layer.append(chip);
        flights.push(chip.animate([
          { transform: 'translate(-50%, -50%)', opacity: 1 },
          { transform: `translate(calc(-50% + ${dx / 2}px), calc(-50% + ${dy / 2 - 24}px))`, opacity: 1 },
          { transform: `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px)) scale(.7)`, opacity: 0 },
        ], { duration: 570, delay: i * 90, easing: 'ease-in-out' }));
      }
    }
    const stop = () => {
      flights.forEach(flight => flight.cancel());
      layer.replaceChildren();
    };
    motion.addEventListener('change', stop);
    window.addEventListener('resize', stop, { once: true });
    return () => {
      motion.removeEventListener('change', stop);
      window.removeEventListener('resize', stop);
      stop();
    };
  }, []); // A fresh component is mounted once per settled hand.
  return <div className="award-layer" ref={overlay} aria-hidden="true" />;
}
