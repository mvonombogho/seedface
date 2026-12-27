"""Does the vote make money? One honest test.

Everything below was fixed before the first run on real prices:

- Positions are decided at a close and traded at the next open, after costs.
- 2000-2004 is only for learning. Results count from 2005 on.
- Fixed versions: the plain vote, then each improvement added one at a time,
  then each improvement on its own.
- "Picked on the past": on the first trading day of each year, the version (or
  single rule) with the best Sharpe over the previous 5 years is used for that
  year. This is what choosing without knowing the future would have given.
- Compared with holding SPY, holding the same list, and the other strategies.
"""

from __future__ import annotations

import json
import math
import os
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import pandas as pd

from .. import strategies as strat_reg
from ..data import load_prices
from ..engine import Costs, run_backtest
from ..metrics import TRADING_DAYS, max_drawdown, sharpe
from ..strategies.base import calendar
from .baskets import BASKETS
from .rules import FAMILIES, RULES, Panel
from .vote import ballots, own_share, tally, weights_from_ballots

LEARN_FROM = "2000-01-03"
UNSEEN_FROM = "2005-01-03"
TRAIN_YEARS = 5
LOAD_FROM = "1997-01-01"

PLAIN = {"voters": "all", "buy": 0.5}
LADDER = {
    "1 plain vote": PLAIN,
    "2 + one vote per family": {"voters": "family", "buy": 0.5},
    "3 + no buying while SPY is under its 200d average": {"voters": "family", "buy": 0.5, "market_filter": True},
    "4 + less money in jumpy stocks": {"voters": "family", "buy": 0.5, "market_filter": True, "inverse_vol": True},
    "5 + 55% to buy, 45% to stay (all improvements)":
        {"voters": "family", "buy": 0.55, "keep": 0.45, "market_filter": True, "inverse_vol": True},
}
ALONE = {
    "plain, only the SPY filter": {**PLAIN, "market_filter": True},
    "plain, only less in jumpy stocks": {**PLAIN, "inverse_vol": True},
    "plain, only 55% to buy, 45% to stay": {"voters": "all", "buy": 0.55, "keep": 0.45},
}
LEVELS = {f"{v} vote, own above {int(b * 100)}%": {"voters": v, "buy": b} for v in ("all", "family") for b in (0.4, 0.6)}
VERSIONS = {**LADDER, **ALONE, **LEVELS}


# --- numbers ----------------------------------------------------------------

def growth(eq: pd.Series, start: float | None = None) -> float:
    """Yearly growth, -100% if the account was wiped out."""
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    ratio = max(0.0, float(eq.iloc[-1])) / (start or float(eq.iloc[0]))
    return ratio ** (1 / years) - 1 if years > 0 else 0.0


def stop_when_broke(eq: pd.Series) -> pd.Series:
    """The engine lets fees push a tiny account below zero. A real one is
    closed at zero and stays there."""
    return eq.where((eq > 0).cummin(), 0.0)


def stats(res, cash_rate: pd.Series | None = None) -> dict:
    eq = stop_when_broke(res.equity)
    if eq.iloc[-1] <= 0:
        return {"final": 0.0, "cagr": -1.0, "sharpe": float("nan"), "max_drawdown": -1.0,
                "invested": float(res.exposure.where(eq > 0, 0.0).mean()), "orders": res.orders, "fees": res.fees_paid,
                "cagr 2005-2015": float("nan"), "cagr 2016-now": float("nan")}
    out = {
        "final": float(eq.iloc[-1]), "cagr": growth(eq, res.capital), "sharpe": sharpe(eq),
        "max_drawdown": max_drawdown(eq), "invested": float(res.exposure.mean()),
        "orders": res.orders, "fees": res.fees_paid,
    }
    for name, a, b in [("2005-2015", None, "2015-12-31"), ("2016-now", "2016-01-01", None)]:
        part = eq.loc[a:b]
        out[f"cagr {name}"] = growth(part) if len(part) > 20 else float("nan")
    if cash_rate is not None:   # what if idle cash had earned the T-bill rate?
        idle = (1 - res.exposure.shift(1)).clip(0, 1).fillna(1)
        extra = idle * cash_rate.reindex(eq.index).ffill().fillna(0) / TRADING_DAYS
        out["cagr_with_interest"] = growth(eq * (1 + extra).cumprod(), res.capital)
    return out


