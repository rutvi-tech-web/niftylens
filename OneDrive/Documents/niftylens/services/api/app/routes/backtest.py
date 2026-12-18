import math
from datetime import datetime, timedelta
from typing import List, Dict, Any

import pandas as pd
import yfinance as yf
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.routes.stock_search import ensure_all_companies_loaded

router = APIRouter(prefix="/api/backtest", tags=["Backtester"])


class BacktestRequest(BaseModel):
    symbol: str = Field(..., min_length=1)
    strategy: str = Field("ema_cross", pattern="^(ema_cross|rsi)$")
    period: str = Field("1y", pattern="^(6mo|1y|2y|5y)$")
    capital: float = Field(100000.0, gt=0)
    fast_ema: int = Field(9, ge=2, le=100)
    slow_ema: int = Field(21, ge=5, le=200)
    rsi_period: int = Field(14, ge=2, le=50)
    rsi_buy: float = Field(30.0, ge=5, le=60)
    rsi_sell: float = Field(70.0, ge=40, le=95)
    stop_loss_pct: float = Field(0.0, ge=0.0, le=50.0)
    target_pct: float = Field(0.0, ge=0.0, le=200.0)
    slippage_pct: float = Field(0.0, ge=0.0, le=5.0)


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, float("nan"))
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50)


def safe_round(val: float, digits: int = 2) -> float:
    try:
        if val is None or math.isnan(val) or math.isinf(val):
            return 0.0
        return round(float(val), digits)
    except Exception:
        return 0.0


