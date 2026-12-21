import pandas as pd

from seedface import strategies, telegram
from seedface.data import load_prices
from seedface.scan import format_message, scan
from seedface.walkforward import make_windows, walk_forward
from tests.conftest import flat_prices, make_prices


def test_windows_never_overlap():
    dates = pd.bdate_range("2005-01-03", "2020-12-31")
    ws = make_windows(dates, 5, 1)
    assert len(ws) == 11
    for w in ws:
        assert w.train_end < w.test_start
    for a, b in zip(ws, ws[1:]):
        assert a.test_end < b.test_start


def test_walk_forward_runs(universe):
    oos, windows, trials = walk_forward(universe, strategies.get("breakout"), train_years=1, test_years=1)
    assert len(windows) >= 1
    assert oos.equity.index[0] >= windows[0].test_start
    assert len(trials) == len(windows) * len(strategies.get("breakout").grid())


def test_scan_reports_new_breakout():
    prices = [100] * 30 + [120]
    data = {"XYZ": flat_prices(prices)}
    res = scan(data, ["breakout"])
    assert res.buys["breakout"] == ["XYZ"]
    msg = format_message(res)
    assert "BUY XYZ" in msg and "never places trades" in msg


def test_telegram_skips_without_secrets(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert telegram.send("hi") is False


def test_price_cache(tmp_path, monkeypatch):
    calls = []
    first = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=50)[0]
    df = make_prices(50, start=first.strftime("%Y-%m-%d"))

    def fake(t, start):
        calls.append(t)
        return df

    a = load_prices("abc", cache_dir=tmp_path, fetcher=fake)
    b = load_prices("ABC", cache_dir=tmp_path, fetcher=fake)
    assert (tmp_path / "ABC.parquet").exists()
    pd.testing.assert_frame_equal(a, b, check_freq=False)
    assert calls == ["ABC"]  # the second call used the fresh cache


def test_unfinished_bar_is_dropped_during_market_hours():
    import datetime as dt

    from seedface.data import drop_unfinished_bar

    df = flat_prices([10, 11, 12], start="2026-12-17")  # Thu, Fri, Mon 21 Dec
    midday = dt.datetime(2026, 12, 21, 13, 0)
    evening = dt.datetime(2026, 12, 21, 18, 0)
    assert drop_unfinished_bar(df, midday).index[-1] == pd.Timestamp("2026-12-18")
    assert drop_unfinished_bar(df, evening).index[-1] == pd.Timestamp("2026-12-21")
