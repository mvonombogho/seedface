import math

import numpy as np
import pandas as pd
import pytest

from seedface import metrics


def test_max_drawdown():
    eq = pd.Series([100, 120, 90, 130, 65], index=pd.bdate_range("2020-01-01", periods=5))
    assert metrics.max_drawdown(eq) == pytest.approx(65 / 130 - 1)


def test_cagr_doubling():
    idx = pd.to_datetime(["2020-01-01", "2022-01-01"])
    eq = pd.Series([100.0, 400.0], index=idx)
    assert metrics.cagr(eq) == pytest.approx(1.0, rel=1e-3)


def test_sharpe_flat_is_zero():
    eq = pd.Series(100.0, index=pd.bdate_range("2020-01-01", periods=50))
    assert metrics.sharpe(eq) == 0.0


def test_sharpe_sign_and_scale():
    rng = np.random.default_rng(0)
    r = rng.normal(0.001, 0.01, 2000)
    eq = pd.Series(100 * np.cumprod(1 + r), index=pd.bdate_range("2010-01-01", periods=2000))
    s = metrics.sharpe(eq)
    assert 1.0 < s < 2.5  # about 0.1 * sqrt(252) = 1.59


def test_deflated_below_probabilistic():
    rng = np.random.default_rng(1)
    r = pd.Series(rng.normal(0.0005, 0.01, 1500))
    psr = metrics.probabilistic_sharpe(r)
    dsr = metrics.deflated_sharpe(r, list(rng.normal(0.02, 0.02, 20)))
    assert 0 <= dsr <= psr <= 1
    assert not math.isnan(dsr)
