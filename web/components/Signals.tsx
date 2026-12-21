import { day, nairobiTime, pct, price, usd } from "@/lib/format";
import type { ScanResult } from "@/lib/types";

export function SignalCounts({ scan }: { scan: ScanResult }) {
  const buys = scan.strategies.reduce((n, s) => n + s.buys.length, 0);
  const sells = scan.strategies.reduce((n, s) => n + s.sells.length, 0);
  return (
    <span>
      <span className="pill buy">{buys} buy</span> <span className="pill sell">{sells} sell</span>
    </span>
  );
}

export default function SignalsView({ scan }: { scan: ScanResult }) {
  const st = scan.settings;
  const active = scan.strategies.filter((s) => s.buys.length || s.sells.length);
  return (
    <div className="stack">
      <div className="card">
        <div className="spread">
          <div>
            <div className="label">Close of</div>
            <div className="big">{day(scan.as_of)}</div>
          </div>
          <SignalCounts scan={scan} />
        </div>
        <p className="muted" style={{ fontSize: "0.85rem", marginTop: 8 }}>
          Signals act at the next open (9:30 AM New York, 5:30 PM Nairobi).
          {scan.created_at ? ` Checked ${nairobiTime(scan.created_at)} Nairobi time.` : ""}
        </p>
        {!scan.has_signals && <p>No new buy or sell signals at this close.</p>}
      </div>

      {active.map((s) => (
        <div key={s.name} className="card">
          <h2>{s.label}</h2>
          <div className="stack">
            {s.buys.map((b) => {
              const gain = b.entry && b.target ? b.target / b.entry - 1 : null;
              const loss = b.entry && b.stop ? b.stop / b.entry - 1 : null;
              return (
                <div key={b.ticker} className="stat">
                  <div className="spread">
                    <strong style={{ fontSize: "1.1rem" }}>{b.ticker}</strong>
                    <span className="pill buy">BUY at next open</span>
                  </div>
                  {b.stop !== undefined ? (
                    <div className="stats" style={{ marginTop: 8 }}>
                      <div>
                        <div className="label">Entry (last close)</div>
                        <div>{price(b.entry)}</div>
                      </div>
                      <div>
                        <div className="label">Stop</div>
                        <div className="down">
                          {price(b.stop)} <small>({pct(loss)})</small>
                        </div>
                      </div>
                      <div>
                        <div className="label">Target</div>
                        <div className="up">
                          {price(b.target)} <small>(+{pct(gain)})</small>
                        </div>
                      </div>
                      <div>
                        <div className="label">Size</div>
                        <div>
                          {b.shares} shares <small>risks {usd(b.risk_usd)}</small>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="muted">Last close {price(b.close)}</div>
                  )}
                </div>
              );
            })}
            {s.sells.map((x) => (
              <div key={x.ticker} className="stat spread">
                <strong>{x.ticker}</strong>
                <span>
                  <span className="pill sell">SELL at next open</span> <small className="muted">last {price(x.close)}</small>
                </span>
              </div>
            ))}
          </div>
        </div>
      ))}

      <div className="card">
        <h2>Holding now</h2>
        <div className="table-wrap">
          <table>
            <tbody>
              {scan.strategies.map((s) => (
                <tr key={s.name}>
                  <td>{s.label}</td>
                  <td style={{ textAlign: "left", whiteSpace: "normal" }}>{s.holding.length ? s.holding.join(", ") : "cash"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted" style={{ fontSize: "0.85rem", marginTop: 8 }}>
          Watchlist: {scan.watchlist.join(", ")}.
        </p>
      </div>

      <p className="muted" style={{ fontSize: "0.85rem" }}>
        Stop is {st.stop_atr} × ATR(14) below the last close (ATR is the typical daily swing). Target is {st.target_r} ×
        that distance above. Size is set so a stop-out loses about {st.risk_pct}% of {usd(st.capital)}. Change these in
        seedface.toml. Advisory only: Seedface never places trades, so check the chart before acting.
      </p>
    </div>
  );
}
