import numpy as np
import pandas as pd

from seedface import momentum_check as mc
from seedface.strategies.momentum_top3 import MomentumTop3
from tests.conftest import make_prices


def closes(data):
    return pd.DataFrame({t: df["Close"] for t, df in data.items()})


def test_same_rule_as_the_strategy(universe):
    for kw in ({}, {"lookback": 63}, {"top_n": 1}, {"absolute": False}):
        pd.testing.assert_frame_equal(mc.momentum_weights(closes(universe), **kw), MomentumTop3(**kw).target_weights(universe),
                                      check_freq=False)


def test_later_decision_day_and_no_peeking(universe):
    c = closes(universe)
    w = mc.momentum_weights(c, day=5)
    month = c.index.to_period("M")
    changed = w.index[(w.diff().abs().sum(axis=1) > 0).to_numpy()]
    nth = pd.Series(1, index=c.index).groupby(month).cumsum()
    assert set(nth[changed]) == {6}
    for cut in (400, 403, 410, 420):
        pd.testing.assert_frame_equal(mc.momentum_weights(c.iloc[:cut], day=5), w.iloc[:cut], check_freq=False)


def test_random_pickers_hold_three_and_differ(universe):
    a, b = (mc.momentum_weights(closes(universe), absolute=False, rng=np.random.default_rng(s)) for s in (1, 2))
    assert ((a.iloc[-1] > 0).sum(), round(a.iloc[-1].sum(), 9)) == (3, 1.0)
    assert not a.equals(b)
    c = closes(universe)
    r = mc.momentum_weights(c, rng=np.random.default_rng(1), risers_only=True)
    up = (c / c.shift(126) - 1) > 0
    day1 = ~r.index.to_period("M").duplicated()
    assert not ((r > 0) & ~up)[day1].any().any()   # only risers are ever picked


def test_check_and_verdict_run():
    data = {t: make_prices(1900, i, drift=0.0002 * i, start="1998-01-02") for i, t in enumerate("ABCDE")}
    spy = make_prices(1900, 9, vol=0.01, start="1998-01-02")
    o = mc.check(data, spy, "2000-01-03", n_random=5)
    assert o["momentum"]["orders"] > 0 and len(o["days"]) == 20
    assert o["cagr_after_one_wipeout"] < o["momentum"]["cagr"]
    assert "random pickers" in mc.show("dow2000", o, "X")
    res = {k: o for k in mc.LISTS}
    text = mc.verdict(res)
    assert text.count("PASS") + text.count("FAIL") == 4


def test_lists_are_clean():
    for name, v in mc.LISTS.items():
        t = v["tickers"].split()
        assert len(t) == len(set(t)), name
    n = {k: len(v["tickers"].split()) for k, v in mc.LISTS.items()}
    assert (n["dow2000"], n["dow2005"], n["dow2010"], n["dow2015"], n["countries"]) == (27, 29, 30, 30, 17)
