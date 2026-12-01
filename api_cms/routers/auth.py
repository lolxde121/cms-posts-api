"""
api_cms/routers/auth.py - Login y emisión de JWT
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from shared.database import get_db
from shared.models import User
from shared.auth import verify_password, create_access_token

router = APIRouter(prefix="/api/v1/auth", tags=["Autenticación"])


@router.post("/login", summary="Iniciar sesión → JWT")
def login(body: dict, db: Session = Depends(get_db)):
    """
    Recibe {email, password}.
    Devuelve {access_token, token_type: 'bearer'} válido 8 horas.
    401 si las credenciales son incorrectas.
    """
    email = body.get("email", "")
    password = body.get("password", "")
    if not email or not password:
        raise HTTPException(status_code=422, detail="email y password son requeridos")

    user = db.query(User).filter(User.email == email.lower()).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")

    token = create_access_token(user.id, user.email, user.rol.value)
    return {"access_token": token, "token_type": "bearer"}