def luck_check(a: pd.Series, b: pd.Series, n: int = 2000, block: int = 63, seed: int = 0) -> dict:
    """How sure can we be that account `a` really beats `b`? Reshuffles
    quarter-long blocks of history and looks at the spread of the yearly gap."""
    x = np.log(a.clip(lower=1e-9)).diff().dropna()
    y = np.log(b).diff().dropna()
    d = (x - y.reindex(x.index)).dropna().to_numpy()
    rng = np.random.default_rng(seed)
    k = math.ceil(len(d) / block)
    starts = rng.integers(0, len(d) - block + 1, size=(n, k))
    gaps = np.array([d[(s[:, None] + np.arange(block)).ravel()[: len(d)]].mean() for s in starts]) * TRADING_DAYS
    return {"gap_per_year": float(d.mean() * TRADING_DAYS), "low": float(np.quantile(gaps, 0.05)),
            "high": float(np.quantile(gaps, 0.95)), "chance_ahead": float((gaps > 0).mean())}


def independent_voters(b: np.ndarray) -> float:
    """How many truly different voters the 127 amount to (1 = all copies of
    one rule, 127 = all unrelated), from how strongly their answers move together."""
    flat = b.reshape(len(b), -1)
    flat = flat[~np.isnan(flat).all(axis=1)]   # leave out rules that never vote on this list
    flat = flat[:, ~np.isnan(flat).any(axis=0)].astype(float)
    flat = flat[flat.std(axis=1) > 0]
    c = np.corrcoef(flat)
    return float(np.trace(c) ** 2 / (c**2).sum())


# --- choosing on the past ---------------------------------------------------

def pick_on_past(curves: dict[str, pd.Series], dates: pd.DatetimeIndex) -> dict[int, str]:
    """For each unseen year, the name with the best Sharpe over the 5 years before it."""
    picks = {}
    for year in range(pd.Timestamp(UNSEEN_FROM).year, dates[-1].year + 1):
        a, b = f"{year - TRAIN_YEARS}-01-01", f"{year - 1}-12-31"
        scores = {k: sharpe(eq.loc[a:b]) if eq.loc[a:b].min() > 0 else -math.inf for k, eq in curves.items()}
        picks[year] = max(scores, key=scores.get)
    return picks


def stitch(weights: dict[str, pd.DataFrame], picks: dict[int, str]) -> pd.DataFrame:
    """Each year's picked weights. The signal at the last close of a year is
    already next year's first position; using the old pick for that one day
    keeps the choice strictly in the past."""
    return pd.concat([weights[name].loc[str(year)] for year, name in picks.items()])


# --- the run ----------------------------------------------------------------

_G: dict = {}   # shared with worker processes (fork)


def _bt(name: str, start: str, commission: float):
    res = run_backtest(_G["data"], _G["bh"], _G["capital"], Costs(commission, 0.0, _G["slip"]), start=start,
                       weights=_G["weights"][name])
    return res


def _job(args):
    name, start, commission = args
    res = _bt(name, start, commission)
    return name, start, commission, res.equity, res.exposure, res.orders, res.fees_paid


def _run_all(jobs, workers):
    if workers <= 1:
        done = map(_job, jobs)
        return {(n, s, c): _Lite(eq, ex, o, f, _G["capital"]) for n, s, c, eq, ex, o, f in done}
    with ProcessPoolExecutor(workers, mp_context=get_context("fork")) as pool:
        return {(n, s, c): _Lite(eq, ex, o, f, _G["capital"]) for n, s, c, eq, ex, o, f in pool.map(_job, jobs, chunksize=4)}


