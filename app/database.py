"""
database.py - Configuración de la base de datos SQLite con SQLAlchemy 2.0
"""
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Carga las variables del archivo .env
load_dotenv()

# Ruta del archivo de base de datos
DATABASE_URL = "sqlite:///./cms.db"

# Creamos el motor de SQLite (check_same_thread=False es necesario para FastAPI)
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

# Fábrica de sesiones para interactuar con la BD
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Clase base de la que heredan todos los modelos"""
    pass


def get_db():
    """Dependencia de FastAPI: abre y cierra la sesión de BD automáticamente"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
