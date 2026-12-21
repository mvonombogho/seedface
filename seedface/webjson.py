"""Backtest results as one JSON file for the Seedface web app.

The GitHub "backtest" workflow writes this file and publishes it to the
`seedface-data` branch as runs/<id>.json; the web app reads it from there.
Equity curves are thinned to a few hundred points so the file stays small;
yearly returns and the worst drop are worked out from the full daily curve.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import os
from pathlib import Path

import pandas as pd

from .report import SURVIVORSHIP_NOTE

SCHEMA_VERSION = 1


def clean(x):
    """Make a value JSON-safe: NaN/inf become null, numpy and pandas types become plain ones."""
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (pd.Timestamp, dt.date)):
        return x.date().isoformat() if isinstance(x, pd.Timestamp) else x.isoformat()
    if hasattr(x, "item") and not isinstance(x, (str, bytes)):
        x = x.item()
    if isinstance(x, float):
        return None if math.isnan(x) or math.isinf(x) else round(x, 6)
    return x


def thin(equity: pd.Series, max_points: int = 600) -> list[list]:
    """Every n-th point (plus the last one), as [date, value] pairs."""
    if equity.empty:
        return []
    step = max(1, math.ceil(len(equity) / max_points))
    picked = equity.iloc[::step]
    if picked.index[-1] != equity.index[-1]:
        picked = pd.concat([picked, equity.iloc[[-1]]])
    return [[d.date().isoformat(), round(float(v), 2)] for d, v in picked.items()]


def yearly_returns(equity: pd.Series) -> list[dict]:
    """Return for each calendar year (the first and last years are partial)."""
    if equity.empty:
        return []
    out, prev = [], float(equity.iloc[0])
    for year, chunk in equity.groupby(equity.index.year):
        last = float(chunk.iloc[-1])
        out.append({"year": int(year), "return": last / prev - 1 if prev else None, "partial": False})
        prev = last
    first, last = equity.index[0], equity.index[-1]
    if (first.month, first.day) > (1, 7):
        out[0]["partial"] = True
    if (last.month, last.day) < (12, 24):
        out[-1]["partial"] = True
    return out


def worst_drop(equity: pd.Series) -> dict:
    """The biggest fall from a high: when it peaked, when it bottomed, when (if) it got back."""
    if equity.empty:
        return {}
    dd = equity / equity.cummax() - 1
    trough = dd.idxmin()
    peak = equity.loc[:trough].idxmax()
    after = equity.loc[trough:]
    back = after[after >= equity.loc[peak]]
    return {
        "depth": float(dd.min()),
        "peak_date": peak,
        "trough_date": trough,
        "recovered_date": back.index[0] if len(back) else None,
        "days_down": int((trough - peak).days),
    }


def trades_list(result, max_trades: int = 400) -> tuple[list[dict], int]:
    rows = [
        {
            "ticker": t.ticker,
            "entry_date": t.entry_date,
            "exit_date": t.exit_date,
            "entry_price": t.entry_price,
            "exit_price": t.exit_price,
            "pnl": t.pnl,
            "return": t.return_pct,
            "days": t.days_held,
            "open": t.is_open,
        }
        for t in result.trades
    ]
    return rows[-max_trades:], len(rows)


def entry(name: str, result, summary: dict, walkforward: dict | None = None, benchmark: bool = False,
          label: str | None = None) -> dict:
    trades, total = trades_list(result)
    return {
        "name": name,
        "label": label or name,
        "benchmark": benchmark,
        "params": result.params,
        "summary": summary,
        "walkforward": walkforward,
        "equity": thin(result.equity),
        "yearly": yearly_returns(result.equity),
        "worst_drop": worst_drop(result.equity),
        "trades": trades,
        "trades_total": total,
    }


def payload(kind: str, title: str, tickers: list[str], entries: list[dict], settings: dict | None = None) -> dict:
    run_id = os.environ.get("GITHUB_RUN_ID")
    repo = os.environ.get("GITHUB_REPOSITORY")
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    return {
        "schema": SCHEMA_VERSION,
        "kind": kind,
        "id": os.environ.get("SEEDFACE_REQUEST_ID") or None,
        "title": title,
        "tickers": list(tickers),
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "github_run_url": f"{server}/{repo}/actions/runs/{run_id}" if run_id and repo else None,
        "settings": settings or {},
        "start": entries[0]["summary"]["start"] if entries else None,
        "end": entries[0]["summary"]["end"] if entries else None,
        "entries": entries,
        "note": SURVIVORSHIP_NOTE,
    }


def write(path: str | Path, data: dict) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(clean(data), separators=(",", ":"), allow_nan=False))
    return p


def meta(data: dict) -> dict:
    """A small summary of one run file, for the web app's list of past runs."""
    entries = [e for e in data.get("entries", []) if not e.get("benchmark")] or data.get("entries", [])
    best = max(entries, key=lambda e: e["summary"].get("sharpe") or -1e9) if entries else None
    return {
        "id": data.get("id"),
        "kind": data.get("kind"),
        "title": data.get("title"),
        "tickers": data.get("tickers", []),
        "created_at": data.get("created_at"),
        "start": data.get("start"),
        "end": data.get("end"),
        "best": {
            "name": best["name"],
            "cagr": best["summary"].get("cagr"),
            "sharpe": best["summary"].get("sharpe"),
            "max_drawdown": best["summary"].get("max_drawdown"),
        } if best else None,
    }


if __name__ == "__main__":
    import sys

    # python -m seedface.webjson meta RESULT.json META.json
    if len(sys.argv) != 4 or sys.argv[1] != "meta":
        sys.exit("usage: python -m seedface.webjson meta RESULT.json META.json")
    write(sys.argv[3], meta(json.loads(Path(sys.argv[2]).read_text())))
