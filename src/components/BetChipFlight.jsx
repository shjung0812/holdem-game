import { useLayoutEffect, useRef } from 'react';
import './bet-chip-flight.css';
import { chipStacks } from '../chipDenominations.js';

export default function BetChipFlight({ action, handNumber }) {
  const overlay = useRef(null);
  const previous = useRef(null);
  const initialized = useRef(false);

  useLayoutEffect(() => {
    const eventKey = action?.eventId == null ? null : `${handNumber}:${action.eventId}`;
    if (!initialized.current) {
      initialized.current = true;
      previous.current = eventKey;
      return;
    }
    if (!eventKey || eventKey === previous.current) {
      previous.current = eventKey;
      return;
    }
    previous.current = eventKey;
    if (!(action.chipsAdded > 0) || document.hidden || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    const layer = overlay.current;
    const table = layer.parentElement;
    const seat = [...table.querySelectorAll('[data-deal-seat]')].find(item => item.dataset.dealSeat === action.playerId);
    const pot = table.querySelector('[data-pot-pile] .chip-bank');
    if (!seat || !pot) return;
    const bounds = layer.getBoundingClientRect();
    const source = (seat.querySelector('.player-balance, .seat-stack') || seat).getBoundingClientRect();
    const target = pot.getBoundingClientRect();
    const startX = source.left + source.width / 2 - bounds.left;
    const startY = source.top + source.height / 2 - bounds.top;
    const dx = target.left + target.width / 2 - bounds.left - startX;
    const dy = target.top + target.height / 2 - bounds.top - startY;
    const chips = [];
    const colors = chipStacks([action.chipsAdded]).flatMap(stack => Array(Math.min(stack.count, 3)).fill(stack.color)).slice(0, 6);
    for (let index = 0; index < colors.length; index++) {
      const chip = document.createElement('i');
      chip.className = `bet-flight-chip flight-${colors[index]}`;
      chip.style.left = `${startX}px`;
      chip.style.top = `${startY}px`;
      chip.style.setProperty('--flight-x', `${dx}px`);
      chip.style.setProperty('--flight-y', `${dy}px`);
      chip.style.setProperty('--flight-mid-x', `${dx * .65}px`);
      chip.style.setProperty('--flight-mid-y', `${dy * .65 - 22}px`);
      chip.style.animationDelay = `${index * 80}ms`;
      chip.addEventListener('animationend', () => chip.remove(), { once: true });
      layer.append(chip);
      chips.push(chip);
    }
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const stop = () => chips.forEach(chip => chip.remove());
    motion.addEventListener('change', stop);
    window.addEventListener('resize', stop, { once: true });
    return () => {
      motion.removeEventListener('change', stop);
      window.removeEventListener('resize', stop);
      stop();
    };
  }, [handNumber, action?.eventId]);

  return <div className="bet-flight-layer" ref={overlay} aria-hidden="true" />;
}
