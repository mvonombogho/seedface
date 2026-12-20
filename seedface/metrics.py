"""Performance numbers for a backtest."""

from __future__ import annotations

import math
from statistics import NormalDist

import numpy as np
import pandas as pd

TRADING_DAYS = 252
_N = NormalDist()


def daily_returns(equity: pd.Series) -> pd.Series:
    return equity.pct_change().dropna()


def cagr(equity: pd.Series) -> float:
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    if years <= 0 or equity.iloc[0] <= 0:
        return 0.0
    return (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1


def sharpe(equity: pd.Series) -> float:
    """Annualised Sharpe ratio, risk-free rate taken as 0."""
    r = daily_returns(equity)
    sd = r.std()
    if len(r) < 2 or not sd or np.isnan(sd):
        return 0.0
    return float(r.mean() / sd * math.sqrt(TRADING_DAYS))


def max_drawdown(equity: pd.Series) -> float:
    """Worst fall from a previous high, as a negative fraction (e.g. -0.35)."""
    peak = equity.cummax()
    return float((equity / peak - 1).min())


def probabilistic_sharpe(returns: pd.Series, benchmark_sr: float = 0.0) -> float:
    """Chance the true (per-day) Sharpe is above benchmark_sr, allowing for
    skew and fat tails (Bailey & Lopez de Prado)."""
    r = returns.dropna()
    n = len(r)
    if n < 30 or r.std() == 0:
        return float("nan")
    sr = r.mean() / r.std()
    skew = float(r.skew())
    kurt = float(r.kurt()) + 3.0
    denom = 1 - skew * sr + (kurt - 1) / 4 * sr**2
    if denom <= 0:
        return float("nan")
    return _N.cdf((sr - benchmark_sr) * math.sqrt(n - 1) / math.sqrt(denom))


def deflated_sharpe(returns: pd.Series, trial_sharpes_daily: list[float], n_trials: int | None = None) -> float:
    """Probabilistic Sharpe against the best Sharpe you would expect from luck
    alone after trying n_trials settings (default: one per Sharpe given).
    The spread of luck is estimated from trial_sharpes_daily."""
    trials = [s for s in trial_sharpes_daily if s is not None and not np.isnan(s)]
    n = n_trials or len(trials)
    if n <= 1 or len(trials) < 2:
        return probabilistic_sharpe(returns, 0.0)
    var = float(np.var(trials, ddof=1))
    gamma = 0.5772156649
    sr0 = math.sqrt(var) * ((1 - gamma) * _N.inv_cdf(1 - 1 / n) + gamma * _N.inv_cdf(1 - 1 / (n * math.e)))
    return probabilistic_sharpe(returns, sr0)


def summarize(result, trial_sharpes_daily: list[float] | None = None, n_trials: int | None = None) -> dict:
    eq = result.equity
    closed = result.closed_trades
    wins = [t for t in closed if t.pnl > 0]
    losses = [t for t in closed if t.pnl <= 0]
    gross_win = sum(t.pnl for t in wins)
    gross_loss = -sum(t.pnl for t in losses)
    rets = daily_returns(eq)
    out = {
        "start": eq.index[0].date().isoformat(),
        "end": eq.index[-1].date().isoformat(),
        "start_equity": float(eq.iloc[0]),
        "final_equity": float(eq.iloc[-1]),
        "total_return": float(eq.iloc[-1] / result.capital - 1),
        "cagr": cagr(eq),
        "sharpe": sharpe(eq),
        "max_drawdown": max_drawdown(eq),
        "trades": len(closed),
        "open_trades": len(result.trades) - len(closed),
        "win_rate": len(wins) / len(closed) if closed else float("nan"),
        "avg_win": float(np.mean([t.return_pct for t in wins])) if wins else float("nan"),
        "avg_loss": float(np.mean([t.return_pct for t in losses])) if losses else float("nan"),
        "profit_factor": gross_win / gross_loss if gross_loss > 0 else float("nan"),
        "avg_days_held": float(np.mean([t.days_held for t in closed])) if closed else float("nan"),
        "exposure": float(result.exposure.mean()),
        "orders": result.orders,
        "fees_paid": result.fees_paid,
        "prob_sharpe_above_0": probabilistic_sharpe(rets, 0.0),
    }
    if trial_sharpes_daily:
        out["deflated_sharpe"] = deflated_sharpe(rets, trial_sharpes_daily, n_trials)
        out["settings_tried"] = n_trials or len(trial_sharpes_daily)
    return out
