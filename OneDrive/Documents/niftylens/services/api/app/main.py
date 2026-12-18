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
