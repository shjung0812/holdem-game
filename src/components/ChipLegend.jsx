import ChipBank, { DENOMINATIONS } from './ChipBank.jsx';

const colorNames = { gold: '금색', black: '검정', green: '초록', blue: '파랑', red: '빨강', white: '흰색' };

function LegendItems() {
  return (
    <ul className="chip-legend-list">
      {DENOMINATIONS.map(([value, color]) => (
        <li key={value}>
          <span aria-hidden="true"><ChipBank amount={value} kind="legend-chip" /></span>
          <span><span className="chip-color-name">{colorNames[color]} </span>{value.toLocaleString('ko-KR')}</span>
        </li>
      ))}
    </ul>
  );
}

export default function ChipLegend() {
  return (
    <aside className="chip-legend" aria-label="칩 금액 안내">
      <div className="chip-legend-desktop"><h2>칩 안내</h2><LegendItems /></div>
      <details className="chip-legend-compact">
        <summary>칩 안내</summary>
        <div className="chip-legend-popover"><strong>칩 금액</strong><LegendItems /></div>
      </details>
    </aside>
  );
}
