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
from .indicators import atr


@dataclass
class Levels:
    """Advisory trade plan for one BUY signal, from the last close."""

    entry: float          # last close; the real fill is the next open
    stop: float
    target: float
    atr: float
    risk_per_share: float
    shares: int           # sized so hitting the stop loses risk_usd
    risk_usd: float

    def as_dict(self) -> dict:
        return {k: round(v, 4) if isinstance(v, float) else v for k, v in self.__dict__.items()}


def trade_levels(df: pd.DataFrame, capital: float = 10000.0, stop_atr: float = 2.0, target_r: float = 2.0,
                 risk_pct: float = 1.0) -> Levels | None:
    """Stop = close - stop_atr x ATR(14); target = close + target_r x stop distance;
    shares so that a stop-out costs risk_pct % of capital (and never more than the capital)."""
    a = atr(df).iloc[-1] if len(df) else float("nan")
    close = float(df["Close"].iloc[-1]) if len(df) else float("nan")
    if not (a == a) or a <= 0 or not (close == close):
        return None
    risk_ps = stop_atr * float(a)
    risk_usd = capital * risk_pct / 100
    shares = int(min(risk_usd / risk_ps, capital / close)) if risk_ps > 0 else 0
    return Levels(
        entry=close,
        stop=max(close - risk_ps, 0.0),
        target=close + target_r * risk_ps,
        atr=float(a),
        risk_per_share=risk_ps,
        shares=shares,
        risk_usd=shares * risk_ps,
    )


@dataclass
class ScanResult:
    as_of: pd.Timestamp
    buys: dict[str, list[str]] = field(default_factory=dict)
    sells: dict[str, list[str]] = field(default_factory=dict)
    holding: dict[str, list[str]] = field(default_factory=dict)
    last_close: dict[str, float] = field(default_factory=dict)
    levels: dict[str, Levels] = field(default_factory=dict)   # per ticker with a BUY today
    settings: dict = field(default_factory=dict)

    @property
    def has_signals(self) -> bool:
        return any(self.buys.values()) or any(self.sells.values())


def scan(data: dict[str, pd.DataFrame], strategy_names: list[str], capital: float = 10000.0,
         stop_atr: float = 2.0, target_r: float = 2.0, risk_pct: float = 1.0) -> ScanResult:
    as_of = max(df.index[-1] for df in data.values())
    res = ScanResult(as_of=as_of)
    res.settings = {"capital": capital, "stop_atr": stop_atr, "target_r": target_r, "risk_pct": risk_pct}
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
    for t in sorted({t for b in res.buys.values() for t in b}):
        lv = trade_levels(data[t], capital, stop_atr, target_r, risk_pct)
        if lv:
            res.levels[t] = lv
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
            lv = res.levels.get(t)
            if lv:
                lines.append(f"    stop {lv.stop:.2f}, target {lv.target:.2f}, {lv.shares} shares risks ${lv.risk_usd:,.0f}")
        for t in sells:
            lines.append(f"  SELL {t} at next open (last close {res.last_close.get(t, float('nan')):.2f})")
    lines.append("")
    lines.append("Holding now:")
    for name, held in res.holding.items():
        lines.append(f"  {LABELS.get(name, name)}: {', '.join(held) if held else 'cash'}")
    lines.append("")
    lines.append("Advisory only. Seedface never places trades. Check the chart before acting.")
    return "\n".join(lines)


def scan_payload(res: ScanResult, watchlist: list[str]) -> dict:
    """The scan as plain data, for the web app (signals/latest.json)."""
    strategies = []
    for name in res.holding:
        strategies.append({
            "name": name,
            "label": LABELS.get(name, name),
            "buys": [{"ticker": t, "close": res.last_close.get(t), **(res.levels[t].as_dict() if t in res.levels else {})}
                     for t in res.buys.get(name, [])],
            "sells": [{"ticker": t, "close": res.last_close.get(t)} for t in res.sells.get(name, [])],
            "holding": res.holding.get(name, []),
        })
    return {
        "kind": "scan",
        "as_of": res.as_of.date().isoformat(),
        "has_signals": res.has_signals,
        "watchlist": list(watchlist),
        "settings": res.settings,
        "last_close": {t: round(v, 4) for t, v in res.last_close.items()},
        "strategies": strategies,
    }


def run_scan(watchlist: list[str], strategy_names: list[str], start: str = "2018-01-01", levels: dict | None = None,
             **load_kw) -> ScanResult:
    data = load_many(watchlist, start=start, **load_kw)
    return scan(data, strategy_names, **(levels or {}))
