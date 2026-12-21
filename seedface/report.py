"""Write a backtest report: summary text, equity chart, trades and equity CSVs."""

from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path

import pandas as pd

SURVIVORSHIP_NOTE = (
    "Survivorship bias: prices come from Yahoo Finance, which only lists stocks "
    "that still trade today. Testing on today's winners skips the companies that "
    "failed or were delisted, so these results are likely better than reality."
)


def _pct(x):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x * 100:.1f}%"


def _num(x, nd=2):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{nd}f}"


def summary_rows(s: dict, bench: dict | None = None) -> list[tuple[str, str, str]]:
    b = bench or {}
    rows = [
        ("Final equity", f"${s['final_equity']:,.0f}", f"${b['final_equity']:,.0f}" if b else ""),
        ("Total return", _pct(s["total_return"]), _pct(b.get("total_return")) if b else ""),
        ("CAGR (yearly growth)", _pct(s["cagr"]), _pct(b.get("cagr")) if b else ""),
        ("Sharpe", _num(s["sharpe"]), _num(b.get("sharpe")) if b else ""),
        ("Max drawdown", _pct(s["max_drawdown"]), _pct(b.get("max_drawdown")) if b else ""),
        ("Closed trades", str(s["trades"]), ""),
        ("Win rate", _pct(s["win_rate"]), ""),
        ("Avg win / avg loss", f"{_pct(s['avg_win'])} / {_pct(s['avg_loss'])}", ""),
        ("Profit factor", _num(s["profit_factor"]), ""),
        ("Avg days held", _num(s["avg_days_held"], 0), ""),
        ("Time invested", _pct(s["exposure"]), _pct(b.get("exposure")) if b else ""),
        ("Fees + commission paid", f"${s['fees_paid']:,.0f}", ""),
        ("Chance Sharpe > 0", _pct(s["prob_sharpe_above_0"]), ""),
    ]
    if "deflated_sharpe" in s:
        rows.append((f"Deflated Sharpe ({s['settings_tried']} settings tried)", _pct(s["deflated_sharpe"]), ""))
    return rows


def text_summary(title: str, s: dict, bench: dict | None = None) -> str:
    lines = [title, f"{s['start']} to {s['end']}", ""]
    width = max(len(r[0]) for r in summary_rows(s, bench))
    head = f"{'':<{width}}  {'Strategy':>12}" + (f"  {'Buy & hold':>12}" if bench else "")
    lines.append(head)
    for name, a, b in summary_rows(s, bench):
        lines.append(f"{name:<{width}}  {a:>12}" + (f"  {b:>12}" if bench else ""))
    return "\n".join(lines)


def _chart(path: Path, title: str, equity: pd.Series, bench: pd.Series | None):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    ax1.plot(equity.index, equity.values, color="#1f4e79", lw=1.4, label="Strategy")
    if bench is not None:
        ax1.plot(bench.index, bench.values, color="#9a9a9a", lw=1.1, label="Buy & hold")
    ax1.set_yscale("log")
    ax1.set_title(title)
    ax1.set_ylabel("Account value (USD, log)")
    ax1.grid(alpha=0.3)
    ax1.legend(frameon=False)
    dd = equity / equity.cummax() - 1
    ax2.fill_between(dd.index, dd.values * 100, 0, color="#b03a2e", alpha=0.5)
    ax2.set_ylabel("Drawdown %")
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def write_report(
    result,
    summary: dict,
    bench_result=None,
    bench_summary: dict | None = None,
    out_dir: str | Path = "reports",
    title: str | None = None,
    extra_md: str = "",
) -> Path:
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    name = f"{stamp}_{result.strategy}_{'-'.join(result.tickers)[:60]}"
    folder = Path(out_dir) / name
    folder.mkdir(parents=True, exist_ok=True)
    title = title or f"{result.strategy} on {', '.join(result.tickers)}"

    _chart(folder / "equity.png", title, result.equity, bench_result.equity if bench_result is not None else None)
    eq = pd.DataFrame({"strategy": result.equity})
    if bench_result is not None:
        eq["buy_hold"] = bench_result.equity
    eq.to_csv(folder / "equity.csv", index_label="date")
    pd.DataFrame(
        [
            {
                "ticker": t.ticker,
                "entry_date": t.entry_date.date(),
                "exit_date": t.exit_date.date() if t.exit_date is not None else None,
                "entry_price": round(t.entry_price, 4),
                "exit_price": round(t.exit_price, 4) if t.exit_price is not None else None,
                "pnl": round(t.pnl, 2),
                "return_pct": round(t.return_pct * 100, 2),
                "days_held": t.days_held,
                "still_open": t.is_open,
            }
            for t in result.trades
        ]
    ).to_csv(folder / "trades.csv", index=False)
    (folder / "summary.json").write_text(
        json.dumps({"strategy": summary, "buy_hold": bench_summary, "params": result.params}, indent=2, default=str)
    )

    md = [f"# {title}", "", f"Period: {summary['start']} to {summary['end']}", ""]
    md.append(f"Settings: `{result.params}`  ")
    c = result.costs
    md.append(
        f"Costs: ${c.commission:g} per order + {c.commission_bps:g} bps, slippage {c.slippage_bps:g} bps. "
        f"Trades fill at the next day's open. Starting capital ${result.capital:,.0f}."
    )
    md += ["", "| | Strategy | Buy & hold |", "|---|---:|---:|"]
    for n, a, b in summary_rows(summary, bench_summary):
        md.append(f"| {n} | {a} | {b} |")
    md += ["", "![equity](equity.png)", ""]
    if extra_md:
        md += [extra_md, ""]
    md += [
        "## Reading this",
        "- **CAGR**: average yearly growth. **Sharpe**: return per unit of ups and downs; above 1 is good, "
        "above 2 is rare for daily stock strategies.",
        "- **Max drawdown**: the worst fall from a previous high. Ask yourself if you would have kept "
        "trading through it.",
        "- **Deflated Sharpe**: the chance the edge is real after allowing for how many settings were tried. "
        "Below 95% means it could easily be luck.",
        "",
        f"> {SURVIVORSHIP_NOTE}",
        "",
    ]
    (folder / "report.md").write_text("\n".join(md))
    return folder


