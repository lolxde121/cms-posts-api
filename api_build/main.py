"""
api_build/main.py - API de Construcción del Sitio Estático
Puerto por defecto: 8002
Arranca con: uvicorn api_build.main:app --port 8002 --reload
"""
import asyncio
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from shared.database import engine, Base, SessionLocal
from shared.errors import register_error_handlers
from api_build.routers import public_content, rebuild, deploy
from api_build.services.static_generator import generate_static_site, OUTPUT_DIR

load_dotenv()

CORS_ORIGINS = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"
).split(",")


@asynccontextmanager
async def lifespan(app: FastAPI):
    from shared import models
    from shared.landing_defaults import ensure_landing_columns
    Base.metadata.create_all(bind=engine)
    ensure_landing_columns(engine)
    db = SessionLocal()
    try:
        generate_static_site(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="Build API — Sitio Estático",
    description=(
        "**API 2 de 3** | Puerto 8002\n\n"
        "Endpoints públicos para generadores de sitios estáticos + rebuild + historial de builds."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # Build API es pública — consume el SSG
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

app.include_router(public_content.router)
app.include_router(rebuild.router)
app.include_router(deploy.router)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/site", StaticFiles(directory=str(OUTPUT_DIR), html=True), name="static_site")


@app.get("/health", tags=["Sistema"])
def health():
    return {"status": "ok", "api": "build", "puerto": 8002}
