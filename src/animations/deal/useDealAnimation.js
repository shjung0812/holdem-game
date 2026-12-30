import { useLayoutEffect, useRef } from 'react';
import { createScene } from './runtime.js';
import { animationTime } from './timing.js';

// A mounted scene owns its initial server snapshot; subsequent polls do not restart it.
export function useDealAnimation(snapshot, play, clampElapsed = false) {
  const overlay = useRef(null);
  const initial = useRef(snapshot);
  useLayoutEffect(() => {
    const media = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (media.matches || document.hidden) return;
    const time = animationTime(initial.current, Date.now(), clampElapsed);
    if (!time) return;
    const scene = createScene(overlay.current, media);
    const timeout = play(scene, initial.current, time);
    if (timeout == null) {
      scene.finish();
      return;
    }
    scene.start(timeout);
    return scene.finish;
  }, []);
  return overlay;
}
