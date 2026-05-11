"""
Signal Engine — Gate 1: Quad Divergence
Logic:
  Stage 1: All 4 stochastic lines (fast %K, fast %D, slow %K, slow %D) below oversold (20)
  Stage 2: Price makes a lower low while fast %K holds higher (bullish divergence)
  Entry:   Fast %K crosses back above oversold threshold
"""

import pandas as pd
import numpy as np
from utils.logger import get_logger
from utils.indicators import stochastic

logger = get_logger("signal_engine")


class SignalEngine:
    def __init__(self, config: dict):
        self.fast_k_period = config["stoch_fast_k"]
        self.fast_d_period = config["stoch_fast_d"]
        self.slow_k_period = config["stoch_slow_k"]
        self.slow_d_period = config["stoch_slow_d"]
        self.oversold = config["stoch_oversold"]
        self.overbought = config["stoch_overbought"]

    def check_quad_divergence(self, bars: pd.DataFrame) -> dict:
        """
        Returns:
            valid: bool
            reason: str (if failed)
            divergence_candle_low: float (for stop placement)
            entry_bar: int (index of trigger bar)
        """
        try:
            fast_k, fast_d = stochastic(bars, self.fast_k_period, self.fast_d_period)
            slow_k, slow_d = stochastic(bars, self.slow_k_period, self.slow_d_period)
        except Exception as e:
            return {"valid": False, "reason": f"Indicator error: {e}"}

        # Need at least the last 10 bars for divergence scan
        lookback = 10
        recent_fast_k = fast_k.iloc[-lookback:]
        recent_fast_d = fast_d.iloc[-lookback:]
        recent_slow_k = slow_k.iloc[-lookback:]
        recent_slow_d = slow_d.iloc[-lookback:]
        recent_close = bars["close"].iloc[-lookback:]
        recent_low = bars["low"].iloc[-lookback:]

        # ── Stage 1: All 4 lines must have been below oversold in the window ──
        all_four_washed = (
            (recent_fast_k < self.oversold).any()
            and (recent_fast_d < self.oversold).any()
            and (recent_slow_k < self.oversold).any()
            and (recent_slow_d < self.oversold).any()
        )
        if not all_four_washed:
            return {"valid": False, "reason": "Stage 1 fail — not all 4 stoch lines washed below 20"}

        # ── Stage 2: Find divergence — price lower low, fast_k higher low ──
        # Look at two troughs in the recent window
        # Find the two lowest fast_k points
        trough_indices = self._find_troughs(recent_fast_k.values)
        if len(trough_indices) < 2:
            return {"valid": False, "reason": "Stage 2 fail — not enough troughs to compare"}

        t1_idx, t2_idx = trough_indices[-2], trough_indices[-1]  # earlier, later

        price_lower_low = recent_close.iloc[t2_idx] < recent_close.iloc[t1_idx]
        stoch_higher_low = recent_fast_k.iloc[t2_idx] > recent_fast_k.iloc[t1_idx]

        if not (price_lower_low and stoch_higher_low):
            return {"valid": False, "reason": "Stage 2 fail — no bullish divergence (price/stoch not diverging)"}

        # ── Entry trigger: Fast %K crosses above oversold on current bar ──
        last_fast_k = fast_k.iloc[-1]
        prev_fast_k = fast_k.iloc[-2]

        crossed_above = (prev_fast_k < self.oversold) and (last_fast_k >= self.oversold)
        if not crossed_above:
            return {"valid": False, "reason": f"Entry not triggered — fast_k={last_fast_k:.1f} hasn't crossed above {self.oversold}"}

        # Stop placement: 1 tick below the divergence candle low
        divergence_candle_low = recent_low.iloc[t2_idx]

        logger.debug(
            f"Quad Div confirmed | fast_k: {prev_fast_k:.1f}→{last_fast_k:.1f} | "
            f"div_low: {divergence_candle_low:.4f}"
        )

        return {
            "valid": True,
            "reason": "Quad Divergence confirmed",
            "divergence_candle_low": divergence_candle_low,
            "fast_k_at_entry": last_fast_k,
        }

    def check_exit_signal(self, bars: pd.DataFrame, mode: str) -> dict:
        """
        Exit logic:
          - downtrend/scalp: exit when fast_k hits 80
          - uptrend/continuation: trail with slow_k (exit when slow_k turns down from above 80)
        """
        fast_k, _ = stochastic(bars, self.fast_k_period, self.fast_d_period)
        slow_k, _ = stochastic(bars, self.slow_k_period, self.slow_d_period)

        last_fast_k = fast_k.iloc[-1]
        last_slow_k = slow_k.iloc[-1]
        prev_slow_k = slow_k.iloc[-2]

        if mode == "downtrend":
            # Scalp exit: fast_k reaches overbought
            if last_fast_k >= self.overbought:
                return {"exit": True, "reason": f"Scalp exit — fast_k hit {last_fast_k:.1f}"}

        elif mode == "uptrend":
            # Trail exit: slow_k was above 80 and turns down
            if prev_slow_k >= self.overbought and last_slow_k < prev_slow_k:
                return {"exit": True, "reason": f"Trail exit — slow_k turning down from {prev_slow_k:.1f}"}

        return {"exit": False, "reason": "Hold"}

    @staticmethod
    def _find_troughs(values: np.ndarray, min_distance: int = 2) -> list:
        """Find local minima indices in a series."""
        troughs = []
        for i in range(1, len(values) - 1):
            if values[i] < values[i - 1] and values[i] < values[i + 1]:
                if not troughs or (i - troughs[-1]) >= min_distance:
                    troughs.append(i)
        return troughs
