import Link from "next/link";
import SignalsView from "@/components/Signals";
import { attempt, ErrorNotice, SetupNotice } from "@/components/ui";
import { getSignals, listSignalDays } from "@/lib/data";
import { day } from "@/lib/format";

export const dynamic = "force-dynamic";

export default async function SignalsPage({ searchParams }: { searchParams: Promise<{ day?: string }> }) {
  const { day: picked } = await searchParams;
  const [[scan, error], [days]] = await Promise.all([attempt(() => getSignals(picked)), attempt(() => listSignalDays(10))]);
  return (
    <>
      <h1>Signals</h1>
      <p className="muted">What the daily scan found after the US close (runs Monday to Friday, 1:30 AM Nairobi).</p>
      <SetupNotice />
      {error ? <ErrorNotice error={error} /> : null}
      {days && days.length > 1 && (
        <div className="chips" style={{ marginBottom: 12 }}>
          <Link className={`chip ${picked ? "off" : ""}`} href="/signals">
            Latest
          </Link>
          {days.map((d) => (
            <Link key={d} className={`chip ${picked === d ? "" : "off"}`} href={`/signals?day=${d}`}>
              {day(d)}
            </Link>
          ))}
        </div>
      )}
      {scan ? (
        <SignalsView scan={scan} />
      ) : (
        !error && (
          <div className="card">
            <p>No scan results yet.</p>
            <p className="muted">
              The daily scan publishes here after its next run. You can also start it on GitHub: Actions, then daily
              scan, then Run workflow.
            </p>
          </div>
        )
      )}
    </>
  );
}