def compare_report(rows: list[dict], tickers: list[str], out_dir="reports", walkforward=False) -> Path:
    """One folder comparing every strategy: report.md, compare.csv, equity.png."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    folder = Path(out_dir) / f"{stamp}_compare_{'-'.join(tickers)[:60]}"
    folder.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(10, 5.5))
    for r in rows:
        eq = r["result"].equity
        style = {"color": "#9a9a9a", "lw": 1.6, "ls": "--"} if r["strategy"] == "buy_hold" else {"lw": 1.2}
        ax.plot(eq.index, eq.values, label=r["strategy"], **style)
    ax.set_yscale("log")
    ax.set_ylabel("Account value (USD, log)")
    ax.set_title(f"All strategies on {', '.join(tickers)}")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(folder / "equity.png", dpi=110)
    plt.close(fig)

    table = []
    for r in rows:
        s = r["summary"]
        rec = {
            "strategy": r["strategy"],
            "final_equity": round(s["final_equity"], 2),
            "cagr": s["cagr"],
            "sharpe": s["sharpe"],
            "max_drawdown": s["max_drawdown"],
            "trades": s["trades"],
            "win_rate": s["win_rate"],
            "exposure": s["exposure"],
            "fees_paid": s["fees_paid"],
        }
        w = r.get("walkforward")
        if w:
            rec.update({"wf_cagr": w["cagr"], "wf_sharpe": w["sharpe"], "wf_deflated_sharpe": w.get("deflated_sharpe")})
        table.append(rec)
    pd.DataFrame(table).to_csv(folder / "compare.csv", index=False)

    s0 = rows[0]["summary"]
    md = [f"# All strategies on {', '.join(tickers)}", "", f"Period: {s0['start']} to {s0['end']}. Default settings, ranked by Sharpe.", ""]
    head = "| Strategy | Final | CAGR | Sharpe | Max drawdown | Trades | Win rate | Time invested |"
    sep = "|---|---:|---:|---:|---:|---:|---:|---:|"
    if walkforward:
        head += " Walk-forward CAGR | Walk-forward Sharpe | Deflated Sharpe |"
        sep += "---:|---:|---:|"
    md += [head, sep]
    for r in rows:
        s = r["summary"]
        line = (
            f"| {r['strategy']} | ${s['final_equity']:,.0f} | {_pct(s['cagr'])} | {_num(s['sharpe'])} | "
            f"{_pct(s['max_drawdown'])} | {s['trades']} | {_pct(s['win_rate'])} | {_pct(s['exposure'])} |"
        )
        if walkforward:
            w = r.get("walkforward")
            line += f" {_pct(w['cagr'])} | {_num(w['sharpe'])} | {_pct(w.get('deflated_sharpe'))} |" if w else " - | - | - |"
        md.append(line)
    md += ["", "![equity](equity.png)", ""]
    if walkforward:
        md += [
            "Walk-forward columns: settings re-tuned each year on the years before, tested on the next unseen year. "
            "This is the fairer number; the default-settings columns can flatter a strategy. "
            "Walk-forward starts after the first tuning years, so it covers a shorter period.",
            "",
        ]
    md += [f"> {SURVIVORSHIP_NOTE}", ""]
    (folder / "report.md").write_text("\n".join(md))
    return folder
