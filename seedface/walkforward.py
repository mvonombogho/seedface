"""Walk-forward testing.

The history is cut into windows. In each window the strategy's settings are
tuned on the older years (train) and then run, untouched, on the next year it
has never seen (test). Only the test years are stitched into the final equity
curve, so the result is what you would have got by re-tuning once a year with
no knowledge of the future.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

from .engine import Costs, Result, run_backtest
from .metrics import TRADING_DAYS, sharpe
from .strategies.base import calendar


@dataclass
class Window:
    train_start: pd.Timestamp
    train_end: pd.Timestamp
    test_start: pd.Timestamp
    test_end: pd.Timestamp
    params: dict | None = None
    train_sharpe: float | None = None
    test_return: float | None = None
    test_sharpe: float | None = None


def make_windows(dates: pd.DatetimeIndex, train_years: int, test_years: int, start=None) -> list[Window]:
    first = pd.Timestamp(start) if start is not None else dates[0]
    first = max(first, dates[0])
    last = dates[-1]
    windows = []
    train_start = first
    while True:
        train_end = train_start + pd.DateOffset(years=train_years) - pd.Timedelta(days=1)
        test_start = train_end + pd.Timedelta(days=1)
        test_end = min(test_start + pd.DateOffset(years=test_years) - pd.Timedelta(days=1), last)
        if test_start > last or (test_end - test_start).days < 20:
            break
        windows.append(Window(train_start, train_end, test_start, test_end))
        train_start = train_start + pd.DateOffset(years=test_years)
    return windows


def walk_forward(
    data: dict[str, pd.DataFrame],
    strategy_cls,
    train_years: int = 5,
    test_years: int = 1,
    capital: float = 10_000.0,
    costs: Costs | None = None,
    start=None,
) -> tuple[Result, list[Window], list[float]]:
    """Return (stitched out-of-sample result, windows, daily Sharpe of every
    setting tried) for strategy_cls."""
    costs = costs or Costs()
    dates = calendar(data)
    windows = make_windows(dates, train_years, test_years, start)
    if not windows:
        raise ValueError(
            f"Not enough history for {train_years} train + {test_years} test years "
            f"({dates[0].date()} to {dates[-1].date()})"
        )
    grid = strategy_cls.grid()
    trial_sharpes: list[float] = []
    pieces: list[pd.Series] = []
    trades = []
    orders = 0
    fees = 0.0
    expo = []

    for w in windows:
        best, best_sr = None, -math.inf
        for params in grid:
            res = run_backtest(data, strategy_cls(**params), capital, costs, start=w.train_start, end=w.train_end)
            sr = sharpe(res.equity)
            trial_sharpes.append(sr / math.sqrt(TRADING_DAYS))
            if sr > best_sr:
                best, best_sr = params, sr
        w.params = {**strategy_cls.default_params, **(best or {})}
        w.train_sharpe = best_sr
        test = run_backtest(data, strategy_cls(**w.params), capital, costs, start=w.test_start, end=w.test_end)
        w.test_return = float(test.equity.iloc[-1] / capital - 1)
        w.test_sharpe = sharpe(test.equity)
        # chain the test year onto the running curve
        growth = test.equity / capital
        if pieces:
            growth = growth * (pieces[-1].iloc[-1] / capital)
        pieces.append(growth * capital)
        if w is not windows[-1]:
            # a position still held at the end of a test year counts as
            # closed at that close; the next year starts again from cash
            for t in test.trades:
                t.is_open = False
        trades.extend(test.trades)
        orders += test.orders
        fees += test.fees_paid
        expo.append(test.exposure)

    equity = pd.concat(pieces)
    equity = equity[~equity.index.duplicated(keep="last")]
    oos = Result(
        strategy=strategy_cls.name,
        params={"walk_forward": f"{train_years}y train / {test_years}y test"},
        tickers=list(data),
        equity=equity,
        trades=trades,
        orders=orders,
        exposure=pd.concat(expo),
        weights=pd.DataFrame(),
        capital=capital,
        costs=costs,
        fees_paid=fees,
        meta={"windows": windows},
    )
    return oos, windows, trial_sharpes
