"""
api_cms/main.py - API de Gestión de Contenido (CMS)
Puerto por defecto: 8001
Arranca con: uvicorn api_cms.main:app --port 8001 --reload
"""
import asyncio
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from shared.database import engine, Base
from shared.errors import register_error_handlers
from api_cms.routers import auth, posts, authors, categories, integrations

load_dotenv()

CORS_ORIGINS = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"
).split(",")


def _init_usuarios():
    from shared.database import SessionLocal
    from shared.models import User, RolEnum
    from shared.auth import hash_password
    db = SessionLocal()
    try:
        for email, rol in [("admin@test.com", RolEnum.ADMIN), ("editor@test.com", RolEnum.EDITOR)]:
            if not db.query(User).filter(User.email == email).first():
                db.add(User(email=email, password_hash=hash_password("Test1234!"), rol=rol))
                print(f"  ✅ Usuario creado: {email}")
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    from shared import models
    from shared.landing_defaults import ensure_landing_columns
    Base.metadata.create_all(bind=engine)
    ensure_landing_columns(engine)
    _init_usuarios()
    yield


app = FastAPI(
    title="CMS API — Gestión de Contenido",
    description=(
        "**API 1 de 3** | Puerto 8001\n\n"
        "Gestiona posts, autores, categorías e integraciones. Requiere JWT.\n"
    ),
    version="2.0.0",
    lifespan=lifespan,
)

# ── CORS ────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Timeout 5s ──────────────────────────────────────────────────────────────
@app.middleware("http")
async def timeout_middleware(request: Request, call_next):
    try:
        return await asyncio.wait_for(call_next(request), timeout=5.0)
    except asyncio.TimeoutError:
        return JSONResponse(504, {"error": {"code": "TIMEOUT", "message": "Tiempo de espera agotado"}})

register_error_handlers(app)

app.include_router(auth.router)
app.include_router(posts.router)
app.include_router(authors.router)
app.include_router(categories.router)
app.include_router(integrations.router)

# Servir uploads de imágenes locales (si existen)
uploads_dir = os.path.join(os.path.dirname(__file__), "..", "uploads")
os.makedirs(uploads_dir, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=uploads_dir), name="uploads")


@app.get("/health", tags=["Sistema"])
def health():
    return {"status": "ok", "api": "cms", "puerto": 8001}
