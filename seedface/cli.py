"""Command line: `seedface <command> ...`

  seedface list
  seedface run rsi_bounce AAPL MSFT
  seedface run ma_cross SPY --param fast=20 --param slow=100 --start 2010-01-01
  seedface walkforward breakout SPY QQQ --train-years 5 --test-years 1
  seedface compare SPY AAPL MSFT --walkforward   # all strategies side by side
  seedface scan            # print today's signals
  seedface scan --telegram # also send them to Telegram (if the secrets are set)

Add --json FILE to run, walkforward, compare or scan to also write the result
as JSON for the web app (see web/ and the backtest workflow).
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from zoneinfo import ZoneInfo

from . import strategies as strat_reg
from .config import load_config
from .data import load_many
from .engine import Costs, run_backtest
from .metrics import summarize
from .report import SURVIVORSHIP_NOTE, text_summary, write_report


def _parse_value(v: str):
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    for cast in (int, float):
        try:
            return cast(v)
        except ValueError:
            pass
    return v


def _params(pairs) -> dict:
    out = {}
    for p in pairs or []:
        if "=" not in p:
            raise SystemExit(f"--param must look like name=value, got {p!r}")
        k, v = p.split("=", 1)
        out[k.strip()] = _parse_value(v.strip())
    return out


def _costs(args, cfg) -> Costs:
    b = cfg["backtest"]
    return Costs(
        commission=args.commission if args.commission is not None else float(b["commission"]),
        commission_bps=float(b["commission_bps"]),
        slippage_bps=args.slippage_bps if args.slippage_bps is not None else float(b["slippage_bps"]),
    )


def _common(p):
    p.add_argument("strategy", help="strategy name (see `seedface list`)")
    p.add_argument("tickers", nargs="+", help="one or more tickers, e.g. AAPL MSFT")
    p.add_argument("--start", help="first date to trade (YYYY-MM-DD); default from seedface.toml")
    p.add_argument("--end", help="last date (YYYY-MM-DD); default today")
    p.add_argument("--capital", type=float, help="starting cash in USD")
    p.add_argument("--commission", type=float, help="USD per order")
    p.add_argument("--slippage-bps", type=float, help="slippage in basis points")
    p.add_argument("--out", default="reports", help="folder for reports (default: reports)")
    p.add_argument("--no-report", action="store_true", help="print the summary only, write no files")
    p.add_argument("--refresh", action="store_true", help="redownload prices instead of using the cache")
    p.add_argument("--json", help="also write the result as JSON for the web app to this file")


def _settings(args, cfg, start, mode, **extra) -> dict:
    c = _costs(args, cfg)
    return {
        "mode": mode,
        "start": start,
        "capital": args.capital or float(cfg["backtest"]["capital"]),
        "commission": c.commission,
        "commission_bps": c.commission_bps,
        "slippage_bps": c.slippage_bps,
        **extra,
    }


def _load(args, cfg, warmup_years=2):
    start = args.start or cfg["backtest"]["start"]
    # load extra history before the start so long indicators are warmed up
    load_start = (dt.date.fromisoformat(start) - dt.timedelta(days=int(365.25 * warmup_years))).isoformat()
    return start, load_many(args.tickers, start=load_start, end=args.end, refresh=args.refresh)


def cmd_list(args, cfg):
    for name, cls in strat_reg.registry().items():
        print(f"{name:<15} {cls.description}")
        if cls.default_params:
            print(f"{'':<15} defaults: {cls.default_params}")


def cmd_run(args, cfg):
    cls = strat_reg.get(args.strategy)
    strategy = cls(**_params(args.param))
    start, data = _load(args, cfg)
    capital = args.capital or float(cfg["backtest"]["capital"])
    costs = _costs(args, cfg)
    res = run_backtest(data, strategy, capital, costs, start=start)
    bench = run_backtest(data, strat_reg.get("buy_hold")(), capital, costs, start=start)
    s, bs = summarize(res), summarize(bench)
    title = f"{strategy} on {', '.join(res.tickers)}"
    print(text_summary(title, s, bs))
    print(f"\n{SURVIVORSHIP_NOTE}")
    if not args.no_report:
        folder = write_report(res, s, bench, bs, args.out, title)
        print(f"\nReport: {folder}/report.md")
    if args.json:
        from . import webjson

        entries = [webjson.entry(strategy.name, res, s), webjson.entry("buy_hold", bench, bs, benchmark=True)]
        webjson.write(args.json, webjson.payload("run", title, res.tickers, entries,
                                                 _settings(args, cfg, start, "run", strategy=strategy.name)))
        print(f"JSON: {args.json}")
    return s


def cmd_walkforward(args, cfg):
    from .walkforward import walk_forward

    cls = strat_reg.get(args.strategy)
    start, data = _load(args, cfg)
    capital = args.capital or float(cfg["backtest"]["capital"])
    costs = _costs(args, cfg)
    oos, windows, trials = walk_forward(data, cls, args.train_years, args.test_years, capital, costs, start)
    bench = run_backtest(data, strat_reg.get("buy_hold")(), capital, costs, start=oos.equity.index[0])
    s, bs = summarize(oos, trials, len(cls.grid())), summarize(bench)
    title = f"{cls.name} walk-forward ({args.train_years}y tune / {args.test_years}y test) on {', '.join(oos.tickers)}"
    print(text_summary(title, s, bs))
    rows = ["| Test period | Settings picked on the years before | Test return | Test Sharpe |", "|---|---|---:|---:|"]
    print("\nEach test year used settings picked only from the years before it:")
    for w in windows:
        picked = {k: v for k, v in w.params.items() if k in cls.param_grid} or w.params
        line = f"  {w.test_start.date()} to {w.test_end.date()}  {picked}  return {w.test_return * 100:6.1f}%  Sharpe {w.test_sharpe:5.2f}"
        print(line)
        rows.append(f"| {w.test_start.date()} to {w.test_end.date()} | `{picked}` | {w.test_return * 100:.1f}% | {w.test_sharpe:.2f} |")
    print(f"\n{SURVIVORSHIP_NOTE}")
    if not args.no_report:
        extra = "## Walk-forward windows\n\n" + "\n".join(rows)
        folder = write_report(oos, s, bench, bs, args.out, title, extra_md=extra)
        print(f"\nReport: {folder}/report.md")
    if args.json:
        from . import webjson

        e = webjson.entry(cls.name, oos, s, label=f"{cls.name} (walk-forward)")
        e["windows"] = [
            {"test_start": w.test_start, "test_end": w.test_end,
             "params": {k: v for k, v in w.params.items() if k in cls.param_grid} or w.params,
             "return": w.test_return, "sharpe": w.test_sharpe}
            for w in windows
        ]
        entries = [e, webjson.entry("buy_hold", bench, bs, benchmark=True)]
        webjson.write(args.json, webjson.payload(
            "walkforward", title, oos.tickers, entries,
            _settings(args, cfg, start, "walkforward", strategy=cls.name,
                      train_years=args.train_years, test_years=args.test_years)))
        print(f"JSON: {args.json}")
    return s


def cmd_compare(args, cfg):
    """Run every strategy on the same tickers and rank them side by side."""
    from .report import compare_report

    start, data = _load(args, cfg)
    capital = args.capital or float(cfg["backtest"]["capital"])
    costs = _costs(args, cfg)
    rows = []
    for name, cls in strat_reg.registry().items():
        res = run_backtest(data, cls(), capital, costs, start=start)
        s = summarize(res)
        row = {"strategy": name, "result": res, "summary": s}
        if args.walkforward and cls.param_grid:
            from .walkforward import walk_forward

            try:
                oos, _, trials = walk_forward(data, cls, args.train_years, args.test_years, capital, costs, start)
                row["walkforward"] = summarize(oos, trials, len(cls.grid()))
            except ValueError as e:
                print(f"{name}: walk-forward skipped ({e})")
        rows.append(row)
    rows.sort(key=lambda r: r["summary"]["sharpe"], reverse=True)

    tickers = ", ".join(data)
    print(f"All strategies on {tickers}, {rows[0]['summary']['start']} to {rows[0]['summary']['end']}")
    print("Default settings, ranked by Sharpe. Fills at next open after costs.\n")
    head = f"{'Strategy':<15}{'Final':>12}{'CAGR':>8}{'Sharpe':>8}{'Max DD':>9}{'Trades':>8}{'Win':>7}{'Invested':>10}"
    if args.walkforward:
        head += f"{'WF CAGR':>9}{'WF Sharpe':>11}"
    print(head)
    for r in rows:
        s = r["summary"]
        win = "n/a" if s["win_rate"] != s["win_rate"] else f"{s['win_rate'] * 100:.0f}%"
        line = (
            f"{r['strategy']:<15}{'$' + format(s['final_equity'], ',.0f'):>12}{s['cagr'] * 100:>7.1f}%"
            f"{s['sharpe']:>8.2f}{s['max_drawdown'] * 100:>8.1f}%{s['trades']:>8}{win:>7}{s['exposure'] * 100:>9.0f}%"
        )
        if args.walkforward:
            w = r.get("walkforward")
            line += f"{w['cagr'] * 100:>8.1f}%{w['sharpe']:>11.2f}" if w else f"{'-':>9}{'-':>11}"
        print(line)
    if args.walkforward:
        print("\nWF columns: re-tuned each year on earlier years, tested on the next unseen year. They start "
              f"after the first {args.train_years} tuning years, so they cover a shorter period.")
    if len(data) < 4:
        print("\nNote: momentum_top3 holds the top 3 tickers, so with 3 or fewer it just holds them all.")
    print(f"\n{SURVIVORSHIP_NOTE}")
    if not args.no_report:
        folder = compare_report(rows, list(data), args.out, bool(args.walkforward))
        print(f"\nReport: {folder}/report.md")
    if args.json:
        from . import webjson

        entries = [webjson.entry(r["strategy"], r["result"], r["summary"], r.get("walkforward"),
                                 benchmark=r["strategy"] == "buy_hold") for r in rows]
        webjson.write(args.json, webjson.payload(
            "compare", f"All strategies on {tickers}", list(data), entries,
            _settings(args, cfg, start, "compare", walkforward=bool(args.walkforward),
                      train_years=args.train_years, test_years=args.test_years)))
        print(f"JSON: {args.json}")
    return rows


def _expected_session(now_ny: dt.datetime) -> dt.date:
    """The NYSE session whose close the scan should see (ignores holidays)."""
    d = now_ny.date()
    if now_ny.hour < 17:   # before ~5 PM New York, today's bar may not be final
        d -= dt.timedelta(days=1)
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return d


def cmd_scan(args, cfg):
    from . import telegram
    from .scan import format_message, run_scan

    sc = cfg["scan"]
    watchlist = args.tickers or sc["watchlist"]
    names = args.strategies or sc["strategies"]
    levels = {
        "capital": float(cfg["backtest"]["capital"]),
        "stop_atr": float(sc.get("stop_atr", 2.0)),
        "target_r": float(sc.get("target_r", 2.0)),
        "risk_pct": float(sc.get("risk_pct", 1.0)),
    }
    res = run_scan(watchlist, names, refresh=True, levels=levels)
    expected = _expected_session(dt.datetime.now(ZoneInfo("America/New_York")))
    if args.require_today and res.as_of.date() != expected:
        print(f"Latest price is {res.as_of.date()}, expected {expected} (holiday or data not out yet). Skipping.")
        return
    msg = format_message(res)
    print(msg)
    if args.json:
        import datetime as _dt

        from . import webjson
        from .scan import scan_payload

        data = scan_payload(res, watchlist)
        data["created_at"] = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
        webjson.write(args.json, data)
        print(f"JSON: {args.json}")
    if args.telegram:
        if res.has_signals or sc.get("send_when_quiet", True):
            telegram.send(msg)
        else:
            print("Quiet day and send_when_quiet is off; nothing sent.")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="seedface", description="Backtest and scan NYSE stock strategies on daily bars.")
    ap.add_argument("--config", default="seedface.toml", help="settings file (default: seedface.toml)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="show available strategies")

    p = sub.add_parser("run", help="backtest one strategy")
    _common(p)
    p.add_argument("--param", action="append", help="override a setting, e.g. --param fast=20 (repeatable)")

    p = sub.add_parser("walkforward", help="tune on older years, test on unseen years")
    _common(p)
    p.add_argument("--train-years", type=int, default=5)
    p.add_argument("--test-years", type=int, default=1)

    p = sub.add_parser("compare", help="run every strategy on the same tickers and rank them")
    p.add_argument("tickers", nargs="+", help="one or more tickers, e.g. SPY AAPL MSFT")
    for flag, kw in [
        ("--start", {"help": "first date to trade (YYYY-MM-DD)"}),
        ("--end", {"help": "last date (YYYY-MM-DD)"}),
        ("--capital", {"type": float, "help": "starting cash in USD"}),
        ("--commission", {"type": float, "help": "USD per order"}),
        ("--slippage-bps", {"type": float, "help": "slippage in basis points"}),
        ("--out", {"default": "reports", "help": "folder for reports"}),
    ]:
        p.add_argument(flag, **kw)
    p.add_argument("--no-report", action="store_true")
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--json", help="also write the result as JSON for the web app to this file")
    p.add_argument("--walkforward", action="store_true", help="also walk-forward test each tunable strategy (slower)")
    p.add_argument("--train-years", type=int, default=5)
    p.add_argument("--test-years", type=int, default=1)

    p = sub.add_parser("scan", help="today's signals for the watchlist")
    p.add_argument("--tickers", nargs="+", help="override the watchlist")
    p.add_argument("--strategies", nargs="+", help="override the scan strategies")
    p.add_argument("--telegram", action="store_true", help="send the result to Telegram if secrets are set")
    p.add_argument("--require-today", action="store_true", help="skip quietly if the latest close is not today's")
    p.add_argument("--json", help="also write the signals as JSON for the web app to this file")

    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    try:
        {"list": cmd_list, "run": cmd_run, "walkforward": cmd_walkforward, "compare": cmd_compare, "scan": cmd_scan}[args.cmd](args, cfg)
    except (KeyError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
