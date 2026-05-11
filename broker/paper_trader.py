"""
Paper Trader — Simulates all trades locally.
No real orders sent. All results logged to paper_trades.json.
Use this to validate edge before going live.
"""

import json
import os
from datetime import datetime
from pathlib import Path
import pytz

import pandas as pd
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from datetime import timedelta

from utils.logger import get_logger

logger = get_logger("paper_trader")
ET = pytz.timezone("America/New_York")


class PaperTrader:
    def __init__(self, config: dict):
        import os
        api_key = config.get("alpaca_api_key") or os.getenv("ALPACA_API_KEY", "")
        secret = config.get("alpaca_secret_key") or os.getenv("ALPACA_SECRET_KEY", "")
        self.data = StockHistoricalDataClient(api_key or None, secret or None)
        self.config = config

        self.log_path = Path(config.get("log_dir", "logs/")) / "paper_trades.json"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

        self.open_positions: dict = {}  # symbol -> trade dict
        self._load_existing_log()
        logger.info(f"Paper Trader initialized | log: {self.log_path}")

    def get_bars(self, symbol: str, timeframe: str = "30Min", limit: int = 100) -> pd.DataFrame | None:
        try:
            tf = TimeFrame(30, "Min")
            req = StockBarsRequest(
                symbol_or_symbols=symbol,
                timeframe=tf,
                start=datetime.now(ET) - timedelta(days=5),
                limit=limit,
            )
            bars = self.data.get_stock_bars(req).df
            if isinstance(bars.index, pd.MultiIndex):
                bars = bars.xs(symbol, level="symbol")
            return bars.reset_index(drop=True)
        except Exception as e:
            logger.error(f"get_bars error for {symbol}: {e}")
            return None

    def execute_trade(self, trade: dict):
        symbol = trade["symbol"]

        if symbol in self.open_positions:
            logger.info(f"[PAPER] {symbol}: Already have open paper position, skipping.")
            return

        entry = trade["entry"]
        stop = trade["stop"]
        risk_per_share = abs(entry - stop)

        paper_account_size = 25_000  # simulated account
        risk_dollars = paper_account_size * (self.config["risk_per_trade_pct"] / 100)
        shares = int(risk_dollars / risk_per_share) if risk_per_share > 0 else 0

        if shares < 1:
            logger.warning(f"[PAPER] {symbol}: Position size < 1 share, skipping.")
            return

        trade["shares"] = shares
        trade["risk_dollars"] = round(risk_dollars, 2)
        trade["status"] = "open"
        trade["pnl"] = None
        trade["exit_price"] = None
        trade["exit_reason"] = None

        self.open_positions[symbol] = trade
        self._log_trade(trade)

        logger.info(
            f"[PAPER] 🟢 ENTRY: {symbol} | {shares} shares @ {entry:.2f} | "
            f"stop @ {stop:.2f} | risk ${risk_dollars:.2f} | mode: {trade['mode']}"
        )

    def close_paper_position(self, symbol: str, exit_price: float, reason: str):
        if symbol not in self.open_positions:
            logger.warning(f"[PAPER] No open position for {symbol}")
            return

        trade = self.open_positions.pop(symbol)
        entry = trade["entry"]
        shares = trade["shares"]
        pnl = round((exit_price - entry) * shares, 2)

        trade["exit_price"] = exit_price
        trade["exit_reason"] = reason
        trade["pnl"] = pnl
        trade["status"] = "closed"
        trade["exit_time"] = datetime.now(ET).isoformat()

        self._log_trade(trade)
        emoji = "✅" if pnl > 0 else "🔴"
        logger.info(
            f"[PAPER] {emoji} EXIT: {symbol} @ {exit_price:.2f} | "
            f"P&L: ${pnl:+.2f} | reason: {reason}"
        )

    def print_summary(self):
        trades = self._load_all_trades()
        closed = [t for t in trades if t.get("status") == "closed"]
        if not closed:
            logger.info("[PAPER] No closed trades yet.")
            return
        wins = [t for t in closed if t["pnl"] > 0]
        losses = [t for t in closed if t["pnl"] <= 0]
        total_pnl = sum(t["pnl"] for t in closed)
        win_rate = len(wins) / len(closed) * 100
        logger.info(
            f"[PAPER SUMMARY] Trades: {len(closed)} | "
            f"Win Rate: {win_rate:.1f}% | Total P&L: ${total_pnl:+.2f} | "
            f"W:{len(wins)} L:{len(losses)}"
        )

    def _log_trade(self, trade: dict):
        all_trades = self._load_all_trades()
        # Update existing or append
        for i, t in enumerate(all_trades):
            if t["symbol"] == trade["symbol"] and t.get("timestamp") == trade.get("timestamp"):
                all_trades[i] = trade
                break
        else:
            all_trades.append(trade)
        with open(self.log_path, "w") as f:
            json.dump(all_trades, f, indent=2)

    def _load_all_trades(self) -> list:
        if not self.log_path.exists():
            return []
        with open(self.log_path) as f:
            return json.load(f)

    def _load_existing_log(self):
        trades = self._load_all_trades()
        open_trades = [t for t in trades if t.get("status") == "open"]
        for t in open_trades:
            self.open_positions[t["symbol"]] = t
        if open_trades:
            logger.info(f"[PAPER] Restored {len(open_trades)} open paper positions.")
