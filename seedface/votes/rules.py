"""The 127 one-rule traders.

Each rule looks at one simple thing and answers, at each close, "own it" (1),
"don't own it" (0) or "not enough history yet" (NaN, which means it abstains).
All rules only look backwards, so the answer at a close uses nothing later.

80 of the labels were read from an Instagram post by msbintel (slide 2 of 6).
That slide showed 82 labels of the 127 and none of the exact definitions, so:

- the definitions below are ours (textbook versions of each idea);
- "Bitcoin ..." rules became "SPY ..." rules, because we trade US stocks;
- "Own only on Sat / Sun" were dropped (no weekend session);
- 47 labels were filled in with neighbouring settings (marked added=True).

The post is about crypto and counts calendar days. Here N days means N
trading days. The list was fixed before any test on real prices.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..indicators import highest, lowest, rsi, sma

YEAR = 252
F = pd.DataFrame


@dataclass
class Panel:
    """Prices as wide tables: one row per day, one column per ticker."""

    open: F
    high: F
    low: F
    close: F
    volume: F
    market: pd.Series    # SPY's close: the reference for "market" rules

    @classmethod
    def build(cls, data: dict[str, F], dates: pd.DatetimeIndex, market: pd.Series | None = None) -> "Panel":
        def wide(col):
            return pd.DataFrame({t: df[col] for t, df in data.items()}).reindex(dates).ffill()

        close = wide("Close")
        if market is None:
            market = data["SPY"]["Close"] if "SPY" in data else (1 + close.pct_change().mean(axis=1)).cumprod()
        return cls(wide("Open"), wide("High"), wide("Low"), close, wide("Volume"), market.reindex(dates).ffill())


@dataclass(frozen=True)
class Rule:
    label: str
    family: str
    fn: Callable[[Panel], F]
    added: bool = False   # not visible on the slide; filled in by us

    def signal(self, p: Panel) -> F:
        return self.fn(p).astype("float32").where(p.close.notna())


def _yes(cond: F, *needs) -> F:
    """1/0 from a condition, NaN where an input is not known yet."""
    out = cond.astype(float)
    for n in needs:
        out = out.where(n.notna())
    return out


def _hold(entry: F, exit_: F, *needs) -> F:
    """1 from an entry day until an exit day. Entry and exit never overlap."""
    state = pd.DataFrame(np.nan, index=entry.index, columns=entry.columns)
    state = state.mask(exit_, 0.0).mask(entry, 1.0).ffill().fillna(0.0)
    for n in needs:
        state = state.where(n.notna())
    return state


def _spread(s: pd.Series, like: F) -> F:
    """The same series in every ticker's column."""
    return pd.DataFrame({c: s for c in like.columns}, index=like.index)


# --- the rule families -----------------------------------------------------

def momentum(n):
    def f(p):
        past = p.close.shift(n)
        return _yes(p.close > past, past)
    return f


