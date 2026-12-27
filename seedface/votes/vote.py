"""Count the votes and turn them into positions.

The plain version: every rule has one vote, a stock is owned while more than
half of the voting rules say "own it", and each stock gets an equal slice of
the account. The other settings are possible improvements, each off by
default so its effect can be measured on its own.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..indicators import sma
from ..strategies.base import Strategy, calendar
from .rules import FAMILIES, RULES, Panel

MIN_VOTERS = 0.5   # no position until half the rules have enough history


def ballots(panel: Panel) -> np.ndarray:
    """Every rule's answer: rules x days x tickers, NaN = abstains."""
    return np.stack([r.signal(panel).to_numpy(dtype="float32") for r in RULES])


def _mean_votes(b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    seen = ~np.isnan(b)
    n = seen.sum(axis=0)
    yes = np.where(seen, b, 0).sum(axis=0, dtype="float64")
    return np.divide(yes, n, out=np.full(n.shape, np.nan), where=n > 0), n


def own_share(b: np.ndarray, voters: str = "all") -> np.ndarray:
    """Share of the vote saying "own it", per day and ticker (NaN = no quorum).

    voters="all": one rule, one vote.
    voters="family": one family, one vote. A family's vote is the share of its
    rules saying own, so 15 near-identical momentum rules count once.
    """
    share, n = _mean_votes(b)
    quorum = n >= MIN_VOTERS * len(b)
    if voters == "family":
        fam = np.array([r.family for r in RULES])
        share, _ = _mean_votes(np.stack([_mean_votes(b[fam == f])[0] for f in FAMILIES]))
    elif voters != "all":
        raise ValueError(f"voters must be all or family, got {voters!r}")
    return np.where(quorum, share, np.nan)


def hold_from_share(share: np.ndarray, buy: float, keep: float, may_buy: np.ndarray | None = None) -> np.ndarray:
    """Own once the share is above `buy`, and until it is no longer above `keep`.
    `may_buy` (one flag per day) can block new buys without forcing a sale."""
    held = np.zeros(share.shape[1], dtype=bool)
    out = np.zeros(share.shape)
    for i, s in enumerate(share):
        with np.errstate(invalid="ignore"):
            enter = s > buy
            stay = s > keep
        if may_buy is not None and not may_buy[i]:
            enter = np.zeros_like(enter)
        held = np.where(held, stay, enter)
        out[i] = held
    return out


def slices(close: pd.DataFrame, inverse_vol: bool) -> np.ndarray:
    """Share of the account set aside for each ticker when it is owned.

    Equal by default. With inverse_vol, jumpy stocks (60-day volatility) get
    less and quiet ones more, reset on the first trading day of each month.
    Both add up to the same total, so only the split changes.
    """
    n = close.shape[1]
    if not inverse_vol:
        return np.full(close.shape, 1.0 / n)
    inv = 1.0 / close.pct_change(fill_method=None).rolling(60, min_periods=60).std().clip(lower=1e-4)
    w = inv.div(inv.sum(axis=1), axis=0).mul(inv.notna().sum(axis=1) / n, axis=0)
    month = close.index.to_period("M")
    first = np.r_[True, month[1:] != month[:-1]]
    return w.where(pd.Series(first, index=close.index), axis=0).ffill().fillna(0.0).to_numpy()


def weights_from_ballots(b: np.ndarray, panel: Panel, voters="all", buy=0.5, keep=None,
                         market_filter=False, inverse_vol=False) -> pd.DataFrame:
    keep = buy if keep is None else keep
    may_buy = None
    if market_filter:
        may_buy = (panel.market > sma(panel.market, 200)).to_numpy()
    held = hold_from_share(own_share(b, voters), buy, keep, may_buy)
    return pd.DataFrame(held * slices(panel.close, inverse_vol), index=panel.close.index, columns=panel.close.columns)


def tally(b: np.ndarray, col: int, day: int = -1) -> dict:
    """The count for one ticker on one day, in total and per family."""
    v = b[:, day, col]
    fam = {}
    for r, x in zip(RULES, v):
        f = fam.setdefault(r.family, {"own": 0, "no": 0, "abstain": 0})
        f["abstain" if np.isnan(x) else "own" if x else "no"] += 1
    return {"own": int(np.nansum(v)), "no": int((v == 0).sum()), "abstain": int(np.isnan(v).sum()), "families": fam}


class TinyVotes(Strategy):
    """The vote as a normal Seedface strategy.

    Market rules use SPY when it is one of the tickers, otherwise the average
    of the list. study.py always passes the real SPY through `with_market`.
    """

    name = "tiny_votes"
    description = "127 one-rule traders vote daily; own a stock while more than half say own."
    default_params = {"voters": "all", "buy": 0.5, "keep": None, "market_filter": False, "inverse_vol": False}
    param_grid = {"voters": ["all", "family"], "buy": [0.4, 0.5, 0.6]}
    market: pd.Series | None = None
    _memo: tuple | None = None   # last ballots, reused across settings on the same prices

    @classmethod
    def with_market(cls, close: pd.Series) -> type["TinyVotes"]:
        return type(cls.__name__, (cls,), {"market": close, "_memo": None})

    def target_weights(self, data):
        dates = calendar(data)
        cls = type(self)
        key = tuple((t, len(df), df.index[0], df.index[-1], float(df["Close"].sum())) for t, df in data.items())
        if cls._memo is None or cls._memo[0] != key:
            panel = Panel.build(data, dates, self.market)
            cls._memo = (key, panel, ballots(panel))
        _, panel, b = cls._memo
        return weights_from_ballots(b, panel, **self.params)