class _Lite:
    def __init__(self, equity, exposure, orders, fees_paid, capital):
        self.equity, self.exposure, self.orders, self.fees_paid, self.capital = equity, exposure, orders, fees_paid, capital


def study(data: dict[str, pd.DataFrame], spy: pd.DataFrame, cash_rate=None, capital=10_000.0, commission=1.0,
          slippage_bps=5.0, singles=True, others=True, workers=1) -> dict:
    dates = calendar(data)
    panel = Panel.build(data, dates, spy["Close"])
    b = ballots(panel)
    bh = strat_reg.get("buy_hold")()
    weights = {k: weights_from_ballots(b, panel, **v) for k, v in VERSIONS.items()}
    rule_w = {}
    if singles:
        n = len(data)
        rule_w = {r.label: pd.DataFrame(np.nan_to_num(b[i]) / n, index=dates, columns=list(data))
                  for i, r in enumerate(RULES)}
    _G.update(data=data, bh=bh, capital=capital, slip=slippage_bps, weights={**weights, **rule_w})

    fee_levels = (commission, 0.0)
    jobs = [(k, s, c) for k in weights for s in (LEARN_FROM, UNSEEN_FROM) for c in fee_levels]
    jobs += [(k, s, c) for k in rule_w for s in (LEARN_FROM, UNSEEN_FROM) for c in fee_levels]
    runs = _run_all(jobs, workers)

    out: dict = {"tickers": list(data), "from": UNSEEN_FROM, "to": str(dates[-1].date()), "fees": {}}
    for c in fee_levels:
        costs = Costs(c, 0.0, slippage_bps)

        def go(d, st, w=None):
            return run_backtest(d, st, capital, costs, start=UNSEEN_FROM, weights=w)

        spy_run = go({"SPY": spy}, bh)
        list_run = go(data, bh)
        table = {"hold SPY": stats(spy_run, cash_rate), "hold the same list": stats(list_run, cash_rate)}
        curves = {"hold SPY": spy_run.equity, "hold the same list": list_run.equity}
        for k in weights:
            table[k] = stats(runs[k, UNSEEN_FROM, c], cash_rate)
            curves[k] = runs[k, UNSEEN_FROM, c].equity
        picks = pick_on_past({k: runs[k, LEARN_FROM, c].equity for k in weights}, dates)
        res = go(data, bh, stitch(weights, picks))
        name = f"vote, best of {len(weights)} versions picked on the past"
        table[name], curves[name] = stats(res, cash_rate), res.equity
        level = {"picks_versions": picks}
        if singles:
            sp = pick_on_past({k: runs[k, LEARN_FROM, c].equity for k in rule_w}, dates)
            res = go(data, bh, stitch(rule_w, sp))
            table["single rule picked on the past"], curves["single rule picked on the past"] = stats(res, cash_rate), res.equity
            solo = {k: stats(runs[k, UNSEEN_FROM, c]) for k in rule_w}
            table["single rule: Above 200d average"] = stats(runs["Above 200d average", UNSEEN_FROM, c], cash_rate)
            level["picks_rules"] = sp
            level["single_rules"] = {k: {m: v[m] for m in ("cagr", "sharpe", "max_drawdown", "invested")} for k, v in solo.items()}
        if others:
            for nm, cls in strat_reg.registry().items():
                if nm not in ("buy_hold", "tiny_votes"):
                    res = go(data, cls())
                    table[f"current: {nm}"], curves[f"current: {nm}"] = stats(res, cash_rate), res.equity
        level["table"] = table
        curves = {k: stop_when_broke(eq) for k, eq in curves.items()}
        alive = {k: eq for k, eq in curves.items() if eq.iloc[-1] > 0}
        level["vs_spy"] = {k: luck_check(eq, curves["hold SPY"]) for k, eq in alive.items() if k != "hold SPY"}
        level["vs_list"] = {k: luck_check(eq, curves["hold the same list"]) for k, eq in alive.items()
                            if k not in ("hold SPY", "hold the same list")}
        level["yearly"] = {k: {int(y): float(v) for y, v in _yearly(curves[k], capital).items()}
                           for k in ("hold SPY", "hold the same list", "1 plain vote", list(LADDER)[-1], name)}
        level["_curves"] = curves
        out["fees"][f"{c:g}"] = level
    out["independent_voters"] = independent_voters(b)
    share = own_share(b)
    out["average_own_share"] = float(np.nanmean(share[dates >= UNSEEN_FROM]))
    return out


