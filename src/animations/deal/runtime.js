import dealerHandUrl from '../../assets/dealer-hand-poses.png';

// One owner for animations, generated elements, timers and event listeners.
export function createScene(layer, media) {
  const animations = [];
  let timer;
  let stopped = false;
  const animate = (element, frames, options) => {
    const animation = element.animate(frames, options);
    animations.push(animation);
    return animation;
  };
  const finish = () => {
    if (stopped) return;
    stopped = true;
    window.clearTimeout(timer);
    window.removeEventListener('resize', finish);
    media.removeEventListener('change', finish);
    animations.forEach(animation => animation.cancel());
    layer.replaceChildren();
  };
  return {
    layer,
    table: layer.parentElement,
    animate,
    finish,
    start(timeout) {
      timer = window.setTimeout(finish, Math.max(0, timeout));
      window.addEventListener('resize', finish, { once:true });
      media.addEventListener('change', finish);
    },
  };
}

export function addDealerHand(layer, origin, width) {
  const height = width * 4 / 3;
  const hand = document.createElement('div');
  hand.className = 'dealer-hand';
  hand.style.backgroundImage = `url(${dealerHandUrl})`;
  hand.setAttribute('aria-hidden', 'true');
  hand.style.width = `${width}px`;
  hand.style.height = `${height}px`;
  hand.style.left = `${origin.x - width * .22}px`;
  hand.style.top = `${origin.y - height * .78}px`;
  layer.append(hand);
  return hand;
}

export function animateHandPoses(animate, hand, elapsed, duration) {
  animate(hand, [
    { backgroundPositionX:'0%' }, { backgroundPositionX:'33.333%' },
    { backgroundPositionX:'66.667%' }, { backgroundPositionX:'100%' },
  ], { delay:-elapsed, duration, iterations:Infinity, easing:'steps(1,end)' });
}
