# NIFTY 50 Trading Workspace

Streamlit multipage application for NIFTY 50 trading analytics. The workspace now opens on a main page that acts as a launchpad for modules, with the existing contribution monitor available as a dedicated page.

## Files

`app.py`  
Main Streamlit home page. It acts as the workspace entry point, shows the NIFTY trade brief, and provides navigation to dedicated analytics pages.

`src/heatmap_nifty50/ui/contribution_dashboard.py`  
Contribution page renderer for the live NIFTY 50 contribution monitor.

`src/heatmap_nifty50/engine.py`  
Runs the Upstox websocket client in a background thread. It first calls Upstox Market Data Feed Authorize V3 to get the one-time websocket URL, subscribes to `instrument_key` values from `data/instrument_map.json`, extracts LTP and previous close, calculates stock-level contribution, tracks momentum, and writes engine logs to `logs/engine.log`.

`src/heatmap_nifty50/app_state.py`  
Shared app constants, token handling, engine lifecycle helpers, and log helpers used across pages.

`src/heatmap_nifty50/ui/home_dashboard.py`  
Home dashboard renderer. It shows the workspace hero, navigation controls, and the NIFTY market brief for intraday and swing context.

`src/heatmap_nifty50/ui/contribution_dashboard.py`  
Contribution page renderer. It contains the live contribution monitor UI that previously lived directly in `app.py`.

`src/heatmap_nifty50/services/candles.py`  
Upstox Historical Candle V3 client. It maps dashboard timeframes to API units and intervals, requests OHLCV candles, validates responses, and returns clean pandas DataFrames.

`src/heatmap_nifty50/services/market_brief.py`  
Generates the home-page trade brief. It resolves the current NIFTY futures contract and calculates intraday pivot levels, swing context, and quick trade factors.

`src/heatmap_nifty50/ui/reference_chart.py`  
Reusable Streamlit chart panel. It renders the NIFTY spot/future selector, timeframe selector, and Plotly candlestick plus volume chart.

`data/nifty50_weights.csv`  
Sample NIFTY 50 symbol, weight, and sector file. Update this file when NIFTY 50 constituents or weights change.

`data/instrument_map.json`  
Maps Upstox `instrument_key` to trading symbol. Example format:

```json
{
  "NSE_EQ|INE040A01034": "HDFCBANK"
}
```

`requirements.txt`  
Python dependencies required by the dashboard.

`logs/app.log`  
Created automatically. Contains Streamlit dashboard events and startup errors.

`logs/engine.log`  
Created automatically. Contains Upstox websocket connection, subscription, reconnect, tick processing, and error messages.

## Setup

Install dependencies:

```powershell
pip install -r requirements.txt
```

For local package development, install the package in editable mode:

```powershell
python -m pip install -e .
```

Start the dashboard:

```powershell
python -m streamlit run app.py
```

Open:

```text
http://localhost:8501
```

## Token

Paste your Upstox token in the sidebar field named `Upstox access token`.

Recommended token source:

1. Go to `https://account.upstox.com/developer/apps`
2. Open the Analytics tab.
3. Generate an Analytics Token.
4. Paste the token into the dashboard.

Do not prefix the token with `Bearer`.

For less manual entry, set an environment variable before starting Streamlit:

```powershell
$env:UPSTOX_ACCESS_TOKEN="YOUR_TOKEN"
python -m streamlit run app.py
```

Optional local-file method:

Create a file named `upstox_token.txt` in this project folder and place only the token text inside it. This file is intentionally not created by the app.

## Pages

Home page:

`Upstox access token`  
Shared token input used by all pages.

`Open NIFTY 50 Contribution Monitor`  
Navigates to the live contribution page.

`NIFTY 50 Trade Brief`  
Shows spot context, nearest futures spread, intraday bias, swing bias, pivot-based support and resistance, and quick trade factors for intraday and swing decisions.

Contribution page sidebar:

`Upstox access token`  
Token used by the websocket engine. The app uses rerun-safe auto-refresh, so the field should not clear every refresh cycle.

`Feed mode`  
Use `full` for LTP plus OHLC/close data. Use `ltpc` only when you want a lighter feed.

`Start stream`  
Creates the websocket engine and connects to Upstox.

`Stop stream`  
Stops the websocket engine immediately. Use this first if you see a `429 Too Many Requests` message.

`Restart stream`  
Stops the current engine and creates a new websocket connection.

`Back to Home`  
Returns to the workspace launch page.

`Debug logs`  
Shows recent lines from `logs/app.log` and `logs/engine.log`.

Contribution page main area:

`NIFTY 50`, `NIFTY Fut`, `Fut - Spot`, `Positive`, `Negative`, `Momentum`  
Live summary metrics from the websocket feed.

`Reference Chart`  
Candlestick and volume chart for NIFTY 50 spot or the nearest active NIFTY future. Available timeframes are `5m`, `15m`, `1h`, `4h`, `1D`, and `1W`.

`Top/Bottom Contributors`, `Sector Summary`, `All Stocks`  
Detailed live contribution analysis tables and charts.

## Debugging

If the app stays on `Connecting to Upstox market data feed`:

1. Expand `Debug logs` in the sidebar.
2. Check `logs/engine.log`.
3. Look for authentication, subscription, or websocket close messages.
4. Confirm the token has Market Data Feed V3 access.
5. Confirm the current time is during an active market session.

If you see `429 Too Many Requests`:

1. Click `Stop stream`.
2. Wait at least 5 minutes.
3. Confirm no other copy of this dashboard or another script is using the same Upstox token.
4. Click `Start stream` once.
5. Watch `Connection status` and `Debug logs`.

The engine uses the official Authorize V3 websocket URL flow and stops automatic reconnect after a 429. Wait at least 5 minutes before pressing `Start stream` again.

Useful PowerShell commands:

```powershell
Get-Content .\logs\engine.log -Tail 80
Get-Content .\logs\app.log -Tail 80
```

If the token field becomes empty:

1. Install the updated dependencies from `requirements.txt`.
2. Restart Streamlit.
3. Keep `Auto-refresh` enabled; it now uses Streamlit reruns, not full browser reloads.
4. For persistence across browser refreshes, use `UPSTOX_ACCESS_TOKEN` or `upstox_token.txt`.

## Calculation

For each stock:

```text
change_pct = (ltp - prev_close) / prev_close * 100
contribution = weight * change_pct / 100
contribution_delta = current_contribution - previous_contribution
```

Total NIFTY contribution:

```text
sum(contribution)
```
