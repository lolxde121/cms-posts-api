"""
auth.py - Lógica de autenticación JWT y dependencias de roles (Fase 3)
"""
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
import bcrypt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, RolEnum

# Duración del token: 8 horas
TOKEN_EXPIRATION_HOURS = 8

# Esquema de seguridad HTTP Bearer (para el botón "Authorize" en /docs)
bearer_scheme = HTTPBearer(auto_error=False)


def get_secret_key() -> str:
    """Lee la clave secreta del entorno"""
    key = os.getenv("SECRET_KEY", "clave_por_defecto_insegura")
    return key


def hash_password(password: str) -> str:
    """Genera el hash bcrypt de una contraseña"""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    """Verifica si la contraseña coincide con el hash"""
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_access_token(user_id: int, email: str, rol: str) -> str:
    """Crea un token JWT con expiración de 8 horas"""
    expire = datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRATION_HOURS)
    payload = {
        "sub": str(user_id),
        "email": email,
        "rol": rol,
        "exp": expire,
    }
    return jwt.encode(payload, get_secret_key(), algorithm="HS256")


def decode_token(token: str) -> dict:
    """Decodifica y valida el token JWT"""
    try:
        return jwt.decode(token, get_secret_key(), algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expirado")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token inválido")


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db)
) -> User:
    """Dependencia que extrae el usuario del token JWT (401 si no hay token válido)"""
    if not credentials:
        raise HTTPException(status_code=401, detail="Se requiere autenticación")
    payload = decode_token(credentials.credentials)
    user = db.get(User, int(payload["sub"]))
    if not user:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")
    return user


def require_roles(*roles: RolEnum):
    """
    Fábrica de dependencias que exige que el usuario tenga uno de los roles dados.
    Uso: Depends(require_roles(RolEnum.ADMIN))
    """
    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.rol not in roles:
            raise HTTPException(status_code=403, detail="No tienes permiso para esta acción")
        return current_user
    return dependency


# Dependencias preconfiguradas para los routers
require_admin = require_roles(RolEnum.ADMIN)
require_admin_or_editor = require_roles(RolEnum.ADMIN, RolEnum.EDITOR)
