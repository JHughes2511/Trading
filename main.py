"""
HPS Super Signal Bot
Strategy: Quad Divergence + HPS Playbook + CE+FVG
Timeframe: 30-min | Broker: Alpaca
"""

import time
import schedule
from datetime import datetime
import pytz

from core.signal_engine import SignalEngine
from core.gate_checker import GateChecker
from broker.alpaca_client import AlpacaClient
from broker.paper_trader import PaperTrader
from utils.logger import get_logger
from config import CONFIG

logger = get_logger("main")
ET = pytz.timezone("America/New_York")


def is_tradeable_time() -> bool:
    """No trades before 10:00 AM ET."""
    now = datetime.now(ET)
    if now.weekday() >= 5:
        return False  # weekend
    market_open = now.replace(hour=9, minute=30, second=0, microsecond=0)
    safe_start = now.replace(hour=10, minute=0, second=0, microsecond=0)
    market_close = now.replace(hour=16, minute=0, second=0, microsecond=0)
    return safe_start <= now < market_close


def run_cycle(engine: SignalEngine, checker: GateChecker, trader):
    if not is_tradeable_time():
        logger.info("Outside trading window — skipping cycle.")
        return

    for symbol in CONFIG["watchlist"]:
        logger.info(f"--- Scanning {symbol} ---")

        # Pull 30-min OHLCV bars
        bars = trader.get_bars(symbol, timeframe="30Min", limit=100)
        if bars is None or len(bars) < 60:
            logger.warning(f"{symbol}: Not enough bars, skipping.")
            continue

        # ----- GATE 1: Quad Divergence -----
        quad_result = engine.check_quad_divergence(bars)
        if not quad_result["valid"]:
            logger.info(f"{symbol}: Gate 1 FAIL — {quad_result['reason']}")
            continue
        logger.info(f"{symbol}: Gate 1 PASS — Quad Divergence confirmed")

        # ----- GATE 2: HPS Playbook (EMA structure + VWAP) -----
        hps_result = checker.check_hps_playbook(bars)
        if not hps_result["valid"]:
            logger.info(f"{symbol}: Gate 2 FAIL — {hps_result['reason']}")
            continue
        logger.info(f"{symbol}: Gate 2 PASS — HPS Playbook: {hps_result['mode']}")

        # ----- GATE 3: CE + FVG Confluence -----
        fvg_result = checker.check_ce_fvg(bars)
        if not fvg_result["valid"]:
            logger.info(f"{symbol}: Gate 3 FAIL — {fvg_result['reason']}")
            continue
        logger.info(f"{symbol}: Gate 3 PASS — CE+FVG confluence at {fvg_result['zone']}")

        # ----- ALL 3 GATES CONFIRMED: SUPER SIGNAL -----
        logger.info(f"🚨 SUPER SIGNAL FIRED: {symbol}")

        entry_price = bars["close"].iloc[-1]
        stop_price = quad_result["divergence_candle_low"] - CONFIG["stop_tick_offset"]
        mode = hps_result["mode"]  # "uptrend" or "downtrend"

        trade = {
            "symbol": symbol,
            "entry": entry_price,
            "stop": stop_price,
            "mode": mode,
            "fvg_zone": fvg_result["zone"],
            "timestamp": datetime.now(ET).isoformat(),
        }

        trader.execute_trade(trade)


def main():
    logger.info("=" * 50)
    logger.info("HPS Super Signal Bot Starting")
    logger.info(f"Mode: {'PAPER' if CONFIG['paper_trading'] else '⚠️  LIVE'}")
    logger.info(f"Watchlist: {CONFIG['watchlist']}")
    logger.info("=" * 50)

    engine = SignalEngine(CONFIG)
    checker = GateChecker(CONFIG)

    if CONFIG["paper_trading"]:
        trader = PaperTrader(CONFIG)
    else:
        trader = AlpacaClient(CONFIG)

    # Run every 30 minutes on the bar close (aligned to :00 and :30)
    schedule.every(30).minutes.do(run_cycle, engine, checker, trader)

    # Run immediately on start
    run_cycle(engine, checker, trader)

    while True:
        schedule.run_pending()
        time.sleep(10)


if __name__ == "__main__":
    main()
