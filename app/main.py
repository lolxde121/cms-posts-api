"""
main.py - Punto de entrada de la aplicación FastAPI (Fase 1)
Aquí se configura la app, se registran los routers y se crean las tablas.
"""
import asyncio
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.database import engine, Base
from app.errors import http_exception_handler, validation_exception_handler
from app.routers import auth, posts, authors, categories

# Cargamos las variables de entorno desde .env
load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Se ejecuta al arrancar la app:
    1. Crea las tablas en SQLite si no existen.
    2. Crea los usuarios por defecto (admin y editor).
    """
    # Importamos los modelos para que SQLAlchemy los registre
    from app import models
    Base.metadata.create_all(bind=engine)

    # Creamos los usuarios iniciales
    _crear_usuarios_iniciales()

    yield  # La app corre aquí


def _crear_usuarios_iniciales():
    """Crea admin@test.com y editor@test.com si no existen"""
    from app.database import SessionLocal
    from app.models import User, RolEnum
    from app.auth import hash_password

    db = SessionLocal()
    try:
        usuarios = [
            {"email": "admin@test.com", "password": "Test1234!", "rol": RolEnum.ADMIN},
            {"email": "editor@test.com", "password": "Test1234!", "rol": RolEnum.EDITOR},
        ]
        for u in usuarios:
            existing = db.query(User).filter(User.email == u["email"]).first()
            if not existing:
                user = User(
                    email=u["email"],
                    password_hash=hash_password(u["password"]),
                    rol=u["rol"],
                )
                db.add(user)
                print(f"✅ Usuario creado: {u['email']} ({u['rol'].value})")
        db.commit()
    finally:
        db.close()


# Creamos la app FastAPI con documentación en español
app = FastAPI(
    title="CMS Posts API",
    description="API REST para gestionar Posts, Autores y Categorías de un CMS.",
    version="1.0.0",
    lifespan=lifespan,
)

# ==================== MIDDLEWARE DE TIMEOUT (5s) ====================
@app.middleware("http")
async def timeout_middleware(request: Request, call_next):
    """Aplica un timeout de 5 segundos a todos los endpoints"""
    try:
        return await asyncio.wait_for(call_next(request), timeout=5.0)
    except asyncio.TimeoutError:
        return JSONResponse(
            status_code=504,
            content={"error": {"code": "TIMEOUT", "message": "La solicitud tardó demasiado"}}
        )


# ==================== MANEJADORES DE ERRORES ====================
# Reemplazamos el formato de error por defecto de FastAPI
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)


# ==================== ROUTERS ====================
app.include_router(auth.router)
app.include_router(posts.router)
app.include_router(authors.router)
app.include_router(categories.router)


# ==================== HEALTH CHECK (Fase 1) ====================
@app.get("/health", tags=["Sistema"], summary="Estado de la API")
def health():
    """Endpoint público para verificar que la API está funcionando"""
    return {"status": "ok"}