@router.post("/run")
async def run_backtest(req: BacktestRequest):
    raw = req.symbol.strip()
    raw_up = raw.upper()
    raw_low = raw.lower()

    companies = await ensure_all_companies_loaded()
    matched = next(
        (c for c in companies if c["symbol"].upper() == raw_up or c["raw_symbol"].upper() == raw_up),
        None,
    )
    if not matched:
        matched = next(
            (c for c in companies if raw_low in c["name"].lower()),
            None,
        )

    ticker_sym = matched["symbol"] if matched else raw_up

    days_map = {"6mo": 185, "1y": 370, "2y": 735, "5y": 1830}
    start_date = (datetime.now() - timedelta(days=days_map[req.period])).strftime("%Y-%m-%d")

    try:
        df = yf.Ticker(ticker_sym).history(start=start_date, interval="1d")
        if (df is None or df.empty) and "." not in ticker_sym:
            for alt in [f"{ticker_sym}.NS", f"{ticker_sym}.BO"]:
                df = yf.Ticker(alt).history(start=start_date, interval="1d")
                if df is not None and not df.empty:
                    ticker_sym = alt
                    break

        if df is None or df.empty or len(df) < 30:
            raise HTTPException(status_code=404, detail=f"Not enough historical data for '{raw}'. Please select a company from the dropdown.")

        df = df[["Close"]].dropna().copy()
        df.index = df.index.tz_localize(None)

        try:
            info = yf.Ticker(ticker_sym).info or {}
            currency = (info.get("currency") or ("INR" if ticker_sym.endswith((".NS", ".BO")) else "USD")).upper()
        except Exception:
            currency = "INR" if ticker_sym.endswith((".NS", ".BO")) else "USD"

        if req.strategy == "ema_cross":
            if req.fast_ema >= req.slow_ema:
                raise HTTPException(status_code=400, detail="Fast EMA must be smaller than Slow EMA.")
            df["fast"] = df["Close"].ewm(span=req.fast_ema, adjust=False).mean()
            df["slow"] = df["Close"].ewm(span=req.slow_ema, adjust=False).mean()
            df["signal"] = 0
            df.loc[df["fast"] > df["slow"], "signal"] = 1
        else:
            df["rsi"] = compute_rsi(df["Close"], req.rsi_period)
            sig = []
            in_pos = False
            for r in df["rsi"]:
                if not in_pos and r < req.rsi_buy:
                    in_pos = True
                elif in_pos and r > req.rsi_sell:
                    in_pos = False
                sig.append(1 if in_pos else 0)
            df["signal"] = sig

        cash = float(req.capital)
        shares = 0.0
        entry_price = 0.0
        entry_date = ""
        fee_rate = float(req.slippage_pct) / 100.0
        sl_rate = float(req.stop_loss_pct) / 100.0
        tp_rate = float(req.target_pct) / 100.0
        trades: List[Dict[str, Any]] = []
        equity_curve: List[float] = []
        bh_shares = float(req.capital) / float(df["Close"].iloc[0])
        bh_curve: List[float] = []
        labels: List[str] = []

        for dt, row in df.iterrows():
            price = float(row["Close"])
            s = int(row["signal"])
            date_str = dt.strftime("%Y-%m-%d")

            exit_reason = None
            if shares > 0.0:
                move_pct = (price - entry_price) / entry_price
                if sl_rate > 0 and move_pct <= -sl_rate:
                    exit_reason = "Stop-Loss"
                elif tp_rate > 0 and move_pct >= tp_rate:
                    exit_reason = "Target"
                elif s == 0:
                    exit_reason = "Signal"

            if s == 1 and shares == 0.0:
                eff_entry = price * (1.0 + fee_rate)
                shares = cash / eff_entry
                cash = 0.0
                entry_price = eff_entry
                entry_date = date_str
            elif exit_reason and shares > 0.0:
                eff_exit = price * (1.0 - fee_rate)
                cash = shares * eff_exit
                pnl = (eff_exit - entry_price) * shares
                pnl_pct = ((eff_exit - entry_price) / entry_price) * 100
                trades.append({
                    "entry_date": entry_date,
                    "exit_date": date_str,
                    "entry_price": safe_round(entry_price),
                    "exit_price": safe_round(eff_exit),
                    "pnl": safe_round(pnl),
                    "pnl_pct": safe_round(pnl_pct),
                    "reason": exit_reason,
                })
                shares = 0.0

            equity = cash + (shares * price)
            equity_curve.append(safe_round(equity))
            bh_curve.append(safe_round(bh_shares * price))
            labels.append(dt.strftime("%d %b %y"))

        final_price = float(df["Close"].iloc[-1])
        final_equity = cash + (shares * final_price)
        if shares > 0.0:
            pnl = (final_price - entry_price) * shares
            pnl_pct = ((final_price - entry_price) / entry_price) * 100
            trades.append({
                "entry_date": entry_date,
                "exit_date": df.index[-1].strftime("%Y-%m-%d") + " (Open)",
                "entry_price": safe_round(entry_price),
                "exit_price": safe_round(final_price),
                "pnl": safe_round(pnl),
                "pnl_pct": safe_round(pnl_pct),
                "reason": "Open",
            })

        total_return_pct = ((final_equity - req.capital) / req.capital) * 100
        bh_return_pct = ((bh_curve[-1] - req.capital) / req.capital) * 100

        wins = [t for t in trades if t["pnl"] > 0]
        win_rate = (len(wins) / len(trades) * 100) if trades else 0.0

        eq_series = pd.Series(equity_curve)
        rolling_max = eq_series.cummax()
        drawdown = (eq_series - rolling_max) / rolling_max * 100
        max_drawdown = float(drawdown.min()) if not drawdown.empty else 0.0

        return {
            "symbol": ticker_sym,
            "currency": currency,
            "strategy": req.strategy,
            "period": req.period,
            "initial_capital": safe_round(req.capital),
            "final_capital": safe_round(final_equity),
            "total_return_pct": safe_round(total_return_pct),
            "buy_hold_return_pct": safe_round(bh_return_pct),
            "total_trades": len(trades),
            "win_rate_pct": safe_round(win_rate),
            "max_drawdown_pct": safe_round(max_drawdown),
            "equity_curve": {
                "labels": labels,
                "strategy": equity_curve,
                "buy_hold": bh_curve,
            },
            "trades": list(reversed(trades))[:50],
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
