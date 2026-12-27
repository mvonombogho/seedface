import numpy as np
import pandas as pd
import pytest

from seedface.engine import run_backtest
from seedface.votes import study
from seedface.votes.baskets import BASKETS
from seedface.votes.rules import FAMILIES, RULES, Panel
from seedface.votes.vote import TinyVotes, ballots, hold_from_share, own_share, slices, tally
from tests.conftest import flat_prices, make_prices

BY_LABEL = {r.label: i for i, r in enumerate(RULES)}


def panel(data, market=None):
    dates = next(iter(data.values())).index
    return Panel.build(data, dates, market)


def test_there_are_127_different_rules():
    assert len(RULES) == 127 and len(BY_LABEL) == 127
    assert sum(not r.added for r in RULES) == 80
    assert len(FAMILIES) == 18


def test_ballots_are_yes_no_or_abstain(universe):
    b = ballots(panel(universe))
    assert b.shape == (127, 800, 5)
    assert set(np.unique(b[~np.isnan(b)])) == {0.0, 1.0}
    assert not np.isnan(b[:, -1]).any()   # with 800 days nobody abstains any more


def test_no_rule_sees_the_future(universe):
    """Cutting off or changing later prices never changes an earlier vote."""
    spy = make_prices(seed=42)["Close"]
    full = ballots(panel(universe, spy))
    for cut in (300, 551, 700):
        early = {t: df.iloc[:cut] for t, df in universe.items()}
        np.testing.assert_array_equal(ballots(panel(early, spy.iloc[:cut])), full[:, :cut])
    w = TinyVotes(voters="family", market_filter=True, inverse_vol=True, buy=0.45, keep=0.35)
    cut = {t: df.iloc[:600] for t, df in universe.items()}
    pd.testing.assert_frame_equal(w.target_weights(cut), w.target_weights(universe).iloc[:600], check_freq=False)


def test_simple_rules_by_hand():
    up = panel({"X": flat_prices(np.linspace(100, 200, 500))})
    b = ballots(up)[:, -1, 0]
    for label in ("Momentum 30d", "Above 200d average", "Average cross 50/200", "RSI 14 above 50", "After 3 up days",
                  "Breakout 55d", "SPY above 200d"):
        assert b[BY_LABEL[label]] == 1, label
    for label in ("Buy 20% drop", "RSI 14 dip under 30", "Band dip 30d 2", "After 3 down days"):
        assert b[BY_LABEL[label]] == 0, label
    fell = ballots(panel({"X": flat_prices([100.0] * 300 + [75.0] * 3)}))[:, -1, 0]
    assert fell[BY_LABEL["Buy 20% drop"]] == 1 and fell[BY_LABEL["Buy 30% drop"]] == 0
    assert fell[BY_LABEL["Momentum 5d"]] == 0


def test_spy_does_not_compete_with_itself():
    """Even when two downloads of SPY differ in the last digits."""
    spy = make_prices(500)
    noise = 1 + np.random.default_rng(1).normal(0, 1e-7, 500)
    b = ballots(panel({"SPY": spy}, spy["Close"] * noise))
    assert np.isnan(b[BY_LABEL["Stronger half 90d"]]).all()
    assert 1 < study.independent_voters(b) < 127


def test_weekday_rule_is_in_the_market_on_its_day():
    df = make_prices(60)
    b = ballots(panel({"X": df}))
    held = pd.Series(b[BY_LABEL["Own only on Mon"], :, 0], index=df.index).shift(1)   # traded at the next open
    assert set(held[held == 1].index.dayofweek) == {0}


def test_one_vote_per_family():
    b = np.zeros((127, 1, 1), dtype="float32")
    for i, r in enumerate(RULES):
        b[i] = r.family == "Momentum"
    assert own_share(b)[0, 0] == pytest.approx(15 / 127)
    assert own_share(b, "family")[0, 0] == pytest.approx(1 / 18)
    b[:70] = np.nan
    assert np.isnan(own_share(b)[0, 0])   # too few voters: no decision
    t = tally(b, 0)
    assert t["own"] + t["no"] + t["abstain"] == 127 and t["abstain"] == 70


