from pathlib import Path

from seedface import cli


def test_run_and_walkforward_write_reports(universe, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "load_many", lambda tickers, **kw: {t: universe[t] for t in tickers})
    cfg = tmp_path / "none.toml"
    rc = cli.main(["--config", str(cfg), "run", "ma_cross", "AAA", "BBB", "--start", "2015-06-01",
                   "--param", "fast=20", "--param", "slow=100", "--out", str(tmp_path)])
    assert rc == 0
    rc = cli.main(["--config", str(cfg), "walkforward", "breakout", "AAA", "--start", "2015-01-01",
                   "--train-years", "1", "--test-years", "1", "--out", str(tmp_path)])
    assert rc == 0
    reports = sorted(Path(tmp_path).glob("*/report.md"))
    assert len(reports) == 2
    for r in reports:
        assert (r.parent / "equity.png").stat().st_size > 1000
        assert "Survivorship" in r.read_text()


def test_unknown_strategy_is_a_clean_error(tmp_path):
    assert cli.main(["--config", str(tmp_path / "x.toml"), "run", "nope", "AAA"]) == 2


def test_compare_ranks_every_strategy(universe, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_many", lambda tickers, **kw: {t: universe[t] for t in tickers})
    rc = cli.main(["--config", str(tmp_path / "none.toml"), "compare", "AAA", "BBB", "CCC", "DDD",
                   "--start", "2015-01-01", "--walkforward", "--train-years", "1", "--test-years", "1",
                   "--out", str(tmp_path)])
    assert rc == 0
    out = capsys.readouterr().out
    for name in ["buy_hold", "ma_cross", "rsi_bounce", "breakout", "momentum_top3"]:
        assert name in out
    folder = next(Path(tmp_path).glob("*_compare_*"))
    assert (folder / "equity.png").exists() and (folder / "compare.csv").exists()
    assert "Walk-forward" in (folder / "report.md").read_text()
