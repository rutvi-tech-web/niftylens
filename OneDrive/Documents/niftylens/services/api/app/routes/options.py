import random
from typing import List, Dict, Any
from fastapi import APIRouter, Query

router = APIRouter(prefix="/api/options", tags=["Options Chain"])


def calculate_max_pain(strikes: List[Dict[str, Any]]) -> int:
    min_pain = float("inf")
    max_pain_strike = strikes[len(strikes) // 2]["strike"]

    for target in strikes:
        expiry_price = target["strike"]
        total_pain = 0
        for row in strikes:
            strike = row["strike"]
            # Call buyers profit if expiry > strike
            if expiry_price > strike:
                total_pain += (expiry_price - strike) * row["call_oi"]
            # Put buyers profit if expiry < strike
            if expiry_price < strike:
                total_pain += (strike - expiry_price) * row["put_oi"]
        if total_pain < min_pain:
            min_pain = total_pain
            max_pain_strike = expiry_price

    return max_pain_strike


@router.get("/chain")
async def get_option_chain(symbol: str = Query("NIFTY", pattern="^(NIFTY|BANKNIFTY)$")):
    if symbol == "NIFTY":
        spot = 25660.25
        step = 50
        atm = round(spot / step) * step
    else:
        spot = 63579.75
        step = 100
        atm = round(spot / step) * step

    chain = []
    total_call_oi = 0
    total_put_oi = 0

    # Generate 11 strikes centered around ATM (5 below, ATM, 5 above)
    for i in range(-5, 6):
        strike = atm + (i * step)
        dist = abs(i)

        # Higher OI near ATM and round numbers
        call_oi = int(max(15000, (120000 - dist * 14000) * random.uniform(0.8, 1.3)))
        put_oi = int(max(15000, (130000 - dist * 13000) * random.uniform(0.8, 1.3)))

        if strike > atm:
            call_oi = int(call_oi * 1.25)
        elif strike < atm:
            put_oi = int(put_oi * 1.25)

        call_chg_oi = int(random.uniform(-12000, 28000))
        put_chg_oi = int(random.uniform(-10000, 32000))

        # Approximate option LTP
        call_ltp = round(max(12.0, (spot - strike) + (180 - dist * 22) + random.uniform(-4, 4)), 2)
        put_ltp = round(max(12.0, (strike - spot) + (180 - dist * 22) + random.uniform(-4, 4)), 2)

        total_call_oi += call_oi
        total_put_oi += put_oi

        chain.append({
            "strike": strike,
            "is_atm": strike == atm,
            "call_oi": call_oi,
            "call_chg_oi": call_chg_oi,
            "call_ltp": call_ltp,
            "put_ltp": put_ltp,
            "put_chg_oi": put_chg_oi,
            "put_oi": put_oi,
        })

    pcr = round(total_put_oi / total_call_oi, 2) if total_call_oi else 1.0
    max_pain = calculate_max_pain(chain)

    if pcr >= 1.2:
        signal = "Bullish"
    elif pcr <= 0.8:
        signal = "Bearish"
    else:
        signal = "Neutral"

    return {
        "symbol": symbol,
        "spot": spot,
        "atm": atm,
        "pcr": pcr,
        "signal": signal,
        "max_pain": max_pain,
        "total_call_oi": total_call_oi,
        "total_put_oi": total_put_oi,
        "chain": chain,
        "source": "simulated_chain (ready for broker API)"
    }
