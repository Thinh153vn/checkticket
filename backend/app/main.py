from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import campaigns, health, prices, settings as settings_api
from app.core.scheduler import start_scheduler, stop_scheduler
from app.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


app = FastAPI(title="Flight Hunter API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(campaigns.router)
app.include_router(prices.router)
app.include_router(health.router)
app.include_router(settings_api.router)


@app.get("/health")
async def healthcheck() -> dict:
    return {"status": "ok"}
