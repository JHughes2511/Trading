"""
Technical Indicator Utilities
"""

import pandas as pd
import numpy as np


def stochastic(bars: pd.DataFrame, k_period: int, d_period: int) -> tuple[pd.Series, pd.Series]:
    """
    Standard Stochastic Oscillator.
    %K = (close - lowest_low) / (highest_high - lowest_low) * 100
    %D = SMA of %K over d_period
    """
    low_min = bars["low"].rolling(window=k_period).min()
    high_max = bars["high"].rolling(window=k_period).max()

    denom = high_max - low_min
    denom = denom.replace(0, np.nan)

    k = ((bars["close"] - low_min) / denom) * 100
    d = k.rolling(window=d_period).mean()

    return k.fillna(50), d.fillna(50)


def ema(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(span=period, adjust=False).mean()


def vwap(bars: pd.DataFrame) -> pd.Series:
    typical = (bars["high"] + bars["low"] + bars["close"]) / 3
    vol = bars["volume"].replace(0, np.nan).fillna(1)
    return (typical * vol).cumsum() / vol.cumsum()
