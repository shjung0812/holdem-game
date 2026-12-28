const courtRanks = { J: 'jack', Q: 'queen', K: 'king' };
const suitNames = { '♠': 'spades', '♥': 'hearts', '♦': 'diamonds', '♣': 'clubs' };

// Keep the hit area still while its printed surface tilts under the light.
function lightCard(event) {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const card = event.currentTarget;
  const rect = card.getBoundingClientRect();
  const fraction = value => Math.max(0, Math.min(1, value));
  const x = fraction((event.clientX - rect.left) / rect.width);
  const y = fraction((event.clientY - rect.top) / rect.height);
  card.style.setProperty('--light-x', `${x * 100}%`);
  card.style.setProperty('--light-y', `${y * 100}%`);
  card.style.setProperty('--tilt-x', `${(0.5 - y) * 17}deg`);
  card.style.setProperty('--tilt-y', `${(x - 0.5) * 21}deg`);
  card.style.setProperty('--shadow-x', `${(0.5 - x) * 8}px`);
}

function resetLight(event) {
  for (const property of ['--light-x', '--light-y', '--tilt-x', '--tilt-y', '--shadow-x']) {
    event.currentTarget.style.removeProperty(property);
  }
}

export default function PlayingCard({ card, hidden = false, className = '' }) {
  if (hidden) return <div className={`card back ${className}`} aria-label="비공개 카드" />;
  if (!card) return <div className="card back empty-card" aria-hidden="true" />;
  const courtRank = courtRanks[card.rank];
  const portrait = courtRank && new URL(
    `../assets/court/${courtRank}-${suitNames[card.suit]}.webp`, import.meta.url,
  ).href;
  const isRed = card.suit === '♥' || card.suit === '♦';
  return (
    <div className={`card printed ${isRed ? 'red' : ''} ${className}`}
      role="img" aria-label={`${card.rank}${card.suit}`}
      onPointerMove={lightCard} onPointerDown={lightCard} onPointerLeave={resetLight}
      onPointerCancel={resetLight} onPointerUp={event => { if (event.pointerType !== 'mouse') resetLight(event); }}>
      <span className={portrait ? 'card-stock court-stock' : 'card-stock'} aria-hidden="true">
        <span className="rank">{card.rank}</span>
        {portrait ? (
          <>
            <img className="court-portrait" src={portrait} alt="" draggable={false} />
            <span className="court-pip">{card.suit}</span>
          </>
        ) : <span className="suit">{card.suit}</span>}
        <span className="reverse-rank">{card.rank}</span>
        <span className="card-glint" />
      </span>
    </div>
  );
}
