"""
routers/auth.py - Endpoint de login (Fase 3)
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.auth import verify_password, create_access_token
from app.schemas import LoginRequest, TokenResponse

router = APIRouter(prefix="/api/v1/auth", tags=["Autenticación"])


@router.post("/login", response_model=TokenResponse, summary="Iniciar sesión")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    """
    Recibe email y password, devuelve un JWT válido por 8 horas.
    Devuelve 401 si las credenciales son incorrectas.
    """
    # Buscamos el usuario por email
    user = db.query(User).filter(User.email == body.email).first()

    # Si no existe o la contraseña no coincide, devolvemos 401
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")

    # Generamos y devolvemos el token
    token = create_access_token(user.id, user.email, user.rol.value)
    return TokenResponse(access_token=token)
