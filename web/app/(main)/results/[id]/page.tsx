import Link from "next/link";
import { notFound } from "next/navigation";
import EquityChart from "@/components/EquityChart";
import { attempt, colorFor, ErrorNotice } from "@/components/ui";
import { getRun } from "@/lib/data";
import { day, nairobiTime, num, pct, price, usd } from "@/lib/format";
import { strategyLabel } from "@/lib/strategies";
import type { Entry } from "@/lib/types";

export const dynamic = "force-dynamic";

function nameOf(e: Entry) {
  const base = strategyLabel(e.name);
  return e.label && e.label !== e.name ? e.label.replace(e.name, base) : base;
}

const cls = (x: number | null | undefined) => (x == null || x === 0 ? "" : x > 0 ? "cell-up" : "cell-down");

export default async function ResultPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const [run, error] = await attempt(() => getRun(id));
  if (error) return <ErrorNotice error={error} />;
  if (!run) notFound();

  const entries = run.entries;
  const hasWF = entries.some((e) => e.walkforward);
  const years = [...new Set(entries.flatMap((e) => e.yearly.map((y) => y.year)))].sort((a, b) => b - a);
  const partial = new Set(entries.flatMap((e) => e.yearly.filter((y) => y.partial).map((y) => y.year)));
  const s = run.settings as Record<string, number | string | boolean>;

  const rows: [string, (e: Entry) => React.ReactNode, ((e: Entry) => number | null)?][] = [
    ["Final value", (e) => usd(e.summary.final_equity)],
    ["Yearly growth (CAGR)", (e) => pct(e.summary.cagr), (e) => e.summary.cagr],
    ["Total return", (e) => pct(e.summary.total_return, 0), (e) => e.summary.total_return],
    ["Sharpe", (e) => num(e.summary.sharpe)],
    ["Worst drop", (e) => pct(e.summary.max_drawdown), (e) => e.summary.max_drawdown],
    ["Closed trades", (e) => e.summary.trades],
    ["Win rate", (e) => pct(e.summary.win_rate, 0)],
    ["Avg win / loss", (e) => `${pct(e.summary.avg_win)} / ${pct(e.summary.avg_loss)}`],
    ["Profit factor", (e) => num(e.summary.profit_factor)],
    ["Time invested", (e) => pct(e.summary.exposure, 0)],
    ["Fees paid", (e) => usd(e.summary.fees_paid)],
    ["Chance Sharpe > 0", (e) => pct(e.summary.prob_sharpe_above_0, 0)],
  ];
  if (hasWF) {
    rows.push(
      ["Walk-forward CAGR", (e) => (e.walkforward ? pct(e.walkforward.cagr) : "–"), (e) => e.walkforward?.cagr ?? null],
      ["Walk-forward Sharpe", (e) => (e.walkforward ? num(e.walkforward.sharpe) : "–")],
      ["Deflated Sharpe", (e) => (e.walkforward ? pct(e.walkforward.deflated_sharpe ?? null, 0) : "–")],
    );
  }
  if (entries.some((e) => e.summary.deflated_sharpe != null)) {
    rows.push(["Deflated Sharpe", (e) => pct(e.summary.deflated_sharpe ?? null, 0)]);
  }

  return (
    <>
      <p>
        <Link href="/results">← All results</Link>
      </p>
      <h1>{run.title}</h1>
      <p className="muted">
        {day(run.start)} to {day(run.end)} · run {nairobiTime(run.created_at)}
        {run.github_run_url?.startsWith("https://github.com/") && (
          <>
            {" "}
            · <a href={run.github_run_url}>GitHub log</a>
          </>
        )}
      </p>
      <p className="muted" style={{ fontSize: "0.85rem" }}>
        Start {usd(Number(s.capital))}, ${String(s.commission)} per order, {String(s.slippage_bps)} bps slippage. Trades
        fill at the next day&apos;s open.
        {run.kind === "compare" && " Default settings, sorted by Sharpe."}
      </p>

      <section className="card">
        <h2>Account value</h2>
        <EquityChart
          series={entries.map((e, i) => ({
            name: e.name,
            label: nameOf(e),
            color: colorFor(e.name, i),
            dashed: e.benchmark,
            points: e.equity,
          }))}
        />
      </section>

      <section className="card">
        <h2>Side by side</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th></th>
                {entries.map((e, i) => (
                  <th key={e.name}>
                    <span className="dot" style={{ background: colorFor(e.name, i) }} />
                    {nameOf(e)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map(([label, render, sign]) => (
                <tr key={label}>
                  <td>{label}</td>
                  {entries.map((e) => (
                    <td key={e.name} className={sign ? cls(sign(e)) : ""}>
                      {render(e)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {hasWF && (
          <p className="muted" style={{ fontSize: "0.85rem", marginTop: 8 }}>
            Walk-forward rows: settings re-tuned each year on earlier years, then tested on the next unseen year. That is
            the fairer number. Deflated Sharpe below 95% means the edge could easily be luck.
          </p>
        )}
      </section>

      <section className="card">
        <h2>Worst drop</h2>
        <div className="grid">
          {entries.map((e, i) => (
            <div key={e.name} className="stat">
              <div className="label">
                <span className="dot" style={{ background: colorFor(e.name, i) }} />
                {nameOf(e)}
              </div>
              <div className="big down">{pct(e.worst_drop.depth)}</div>
              <div className="muted" style={{ fontSize: "0.85rem" }}>
                High on {day(e.worst_drop.peak_date)}, low on {day(e.worst_drop.trough_date)} ({e.worst_drop.days_down}{" "}
                days falling).{" "}
                {e.worst_drop.recovered_date
                  ? `Back to the old high on ${day(e.worst_drop.recovered_date)}.`
                  : "Not back to the old high yet."}
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="card">
        <h2>Year by year</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Year</th>
                {entries.map((e) => (
                  <th key={e.name}>{nameOf(e)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {years.map((y) => (
                <tr key={y}>
                  <td>
                    {y}
                    {partial.has(y) ? "*" : ""}
                  </td>
                  {entries.map((e) => {
                    const r = e.yearly.find((x) => x.year === y)?.return ?? null;
                    return (
                      <td key={e.name} className={cls(r)}>
                        {r == null ? "–" : pct(r)}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {partial.size > 0 && (
          <p className="muted" style={{ fontSize: "0.85rem", marginTop: 8 }}>
            * Part of a year only.
          </p>
        )}
      </section>

      {entries
        .filter((e) => e.windows?.length)
        .map((e) => (
          <section key={e.name} className="card">
            <h2>Walk-forward years for {strategyLabel(e.name)}</h2>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Test period</th>
                    <th>Settings picked on earlier years</th>
                    <th>Return</th>
                    <th>Sharpe</th>
                  </tr>
                </thead>
                <tbody>
                  {e.windows!.map((w) => (
                    <tr key={w.test_start}>
                      <td>
                        {day(w.test_start)} to {day(w.test_end)}
                      </td>
                      <td style={{ textAlign: "left" }}>
                        {Object.entries(w.params)
                          .map(([k, v]) => `${k}=${v}`)
                          .join(", ")}
                      </td>
                      <td className={cls(w.return)}>{pct(w.return)}</td>
                      <td>{num(w.sharpe)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ))}

      <section className="card">
        <h2>Trades</h2>
        {entries
          .filter((e) => e.trades_total > 0)
          .map((e) => (
            <details key={e.name}>
              <summary>
                {nameOf(e)} · {e.trades_total} trades
              </summary>
              <div className="inner">
                {e.trades_total > e.trades.length && (
                  <p className="muted" style={{ fontSize: "0.85rem" }}>
                    Showing the latest {e.trades.length}. The full list is in the GitHub run&apos;s report files.
                  </p>
                )}
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Ticker</th>
                        <th>Bought</th>
                        <th>Sold</th>
                        <th>Buy price</th>
                        <th>Sell price</th>
                        <th>Return</th>
                        <th>Profit</th>
                        <th>Days</th>
                      </tr>
                    </thead>
                    <tbody>
                      {[...e.trades].reverse().map((t, i) => (
                        <tr key={i}>
                          <td>{t.ticker}</td>
                          <td>{day(t.entry_date)}</td>
                          <td>{t.open ? "still open" : day(t.exit_date)}</td>
                          <td>{price(t.entry_price)}</td>
                          <td>{price(t.exit_price)}</td>
                          <td className={cls(t.return)}>{pct(t.return)}</td>
                          <td className={cls(t.pnl)}>{usd(t.pnl)}</td>
                          <td>{t.days}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </details>
          ))}
      </section>

      <p className="muted" style={{ fontSize: "0.85rem" }}>{run.note}</p>
    </>
  );
}
