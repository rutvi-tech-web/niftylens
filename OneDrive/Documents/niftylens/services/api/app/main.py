from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.routes import health, market, news, screener, options, stock_search

app = FastAPI(title=settings.APP_NAME)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(market.router)
app.include_router(news.router)
app.include_router(screener.router)
app.include_router(options.router)
app.include_router(stock_search.router)


@app.get("/")
async def root():
    return {"message": f"Welcome to {settings.APP_NAME}. Visit /docs for Swagger UI."}

from app.routes import backtest
app.include_router(backtest.router)


# --- Dynamic Backend Autocomplete Endpoint ---
import csv as _csv
from pathlib import Path as _Path

_SUGGEST_CACHE = []

def _load_suggest_cache():
    global _SUGGEST_CACHE
    if _SUGGEST_CACHE:
        return _SUGGEST_CACHE
    # Search common locations for the CSV file
    candidates = [
        _Path("stock_market_companies_india_global.csv"),
        _Path("services/api/stock_market_companies_india_global.csv"),
        _Path(__file__).resolve().parent.parent / "stock_market_companies_india_global.csv",
        _Path(__file__).resolve().parent.parent.parent.parent / "stock_market_companies_india_global.csv",
    ]
    for csv_path in candidates:
        if csv_path.exists():
            try:
                with open(csv_path, newline="", encoding="utf-8", errors="ignore") as f:
                    reader = _csv.DictReader(f)
                    for row in reader:
                        sym = (row.get("symbol") or row.get("Symbol") or row.get("ticker") or row.get("Ticker") or "").strip()
                        name = (row.get("name") or row.get("Name") or row.get("company") or row.get("Company") or sym).strip()
                        exch = (row.get("exchange") or row.get("Exchange") or "").strip()
                        if sym:
                            _SUGGEST_CACHE.append({"symbol": sym, "name": name, "exchange": exch})
                if _SUGGEST_CACHE:
                    return _SUGGEST_CACHE
            except Exception:
                pass
    # Fallback master list if CSV isn't found
    _SUGGEST_CACHE = [
        {"symbol": "RELIANCE.NS", "name": "Reliance Industries Ltd", "exchange": "NSE"},
        {"symbol": "TCS.NS", "name": "Tata Consultancy Services", "exchange": "NSE"},
        {"symbol": "HDFCBANK.NS", "name": "HDFC Bank Ltd", "exchange": "NSE"},
        {"symbol": "INFY.NS", "name": "Infosys Ltd", "exchange": "NSE"},
        {"symbol": "ICICIBANK.NS", "name": "ICICI Bank Ltd", "exchange": "NSE"},
        {"symbol": "SBIN.NS", "name": "State Bank of India", "exchange": "NSE"},
        {"symbol": "BHARTIARTL.NS", "name": "Bharti Airtel Ltd", "exchange": "NSE"},
        {"symbol": "ITC.NS", "name": "ITC Ltd", "exchange": "NSE"},
        {"symbol": "LT.NS", "name": "Larsen & Toubro Ltd", "exchange": "NSE"},
        {"symbol": "KOTAKBANK.NS", "name": "Kotak Mahindra Bank", "exchange": "NSE"},
        {"symbol": "AXISBANK.NS", "name": "Axis Bank Ltd", "exchange": "NSE"},
        {"symbol": "TATAMOTORS.NS", "name": "Tata Motors Ltd", "exchange": "NSE"},
        {"symbol": "WIPRO.NS", "name": "Wipro Ltd", "exchange": "NSE"},
        {"symbol": "HCLTECH.NS", "name": "HCL Technologies Ltd", "exchange": "NSE"},
        {"symbol": "ADANIENT.NS", "name": "Adani Enterprises Ltd", "exchange": "NSE"},
        {"symbol": "ADANIPORTS.NS", "name": "Adani Ports & SEZ", "exchange": "NSE"},
        {"symbol": "MARUTI.NS", "name": "Maruti Suzuki India", "exchange": "NSE"},
        {"symbol": "SUNPHARMA.NS", "name": "Sun Pharma Industries", "exchange": "NSE"},
        {"symbol": "BAJFINANCE.NS", "name": "Bajaj Finance Ltd", "exchange": "NSE"},
        {"symbol": "ASIANPAINT.NS", "name": "Asian Paints Ltd", "exchange": "NSE"},
        {"symbol": "TITAN.NS", "name": "Titan Company Ltd", "exchange": "NSE"},
        {"symbol": "AAPL", "name": "Apple Inc.", "exchange": "NASDAQ"},
        {"symbol": "MSFT", "name": "Microsoft Corporation", "exchange": "NASDAQ"},
        {"symbol": "GOOGL", "name": "Alphabet Inc.", "exchange": "NASDAQ"},
        {"symbol": "NVDA", "name": "NVIDIA Corporation", "exchange": "NASDAQ"},
        {"symbol": "TSLA", "name": "Tesla Inc.", "exchange": "NASDAQ"},
    ]
    return _SUGGEST_CACHE

@app.get("/api/stocks/suggest")
def suggest_stocks(q: str = "", limit: int = 8):
    query = q.strip().lower()
    items = _load_suggest_cache()
    if not query:
        return {"query": q, "results": items[:limit]}
    starts = [x for x in items if x["symbol"].lower().startswith(query) or x["name"].lower().startswith(query)]
    contains = [x for x in items if x not in starts and (query in x["symbol"].lower() or query in x["name"].lower())]
    return {"query": q, "results": (starts + contains)[:limit]}


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "NiftyLens API"}