def test_buy_and_keep_levels_and_market_filter():
    share = np.array([[np.nan], [0.52], [0.56], [0.50], [0.46], [0.44], [0.50], [0.60]])
    assert hold_from_share(share, 0.5, 0.5).ravel().tolist() == [0, 1, 1, 0, 0, 0, 0, 1]
    assert hold_from_share(share, 0.55, 0.45).ravel().tolist() == [0, 0, 1, 1, 1, 0, 0, 1]
    ok = np.array([1, 1, 1, 0, 0, 0, 0, 0], dtype=bool)
    assert hold_from_share(share, 0.55, 0.45, ok).ravel().tolist() == [0, 0, 1, 1, 1, 0, 0, 0]   # keeps, never adds


def test_jumpy_stocks_get_less():
    quiet, jumpy = make_prices(400, 1, vol=0.005), make_prices(400, 2, vol=0.03)
    close = pd.DataFrame({"Q": quiet.Close, "J": jumpy.Close})
    w = slices(close, True)
    assert w[-1, 0] > 3 * w[-1, 1] and w[-1].sum() == pytest.approx(1.0)
    assert slices(close, False)[-1].tolist() == [0.5, 0.5]


def test_picks_only_use_earlier_years():
    dates = pd.bdate_range("2000-01-03", "2007-12-31")
    rng = np.random.default_rng(0)
    curves = {k: pd.Series(np.exp(np.cumsum(rng.normal(0.0003, 0.01, len(dates)))), index=dates) for k in "abc"}
    picks = study.pick_on_past(curves, dates)
    changed = {k: s.copy() for k, s in curves.items()}
    for i, s in enumerate(changed.values()):
        s.loc["2006-01-01":] *= np.exp(np.linspace(0, i - 1, len(s.loc["2006-01-01":])))
    assert list(picks) == [2005, 2006, 2007]
    after = study.pick_on_past(changed, dates)
    assert (after[2005], after[2006]) == (picks[2005], picks[2006])


def test_study_runs_and_reports(capsys):
    data = {t: make_prices(2400, i, start="1998-01-02") for i, t in enumerate("ABCD")}
    spy = make_prices(2400, 9, start="1998-01-02", vol=0.01)
    out = study.study(data, spy, pd.Series(0.03, index=spy.index), singles=False)
    text = study.show("sectors", out)
    t = out["fees"]["1"]["table"]
    assert {"hold SPY", "hold the same list", "current: ma_cross", *study.VERSIONS} <= set(t)
    assert t["1 plain vote"]["cagr_with_interest"] > t["1 plain vote"]["cagr"]
    assert t["1 plain vote"]["fees"] == t["1 plain vote"]["orders"] > 0
    assert out["fees"]["0"]["table"]["1 plain vote"]["fees"] == 0
    assert "Year by year" in text


def test_an_empty_account_stays_empty():
    eq = pd.Series([100.0, 5.0, -3.0, 4.0], index=pd.bdate_range("2020-01-01", periods=4))
    assert study.stop_when_broke(eq).tolist() == [100, 5, 0, 0]
    res = study._Lite(eq, eq * 0 + 0.5, 9, 9.0, 100.0)
    s = study.stats(res)
    assert s["final"] == 0 and s["cagr"] == -1 and s["max_drawdown"] == -1


def test_works_as_a_normal_strategy(universe):
    res = run_backtest(universe, TinyVotes(), 10_000)
    assert res.equity.iloc[-1] > 0 and 0 < res.exposure.mean() < 1


def test_lists_have_no_repeats():
    for name, b in BASKETS.items():
        assert len(set(b["tickers"])) == len(b["tickers"]), name
    assert len(BASKETS["dow2005"]["tickers"]) == 29
