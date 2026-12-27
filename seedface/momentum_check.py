"""Is momentum_top3 real, or did it get lucky on one list?

  python -m seedface.momentum_check              # all lists
  python -m seedface.momentum_check dow2010      # one list

The rule is the existing momentum_top3 with its default settings, not tuned.
Everything here (lists, checks and pass mark) was fixed before the first run.

Every list is what someone could have written down on its start date: the Dow
30 on that day, or a full family of funds. Members are never updated later.
"""

from __future__ import annotations

import argparse
import json
import math
import os
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import pandas as pd

from .data import load_prices
from .engine import Costs, run_backtest
from .metrics import TRADING_DAYS, max_drawdown, sharpe
from .strategies.base import calendar
from .strategies.buy_hold import BuyHold
from .strategies.momentum_top3 import MomentumTop3

LOAD_FROM = "1998-01-01"
CAPITAL, COMMISSION, SLIPPAGE = 10_000.0, 1.0, 5.0
N_RANDOM = 300

LISTS: dict[str, dict] = {
    "dow2000": {
        "start": "2000-01-03", "about": "Dow 30 on 1 Jan 2000",
        "tickers": "AA AXP BA C CAT DD DIS GE HD HON HPQ IBM INTC IP JNJ JPM KO MCD MMM MO MRK MSFT PG RTX T WMT XOM",
        "missing": "Eastman Kodak (bankrupt 2012), old General Motors (bankrupt 2009), old AT&T (bought 2005)",
    },
    "dow2005": {
        "start": "2005-01-03", "about": "Dow 30 on 1 Jan 2005",
        "tickers": "AA AIG AXP BA C CAT DD DIS GE HD HON HPQ IBM INTC JNJ JPM KO MCD MMM MO MRK MSFT PFE PG RTX T VZ "
                   "WMT XOM",
        "missing": "old General Motors (bankrupt 2009)",
    },
    "dow2010": {
        "start": "2010-01-04", "about": "Dow 30 on 1 Jan 2010",
        "tickers": "AA AXP BA BAC CAT CSCO CVX DD DIS GE HD HPQ IBM INTC JNJ JPM KO MCD MDLZ MMM MRK MSFT PFE PG RTX T "
                   "TRV VZ WMT XOM",
        "missing": "",
    },
    "dow2015": {
        "start": "2015-01-02", "about": "Dow 30 on 1 Jan 2015",
        "tickers": "AXP BA CAT CSCO CVX DD DIS GE GS HD IBM INTC JNJ JPM KO MCD MMM MRK MSFT NKE PFE PG RTX T TRV UNH "
                   "V VZ WMT XOM",
        "missing": "",
    },
    "sectors": {
        "start": "2000-01-03", "about": "the 9 original US sector funds",
        "tickers": "XLB XLE XLF XLI XLK XLP XLU XLV XLY", "missing": "",
    },
    "countries": {
        "start": "2000-01-03", "about": "the 17 original single-country funds (launched 1996)",
        "tickers": "EWA EWC EWD EWG EWH EWI EWJ EWK EWL EWM EWN EWO EWP EWQ EWS EWU EWW", "missing": "",
    },
    "assets": {
        "start": "2007-01-03", "about": "US, foreign and emerging shares, property, bonds, gold, commodities",
        "tickers": "SPY EFA EEM IYR TLT IEF GLD DBC", "missing": "",
    },
}
DOWS = [k for k in LISTS if k.startswith("dow")]

# Other settings, to see if the result hangs on one lucky number. Never used to pick.
NEARBY = {
    "3-month return": {"lookback": 63}, "9-month return": {"lookback": 189}, "12-month return": {"lookback": 252},
    "hold top 1": {"top_n": 1}, "hold top 2": {"top_n": 2}, "hold top 5": {"top_n": 5},
    "always invested": {"absolute": False},
}
PASS_MARK = """Pass mark, set before the first run (4 checks, all needed for a clear yes):
  A. grows faster than holding the same list on at least 5 of 7 lists
  B. grows faster than SPY on at least 5 of 7 lists
  C. beats at least 90% of random pickers on at least 4 of 7 lists
  D. still grows faster than SPY without its two best stocks on at least 3 of the 4 Dow lists"""


