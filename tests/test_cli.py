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


def test_json_output_for_web_app(universe, tmp_path, monkeypatch):
    import json

    monkeypatch.setattr(cli, "load_many", lambda tickers, **kw: {t: universe[t] for t in tickers})
    monkeypatch.setenv("SEEDFACE_REQUEST_ID", "abc123")
    out = tmp_path / "runs" / "abc123.json"
    assert cli.main(["compare", "AAA", "BBB", "CCC", "DDD", "--start", "2016-01-04", "--no-report",
                     "--walkforward", "--train-years", "1", "--json", str(out)]) == 0
    data = json.loads(out.read_text())
    assert data["kind"] == "compare" and data["id"] == "abc123"
    assert {e["name"] for e in data["entries"]} == {"buy_hold", "ma_cross", "rsi_bounce", "breakout", "momentum_top3", "tiny_votes"}
    e = data["entries"][0]
    assert e["equity"] and len(e["equity"]) <= 601 and e["yearly"] and e["worst_drop"]["depth"] <= 0
    assert any(x["walkforward"] for x in data["entries"])

    for cmd in (["run", "rsi_bounce"], ["walkforward", "breakout", "--train-years", "1"]):
        out = tmp_path / f"{cmd[0]}.json"
        assert cli.main([*cmd, "AAA", "BBB", "--start", "2016-01-04", "--no-report", "--json", str(out)]) == 0
        data = json.loads(out.read_text())
        assert data["kind"] == cmd[0] and data["entries"][-1]["benchmark"] is True
    assert data["entries"][0]["windows"]


def test_meta_summary(universe, tmp_path, monkeypatch):
    import json

    from seedface import webjson

    monkeypatch.setattr(cli, "load_many", lambda tickers, **kw: {t: universe[t] for t in tickers})
    out = tmp_path / "r.json"
    cli.main(["run", "ma_cross", "AAA", "--start", "2016-01-04", "--no-report", "--json", str(out)])
    m = webjson.meta(json.loads(out.read_text()))
    assert m["kind"] == "run" and m["best"]["name"] == "ma_cross"
