# NiftyLens — Fintech Market Terminal

A modern fintech market terminal built with **FastAPI**, **Tailwind CSS**, and **yfinance** featuring interactive charts, strategy backtesting, and a browser-persisted portfolio tracker.

## Features
- **Stock Search & Market Data:** Search NSE, BSE, and global tickers with live pricing powered by `yfinance`.
- **Interactive OHLC Candlestick Charts:** Visual price action analysis across multiple timeframes (`1d`, `1wk`, `1mo`, `6mo`, `1y`, `5y`).
- **Backtester Pro:** Test EMA/RSI trading strategies with Stop-Loss, Target Profit, slippage controls, and CSV export.
- **Watchlist & Portfolio Tracker:** Track holdings with `localStorage` persistence, summary cards (**Total Invested**, **Current Value**, **Overall P&L**), and live price updates.

## Tech Stack
- **Backend:** FastAPI, Python, `yfinance`
- **Frontend:** HTML, Tailwind CSS, JavaScript (`localStorage`)

## Local Setup

### 1. Start the Backend (FastAPI)
```powershell
cd services/api
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000