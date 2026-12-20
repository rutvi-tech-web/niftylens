# NiftyLens

High-performance Indian & Global fintech terminal built with **FastAPI**, **yfinance**, and **Tailwind CSS**.

## Key Features
- **Live NIFTY 50 & Stock Explorer:** Smooth Canvas line chart and LightweightCharts Candlestick view with automatic OHLC fallback.
- **Dynamic Backend Autocomplete:** Real-time `/api/stocks/suggest` ticker lookup.
- **Watchlist & Portfolio:** Live P&L tracking, CSV export, and `localStorage` persistence.
- **NiftyLens Edge & Phase 2 Intelligence:**
  - *Why Did My Stock Move?* ? Instant macro, flow & sector causal breakdown.
  - *Time Machine ? Regret Tracker* ? Missed profit / saved loss & discipline score.
  - Macro-Domino simulator, Sector X-Ray, and Panic/FOMO meter.

## Local Setup
1. Backend: `cd services/api && uvicorn app.main:app --reload`
2. Frontend: Open `apps/web/niftylens.html` with Live Server.
