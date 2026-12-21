"use client";
import { useActionState, useState } from "react";
import { STRATEGIES } from "@/lib/strategies";
import { startTest } from "./actions";

const MODES = [
  { value: "compare", label: "All five", hint: "Every strategy side by side, with walk-forward" },
  { value: "run", label: "One strategy", hint: "Default settings against buy and hold" },
  { value: "walkforward", label: "Walk-forward", hint: "Tune on old years, test on unseen ones" },
];

const PRESETS = ["SPY AAPL MSFT", "SPY QQQ AAPL MSFT NVDA AMZN JPM XOM", "SPY TLT GLD QQQ"];

export default function RunForm() {
  const [state, action, pending] = useActionState(startTest, undefined);
  const [mode, setMode] = useState("compare");
  const [tickers, setTickers] = useState("SPY AAPL MSFT");
  return (
    <form action={action} className="stack">
      <div>
        <div className="label" style={{ marginBottom: 6 }}>
          What to run
        </div>
        <div className="choices">
          {MODES.map((m) => (
            <label key={m.value} className="choice">
              <input type="radio" name="mode" value={m.value} checked={mode === m.value} onChange={() => setMode(m.value)} />
              <span>
                {m.label}
                <small className="muted">{m.hint}</small>
              </span>
            </label>
          ))}
        </div>
      </div>
      {mode !== "compare" && (
        <label className="field">
          Strategy
          <select name="strategy" defaultValue="rsi_bounce">
            {STRATEGIES.filter((s) => mode === "run" || s.name !== "buy_hold").map((s) => (
              <option key={s.name} value={s.name}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
      )}
      <label className="field">
        Tickers
        <input
          type="text"
          name="tickers"
          value={tickers}
          onChange={(e) => setTickers(e.target.value)}
          autoCapitalize="characters"
          autoCorrect="off"
          spellCheck={false}
          placeholder="SPY AAPL MSFT"
        />
      </label>
      <div className="chips">
        {PRESETS.map((p) => (
          <button key={p} type="button" className="chip" onClick={() => setTickers(p)}>
            {p}
          </button>
        ))}
      </div>
      <label className="field">
        Start date
        <input type="date" name="start" defaultValue="2005-01-01" min="1990-01-01" />
      </label>
      {state?.error && <div className="notice error">{state.error}</div>}
      <button className="primary" type="submit" disabled={pending}>
        {pending ? "Starting…" : "Run on GitHub"}
      </button>
      <p className="muted" style={{ fontSize: "0.85rem" }}>
        Runs on GitHub Actions and usually takes 1 to 4 minutes. You can leave this page; the result shows up under
        Results.
      </p>
    </form>
  );
}
