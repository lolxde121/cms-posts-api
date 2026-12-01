"""
api_metrics/main.py - API de Métricas y Analítica
Puerto por defecto: 8003
Arranca con: uvicorn api_metrics.main:app --port 8003 --reload
"""
import asyncio
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from shared.database import engine, Base
from shared.errors import register_error_handlers
from api_metrics.routers import track, reports

load_dotenv()

CORS_ORIGINS = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"
).split(",")


@asynccontextmanager
async def lifespan(app: FastAPI):
    from shared import models
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Metrics API — Analítica",
    description=(
        "**API 3 de 3** | Puerto 8003\n\n"
        "Tracking de visitas (público) y reportes de métricas (autenticado)."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # tracking es público
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

@app.middleware("http")
async def timeout_middleware(request: Request, call_next):
    try:
        return await asyncio.wait_for(call_next(request), timeout=5.0)
    except asyncio.TimeoutError:
        return JSONResponse(504, {"error": {"code": "TIMEOUT", "message": "Tiempo de espera agotado"}})

register_error_handlers(app)

app.include_router(track.router)
app.include_router(reports.router)


@app.get("/health", tags=["Sistema"])
def health():
    return {"status": "ok", "api": "metrics", "puerto": 8003}
