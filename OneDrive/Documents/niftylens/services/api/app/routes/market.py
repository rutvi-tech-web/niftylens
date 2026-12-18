import asyncio
import random
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter(tags=["Market"])


@router.websocket("/ws/market")
async def market_ws(websocket: WebSocket):
    await websocket.accept()
    nifty = 24500.0
    banknifty = 52300.0
    try:
        while True:
            nifty = round(nifty + random.uniform(-8.5, 8.5), 2)
            banknifty = round(banknifty + random.uniform(-22.0, 22.0), 2)
            await websocket.send_json({
                "NIFTY50": nifty,
                "BANKNIFTY": banknifty,
                "source": "mock_stream"
            })
            await asyncio.sleep(1.5)
    except WebSocketDisconnect:
        print("Client disconnected from /ws/market")
