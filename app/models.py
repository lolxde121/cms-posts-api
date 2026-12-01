"""
models.py - Tablas de la base de datos (Fase 2)
Cada clase representa una tabla en SQLite.
"""
import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Column, Integer, String, Text, Enum as SAEnum,
    ForeignKey, DateTime, UniqueConstraint
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow():
    """Devuelve la hora actual en UTC (sin zona horaria almacenada, pero es UTC)"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# --- Enums ---
class RolEnum(str, enum.Enum):
    ADMIN = "ADMIN"
    EDITOR = "EDITOR"


class EstadoPostEnum(str, enum.Enum):
    BORRADOR = "BORRADOR"
    PUBLICADO = "PUBLICADO"
    ARCHIVADO = "ARCHIVADO"


# --- Modelos ---

class User(Base):
    """Tabla de usuarios del CMS (solo para autenticación)"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(254), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    rol = Column(SAEnum(RolEnum), nullable=False)


class Author(Base):
    """Tabla de autores de los posts"""
    __tablename__ = "authors"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), nullable=False)
    email = Column(String(254), unique=True, nullable=False, index=True)
    bio = Column(String(500), nullable=True)
    creado_en = Column(DateTime, default=utcnow, nullable=False)
    actualizado_en = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    # Relación: un autor puede tener muchos posts
    posts = relationship("Post", back_populates="author")


class Category(Base):
    """Tabla de categorías"""
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(60), nullable=False)
    slug = Column(String(80), unique=True, nullable=False, index=True)
    creado_en = Column(DateTime, default=utcnow, nullable=False)
    actualizado_en = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    # Unicidad de nombre ignorando mayúsculas se maneja en el router
    posts = relationship("Post", back_populates="category")


class Post(Base):
    """Tabla de posts del blog"""
    __tablename__ = "posts"

    id = Column(Integer, primary_key=True, index=True)
    titulo = Column(String(150), nullable=False)
    slug = Column(String(160), unique=True, nullable=False, index=True)
    cuerpo = Column(Text, nullable=False)
    estado = Column(SAEnum(EstadoPostEnum), default=EstadoPostEnum.BORRADOR, nullable=False)
    autor_id = Column(Integer, ForeignKey("authors.id"), nullable=False)
    categoria_id = Column(Integer, ForeignKey("categories.id"), nullable=False)
    creado_en = Column(DateTime, default=utcnow, nullable=False)
    actualizado_en = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
    publicado_en = Column(DateTime, nullable=True)

    # Relaciones con autor y categoría
    author = relationship("Author", back_populates="posts")
    category = relationship("Category", back_populates="posts")
