from fastapi import APIRouter

router = APIRouter(prefix="/api/screener", tags=["Market & Screener"])

@router.get("/overview")
async def market_overview():
    return {
        "as_of": "17 Dec 2026 (EOD Snapshot)",
        "indices": [
            {"name": "NIFTY 50", "value": 25660.25, "change_pct": -0.03},
            {"name": "SENSEX", "value": 83586.55, "change_pct": 0.06},
            {"name": "BANK NIFTY", "value": 63579.75, "change_pct": 0.52},
            {"name": "INDIA VIX", "value": 14.16, "change_pct": -2.88},
        ],
        "macro": {
            "brent_crude_usd": 85.93,
            "usd_inr": 92.29,
            "rbi_repo_rate": "6.00%",
        },
        "top_picks": [
            {"symbol": "ICICIBANK", "sector": "Banking", "pe": 21.7, "roe": 15.3, "tag": "Consistent Compounder"},
            {"symbol": "SBIN", "sector": "PSU Bank", "pe": 12.2, "roe": 14.9, "tag": "Value Pick"},
            {"symbol": "LT", "sector": "Infra", "pe": 34.0, "roe": 13.2, "tag": "India Capex Play"},
            {"symbol": "SUNPHARMA", "sector": "Pharma", "pe": 40.1, "roe": 14.7, "tag": "Defensive Leader"},
            {"symbol": "ADANIPORTS", "sector": "Ports", "pe": 32.6, "roe": 15.6, "tag": "Strong Guidance"},
            {"symbol": "TCS", "sector": "IT", "pe": 17.6, "roe": 48.2, "tag": "High ROE / Dip Buy"},
            {"symbol": "TITAN", "sector": "Consumer", "pe": 81.5, "roe": 37.1, "tag": "Brand Moat"},
        ]
    }
