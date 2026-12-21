// Mirrors seedface/strategies/*.py (names must match the Python files).
export const STRATEGIES = [
  { name: "buy_hold", label: "Buy and hold", rule: "Buy on day one and hold. The baseline everything must beat." },
  { name: "ma_cross", label: "50/200 MA cross", rule: "Hold while the 50-day average is above the 200-day average." },
  {
    name: "rsi_bounce",
    label: "RSI bounce",
    rule: "Buy when RSI(14) is under 30 and price is above its 200-day average; sell when RSI is over 55 or price drops below the 200-day average.",
  },
  { name: "breakout", label: "20-day breakout", rule: "Buy a close above the 20-day high; sell a close below the 10-day low." },
  {
    name: "momentum_top3",
    label: "Momentum top 3",
    rule: "Each month, hold the 3 tickers with the best 6-month return. Give it 4 or more tickers.",
  },
] as const;

export type StrategyName = (typeof STRATEGIES)[number]["name"];

export function strategyLabel(name: string): string {
  return STRATEGIES.find((s) => s.name === name)?.label ?? name;
}

export const TICKER_RE = /^[A-Z0-9.^=-]{1,12}$/;

/** Clean a tickers box: uppercase, split on spaces or commas, drop repeats. Throws on anything odd. */
export function parseTickers(raw: string): string[] {
  const list = [...new Set(raw.toUpperCase().split(/[\s,]+/).filter(Boolean))];
  if (list.length === 0) throw new Error("Add at least one ticker.");
  if (list.length > 20) throw new Error("Use 20 tickers or fewer.");
  const bad = list.filter((t) => !TICKER_RE.test(t));
  if (bad.length) throw new Error(`These don't look like tickers: ${bad.join(", ")}`);
  return list;
}
