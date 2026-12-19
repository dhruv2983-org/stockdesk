# stockdesk

Stock analysis dashboard for Indian markets. Login via a broker provider (Upstox today), then build
saved **views** of stocks and analyse them.

```
packages/   shared libs: core (config/errors), db, cache, auth (provider contract), upstox client, nse index lists, indicators
services/
  api/      FastAPI, Controller -> Service -> Repository per module (auth, instruments, views, analysis/moving_average)
  web/      FastAPI serving the static SPA (login, dashboard, Analysis -> Moving Average)
main.py     gateway mounting api at /api and web at /
```

## Run
```
./venv/bin/python -m scripts.sync_instruments   # once: load NSE symbols from Upstox
./scripts/run_dev.sh                            # http://127.0.0.1:8000
```
Split later: `uvicorn services.api.app:app --port 8000` and `uvicorn services.web.app:app --port 3000`,
then set `app.web_api_base` to the API origin and list the web origin in `app.cors_origins`.

## Config (`config.yaml`, gitignored; template in `config.example.yaml`)
Fill `auth.upstox.client_id/client_secret`; the Upstox app's redirect URL must be
`http://localhost:8000/api/auth/upstox/callback`. Sessions last until Upstox's daily ~03:30 IST token expiry.

## Adding a login provider
Implement `packages.auth.AuthProvider`, add a config block in `AuthCfg`, register it in `packages/auth/registry.py`.
(Market data still uses the Upstox token; other providers will need a data adapter.)

## Stock page and orders
Click a symbol in a view to open its page: live quote (polled every 2s), day stats, 52-week range, candlestick
chart (1m / 30m / 1D) with optional MA5/20/50/200 lines, crossover summary, and a Buy/Sell ticket.
`trading.mode: paper` (default) fills instantly at the live price and is stored locally (delivery sells need
paper holdings). `live` sends real Upstox orders (needs your static IP whitelisted at Upstox) and requires an
explicit confirmation. `max_order_value` / `max_order_qty` apply in both modes. Switching to live is a
config change plus a server restart.

## Moving Average views
Import NIFTY 50/500 etc. (official NSE CSV) into a saved view; rank order is per user and editable
(drag, or type a rank). Columns: MA5/20/50/200, the date of the last cross (any pair), and golden/death crossover recency (trading days) for
Short = 5/20, Mid = 20/50, Long = 50/200. MAs come from completed daily bars (cached 6h); spot is live LTP.
