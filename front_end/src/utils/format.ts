export const fmtMoney = (n: number | null | undefined, currency = 'USD') =>
  n == null ? '—' : new Intl.NumberFormat(undefined, { style: 'currency', currency, maximumFractionDigits: 0 }).format(n);
