"""Read seedface.toml (all settings optional)."""

from __future__ import annotations

import tomllib
from pathlib import Path

DEFAULTS = {
    "backtest": {"start": "2005-01-01", "capital": 10000.0, "commission": 1.0, "commission_bps": 0.0, "slippage_bps": 5.0},
    "scan": {
        "watchlist": ["SPY", "QQQ", "AAPL", "MSFT"],
        "strategies": ["ma_cross", "rsi_bounce", "breakout", "momentum_top3"],
        "send_when_quiet": True,
        # Levels shown with each BUY signal (advisory):
        "stop_atr": 2.0,      # stop this many ATR(14) below the last close
        "target_r": 2.0,      # target = this many times the stop distance above the close
        "risk_pct": 1.0,      # shares sized so hitting the stop loses this % of capital
    },
}


def load_config(path: str | Path = "seedface.toml") -> dict:
    cfg = {k: dict(v) for k, v in DEFAULTS.items()}
    p = Path(path)
    if p.exists():
        with p.open("rb") as f:
            user = tomllib.load(f)
        for section, values in user.items():
            cfg.setdefault(section, {}).update(values)
    return cfg
