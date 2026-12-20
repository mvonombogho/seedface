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
