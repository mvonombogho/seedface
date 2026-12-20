import numpy as np
import pandas as pd
import pytest


def make_prices(n=800, seed=0, drift=0.0004, vol=0.015, start="2015-01-02", base=100.0):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start, periods=n)
    rets = rng.normal(drift, vol, n)
    close = base * np.exp(np.cumsum(rets))
    open_ = close * np.exp(rng.normal(0, 0.003, n))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.004, n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.004, n)))
    vol_ = rng.integers(1e6, 5e6, n).astype(float)
    return pd.DataFrame({"Open": open_, "High": high, "Low": low, "Close": close, "Volume": vol_}, index=dates)


def flat_prices(prices, start="2020-01-01"):
    """Bars where open == close == the given list (easy to hand-check)."""
    dates = pd.bdate_range(start, periods=len(prices))
    p = np.array(prices, dtype=float)
    return pd.DataFrame({"Open": p, "High": p, "Low": p, "Close": p, "Volume": 1e6}, index=dates)


@pytest.fixture
def universe():
    return {t: make_prices(seed=i, drift=0.0002 * (i + 1)) for i, t in enumerate(["AAA", "BBB", "CCC", "DDD", "EEE"])}
