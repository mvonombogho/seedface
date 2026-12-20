"""Daily signal scan.

After the US close, run each scan strategy on the watchlist and report what
changed at that close: new entries (BUY at the next open) and exits (SELL at
the next open), plus what each strategy is currently holding.

The scan uses exactly the same target_weights() as the backtest, so a live
alert and a backtest trade come from the same rule.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from . import strategies as strat_reg
from .data import load_many


@dataclass
class ScanResult:
    as_of: pd.Timestamp
    buys: dict[str, list[str]] = field(default_factory=dict)
    sells: dict[str, list[str]] = field(default_factory=dict)
    holding: dict[str, list[str]] = field(default_factory=dict)
    last_close: dict[str, float] = field(default_factory=dict)

    @property
    def has_signals(self) -> bool:
        return any(self.buys.values()) or any(self.sells.values())


def scan(data: dict[str, pd.DataFrame], strategy_names: list[str]) -> ScanResult:
    as_of = max(df.index[-1] for df in data.values())
    res = ScanResult(as_of=as_of)
    res.last_close = {t: float(df["Close"].iloc[-1]) for t, df in data.items() if df.index[-1] == as_of}
    for name in strategy_names:
        st = strat_reg.get(name)()
        w = st.target_weights(data)
        if len(w) < 2:
            continue
        now, prev = w.iloc[-1], w.iloc[-2]
        res.buys[name] = [t for t in w.columns if now[t] > 1e-9 and prev[t] <= 1e-9]
        res.sells[name] = [t for t in w.columns if now[t] <= 1e-9 and prev[t] > 1e-9]
        res.holding[name] = [t for t in w.columns if now[t] > 1e-9]
    return res


LABELS = {
    "ma_cross": "50/200 MA cross",
    "rsi_bounce": "RSI bounce",
    "breakout": "20-day breakout",
    "momentum_top3": "Momentum top 3",
    "buy_hold": "Buy and hold",
}


def format_message(res: ScanResult) -> str:
    day = res.as_of.strftime("%a %d %b %Y")
    lines = [f"Seedface scan, close of {day} (New York)"]
    if not res.has_signals:
        lines.append("No new buy or sell signals today.")
    for name in res.holding:
        buys, sells = res.buys.get(name, []), res.sells.get(name, [])
        if not buys and not sells:
            continue
        lines.append("")
        lines.append(LABELS.get(name, name))
        for t in buys:
            lines.append(f"  BUY {t} at next open (last close {res.last_close.get(t, float('nan')):.2f})")
        for t in sells:
            lines.append(f"  SELL {t} at next open (last close {res.last_close.get(t, float('nan')):.2f})")
    lines.append("")
    lines.append("Holding now:")
    for name, held in res.holding.items():
        lines.append(f"  {LABELS.get(name, name)}: {', '.join(held) if held else 'cash'}")
    lines.append("")
    lines.append("Advisory only. Seedface never places trades. Check the chart before acting.")
    return "\n".join(lines)


def run_scan(watchlist: list[str], strategy_names: list[str], start: str = "2018-01-01", **load_kw) -> ScanResult:
    data = load_many(watchlist, start=start, **load_kw)
    return scan(data, strategy_names)
