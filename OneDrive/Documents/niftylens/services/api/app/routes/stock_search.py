import csv
import io
import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict

import httpx
import yfinance as yf
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/stocks", tags=["Stock Search"])

EXCHANGE_SUFFIX = {
    "NSE": ".NS",
    "BSE": ".BO",
    "NASDAQ": "",
    "NYSE": "",
    "London Stock Exchange": ".L",
    "Tokyo Stock Exchange": ".T",
    "Hong Kong Stock Exchange": ".HK",
    "Korea Exchange": ".KS",
    "Xetra": ".DE",
    "Euronext Paris": ".PA",
    "SIX Swiss Exchange": ".SW",
    "Euronext Amsterdam": ".AS",
    "Toronto Stock Exchange": ".TO",
    "Australian Securities Exchange": ".AX",
    "Taiwan Stock Exchange": ".TW",
    "Singapore Exchange": ".SI",
}

ALL_COMPANIES: List[Dict[str, str]] = []
CSV_PATH = Path(__file__).resolve().parent.parent / "stock_market_companies_india_global.csv"
NSE_LIST_URL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"


def load_csv_companies() -> List[Dict[str, str]]:
    if not CSV_PATH.exists():
        return []
    loaded = []
    with open(CSV_PATH, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = (row.get("company_name") or "").strip()
            raw_sym = (row.get("ticker_symbol") or "").strip().upper()
            country = (row.get("country") or "India").strip()
            exchange = (row.get("exchange") or "NSE").strip()
            sector = (row.get("sector") or "N/A").strip()
            if not raw_sym or not name:
                continue
            suffix = EXCHANGE_SUFFIX.get(exchange, "")
            yf_sym = raw_sym if raw_sym.endswith((".NS", ".BO", ".L", ".T", ".HK", ".KS", ".DE", ".PA", ".SW", ".AS", ".TO", ".AX", ".TW", ".SI")) else f"{raw_sym}{suffix}"
            loaded.append({
                "symbol": yf_sym,
                "raw_symbol": raw_sym,
                "name": name,
                "country": country,
                "exchange": exchange,
                "sector": sector,
            })
    return loaded


async def ensure_all_companies_loaded() -> List[Dict[str, str]]:
    global ALL_COMPANIES
    if ALL_COMPANIES:
        return ALL_COMPANIES

    # 1. Load user's India + Global CSV first (priority)
    csv_items = load_csv_companies()
    seen = {c["symbol"] for c in csv_items}
    combined = list(csv_items)

    # 2. Also append full NSE equity master list so all Indian NSE stocks are covered
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "text/csv,*/*",
    }
    try:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            res = await client.get(NSE_LIST_URL, headers=headers)
            if res.status_code == 200 and "SYMBOL" in res.text:
                reader = csv.DictReader(io.StringIO(res.text))
                for row in reader:
                    sym = (row.get("SYMBOL") or "").strip().upper()
                    name = (row.get("NAME OF COMPANY") or "").strip()
                    series = (row.get(" SERIES") or row.get("SERIES") or "EQ").strip()
                    yf_sym = f"{sym}.NS"
                    if sym and name and series in ("EQ", "BE", "BZ", "") and yf_sym not in seen:
                        seen.add(yf_sym)
                        combined.append({
                            "symbol": yf_sym,
                            "raw_symbol": sym,
                            "name": name,
                            "country": "India",
                            "exchange": "NSE",
                            "sector": "N/A",
                        })
    except Exception:
        pass

    ALL_COMPANIES = combined
    return ALL_COMPANIES


def safe_num(val, digits=2):
    try:
        if val is None or (isinstance(val, float) and math.isnan(val)):
            return None
        return round(float(val), digits)
    except Exception:
        return None


