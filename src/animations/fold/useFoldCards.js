import { useLayoutEffect, useRef, useState } from 'react';
import { foldFlightPath } from './flight.js';
import './fold-cards.css';

const DURATION = 720;
const STALE_SECONDS = 3;

export function useFoldCards(handNumber, events, serverTime) {
  const overlay = useRef(null);
  const previous = useRef(null);
  const active = useRef(new Map());
  const [pendingCount, setPendingCount] = useState(0);

  useLayoutEffect(() => {
    const layer = overlay.current;
    const cleanupAll = () => {
      for (const cleanup of active.current.values()) cleanup();
      active.current.clear();
      setPendingCount(0);
    };
    if (!previous.current || previous.current.hand !== handNumber) {
      cleanupAll();
      // A newly mounted table should show the current pile, not replay the hand.
      previous.current = { hand: handNumber, seen: new Set(events.map(event => event.id)) };
      return;
    }
    const seen = previous.current.seen;
    const fresh = events.filter(event => !seen.has(event.id));
    events.forEach(event => seen.add(event.id));
    if (!fresh.length) return;
    const media = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (document.hidden || media.matches) return;
    const table = layer.parentElement;
    const target = table.querySelector('[data-burn-pile]');
    if (!target) return;
    const bounds = layer.getBoundingClientRect();
    const pile = target.getBoundingClientRect();
    for (const event of fresh) {
      if (Number.isFinite(event.occurredAt) && Number.isFinite(serverTime) && serverTime - event.occurredAt > STALE_SECONDS) continue;
      const seat = [...table.querySelectorAll('[data-deal-seat]')].find(node => node.dataset.dealSeat === event.playerId);
      const cards = [...(seat?.querySelectorAll('.seat-cards .card, .pocket-cards .card') || [])];
      if (cards.length < 2) continue;
      const animations = [], nodes = [];
      let timer;
      const finish = () => {
        if (!active.current.has(event.id)) return;
        active.current.delete(event.id);
        window.clearTimeout(timer);
        animations.forEach(animation => animation.cancel());
        nodes.forEach(node => node.remove());
        setPendingCount(active.current.size);
      };
      active.current.set(event.id, finish);
      cards.slice(0, 2).forEach((card, index) => {
        const rect = card.getBoundingClientRect();
        const start = {x: rect.left + rect.width / 2 - bounds.left, y: rect.top + rect.height / 2 - bounds.top};
        const end = {x: pile.left + pile.width / 2 - bounds.left + (index ? 3 : -3), y: pile.top + pile.height / 2 - bounds.top};
        const element = document.createElement('i');
        element.className = 'pitch-back fold-flight-card';
        element.style.width = `${rect.width}px`;
        element.dataset.foldPlayer = event.playerId;
        layer.append(element); nodes.push(element);
        const animation = element.animate(foldFlightPath(start, end, Math.random, pile.width / rect.width), {duration: DURATION, delay: index * 90, fill:'both', easing:'cubic-bezier(.2,.6,.3,1)'});
        animations.push(animation);
        if (index === 1) animation.onfinish = finish;
      });
      timer = window.setTimeout(finish, DURATION + 140);
    }
    setPendingCount(active.current.size);
  }, [handNumber, events, serverTime]);

  useLayoutEffect(() => {
    const media = window.matchMedia('(prefers-reduced-motion: reduce)');
    const stop = () => {
      for (const cleanup of [...active.current.values()]) cleanup();
    };
    const visibility = () => { if (document.hidden) stop(); };
    window.addEventListener('resize', stop);
    media.addEventListener('change', stop);
    document.addEventListener('visibilitychange', visibility);
    return () => {
      window.removeEventListener('resize', stop);
      media.removeEventListener('change', stop);
      document.removeEventListener('visibilitychange', visibility);
      stop();
    };
  }, []);
  return { overlay, pendingCount };
}
