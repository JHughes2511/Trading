"""
Alpaca Broker Client — Live Trading
Handles: bar fetching, order submission, position management
"""

import os
import pandas as pd
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest, StopOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from datetime import datetime, timedelta
import pytz

from utils.logger import get_logger

logger = get_logger("alpaca_client")
ET = pytz.timezone("America/New_York")


class AlpacaClient:
    def __init__(self, config: dict):
        api_key = config.get("alpaca_api_key") or os.getenv("ALPACA_API_KEY")
        secret = config.get("alpaca_secret_key") or os.getenv("ALPACA_SECRET_KEY")
        base_url = config.get("alpaca_base_url", "https://api.alpaca.markets")

        paper = "paper" in base_url
        self.trading = TradingClient(api_key, secret, paper=paper)
        self.data = StockHistoricalDataClient(api_key, secret)
        self.config = config
        logger.info(f"Alpaca client initialized | paper={paper}")

    def get_bars(self, symbol: str, timeframe: str = "30Min", limit: int = 100) -> pd.DataFrame | None:
        try:
            tf = TimeFrame.Minute if timeframe == "1Min" else TimeFrame(30, "Min")
            req = StockBarsRequest(
                symbol_or_symbols=symbol,
                timeframe=tf,
                start=datetime.now(ET) - timedelta(days=5),
                limit=limit,
            )
            bars = self.data.get_stock_bars(req).df
            if isinstance(bars.index, pd.MultiIndex):
                bars = bars.xs(symbol, level="symbol")
            bars = bars.rename(columns={"open": "open", "high": "high", "low": "low", "close": "close", "volume": "volume"})
            return bars.reset_index(drop=True)
        except Exception as e:
            logger.error(f"get_bars error for {symbol}: {e}")
            return None

    def get_account(self) -> dict:
        account = self.trading.get_account()
        return {
            "equity": float(account.equity),
            "buying_power": float(account.buying_power),
            "cash": float(account.cash),
        }

    def execute_trade(self, trade: dict):
        symbol = trade["symbol"]
        entry = trade["entry"]
        stop = trade["stop"]

        account = self.get_account()
        equity = account["equity"]
        risk_pct = self.config["risk_per_trade_pct"] / 100
        risk_dollars = equity * risk_pct
        stop_distance = abs(entry - stop)

        if stop_distance == 0:
            logger.error(f"{symbol}: Stop distance is 0, skipping trade.")
            return

        shares = int(risk_dollars / stop_distance)
        if shares < 1:
            logger.warning(f"{symbol}: Position size < 1 share, skipping.")
            return

        # Check max open positions
        positions = self.trading.get_all_positions()
        if len(positions) >= self.config["max_open_positions"]:
            logger.warning(f"Max positions reached ({self.config['max_open_positions']}), skipping {symbol}.")
            return

        logger.info(f"EXECUTING: {symbol} | {shares} shares | entry~{entry:.2f} | stop@{stop:.2f}")

        try:
            # Market entry
            order = self.trading.submit_order(
                MarketOrderRequest(
                    symbol=symbol,
                    qty=shares,
                    side=OrderSide.BUY,
                    time_in_force=TimeInForce.DAY,
                )
            )
            logger.info(f"{symbol}: Market order submitted | order_id={order.id}")

            # Stop loss order
            stop_order = self.trading.submit_order(
                StopOrderRequest(
                    symbol=symbol,
                    qty=shares,
                    side=OrderSide.SELL,
                    stop_price=round(stop, 2),
                    time_in_force=TimeInForce.GTC,
                )
            )
            logger.info(f"{symbol}: Stop order placed @ {stop:.2f} | order_id={stop_order.id}")

        except Exception as e:
            logger.error(f"{symbol}: Order error — {e}")

    def close_position(self, symbol: str):
        try:
            self.trading.close_position(symbol)
            logger.info(f"{symbol}: Position closed.")
        except Exception as e:
            logger.error(f"{symbol}: Close error — {e}")