@router.get("/all")
async def get_all_companies(
    q: str = Query("", description="Filter by name, symbol, country or sector"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    companies = await ensure_all_companies_loaded()
    query = q.strip().lower()
    if query:
        filtered = [
            c for c in companies
            if query in c["raw_symbol"].lower()
            or query in c["name"].lower()
            or query in c["country"].lower()
            or query in c["sector"].lower()
        ]
    else:
        filtered = companies

    return {
        "total": len(filtered),
        "all_loaded": len(companies),
        "offset": offset,
        "limit": limit,
        "results": filtered[offset : offset + limit],
    }


@router.get("/suggest")
async def suggest_stocks(q: str = Query(..., min_length=1)):
    query = q.strip().lower()
    companies = await ensure_all_companies_loaded()

    if companies:
        starts = [c for c in companies if c["raw_symbol"].lower().startswith(query) or c["name"].lower().startswith(query)]
        contains = [c for c in companies if query in c["raw_symbol"].lower() or query in c["name"].lower() or query in c["sector"].lower()]
        seen = set()
        results = []
        for item in starts + contains:
            if item["symbol"] not in seen:
                seen.add(item["symbol"])
                results.append(item)
            if len(results) >= 15:
                break
        if results:
            return {"query": q, "source": "csv_and_nse_master", "results": results}

    # Fallback to Yahoo search
    url = "https://query2.finance.yahoo.com/v1/finance/search"
    params = {"q": q.strip(), "quotesCount": 12, "newsCount": 0}
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            res = await client.get(url, params=params, headers=headers)
            if res.status_code == 200:
                quotes = res.json().get("quotes", [])
                results = [
                    {
                        "symbol": item["symbol"],
                        "raw_symbol": item["symbol"].split(".")[0],
                        "name": item.get("longname") or item.get("shortname") or item["symbol"],
                        "exchange": item.get("exchange", ""),
                        "country": "",
                        "sector": "",
                    }
                    for item in quotes
                ]
                return {"query": q, "source": "yahoo_search", "results": results[:12]}
    except Exception:
        pass

    return {"query": q, "source": "none", "results": []}


def fetch_history_for_period(ticker: yf.Ticker, period: str):
    now = datetime.now()
    if period == "1d":
        hist = ticker.history(period="1d", interval="5m")
        fmt = "%H:%M"
        if hist is None or hist.empty:
            hist = ticker.history(period="5d", interval="15m")
            if hist is not None and not hist.empty:
                last_day = hist.index[-1].date()
                hist = hist[hist.index.date == last_day]
    elif period == "1wk":
        start = (now - timedelta(days=10)).strftime("%Y-%m-%d")
        hist = ticker.history(start=start, interval="30m")
        fmt = "%d %b %H:%M"
    elif period == "1mo":
        start = (now - timedelta(days=32)).strftime("%Y-%m-%d")
        hist = ticker.history(start=start, interval="1d")
        fmt = "%d %b"
    elif period == "6mo":
        start = (now - timedelta(days=185)).strftime("%Y-%m-%d")
        hist = ticker.history(start=start, interval="1d")
        fmt = "%d %b"
    elif period == "1y":
        start = (now - timedelta(days=366)).strftime("%Y-%m-%d")
        hist = ticker.history(start=start, interval="1d")
        fmt = "%b %y"
    else:  # 5y
        start = (now - timedelta(days=365 * 5 + 5)).strftime("%Y-%m-%d")
        hist = ticker.history(start=start, interval="1wk")
        fmt = "%b %y"

    labels, prices = [], []
    if hist is not None and not hist.empty:
        for dt, row in hist.iterrows():
            val = float(row["Close"])
            if not math.isnan(val):
                labels.append(dt.strftime(fmt))
                prices.append(round(val, 2))
    return labels, prices


@router.get("/search")
async def search_stock(
    symbol: str = Query(..., min_length=1),
    period: str = Query("6mo", pattern="^(1d|1wk|1mo|6mo|1y|5y)$"),
):
    raw = symbol.strip().upper()
    companies = await ensure_all_companies_loaded()

    # Match against CSV + NSE master list
    matched_meta = next(
        (c for c in companies if c["symbol"].upper() == raw or c["raw_symbol"].upper() == raw),
        None,
    )
    if not matched_meta and companies:
        matched_meta = next(
            (c for c in companies if raw.lower() in c["name"].lower()),
            None,
        )

    if matched_meta:
        ticker_sym = matched_meta["symbol"]
    elif "." in raw:
        ticker_sym = raw
    else:
        ticker_sym = f"{raw}.NS"

    try:
        ticker = yf.Ticker(ticker_sym)
        info = ticker.info or {}

        # If .NS has no data, try bare symbol (US stock) then .BO
        if not info.get("currentPrice") and not info.get("regularMarketPrice") and ticker_sym.endswith(".NS"):
            for alt in [raw, f"{raw}.BO"]:
                alt_info = yf.Ticker(alt).info or {}
                if alt_info.get("currentPrice") or alt_info.get("regularMarketPrice"):
                    ticker_sym = alt
                    ticker = yf.Ticker(ticker_sym)
                    info = alt_info
                    break

        price = info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose")
        if price is None:
            raise HTTPException(status_code=404, detail=f"'{raw}' not found. Select a company from the dropdown.")

        prev_close = info.get("previousClose") or price
        change = price - prev_close
        change_pct = (change / prev_close * 100) if prev_close else 0

        chart_labels, chart_prices = fetch_history_for_period(ticker, period)
        chart_ohlc = []
        try:
            _df_ohlc = yf.Ticker(ticker_sym).history(period=period, interval="5m" if period == "1d" else ("15m" if period == "1wk" else "1d"))
            if _df_ohlc is not None and not _df_ohlc.empty:
                for _idx, _row in _df_ohlc.iterrows():
                    chart_ohlc.append({
                        "time": (_idx.strftime("%Y-%m-%d") if period not in ("1d", "1wk") else int(_idx.timestamp())),
                        "open": round(float(_row["Open"]), 2),
                        "high": round(float(_row["High"]), 2),
                        "low": round(float(_row["Low"]), 2),
                        "close": round(float(_row["Close"]), 2),
                        "volume": int(_row["Volume"]) if "Volume" in _row and _row["Volume"] == _row["Volume"] else 0,
                    })
        except Exception:
            chart_ohlc = []

        period_change = None
        period_change_pct = None
        if len(chart_prices) >= 2:
            start_p, end_p = chart_prices[0], chart_prices[-1]
            period_change = safe_num(end_p - start_p)
            period_change_pct = safe_num(((end_p - start_p) / start_p) * 100) if start_p else 0

        mcap_raw = info.get("marketCap")
        mcap_cr = round(mcap_raw / 1e7, 2) if mcap_raw else None
        roe_raw = info.get("returnOnEquity")
        div_raw = info.get("dividendYield")

        return {
            "symbol": ticker_sym,
            "name": info.get("longName") or info.get("shortName") or (matched_meta["name"] if matched_meta else raw),
            "sector": info.get("sector") or (matched_meta["sector"] if matched_meta else "N/A"),
            "industry": info.get("industry") or (matched_meta["country"] if matched_meta else "N/A"),
            "exchange": matched_meta["exchange"] if matched_meta else ("NSE" if ticker_sym.endswith(".NS") else "GLOBAL"),
            "currency": (info.get("currency") or ("INR" if ticker_sym.endswith((".NS", ".BO")) else "USD")).upper(),
            "price": safe_num(price),
            "prev_close": safe_num(prev_close),
            "change": safe_num(change),
            "change_pct": safe_num(change_pct),
            "period": period,
            "period_change": period_change,
            "period_change_pct": period_change_pct,
            "points": len(chart_prices),
            "week_52_high": safe_num(info.get("fiftyTwoWeekHigh")),
            "week_52_low": safe_num(info.get("fiftyTwoWeekLow")),
            "market_cap_cr": mcap_cr,
            "pe_ratio": safe_num(info.get("trailingPE")),
            "pb_ratio": safe_num(info.get("priceToBook")),
            "eps": safe_num(info.get("trailingEps")),
            "roe_pct": safe_num(roe_raw * 100) if roe_raw is not None else None,
            "dividend_yield_pct": safe_num(div_raw * 100) if div_raw is not None else None,
            "website": info.get("website") or "",
            "summary": (info.get("longBusinessSummary") or "Business summary not available.")[:550] + ("..." if len(info.get("longBusinessSummary") or "") > 550 else ""),
            "chart": {"labels": chart_labels, "prices": chart_prices, "ohlc": chart_ohlc},
            "chart": {"labels": chart_labels, "prices": chart_prices},
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching data for {raw}: {str(e)}")