def momentum_weights(closes: pd.DataFrame, lookback=126, top_n=3, absolute=True, day=0, rng=None,
                     risers_only=False) -> pd.DataFrame:
    """The momentum_top3 rule, plus two things for checking it:
    day = decide on a later trading day of the month; rng = pick at random
    instead of by return (the cash filter stays the same), or with
    risers_only pick at random among the tickers that are up."""
    mom = closes / closes.shift(lookback) - 1
    month = closes.index.to_period("M")
    nth = pd.Series(1, index=closes.index).groupby(month).cumsum().to_numpy() - 1
    size = pd.Series(1, index=closes.index).groupby(month).transform("sum").to_numpy()
    decide = nth == np.minimum(day, size - 1)
    if day:   # the last month may still be running: its last day so far is not "day n"
        decide &= ~((month == month[-1]) & (nth < day))
    W = np.full(closes.shape, np.nan)
    M = mom.to_numpy()
    for i in np.flatnonzero(decide):
        W[i] = 0.0
        ok = np.flatnonzero(M[i] > 0 if risers_only else ~np.isnan(M[i]))
        if len(ok):
            order = rng.permutation(ok) if rng is not None else ok[np.argsort(-M[i][ok], kind="stable")]
            top = order[:top_n]
            if absolute:
                top = top[M[i][top] > 0]
            W[i, top] = 1.0 / top_n
    return pd.DataFrame(W, index=closes.index, columns=closes.columns).ffill().fillna(0.0)


def growth(eq: pd.Series, start_value: float | None = None) -> float:
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    return (max(float(eq.iloc[-1]), 0.0) / (start_value or float(eq.iloc[0]))) ** (1 / years) - 1


def stats(res) -> dict:
    eq = res.equity
    return {"final": float(eq.iloc[-1]), "cagr": growth(eq, res.capital), "sharpe": sharpe(eq),
            "max_drawdown": max_drawdown(eq), "invested": float(res.exposure.mean()), "orders": res.orders,
            "fees": res.fees_paid}


def luck_check(a: pd.Series, b: pd.Series, n=2000, block=63, seed=0) -> dict:
    """Spread of the yearly gap between two accounts when quarter-long blocks
    of history are reshuffled."""
    d = (np.log(a).diff() - np.log(b.reindex(a.index)).diff()).dropna().to_numpy()
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, len(d) - block + 1, size=(n, math.ceil(len(d) / block)))
    gaps = np.array([d[(s[:, None] + np.arange(block)).ravel()[: len(d)]].mean() for s in starts]) * TRADING_DAYS
    return {"gap": float(d.mean() * TRADING_DAYS), "low": float(np.quantile(gaps, 0.05)),
            "high": float(np.quantile(gaps, 0.95)), "chance_ahead": float((gaps > 0).mean())}


def yearly(eq: pd.Series, start_value: float) -> pd.Series:
    last = eq.groupby(eq.index.year).last()
    return last / last.shift(1).fillna(start_value) - 1


def by_ticker(res, top_n=3) -> pd.Series:
    """Rough share of the total growth that came from each ticker."""
    out: dict[str, float] = {}
    for t in res.trades:
        out[t.ticker] = out.get(t.ticker, 0.0) + math.log1p(max(t.return_pct / top_n, -0.99))
    return pd.Series(out).sort_values(ascending=False)


_G: dict = {}


def _random_run(job: tuple[int, bool]) -> float:
    seed, risers_only = job
    w = momentum_weights(_G["closes"], rng=np.random.default_rng(seed), risers_only=risers_only)
    res = run_backtest(_G["data"], BuyHold(), CAPITAL, Costs(0, 0, 0), start=_G["start"], weights=w)
    return growth(res.equity, CAPITAL)


