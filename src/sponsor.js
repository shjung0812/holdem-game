// The table uses only these fields; sponsor data can be replaced or disabled.
export function normalizeSponsor(value) {
  if (!value || typeof value.name !== 'string' || !value.name.trim()) return null;
  return {
    name: value.name.trim(),
    logo: typeof value.logo === 'string' ? value.logo.trim() : '',
    label: typeof value.label === 'string' ? value.label.trim() : '',
  };
}
