import Link from "next/link";
import { SignalCounts } from "@/components/Signals";
import { attempt, ErrorNotice, SetupNotice } from "@/components/ui";
import { getSignals, listRuns } from "@/lib/data";
import { day, nairobiTime, num, pct, tone } from "@/lib/format";
import { strategyLabel } from "@/lib/strategies";

export const dynamic = "force-dynamic";

export default async function Home() {
  const [[scan, scanErr], [runs, runsErr]] = await Promise.all([attempt(() => getSignals()), attempt(() => listRuns(5))]);
  const buys = scan?.strategies.flatMap((s) => s.buys.map((b) => ({ ...b, strategy: s.label }))) ?? [];
  const sells = scan?.strategies.flatMap((s) => s.sells.map((b) => ({ ...b, strategy: s.label }))) ?? [];
  return (
    <>
      <SetupNotice />
      <div className="grid">
        <section className="card">
          <div className="spread">
            <h2>Today&apos;s signals</h2>
            {scan && <SignalCounts scan={scan} />}
          </div>
          {scanErr ? <ErrorNotice error={scanErr} /> : null}
          {scan ? (
            <>
              <p className="muted">Close of {day(scan.as_of)}</p>
              {!scan.has_signals && <p>No new signals.</p>}
              {buys.map((b) => (
                <p key={b.strategy + b.ticker}>
                  <span className="pill buy">BUY</span> <strong>{b.ticker}</strong> <small className="muted">{b.strategy}</small>
                </p>
              ))}
              {sells.map((b) => (
                <p key={b.strategy + b.ticker}>
                  <span className="pill sell">SELL</span> <strong>{b.ticker}</strong> <small className="muted">{b.strategy}</small>
                </p>
              ))}
              <Link href="/signals">Entry, stop and target →</Link>
            </>
          ) : (
            !scanErr && <p className="muted">No scan yet. The first one publishes after the next US close.</p>
          )}
        </section>

        <section className="card">
          <div className="spread">
            <h2>Latest results</h2>
            <Link href="/results">All</Link>
          </div>
          {runsErr ? <ErrorNotice error={runsErr} /> : null}
          {runs?.length ? (
            <div className="stack">
              {runs.slice(0, 3).map((r) => (
                <Link key={r.id} href={`/results/${r.id}`} style={{ display: "block", color: "inherit" }}>
                  <strong>{r.tickers.join(", ")}</strong>{" "}
                  <small className="muted">{nairobiTime(r.created_at)}</small>
                  {r.best && (
                    <div style={{ fontSize: "0.9rem" }}>
                      Best: {strategyLabel(r.best.name)}, <span className={tone(r.best.cagr)}>{pct(r.best.cagr)}/yr</span>,
                      Sharpe {num(r.best.sharpe)}
                    </div>
                  )}
                </Link>
              ))}
            </div>
          ) : (
            !runsErr && <p className="muted">No results yet.</p>
          )}
          <p style={{ marginTop: 12 }}>
            <Link className="button" href="/run">
              Run a test
            </Link>
          </p>
        </section>
      </div>
    </>
  );
}
