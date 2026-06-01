# Binance Futures Testnet Trading Bot

A clean, modular Python CLI application for placing orders on the **Binance USDT-M Futures Testnet**.

---

## Features

| Feature | Details |
|---|---|
| Order types | MARKET, LIMIT, STOP_MARKET (bonus) |
| Sides | BUY and SELL |
| CLI | `argparse`-based with full validation and colour output |
| Logging | Structured file + console logging (DEBUG to file, INFO to console) |
| Error handling | Validation errors, API errors, and network failures all handled cleanly |
| Structure | Separate `client`, `orders`, `validators`, and `logging_config` layers |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST client (HMAC signing, HTTP transport)
│   ├── orders.py          # Order placement logic & response formatting
│   ├── validators.py      # Input validation
│   └── logging_config.py  # Logger factory (file + console)
├── cli.py                 # CLI entry point (argparse)
├── logs/
│   ├── trading_bot_market_order_sample.log
│   └── trading_bot_limit_order_sample.log
├── README.md
└── requirements.txt
```

---

## Setup

### 1. Prerequisites

- Python 3.10+
- A Binance Futures **Testnet** account and API key

### 2. Get Testnet Credentials

1. Visit <https://testnet.binancefuture.com>
2. Log in (GitHub OAuth) → **API Key** tab → generate a key pair
3. Copy your **API Key** and **Secret Key**

### 3. Install Dependencies

```bash
# (recommended) create a virtual environment
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

### 4. Set Environment Variables

```bash
export BINANCE_TESTNET_API_KEY="your_api_key_here"
export BINANCE_TESTNET_API_SECRET="your_api_secret_here"
```

On Windows (PowerShell):
```powershell
$env:BINANCE_TESTNET_API_KEY="your_api_key_here"
$env:BINANCE_TESTNET_API_SECRET="your_api_secret_here"
```

---

## How to Run

All commands are run from the `trading_bot/` root directory.

### Check Account Info

```bash
python cli.py info
```

### Place a MARKET Order

```bash
# BUY 0.001 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# SELL 0.01 ETH at market price
python cli.py place --symbol ETHUSDT --side SELL --type MARKET --quantity 0.01
```

### Place a LIMIT Order

```bash
# SELL 0.001 BTC at 70,000 USDT (GTC)
python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 70000

# BUY 0.01 ETH at 3,200 USDT (IOC)
python cli.py place --symbol ETHUSDT --side BUY --type LIMIT --quantity 0.01 --price 3200 --tif IOC
```

### Place a STOP_MARKET Order (Bonus)

```bash
# Trigger a SELL market order when BTC drops to 58,000
python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 58000
```

### Print Raw JSON Response

Add `--json` to any `place` command:

```bash
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --json
```

### Custom Log Directory

```bash
python cli.py --log-dir /tmp/my_logs place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

---

## Example Output

```
══════════════════════════════════════════════
  Binance Futures Testnet — Order Request
══════════════════════════════════════════════
  Symbol     : BTCUSDT
  Side       : BUY
  Order Type : MARKET
  Quantity   : 0.001
══════════════════════════════════════════════

┌─────────────────────────────────────────────┐
│            ORDER RESULT SUMMARY              │
├─────────────────────────────────────────────┤
│  Order ID   : 3812947201                    │
│  Symbol     : BTCUSDT                       │
│  Side       : BUY                           │
│  Type       : MARKET                        │
│  Status     : FILLED                        │
│  Orig Qty   : 0.001000                      │
│  Exec Qty   : 0.001000                      │
│  Avg Price  : 67234.5000                    │
│  Time InFrc : GTC                           │
└─────────────────────────────────────────────┘

✔  Order placed successfully!
```

---

## Logging

Log files are written to the `logs/` directory (created automatically).

- **File handler**: DEBUG level and above — full request/response details
- **Console handler**: INFO level — human-readable summary

Log filename pattern: `{logger_name}_{YYYYMMDD}.log`

---

## Error Handling

| Error type | Behaviour |
|---|---|
| Invalid CLI input (bad symbol, missing price, etc.) | Clear validation message, exit code 2 |
| Binance API error (wrong symbol, insufficient balance) | Displays API error code + message, exit code 3 |
| Network timeout / connection failure | Descriptive message, exit code 4 |

---

## Assumptions

- All trades use the **USDT-M Futures Testnet** (not Spot or COIN-M)
- Quantity and price precision are not auto-adjusted to exchange `LOT_SIZE` / `PRICE_FILTER` rules — the exchange returns a clear error if these are violated
- `STOP_MARKET` uses `CONTRACT_PRICE` (default) as the working type
- Credentials are provided via environment variables only (not config files) for security

---

## Dependencies

| Package | Purpose |
|---|---|
| `httpx` | Async-capable HTTP client for REST API calls |

No `python-binance` wrapper used — all API calls are direct REST with manual HMAC-SHA256 signing, keeping the dependency footprint minimal and the code transparent.
