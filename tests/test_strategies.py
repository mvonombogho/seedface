import numpy as np
import pandas as pd

from seedface import strategies
from seedface.engine import run_backtest
from seedface.metrics import summarize
from tests.conftest import flat_prices


def test_registry_has_starters():
    names = set(strategies.registry())
    assert {"buy_hold", "ma_cross", "rsi_bounce", "breakout", "momentum_top3"} <= names


def test_all_weights_valid_and_backtest_runs(universe):
    for name, cls in strategies.registry().items():
        st = cls()
        w = st.target_weights(universe)
        assert ((w >= -1e-12) & (w <= 1 + 1e-12)).all().all(), name
        assert (w.sum(axis=1) <= 1 + 1e-9).all(), name
        res = run_backtest(universe, st, 10_000)
        s = summarize(res)
        assert s["final_equity"] > 0, name
        for params in cls.grid():
            cls(**params)  # every grid point is a valid setting


def test_ma_cross_turns_on_after_uptrend():
    prices = [100] * 60 + list(np.linspace(100, 200, 60))
    df = flat_prices(prices)
    sig = strategies.get("ma_cross")(fast=5, slow=20).signal(df)
    assert sig.iloc[25] == 0 and sig.iloc[-1] == 1


def test_breakout_entry_and_exit():
    prices = [100] * 25 + [110] + [111] * 5 + [90] * 3
    df = flat_prices(prices)
    sig = strategies.get("breakout")(entry=20, exit=10).signal(df)
    assert sig.iloc[24] == 0
    assert sig.iloc[25] == 1  # close above the prior 20-day high
    assert sig.iloc[-1] == 0  # close below the prior 10-day low


def test_rsi_bounce_needs_uptrend():
    up = list(np.linspace(50, 150, 260))
    dip = [up[-1] * (1 - 0.03 * k) for k in range(1, 6)]
    df = flat_prices(up + dip)
    sig = strategies.get("rsi_bounce")(trend=200).signal(df)
    assert sig.iloc[-1] == 1  # oversold but still above the 200-day average
    down = flat_prices(list(np.linspace(150, 50, 260)) + [49, 47, 45])
    assert strategies.get("rsi_bounce")(trend=200).signal(down).sum() == 0


def test_momentum_picks_strongest(universe):
    w = strategies.get("momentum_top3")(absolute=False).target_weights(universe)
    last = w.iloc[-1]
    assert (last > 0).sum() == 3
    assert np.isclose(last.sum(), 1.0)
    # only changes on the first trading day of a month
    changes = w.diff().abs().sum(axis=1) > 1e-12
    changed_days = w.index[changes]
    month = pd.Series(w.index.to_period("M"), index=w.index)
    first_days = set(w.index[(month != month.shift(1)).to_numpy()])
    assert set(changed_days[1:]) <= first_days
