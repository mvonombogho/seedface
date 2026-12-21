"""Small, dependency-free indicator helpers. All of them only look backwards."""

import pandas as pd


def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    """Wilder's RSI."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / n, min_periods=n, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / n, min_periods=n, adjust=False).mean()
    rs = gain / loss
    out = 100 - 100 / (1 + rs)
    return out.where(loss != 0, 100.0).where(gain.notna())


def highest(s: pd.Series, n: int) -> pd.Series:
    """Highest value of the previous n bars, not counting today."""
    return s.shift(1).rolling(n, min_periods=n).max()


def lowest(s: pd.Series, n: int) -> pd.Series:
    """Lowest value of the previous n bars, not counting today."""
    return s.shift(1).rolling(n, min_periods=n).min()


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    """Wilder's Average True Range: the typical daily price swing, in dollars."""
    prev_close = df["Close"].shift(1)
    tr = pd.concat(
        [df["High"] - df["Low"], (df["High"] - prev_close).abs(), (df["Low"] - prev_close).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1 / n, min_periods=n, adjust=False).mean()
