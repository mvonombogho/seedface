"""Base classes for strategies.

A strategy turns price history into target portfolio weights. The weight on
date t may only use information up to and including the close of date t. The
engine then trades toward that weight at the OPEN of the next trading day, so
there is no look-ahead.

Two kinds:
- SignalStrategy: decide in/out (1 or 0) for each ticker on its own. Each
  ticker gets an equal slice of the account (1 / number of tickers).
- Strategy: override target_weights() to look at all tickers together
  (for example momentum rotation).
"""

from __future__ import annotations

import itertools

import pandas as pd


class Strategy:
    name = "base"
    description = ""
    default_params: dict = {}
    # Values tried during walk-forward tuning. Keep it small: every extra
    # setting tried makes a lucky result more likely.
    param_grid: dict[str, list] = {}

    def __init__(self, **params):
        unknown = set(params) - set(self.default_params)
        if unknown:
            raise ValueError(f"{self.name}: unknown parameter(s) {sorted(unknown)}")
        self.params = {**self.default_params, **params}

    def __repr__(self) -> str:
        args = ", ".join(f"{k}={v}" for k, v in self.params.items())
        return f"{self.name}({args})"

    @classmethod
    def grid(cls) -> list[dict]:
        if not cls.param_grid:
            return [{}]
        keys = list(cls.param_grid)
        combos = [dict(zip(keys, vals)) for vals in itertools.product(*cls.param_grid.values())]
        return [c for c in combos if cls.valid_params({**cls.default_params, **c})]

    @staticmethod
    def valid_params(params: dict) -> bool:
        return True

    def target_weights(self, data: dict[str, pd.DataFrame]) -> pd.DataFrame:
        raise NotImplementedError


def calendar(data: dict[str, pd.DataFrame]) -> pd.DatetimeIndex:
    idx = None
    for df in data.values():
        idx = df.index if idx is None else idx.union(df.index)
    return idx.sort_values()


class SignalStrategy(Strategy):
    def signal(self, df: pd.DataFrame) -> pd.Series:
        """Return a 0/1 series on df.index: 1 = hold the stock after this close."""
        raise NotImplementedError

    def target_weights(self, data: dict[str, pd.DataFrame]) -> pd.DataFrame:
        dates = calendar(data)
        n = len(data)
        out = {}
        for ticker, df in data.items():
            sig = self.signal(df).fillna(0).clip(0, 1)
            out[ticker] = sig.reindex(dates).ffill().fillna(0) / n
        return pd.DataFrame(out, index=dates)


def stateful_signal(entry: pd.Series, exit_: pd.Series) -> pd.Series:
    """Turn entry/exit conditions into a held position (1 after entry until exit)."""
    held = 0
    out = []
    for e, x in zip(entry.fillna(False).to_numpy(), exit_.fillna(False).to_numpy()):
        if held and x:
            held = 0
        elif not held and e:
            held = 1
        out.append(held)
    return pd.Series(out, index=entry.index, dtype=float)