def check(data: dict[str, pd.DataFrame], spy: pd.DataFrame, start: str, n_random=N_RANDOM, workers=1) -> dict:
    costs = Costs(COMMISSION, 0.0, SLIPPAGE)
    closes = pd.DataFrame({t: df["Close"] for t, df in data.items()}).reindex(calendar(data)).ffill()

    def go(d, c=costs, st=start, w=None, strat=None):
        return run_backtest(d, strat or BuyHold(), CAPITAL, c, start=st, weights=w)

    def subset(drop):
        keep = {t: df for t, df in data.items() if t not in drop}
        return go(keep, strat=MomentumTop3())

    mom, own, hold_spy = go(data, strat=MomentumTop3()), go(data), go({"SPY": spy})
    out = {"tickers": list(data), "start": start, "end": str(mom.equity.index[-1].date()),
           "momentum": stats(mom), "hold_list": stats(own), "spy": stats(hold_spy)}
    out["vs_spy"], out["vs_list"] = luck_check(mom.equity, hold_spy.equity), luck_check(mom.equity, own.equity)

    # which years, which stocks
    y = pd.DataFrame({"momentum": yearly(mom.equity, CAPITAL), "list": yearly(own.equity, CAPITAL),
                      "spy": yearly(hold_spy.equity, CAPITAL)})
    out["years"] = {int(k): v for k, v in y.to_dict("index").items()}
    out["years_ahead_of_spy"] = [int((y.momentum > y.spy).sum()), len(y)]
    out["years_ahead_of_list"] = [int((y.momentum > y.list).sum()), len(y)]
    gap = np.log1p(y.momentum) - np.log1p(y.spy)
    best = gap.nlargest(2).index
    rest = y.drop(best)
    out["best_years"] = [int(b) for b in best]
    out["without_best_years"] = {k: float(np.exp(np.log1p(rest[k]).mean()) - 1) for k in ("momentum", "spy")}
    share = by_ticker(mom)
    out["top_stocks"] = {k: float(v) for k, v in share.head(4).items()}
    out["total_log_growth"] = float(share.sum())
    out["without_best_1"] = stats(subset(list(share.index[:1])))
    out["without_best_2"] = stats(subset(list(share.index[:2])))
    # what one bankruptcy among the three holdings would have cost
    n_years = (mom.equity.index[-1] - mom.equity.index[0]).days / 365.25
    out["cagr_after_one_wipeout"] = (1 + out["momentum"]["cagr"]) * (2 / 3) ** (1 / n_years) - 1

    # starting in other years
    starts = {}
    for yr in range(int(start[:4]), mom.equity.index[-1].year - 2):
        a = go(data, st=f"{yr}-01-01", strat=MomentumTop3())
        starts[yr] = {"momentum": growth(a.equity, CAPITAL),
                      "list": growth(go(data, st=f"{yr}-01-01").equity, CAPITAL),
                      "spy": growth(go({"SPY": spy}, st=f"{yr}-01-01").equity, CAPITAL)}
    out["starts"] = starts

    # nearby settings and other decision days
    out["nearby"] = {k: stats(go(data, w=momentum_weights(closes, **v))) for k, v in NEARBY.items()}
    out["days"] = [growth(go(data, w=momentum_weights(closes, day=d)).equity, CAPITAL) for d in range(0, 20)]

    # random pickers, both sides without costs so only the picking differs
    _G.update(data=data, closes=closes, start=start)
    free = growth(go(data, Costs(0, 0, 0), strat=MomentumTop3()).equity, CAPITAL)
    jobs = [(i, risers) for risers in (False, True) for i in range(n_random)]
    if workers > 1:
        with ProcessPoolExecutor(workers, mp_context=get_context("fork")) as pool:
            got = list(pool.map(_random_run, jobs, chunksize=5))
    else:
        got = [_random_run(j) for j in jobs]
    # "random_risers" was added after the first run: plain random pickers sit
    # in cash whenever they draw a falling stock, which made them easy to beat
    for key, rnd in (("random", got[:n_random]), ("random_risers", got[n_random:])):
        out[key] = {"beaten": float(np.mean(np.array(rnd) < free)), "median": float(np.median(rnd)),
                    "best_5pct": float(np.quantile(rnd, 0.95)), "momentum_no_costs": free}

    # one-day moves so large they could be a data fault (spin-offs, bad splits)
    held = mom.weights.shift(1) > 0
    moves = closes.pct_change(fill_method=None).loc[start:]
    out["big_moves"] = [{"day": str(d.date()), "ticker": t, "move": float(x), "held": bool(held.loc[d, t])}
                        for (d, t), x in moves.stack().items() if abs(x) > 0.2]
    return out


