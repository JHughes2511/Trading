"""
HPS Super Signal Bot — Configuration
All strategy parameters live here. Edit this file to tune the bot.
"""

CONFIG = {
    # ── Broker ──────────────────────────────────────────────────────────────
    "paper_trading": True,          # ALWAYS start True. Flip to False only when live-ready.
    "alpaca_api_key": "",           # Set via env: ALPACA_API_KEY
    "alpaca_secret_key": "",        # Set via env: ALPACA_SECRET_KEY
    "alpaca_base_url": "https://paper-api.alpaca.markets",  # paper endpoint
    # "alpaca_base_url": "https://api.alpaca.markets",      # live endpoint

    # ── Watchlist ────────────────────────────────────────────────────────────
    "watchlist": ["SPY", "QQQ", "AMD", "NVDA", "TSLA"],

    # ── Position Sizing ──────────────────────────────────────────────────────
    "risk_per_trade_pct": 1.0,      # % of account to risk per trade
    "max_open_positions": 3,        # max concurrent positions

    # ── Stochastic Parameters ────────────────────────────────────────────────
    # Fast stochastic (entry trigger)
    "stoch_fast_k": 9,
    "stoch_fast_d": 3,
    # Slow stochastic (trend/exit reference)
    "stoch_slow_k": 60,
    "stoch_slow_d": 10,
    # Oversold/overbought thresholds
    "stoch_oversold": 20,
    "stoch_overbought": 80,

    # ── EMA Stack (HPS Playbook) ─────────────────────────────────────────────
    "ema_periods": [20, 50, 200],

    # ── Stop Loss ────────────────────────────────────────────────────────────
    "stop_tick_offset": 0.01,       # 1 cent below divergence candle low

    # ── FVG Detection ────────────────────────────────────────────────────────
    "fvg_lookback": 30,             # bars to scan for open FVGs
    "fvg_min_gap_pct": 0.001,       # minimum gap size (0.1%) to qualify

    # ── Logging ──────────────────────────────────────────────────────────────
    "log_level": "INFO",
    "log_to_file": True,
    "log_dir": "logs/",

    # ── Time ─────────────────────────────────────────────────────────────────
    "timezone": "America/New_York",
    "no_trade_before": "10:00",     # hard rule — no trades 9:30-10:00 AM ET
    "market_close": "16:00",
}