def _yearly(eq: pd.Series, capital: float) -> pd.Series:
    last = eq.groupby(eq.index.year).last()
    return last / last.shift(1).fillna(capital).where(lambda x: x > 0) - 1


def show(basket: str, out: dict) -> str:
    info = BASKETS.get(basket, {"about": "", "fair": True})
    lines = [f"=== {basket}: {info['about']}"]
    if not info["fair"]:
        lines.append("    NOT a fair list: these names are known winners, so every number is flattered.")
    lines += [f"    {len(out['tickers'])} tickers, unseen years {out['from']} to {out['to']}",
              f"    The {len(RULES)} rules act like about {out['independent_voters']:.0f} independent voters; "
              f"on average {out['average_own_share'] * 100:.0f}% say own."]
    for fee, lv in out["fees"].items():
        lines += ["", f"--- ${fee} per order, trades at next open with slippage",
                  f"{'':<56}{'Final':>10}{'Yearly':>8}{'+int.':>8}{'Sharpe':>8}{'Worst':>8}{'Inv.':>6}{'Orders':>8}{'Fees':>8}"
                  f"{'05-15':>8}{'16-now':>8}  vs SPY a year (90% range), chance ahead"]
        for k, s in lv["table"].items():
            v = lv["vs_spy"].get(k)
            vs = f"{v['gap_per_year'] * 100:+.1f}% ({v['low'] * 100:+.1f} to {v['high'] * 100:+.1f}), {v['chance_ahead'] * 100:.0f}%" if v else ("account emptied by fees" if s["final"] <= 0 else "")
            lines.append(
                f"{k:<56}{s['final']:>10,.0f}{s['cagr'] * 100:>7.1f}%{s.get('cagr_with_interest', float('nan')) * 100:>7.1f}%"
                f"{s['sharpe']:>8.2f}{s['max_drawdown'] * 100:>7.0f}%{s['invested'] * 100:>5.0f}%{s['orders']:>8}{s['fees']:>8,.0f}"
                f"{s['cagr 2005-2015'] * 100:>7.1f}%{s['cagr 2016-now'] * 100:>7.1f}%  {vs}")
        if "single_rules" in lv:
            solo = pd.DataFrame(lv["single_rules"]).T
            t = lv["table"]
            plain, spy, own = t["1 plain vote"], t["hold SPY"], t["hold the same list"]
            lines += ["", f"The {len(solo)} rules traded one by one on the unseen years:",
                      f"  middle rule: {solo.cagr.median() * 100:.1f}% a year, Sharpe {solo.sharpe.median():.2f}",
                      f"  plain vote beats {int((solo.sharpe < plain['sharpe']).sum())} of them on Sharpe, "
                      f"{int((solo.cagr < plain['cagr']).sum())} on yearly growth",
                      f"  beat holding SPY on growth: {int((solo.cagr > spy['cagr']).sum())}, on Sharpe: {int((solo.sharpe > spy['sharpe']).sum())}",
                      f"  beat holding the list on growth: {int((solo.cagr > own['cagr']).sum())}, on Sharpe: {int((solo.sharpe > own['sharpe']).sum())}",
                      "  best by Sharpe (known only afterwards): "
                      + ", ".join(f"{k} {r.sharpe:.2f} / {r.cagr * 100:.1f}%" for k, r in solo.sort_values("sharpe", ascending=False).head(6).iterrows())]
            lines.append("  picked on the past: " + ", ".join(f"{y}: {r}" for y, r in lv["picks_rules"].items()))
        lines.append("Vote version picked on the past: " + ", ".join(f"{y}: {k}" for y, k in lv["picks_versions"].items()))
        lines.append("Year by year: " + " | ".join(["year"] + list(lv["yearly"])))
        first = next(iter(lv["yearly"].values()))
        for y in first:
            lines.append(f"  {y} " + "".join(f"{lv['yearly'][k][y] * 100:>9.1f}%" for k in lv["yearly"]))
    return "\n".join(lines)


