"""
shared/database.py
Configuración única de SQLite compartida por las 3 APIs.
Todas apuntan al mismo archivo cms.db.
"""
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()

DATABASE_URL = "sqlite:///./cms.db"

# check_same_thread=False es necesario para FastAPI con SQLite
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Clase base de la que heredan todos los modelos"""
    pass


def get_db():
    """Dependencia FastAPI: abre y cierra la sesión automáticamente"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
