# HPS Super Signal Bot

**Strategy:** Quad Divergence + HPS Playbook + CE+FVG  
**Timeframe:** 30-minute bars  
**Broker:** Alpaca Markets  
**Default mode:** Paper trading

---

## Strategy Logic

A valid trade requires all 3 gates to confirm simultaneously:

**Gate 1 — Quad Divergence**
- All 4 stochastic lines (9-3 %K/%D and 60-10 %K/%D) wash below 20
- Price makes a lower low while fast %K holds higher
- Entry triggers when fast %K crosses back above 20

**Gate 2 — HPS Playbook**
- Uptrend: price > EMA20 > EMA50 > EMA200, above VWAP
- Downtrend: price < EMA20 < EMA50 < EMA200, below VWAP (scalp mode)
- Choppy = no trade

**Gate 3 — CE + FVG**
- Current price must be inside an open Fair Value Gap, or at its Consequent Encroachment (midpoint)

**Risk management**
- Stop: 1 tick below divergence candle low
- Exit (downtrend/scalp): fast %K hits 80
- Exit (uptrend): slow %K turns down from above 80
- No trades 9:30–10:00 AM ET

---

## Setup

### 1. Install dependencies
```bash
cd hps_bot
pip install -r requirements.txt
```

### 2. Configure API keys
```bash
cp .env.example .env
# Edit .env — paste your Alpaca paper trading keys
```
Get keys: https://alpaca.markets → Paper Trading → API Keys

### 3. Configure watchlist (optional)
Edit `config.py` → `watchlist` to add/remove symbols.

### 4. Run in paper mode
```bash
python main.py
```

Trades log to `logs/paper_trades.json`. Review P&L before going live.

### 5. Go live (only after validating paper results)
In `config.py`:
```python
"paper_trading": False,
"alpaca_base_url": "https://api.alpaca.markets",  # live endpoint
```

---

## File Structure

```
hps_bot/
├── main.py              # Entry point — scan loop
├── config.py            # All strategy parameters
├── core/
│   ├── signal_engine.py # Gate 1: Quad Divergence
│   └── gate_checker.py  # Gate 2: HPS Playbook, Gate 3: CE+FVG
├── broker/
│   ├── alpaca_client.py # Live order execution
│   └── paper_trader.py  # Paper trade simulation + logging
├── utils/
│   ├── indicators.py    # Stochastic, EMA, VWAP calculations
│   └── logger.py        # Logging setup
└── logs/
    ├── hps_bot_YYYY-MM-DD.log
    └── paper_trades.json
```

---

## Paper Trade Log Format

Each entry in `logs/paper_trades.json`:
```json
{
  "symbol": "AMD",
  "entry": 142.50,
  "stop": 141.20,
  "mode": "uptrend",
  "shares": 15,
  "risk_dollars": 25.00,
  "status": "closed",
  "exit_price": 145.80,
  "exit_reason": "fast_k hit 80",
  "pnl": 49.50,
  "timestamp": "2026-05-11T10:32:00"
}
```
