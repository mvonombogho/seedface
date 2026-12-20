import pandas as pd
import pytest

from seedface.engine import Costs, run_backtest
from seedface.strategies.base import Strategy
from tests.conftest import flat_prices, make_prices

FREE = Costs(commission=0, commission_bps=0, slippage_bps=0)


class Fixed(Strategy):
    """Weights given directly, for testing the engine."""

    name = "fixed"

    def __init__(self, weights):
        super().__init__()
        self.w = weights

    def target_weights(self, data):
        return self.w


def test_signal_trades_at_next_open():
    df = flat_prices([10, 10, 10, 20, 20])
    df.loc[df.index[3], "Open"] = 15  # day 3 opens at 15, closes at 20
    w = pd.DataFrame({"X": [0, 0, 1, 1, 1]}, index=df.index, dtype=float)  # signal at close of day 2
    res = run_backtest({"X": df}, Fixed(w), 1000, FREE)
    # bought at day 3 OPEN (15), not day 2 close (10)
    assert res.trades[0].entry_date == df.index[3]
    assert res.trades[0].entry_price == pytest.approx(15)
    assert res.equity.iloc[2] == pytest.approx(1000)
    assert res.equity.iloc[3] == pytest.approx(1000 / 15 * 20)


def test_costs_are_charged():
    df = flat_prices([10, 10, 10, 10])
    w = pd.DataFrame({"X": [1, 1, 0, 0]}, index=df.index, dtype=float)
    costs = Costs(commission=2, commission_bps=0, slippage_bps=100)  # 1% slippage
    res = run_backtest({"X": df}, Fixed(w), 1000, costs)
    # buy at 10.10 on day 1 with $998 after the $2 fee, sell at 9.90 on day 3 minus $2
    bought = (1000 - 2) / 10.10
    expected = bought * 9.90 - 2
    assert res.equity.iloc[-1] == pytest.approx(expected)
    t = res.closed_trades[0]
    assert t.pnl == pytest.approx(expected - 1000)
    assert res.orders == 2
    assert res.fees_paid == pytest.approx(4)


def test_buy_and_hold_matches_price_ratio_without_costs():
    df = make_prices(300)
    w = pd.DataFrame({"X": 1.0}, index=df.index)
    res = run_backtest({"X": df}, Fixed(w), 1000, FREE)
    ratio = df["Close"].iloc[-1] / df["Open"].iloc[1]
    assert res.equity.iloc[-1] == pytest.approx(1000 * ratio)
    assert res.orders == 1


def test_no_lookahead():
    df = make_prices(400, seed=3)
    from seedface.strategies.ma_cross import MACross

    st = MACross(fast=10, slow=30)
    base = run_backtest({"X": df}, st, 1000)
    future = df.copy()
    future.iloc[300:] *= 3  # change only the future
    alt = run_backtest({"X": future}, st, 1000)
    pd.testing.assert_series_equal(base.equity.iloc[:300], alt.equity.iloc[:300])


def test_start_end_window_and_warmup():
    df = make_prices(600, seed=5)
    from seedface.strategies.ma_cross import MACross

    start, end = df.index[300], df.index[450]
    res = run_backtest({"X": df}, MACross(fast=20, slow=100), 1000, start=start, end=end)
    assert res.equity.index[0] == start and res.equity.index[-1] == end
    assert res.equity.iloc[0] > 0


def test_never_spends_more_than_cash():
    data = {"A": make_prices(300, seed=1), "B": make_prices(300, seed=2)}
    idx = data["A"].index
    w = pd.DataFrame({"A": 0.6, "B": 0.6}, index=idx)  # asks for 120%
    res = run_backtest(data, Fixed(w), 1000, Costs())
    assert (res.exposure <= 1.0 + 1e-9).all()
