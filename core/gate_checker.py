"""
Gate Checker
  Gate 2 — HPS Playbook: EMA 20/50/200 structure + VWAP
  Gate 3 — CE + FVG Confluence
"""

import pandas as pd
import numpy as np
from utils.logger import get_logger

logger = get_logger("gate_checker")


class GateChecker:
    def __init__(self, config: dict):
        self.ema_periods = config["ema_periods"]     # [20, 50, 200]
        self.fvg_lookback = config["fvg_lookback"]
        self.fvg_min_gap_pct = config["fvg_min_gap_pct"]

    # ─────────────────────────────────────────────────────────────────────────
    # GATE 2 — HPS Playbook
    # ─────────────────────────────────────────────────────────────────────────
    def check_hps_playbook(self, bars: pd.DataFrame) -> dict:
        """
        Evaluate EMA stack and VWAP to determine trend mode.
        Returns mode: 'uptrend' | 'downtrend' | 'choppy'
        Uptrend:   price > EMA20 > EMA50 > EMA200
        Downtrend: price < EMA20 < EMA50 < EMA200
        Choppy:    mixed — no clear structure, bot skips
        """
        close = bars["close"]
        current_price = close.iloc[-1]

        emas = {}
        for p in self.ema_periods:
            emas[p] = close.ewm(span=p, adjust=False).mean().iloc[-1]

        ema20, ema50, ema200 = emas[20], emas[50], emas[200]

        # VWAP (intraday — calculated from bars available)
        vwap = self._calc_vwap(bars)
        above_vwap = current_price > vwap

        logger.debug(
            f"EMA stack — price:{current_price:.2f} | "
            f"EMA20:{ema20:.2f} EMA50:{ema50:.2f} EMA200:{ema200:.2f} | "
            f"VWAP:{vwap:.2f} above:{above_vwap}"
        )

        # Uptrend: full bull stack
        if (current_price > ema20 > ema50 > ema200) and above_vwap:
            return {"valid": True, "mode": "uptrend", "reason": "Full bull EMA stack, above VWAP"}

        # Downtrend: full bear stack — valid for counter-trend scalp
        if (current_price < ema20 < ema50 < ema200) and not above_vwap:
            return {"valid": True, "mode": "downtrend", "reason": "Full bear EMA stack, below VWAP (scalp mode)"}

        # Mixed — no clear structure
        return {
            "valid": False,
            "mode": "choppy",
            "reason": f"No clean EMA structure | price:{current_price:.2f} EMA20:{ema20:.2f} EMA50:{ema50:.2f} EMA200:{ema200:.2f}",
        }

    # ─────────────────────────────────────────────────────────────────────────
    # GATE 3 — CE + FVG Confluence
    # ─────────────────────────────────────────────────────────────────────────
    def check_ce_fvg(self, bars: pd.DataFrame) -> dict:
        """
        Detect if current price is inside an open Fair Value Gap (FVG)
        or at a Consequent Encroachment (CE = midpoint of an FVG).

        FVG (bullish): candle[i-1].high < candle[i+1].low — gap between them
        CE: midpoint of that gap
        """
        recent = bars.iloc[-self.fvg_lookback:].copy().reset_index(drop=True)
        current_price = bars["close"].iloc[-1]

        fvgs = self._find_bullish_fvgs(recent)

        for fvg in fvgs:
            fvg_low, fvg_high = fvg["low"], fvg["high"]
            ce = (fvg_low + fvg_high) / 2

            # Price inside FVG
            if fvg_low <= current_price <= fvg_high:
                zone_str = f"FVG [{fvg_low:.2f}–{fvg_high:.2f}]"
                logger.debug(f"Price inside {zone_str}")
                return {"valid": True, "zone": zone_str, "type": "FVG", "ce": ce}

            # Price at CE (within 0.1%)
            ce_tolerance = ce * 0.001
            if abs(current_price - ce) <= ce_tolerance:
                zone_str = f"CE {ce:.2f} (FVG [{fvg_low:.2f}–{fvg_high:.2f}])"
                logger.debug(f"Price at {zone_str}")
                return {"valid": True, "zone": zone_str, "type": "CE", "ce": ce}

        return {
            "valid": False,
            "zone": None,
            "reason": f"No open FVG or CE confluence at current price {current_price:.2f}",
        }

    # ─────────────────────────────────────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────────────────────────────────────
    def _find_bullish_fvgs(self, bars: pd.DataFrame) -> list:
        """
        Bullish FVG: 3-candle pattern where candle[i-1].high < candle[i+1].low
        Returns list of open (unfilled) FVGs as {low, high, bar_index}
        """
        fvgs = []
        for i in range(1, len(bars) - 1):
            gap_low = bars["high"].iloc[i - 1]
            gap_high = bars["low"].iloc[i + 1]

            if gap_high > gap_low:
                gap_size_pct = (gap_high - gap_low) / gap_low
                if gap_size_pct >= self.fvg_min_gap_pct:
                    # Check if gap is still open (price hasn't fully filled it)
                    subsequent_lows = bars["low"].iloc[i + 1:]
                    if (subsequent_lows > gap_low).any():
                        fvgs.append({"low": gap_low, "high": gap_high, "bar": i})

        return fvgs

    @staticmethod
    def _calc_vwap(bars: pd.DataFrame) -> float:
        """Standard VWAP: cumulative (typical_price * volume) / cumulative volume."""
        typical = (bars["high"] + bars["low"] + bars["close"]) / 3
        if "volume" not in bars.columns or bars["volume"].sum() == 0:
            return typical.mean()
        vwap = (typical * bars["volume"]).cumsum() / bars["volume"].cumsum()
        return vwap.iloc[-1]