def show(name: str, o: dict, missing: str = "") -> str:
    p = lambda x: f"{x * 100:.1f}%"  # noqa: E731
    L = [f"=== {name}: {LISTS.get(name, {}).get('about', '')}, {len(o['tickers'])} tickers, {o['start']} to {o['end']}"]
    if missing:
        L.append(f"  Missing from the prices: {missing}")
    L.append(f"  {'':<22}{'$10,000 became':>15}{'Yearly':>8}{'Sharpe':>8}{'Worst':>8}{'Orders':>8}")
    for k, lab in [("momentum", "momentum top 3"), ("hold_list", "hold the same list"), ("spy", "hold SPY"),
                   ("without_best_1", "momentum, minus best 1"), ("without_best_2", "momentum, minus best 2")]:
        s = o[k]
        L.append(f"  {lab:<22}{s['final']:>15,.0f}{p(s['cagr']):>8}{s['sharpe']:>8.2f}{p(s['max_drawdown']):>8}{s['orders']:>8}")
    for k, lab in [("vs_spy", "SPY"), ("vs_list", "the list")]:
        v = o[k]
        L.append(f"  gap to {lab} a year: {p(v['gap'])} (90% range {p(v['low'])} to {p(v['high'])}), chance ahead {v['chance_ahead'] * 100:.0f}%")
    L.append(f"  years ahead of SPY {o['years_ahead_of_spy'][0]} of {o['years_ahead_of_spy'][1]}, of the list {o['years_ahead_of_list'][0]} of {o['years_ahead_of_list'][1]}")
    w = o["without_best_years"]
    L.append(f"  without its 2 best years ({', '.join(map(str, o['best_years']))}): momentum {p(w['momentum'])} a year, SPY {p(w['spy'])} in the same years")
    L.append("  growth came from: " + ", ".join(f"{k} {v / o['total_log_growth'] * 100:.0f}%" for k, v in o["top_stocks"].items()))
    L.append(f"  after one bankruptcy among its holdings: {p(o['cagr_after_one_wipeout'])} a year")
    r = o["random"]
    L.append(f"  random pickers (no costs): momentum {p(r['momentum_no_costs'])} beats {r['beaten'] * 100:.0f}% of them; middle one {p(r['median'])}, lucky 5% above {p(r['best_5pct'])}")
    r = o["random_risers"]
    L.append(f"  random pickers among risers only (fairer, added after the first run): beats {r['beaten'] * 100:.0f}% of them; middle one {p(r['median'])}, lucky 5% above {p(r['best_5pct'])}")
    m = [x for x in o["big_moves"] if x["held"]]
    L.append(f"  one-day moves over 20%: {len(o['big_moves'])}, of which {len(m)} while held: "
             + ", ".join(f"{x['ticker']} {x['day']} {x['move'] * 100:+.0f}%" for x in m))
    st = o["starts"]
    L.append(f"  start years where it ends ahead of SPY: {sum(v['momentum'] > v['spy'] for v in st.values())} of {len(st)}, "
             f"ahead of the list: {sum(v['momentum'] > v['list'] for v in st.values())} of {len(st)}")
    L.append("    " + "  ".join(f"{k}: {v['momentum'] * 100:.0f}/{v['list'] * 100:.0f}/{v['spy'] * 100:.0f}" for k, v in st.items()) + "  (momentum/list/SPY)")
    L.append("  nearby settings: " + ", ".join(f"{k} {p(v['cagr'])}" for k, v in o["nearby"].items()))
    d = o["days"]
    L.append(f"  deciding on trading day 1-20 of the month instead: {p(min(d))} to {p(max(d))}, middle {p(float(np.median(d)))}")
    L.append("  year by year (momentum/list/SPY): " + "  ".join(
        f"{k}: {v['momentum'] * 100:.0f}/{v['list'] * 100:.0f}/{v['spy'] * 100:.0f}" for k, v in o["years"].items()))
    return "\n".join(L)


def verdict(res: dict[str, dict]) -> str:
    a = [k for k, o in res.items() if o["momentum"]["cagr"] > o["hold_list"]["cagr"]]
    b = [k for k, o in res.items() if o["momentum"]["cagr"] > o["spy"]["cagr"]]
    c = [k for k, o in res.items() if o["random"]["beaten"] >= 0.9]
    d = [k for k in DOWS if k in res and res[k]["without_best_2"]["cagr"] > res[k]["spy"]["cagr"]]
    marks = [("A", a, 5, len(LISTS)), ("B", b, 5, len(LISTS)), ("C", c, 4, len(LISTS)), ("D", d, 3, len(DOWS))]
    lines = [PASS_MARK, ""]
    for k, got, need, of in marks:
        lines.append(f"  {k}: {len(got)} of {of} (needs {need}) {'PASS' if len(got) >= need else 'FAIL'}  {', '.join(got)}")
    n = sum(len(got) >= need for _, got, need, _ in marks)
    lines.append(f"  {n} of 4 checks passed: " + ("worth paper trading." if n == 4 else "not a clear yes."))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="seedface.momentum_check", description=__doc__.splitlines()[0])
    ap.add_argument("lists", nargs="*", help=f"any of: {', '.join(LISTS)} (default: all)")
    ap.add_argument("--out", default="reports")
    args = ap.parse_args(argv)
    names = args.lists or list(LISTS)
    if set(names) - set(LISTS):
        ap.error("unknown list")
    folder = Path(args.out) / "momentum_check"
    folder.mkdir(parents=True, exist_ok=True)
    spy = load_prices("SPY", start=LOAD_FROM)
    res = {}
    for name in names:
        info, data, failed = LISTS[name], {}, []
        for t in info["tickers"].split():
            try:
                data[t] = spy if t == "SPY" else load_prices(t, start=LOAD_FROM)
            except Exception as e:  # shown, never silently dropped
                failed.append(f"{t} ({e})")
        late = [f"{t} from {df.index[0].date()}" for t, df in data.items() if df.index[0] > pd.Timestamp(info["start"])]
        gone = [f"{t} until {df.index[-1].date()}" for t, df in data.items() if df.index[-1] < spy.index[-1] - pd.Timedelta(days=7)]
        res[name] = check(data, spy, info["start"], workers=os.cpu_count() or 1)
        note = "; ".join(x for x in [info["missing"], *failed, *late, *gone] if x)
        res[name]["missing"] = note
        print(show(name, res[name], note) + "\n", flush=True)
    if set(names) == set(LISTS):
        print(verdict(res))
    (folder / f"{'-'.join(names) if len(names) < 3 else 'all'}.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
