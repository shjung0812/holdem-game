export const DENOMINATIONS = [
  [500, 'gold'],
  [100, 'black'],
  [25, 'green'],
  [10, 'blue'],
  [5, 'red'],
  [1, 'white'],
];

export default function ChipBank({ amount, kind = 'stack' }) {
  let remainder = Math.max(0, Math.floor(amount));
  const stacks = DENOMINATIONS.flatMap(([denomination, color]) => {
    const count = Math.floor(remainder / denomination);
    remainder %= denomination;
    return count ? [{ denomination, color, count }] : [];
  });

  return (
    <span className={`chip-bank ${kind}`} role="img" aria-label={`${amount}칩`}>
      {stacks.map(({ denomination, color, count }) => (
        <span
          className={`chip-stack ${color}`}
          data-denom={denomination}
          key={denomination}
          style={{ '--count': count }}
          title={`${denomination}칩 ${count}개`}
        >
          {Array.from({ length: count }, (_, index) => <i key={index} style={{ '--i': index }} />)}
        </span>
      ))}
    </span>
  );
}