def breakout(n):
    """Buy a close above the last n days' high; sell below the last n/2 days' low."""
    def f(p):
        hi, lo = highest(p.high, n), lowest(p.low, max(2, n // 2))
        return _hold(p.close > hi, p.close < lo, hi)
    return f


def above(n):
    def f(p):
        avg = sma(p.close, n)
        return _yes(p.close > avg, avg)
    return f


def cross(a, b):
    def f(p):
        fast, slow = sma(p.close, a), sma(p.close, b)
        return _yes(fast > slow, slow)
    return f


def macd(a, b, c):
    def ema(x, n):
        return x.ewm(span=n, min_periods=n, adjust=False).mean()

    def f(p):
        line = ema(p.close, a) - ema(p.close, b)
        sig = ema(line, c)
        return _yes(line > sig, sig)
    return f


def rsi_dip(n, x):
    """Buy when RSI falls under x, own until it is back above 50."""
    def f(p):
        r = rsi(p.close, n)
        return _hold(r < x, r > 50, r)
    return f


def rsi_above(n, x):
    def f(p):
        r = rsi(p.close, n)
        return _yes(r > x, r)
    return f


def stochastic(n):
    """Buy when the close is in the bottom fifth of its n-day range, own until the top fifth."""
    def f(p):
        lo, hi = p.low.rolling(n, min_periods=n).min(), p.high.rolling(n, min_periods=n).max()
        k = ((p.close - lo) / (hi - lo).where(hi > lo)).fillna(0.5).where(hi.notna())
        return _hold(k < 0.2, k > 0.8, k)
    return f


def _band(p, n, k):
    mid = sma(p.close, n)
    width = k * p.close.rolling(n, min_periods=n).std()
    return mid, width


def band_dip(n, k):
    """Buy k standard deviations under the n-day average, own until back at the average."""
    def f(p):
        mid, w = _band(p, n, k)
        return _hold(p.close < mid - w, p.close >= mid, w)
    return f


def band_breakout(n, k):
    """Buy k standard deviations over the n-day average, own until under the average."""
    def f(p):
        mid, w = _band(p, n, k)
        return _hold(p.close > mid + w, p.close < mid, w)
    return f


def volume_flow(n):
    """On-balance volume (volume added on up days, taken off on down days) above its n-day average."""
    def f(p):
        obv = (np.sign(p.close.diff()).fillna(0) * p.volume.fillna(0)).cumsum().where(p.close.notna())
        avg = sma(obv, n)
        return _yes(obv > avg, avg)
    return f


def volume_surge(n):
    """An up day on at least twice the n-day average volume: own it for 5 days."""
    def f(p):
        avg = p.volume.shift(1).rolling(n, min_periods=n).mean()
        hit = (p.close > p.close.shift(1)) & (p.volume >= 2 * avg)
        return _yes(hit.astype(float).rolling(5, min_periods=1).max() > 0, avg)
    return f


def calm(n):
    """Own it while its n-day price swings are smaller than usual for the past year."""
    def f(p):
        vol = p.close.pct_change(fill_method=None).rolling(n, min_periods=n).std()
        usual = vol.rolling(YEAR, min_periods=YEAR // 2).median()
        return _yes(vol < usual, usual)
    return f


def stronger_half(n):
    """Own it while its n-day return is in the top half of the list.

    With fewer than 4 tickers there is no useful half, so it is compared with
    SPY instead (and SPY itself abstains).
    """
    def f(p):
        ret = p.close / p.close.shift(n) - 1
        if p.close.shape[1] >= 4:
            return _yes(ret.ge(ret.median(axis=1), axis=0), ret)
        mkt = _spread(p.market / p.market.shift(n) - 1, p.close)
        # Yahoo's adjusted prices wobble in the last digits between downloads,
        # so "the same as SPY" needs a little room
        return _yes(ret > mkt, ret, mkt).where((ret - mkt).abs() > 1e-5)
    return f


def drop(x):
    """Own it while it sits at least x% under its one-year high."""
    def f(p):
        hi = p.close.rolling(YEAR, min_periods=YEAR // 2).max()
        return _yes(p.close <= hi * (1 - x / 100), hi)
    return f


def streak(n, up=True):
    def f(p):
        d = p.close.diff()
        hit = (d > 0) if up else (d < 0)
        return _yes(hit.astype(float).rolling(n, min_periods=n).sum() == n, p.close.shift(n))
    return f


def weekday(day):
    """Own it only for the session that falls on this weekday (0 = Monday).

    Decided at the close before. Uses the plain Mon-Fri calendar, so around
    market holidays it can be a day off.
    """
    def f(p):
        nxt = p.close.index + pd.offsets.BDay(1)
        return _spread(pd.Series((nxt.dayofweek == day).astype(float), index=p.close.index), p.close)
    return f


def market_above(n):
    def f(p):
        avg = sma(p.market, n)
        return _spread((p.market > avg).astype(float).where(avg.notna()), p.close)
    return f


def market_momentum(n):
    def f(p):
        past = p.market.shift(n)
        return _spread((p.market > past).astype(float).where(past.notna()), p.close)
    return f


def _make() -> list[Rule]:
    out: list[Rule] = []

    def add(family, label, fn, seen, extra=()):
        for args, is_extra in [(a, False) for a in seen] + [(a, True) for a in extra]:
            args = args if isinstance(args, tuple) else (args,)
            out.append(Rule(label.format(*args), family, fn(*args), is_extra))

    add("Momentum", "Momentum {}d", momentum, [5, 7, 14, 30, 45, 60, 90, 120, 150, 180, 270, 365], [3, 10, 20])
    add("Breakout", "Breakout {}d", breakout, [20, 55, 70], [10, 30, 40, 100, 150, 200])
    add("Above average", "Above {}d average", above, [10, 20, 30, 50, 200], [5, 75, 100, 150])
    add("Average cross", "Average cross {}/{}", cross,
        [(5, 20), (10, 30), (20, 50), (20, 100), (30, 90), (50, 100), (50, 200), (100, 200)],
        [(10, 20), (10, 50), (20, 200)])
    add("MACD", "MACD {}/{}/{}", macd, [(6, 13, 5), (10, 22, 7), (24, 52, 18)], [(12, 26, 9), (5, 35, 5)])
    add("RSI dip", "RSI {} dip under {}", rsi_dip,
        [(2, 20), (2, 30), (3, 20), (3, 30), (5, 20), (7, 20), (7, 30), (14, 20), (14, 30), (21, 20), (21, 30)],
        [(2, 10), (3, 10), (5, 30), (28, 30)])
    add("RSI above", "RSI {} above {}", rsi_above, [(7, 55), (14, 50), (21, 50), (28, 55)],
        [(7, 50), (14, 55), (21, 55), (28, 50)])
    add("Stochastic", "Stochastic {}", stochastic, [9, 14, 21, 30], [5])
    add("Band dip", "Band dip {}d {}", band_dip, [(10, 1.5), (10, 2), (30, 1.5), (30, 2), (50, 1.5), (50, 2)],
        [(20, 1.5), (20, 2), (100, 1.5), (100, 2)])
    add("Band breakout", "Band breakout {}d {}", band_breakout, [(20, 1), (30, 2), (50, 2), (100, 2)],
        [(20, 2), (30, 1), (50, 1), (100, 1)])
    add("Volume flow", "Volume flow {}d", volume_flow, [10, 20, 50, 100], [30])
    add("Volume surge", "Volume surge {}d", volume_surge, [20], [10, 50])
    add("Calm market", "Calm market {}d", calm, [20, 30], [10, 60])
    add("Stronger half", "Stronger half {}d", stronger_half, [90, 180], [30, 60])
    add("Buy the drop", "Buy {}% drop", drop, [20, 30, 40], [10])
    out.append(Rule("After 3 up days", "Streak", streak(3)))
    out.append(Rule("After 3 down days", "Streak", streak(3, up=False), True))
    for d, (name, extra) in enumerate([("Mon", False), ("Tue", True), ("Wed", True), ("Thu", False), ("Fri", False)]):
        out.append(Rule(f"Own only on {name}", "Weekday", weekday(d), extra))
    add("Market (SPY)", "SPY above {}d", market_above, [50, 100, 200])
    add("Market (SPY)", "SPY momentum {}d", market_momentum, [30], [90])
    return out


RULES: list[Rule] = _make()
FAMILIES: list[str] = list(dict.fromkeys(r.family for r in RULES))
