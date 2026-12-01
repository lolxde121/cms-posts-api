"""
shared/auth.py
Lógica de JWT, hashing de contraseñas y dependencias de roles.
Reutilizado por api_cms y api_metrics (que requieren autenticación admin).
"""
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
import bcrypt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from shared.database import get_db
from shared.models import User, RolEnum

TOKEN_EXPIRATION_HOURS = 8
bearer_scheme = HTTPBearer(auto_error=False)


def get_secret_key() -> str:
    return os.getenv("SECRET_KEY", "clave_insegura_cambiar")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_access_token(user_id: int, email: str, rol: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRATION_HOURS)
    return jwt.encode(
        {"sub": str(user_id), "email": email, "rol": rol, "exp": expire},
        get_secret_key(), algorithm="HS256"
    )


def decode_token(token: str) -> dict:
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
    if not credentials:
        raise HTTPException(status_code=401, detail="Se requiere autenticación")
    payload = decode_token(credentials.credentials)
    user = db.get(User, int(payload["sub"]))
    if not user:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")
    return user


def require_roles(*roles: RolEnum):
    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.rol not in roles:
            raise HTTPException(status_code=403, detail="No tienes permiso para esta acción")
        return current_user
    return dependency


# Dependencias preconfiguradas
require_admin = require_roles(RolEnum.ADMIN)
require_admin_or_editor = require_roles(RolEnum.ADMIN, RolEnum.EDITOR)
