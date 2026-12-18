import xml.etree.ElementTree as ET
from typing import List, Dict, Any
from fastapi import APIRouter
import httpx
from app.services.ai_scorer import analyze_headline

router = APIRouter(prefix="/api/news", tags=["News"])

RSS_FEEDS = [
    "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    "https://www.moneycontrol.com/rss/marketreports.xml",
]

FALLBACK_NEWS = [
    {
        "title": "Nifty 50 rallies on strong Banking and IT buying ahead of weekly expiry",
        "link": "#",
        "published": "Just now",
        "source": "NiftyLens Feed",
        "summary": "Benchmark indices gained sharply led by HDFC Bank, ICICI Bank, and Infosys amid positive global cues."
    },
    {
        "title": "RBI keeps repo rate steady, signals strong domestic GDP growth",
        "link": "#",
        "published": "15 mins ago",
        "source": "NiftyLens Feed",
        "summary": "Central bank maintains a cautious yet growth-supportive stance as inflation stays within comfort band."
    },
    {
        "title": "Tata Motors EV sales surge 22% YoY, analysts upgrade target price",
        "link": "#",
        "published": "32 mins ago",
        "source": "NiftyLens Feed",
        "summary": "Strong urban demand and new model launches boost quarterly auto volume outlook."
    },
    {
        "title": "Crude oil spike raises short-term risk for Energy and Aviation stocks",
        "link": "#",
        "published": "1 hour ago",
        "source": "NiftyLens Feed",
        "summary": "Rising Brent crude prices could pressure margins if supply concerns continue this week."
    },
    {
        "title": "TCS wins major cloud transformation order from European bank",
        "link": "#",
        "published": "2 hours ago",
        "source": "NiftyLens Feed",
        "summary": "Multi-year deal strengthens IT sector revenue visibility for upcoming quarters."
    }
]


async def fetch_rss_items() -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as client:
        for url in RSS_FEEDS:
            try:
                res = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
                if res.status_code != 200:
                    continue
                root = ET.fromstring(res.text)
                for item in root.findall(".//item")[:8]:
                    title = (item.findtext("title") or "").strip()
                    link = (item.findtext("link") or "#").strip()
                    pub = (item.findtext("pubDate") or "Today").strip()
                    desc = (item.findtext("description") or "").strip()
                    if title:
                        items.append({
                            "title": title,
                            "link": link,
                            "published": pub[:22],
                            "source": "ET / Moneycontrol",
                            "summary": desc
                        })
            except Exception:
                continue
    return items[:12]


@router.get("")
async def get_news_sentiment():
    raw_items = await fetch_rss_items()
    used_source = "live_rss"
    if not raw_items:
        raw_items = FALLBACK_NEWS
        used_source = "fallback_sample"

    enriched = []
    sector_totals: Dict[str, List[int]] = {}

    for item in raw_items:
        analysis = analyze_headline(item["title"], item.get("summary", ""))
        entry = {
            "title": item["title"],
            "link": item["link"],
            "published": item["published"],
            "source": item["source"],
            **analysis
        }
        enriched.append(entry)
        sector_totals.setdefault(analysis["sector"], []).append(analysis["score"])

    sector_impact = [
        {"sector": sec, "avg_score": round(sum(vals) / len(vals), 1), "count": len(vals)}
        for sec, vals in sorted(sector_totals.items())
    ]

    overall_score = round(sum(x["score"] for x in enriched) / len(enriched), 1) if enriched else 5.0

    return {
        "mode": used_source,
        "scorer": "rule_based_local",
        "overall_score": overall_score,
        "sector_impact": sector_impact,
        "articles": enriched
    }
