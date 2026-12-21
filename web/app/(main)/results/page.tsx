import Link from "next/link";
import { listRuns } from "@/lib/data";
import { day, nairobiTime, num, pct, tone } from "@/lib/format";
import { strategyLabel } from "@/lib/strategies";
import { attempt, ErrorNotice, SetupNotice } from "@/components/ui";

export const dynamic = "force-dynamic";

const KIND: Record<string, string> = { compare: "All strategies", run: "One strategy", walkforward: "Walk-forward" };

export default async function ResultsPage() {
  const [runs, error] = await attempt(() => listRuns(40));
  return (
    <>
      <div className="spread" style={{ marginBottom: 12 }}>
        <h1>Results</h1>
        <Link className="button" href="/run">
          Run a test
        </Link>
      </div>
      <SetupNotice />
      {error ? <ErrorNotice error={error} /> : null}
      {runs && runs.length === 0 && (
        <div className="card">
          <p>No results yet.</p>
          <p className="muted">
            Start one from the Run tab, or on GitHub: Actions, then backtest, then Run workflow. Results appear here a
            minute or two after the run finishes.
          </p>
        </div>
      )}
      <div className="stack">
        {runs?.map((r) => (
          <Link key={r.id} href={`/results/${r.id}`} className="card" style={{ display: "block", color: "inherit", textDecoration: "none" }}>
            <div className="spread">
              <strong>{r.tickers.join(", ")}</strong>
              <span className="pill">{KIND[r.kind] ?? r.kind}</span>
            </div>
            <div className="muted" style={{ fontSize: "0.85rem" }}>
              {day(r.start)} to {day(r.end)} · run {nairobiTime(r.created_at)}
            </div>
            {r.best && (
              <div style={{ marginTop: 6 }}>
                Best by Sharpe: <strong>{strategyLabel(r.best.name)}</strong>{" "}
                <span className={tone(r.best.cagr)}>{pct(r.best.cagr)}/yr</span>, Sharpe {num(r.best.sharpe)}, worst
                drop <span className="down">{pct(r.best.max_drawdown)}</span>
              </div>
            )}
          </Link>
        ))}
      </div>
    </>
  );
}
