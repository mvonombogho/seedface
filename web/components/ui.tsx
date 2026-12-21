import { dataProblems } from "@/lib/config";

export const COLORS: Record<string, string> = {
  buy_hold: "#8b949e",
  ma_cross: "#4aa3ff",
  rsi_bounce: "#3fb950",
  breakout: "#d29922",
  momentum_top3: "#bc8cff",
};
const EXTRA = ["#f778ba", "#56d4dd", "#ff9b6b"];

export function colorFor(name: string, i: number): string {
  return COLORS[name] ?? EXTRA[i % EXTRA.length];
}

export function SetupNotice() {
  const problems = dataProblems();
  if (!problems.length) return null;
  return (
    <div className="notice">
      <strong>Setup needed.</strong>
      <ul>
        {problems.map((p) => (
          <li key={p}>{p}</li>
        ))}
      </ul>
    </div>
  );
}

export function ErrorNotice({ error }: { error: unknown }) {
  const msg = error instanceof Error ? error.message : String(error);
  return (
    <div className="notice error">
      <strong>Couldn&apos;t load this.</strong> {msg}
    </div>
  );
}

/** Run a loader and return [value, error] so a page can show a friendly message instead of crashing. */
export async function attempt<T>(fn: () => Promise<T>): Promise<[T | null, unknown]> {
  try {
    return [await fn(), null];
  } catch (e) {
    return [null, e];
  }
}