def load_basket(name: str, spy: pd.DataFrame) -> tuple[dict[str, pd.DataFrame], list[str]]:
    data, missing = {}, []
    for t in BASKETS[name]["tickers"]:
        try:
            data[t] = spy if t == "SPY" else load_prices(t, start=LOAD_FROM)
        except Exception as e:  # a delisted or renamed ticker should not stop the test, but must be shown
            missing.append(f"{t} ({type(e).__name__}: {e})")
    return data, missing


def main(names: list[str], capital: float, commission: float, slippage_bps: float, out_dir: str) -> None:
    folder = Path(out_dir) / "votes"
    folder.mkdir(parents=True, exist_ok=True)
    spy = load_prices("SPY", start=LOAD_FROM)
    try:
        cash = load_prices("^IRX", start=LOAD_FROM)["Close"] / 100
    except Exception as e:
        cash = None
        print(f"No T-bill rate ({e}); the '+int.' column is empty.")
    print(f"{len(RULES)} rules in {len(FAMILIES)} families, {len(VERSIONS)} versions of the vote. "
          f"Learning years {LEARN_FROM[:4]}-2004, unseen years from {UNSEEN_FROM}. Start ${capital:,.0f}.")
    print("'+int.' = yearly growth if idle cash had earned the T-bill rate. 'Inv.' = average share of the account in stocks.\n")
    for name in names:
        data, missing = load_basket(name, spy)
        if missing:
            print(f"{name}: no prices for {'; '.join(missing)}")
        print(f"{name}: first price " + ", ".join(f"{t} {df.index[0].date()}" for t, df in data.items()
                                                  if df.index[0] > pd.Timestamp("1998-01-01")))
        big = len(data) > 60
        out = study(data, spy, cash, capital, commission, slippage_bps,
                    singles=BASKETS[name]["fair"] and not big, workers=os.cpu_count() or 1)
        text = show(name, out)
        print(text + "\n", flush=True)
        (folder / f"{name}.txt").write_text(text + "\n")
        for fee, lv in out["fees"].items():
            pd.DataFrame(lv.pop("_curves")).to_csv(folder / f"{name}_fee{fee}_equity.csv", index_label="date")
        (folder / f"{name}.json").write_text(json.dumps(out, indent=1))


def today(tickers: list[str]) -> None:
    """Print the latest vote for each ticker. Advice only; places no orders."""
    spy = load_prices("SPY", start="2020-01-01")
    data = {t.upper(): load_prices(t, start="2020-01-01") for t in tickers}
    dates = calendar(data)
    panel = Panel.build(data, dates, spy["Close"])
    b = ballots(panel)
    share, fam = own_share(b), own_share(b, "family")
    print(f"Votes at the close of {dates[-1].date()} (advice only, no orders are placed)\n")
    for j, t in enumerate(data):
        v = tally(b, j)
        verdict = "OWN" if share[-1, j] > 0.5 else "STAY OUT"
        print(f"{t}: {verdict}  {v['own']} say own, {v['no']} say no, {v['abstain']} abstain "
              f"({share[-1, j] * 100:.0f}% own; {fam[-1, j] * 100:.0f}% with one vote per family)")
        print("   " + ", ".join(f"{f} {c['own']}/{c['own'] + c['no']}" for f, c in v["families"].items()))
