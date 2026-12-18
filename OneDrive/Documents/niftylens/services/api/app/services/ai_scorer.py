import re
from typing import Dict, Any

BULLISH_WORDS = {
    "surge", "rally", "gain", "jump", "soar", "bullish", "profit", "beat",
    "record", "high", "upgrade", "buy", "strong", "growth", "boom", "dividend",
    "expansion", "order", "win", "rise", "up", "positive", "recovery", "outperform"
}

BEARISH_WORDS = {
    "fall", "drop", "plunge", "crash", "bearish", "loss", "miss", "low",
    "downgrade", "sell", "weak", "decline", "slump", "cut", "penalty", "fine",
    "down", "negative", "fear", "risk", "inflation", "default", "warning", "debt"
}

SECTOR_KEYWORDS = {
    "Banking": ["bank", "rbi", "hdfc", "icici", "sbi", "kotak", "axis", "nbfc", "loan", "repo", "rate"],
    "IT": ["tcs", "infosys", "wipro", "hcl", "tech mahindra", "it ", "ai ", "software", "nasdaq"],
    "Auto": ["tata motors", "maruti", "mahindra", "bajaj", "hero", "auto", "ev ", "car", "sales"],
    "Pharma": ["pharma", "cipla", "sun pharma", "dr reddy", "lupin", "fda", "drug", "health"],
    "Energy": ["reliance", "ongc", "ntpc", "power", "coal", "oil", "crude", "solar", "energy", "adani"],
    "FMCG": ["itc", "hul", "nestle", "britannia", "fmcg", "consumer", "rural"],
    "Metals": ["tata steel", "hindalco", "jsw", "vedanta", "metal", "steel", "gold", "silver"]
}


def analyze_headline(title: str, summary: str = "") -> Dict[str, Any]:
    text = f"{title} {summary}".lower()
    words = re.findall(r"[a-z]+", text)

    bull_hits = sum(1 for w in words if w in BULLISH_WORDS)
    bear_hits = sum(1 for w in words if w in BEARISH_WORDS)

    # Base score 5 (Neutral), scale between 1 and 10
    raw_score = 5 + (bull_hits * 1.5) - (bear_hits * 1.5)
    score = max(1, min(10, round(raw_score)))

    if score >= 7:
        sentiment = "Bullish"
    elif score <= 4:
        sentiment = "Bearish"
    else:
        sentiment = "Neutral"

    detected_sector = "Market"
    for sector, kws in SECTOR_KEYWORDS.items():
        if any(kw in text for kw in kws):
            detected_sector = sector
            break

    clean_summary = re.sub(r"<[^>]+>", "", summary).strip()
    if not clean_summary:
        clean_summary = f"Market impact rated {sentiment} ({score}/10) for {detected_sector} sector based on headline momentum."

    return {
        "score": score,
        "sentiment": sentiment,
        "sector": detected_sector,
        "summary": clean_summary[:220] + ("..." if len(clean_summary) > 220 else "")
    }
