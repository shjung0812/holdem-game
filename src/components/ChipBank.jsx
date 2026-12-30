import { DENOMINATIONS, chipStacks } from '../chipDenominations.js';
export { DENOMINATIONS };

export default function ChipBank({ amount, kind = 'stack', payments }) {
  const stacks = chipStacks(payments ?? [amount]);
  const description = stacks.map(stack => `${stack.denomination}칩 ${stack.count}개`).join(', ');
  return (
    <span className={`chip-bank ${kind}`} role="img" aria-label={`${amount}칩${description ? ` (${description})` : ''}`}>
      {stacks.map(({ denomination, color, count }) => {
        // Bound the drawing height while retaining the exact count in the title.
        const visible = kind === 'pot-chips' ? Math.min(count, 8) : count;
        return <span className={`chip-stack ${color}`} data-denom={denomination} data-count={count}
          key={denomination} style={{ '--count': visible }} title={`${denomination}칩 ${count}개`}>
          {Array.from({ length: visible }, (_, index) => <i key={index} style={{ '--i': index }} />)}
          {kind === 'pot-chips' && count > visible && <b className="chip-stack-count">×{count}</b>}
        </span>;
      })}
    </span>
  );
}
