import './position-badges.css';

export default function PositionBadges({ positions = [] }) {
  if (!positions.length) return null;
  return <span className="position-badges" aria-label={`포지션 ${positions.join(', ')}`}>
    {positions.map(position => <span className="position-badge" key={position}>{position}</span>)}
  </span>;
}
