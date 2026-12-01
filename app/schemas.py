"""
schemas.py - Esquemas Pydantic v2 para validación de entrada/salida (Fase 2-6)
"""
import re
from datetime import datetime
from typing import Optional, List, Annotated

from pydantic import BaseModel, field_validator, model_validator, ConfigDict, AfterValidator

from app.models import EstadoPostEnum

# Regex para slugs
SLUG_REGEX = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')

# Regex básico para validar emails (sin email-validator)
EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$')


def validate_email_str(v: str) -> str:
    """Valida formato de email sin depender de email-validator"""
    if not EMAIL_REGEX.match(v):
        raise ValueError("Formato de email inválido")
    return v.lower()


# Tipo de email reutilizable
EmailStr = Annotated[str, AfterValidator(validate_email_str)]


def fmt_dt(dt: Optional[datetime]) -> Optional[str]:
    """Convierte datetime a string ISO 8601 UTC con sufijo Z"""
    if dt is None:
        return None
    # Si no tiene timezone, asumimos que es UTC
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


# ==================== AUTH ====================

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ==================== AUTHORS ====================

class AuthorCreate(BaseModel):
    nombre: str
    email: EmailStr
    bio: Optional[str] = None

    @field_validator("nombre")
    @classmethod
    def validate_nombre(cls, v):
        v = v.strip()
        if len(v) < 2 or len(v) > 100:
            raise ValueError("El nombre debe tener entre 2 y 100 caracteres")
        return v

    @field_validator("bio")
    @classmethod
    def validate_bio(cls, v):
        if v is not None and len(v) > 500:
            raise ValueError("La bio no puede superar 500 caracteres")
        return v

    @field_validator("email")
    @classmethod
    def validate_email_len(cls, v):
        if len(v) > 254:
            raise ValueError("El email no puede superar 254 caracteres")
        return v


class AuthorUpdate(BaseModel):
    nombre: Optional[str] = None
    email: Optional[EmailStr] = None
    bio: Optional[str] = None

    @field_validator("nombre")
    @classmethod
    def validate_nombre(cls, v):
        if v is not None:
            v = v.strip()
            if len(v) < 2 or len(v) > 100:
                raise ValueError("El nombre debe tener entre 2 y 100 caracteres")
        return v

    @field_validator("bio")
    @classmethod
    def validate_bio(cls, v):
        if v is not None and len(v) > 500:
            raise ValueError("La bio no puede superar 500 caracteres")
        return v


# Respuestas de autores (admin - incluye email)
class AuthorAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    autor_id: int
    nombre: str
    email: str
    bio: Optional[str]
    creado_en: Optional[str]
    actualizado_en: Optional[str]


class AuthorAdminListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    autor_id: int
    nombre: str
    email: str
    creado_en: Optional[str]


# Respuestas públicas de autores (sin email)
class AuthorPublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    autor_id: int
    nombre: str
    bio: Optional[str]


class AuthorCreatedResponse(BaseModel):
    autor_id: int
    nombre: str
    email: str
    bio: Optional[str]
    creado_en: str


# ==================== CATEGORIES ====================

class CategoryCreate(BaseModel):
    nombre: str
    slug: str

    @field_validator("nombre")
    @classmethod
    def validate_nombre(cls, v):
        v = v.strip()
        if len(v) < 2 or len(v) > 60:
            raise ValueError("El nombre debe tener entre 2 y 60 caracteres")
        return v

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v):
        if len(v) > 80:
            raise ValueError("El slug no puede superar 80 caracteres")
        if not SLUG_REGEX.match(v):
            raise ValueError("El slug solo puede contener letras minúsculas, números y guiones (ej: mi-categoria)")
        return v


class CategoryUpdate(BaseModel):
    nombre: Optional[str] = None
    slug: Optional[str] = None  # Se rechaza en el router con 409

    @field_validator("nombre")
    @classmethod
    def validate_nombre(cls, v):
        if v is not None:
            v = v.strip()
            if len(v) < 2 or len(v) > 60:
                raise ValueError("El nombre debe tener entre 2 y 60 caracteres")
        return v


class CategoryResponse(BaseModel):
    categoria_id: int
    nombre: str
    slug: str
    creado_en: Optional[str] = None
    actualizado_en: Optional[str] = None


class CategoryPublicResponse(BaseModel):
    categoria_id: int
    nombre: str
    slug: str


# ==================== POSTS ====================

class PostCreate(BaseModel):
    titulo: str
    slug: str
    cuerpo: str
    autor_id: int
    categoria_id: int

    @field_validator("titulo")
    @classmethod
    def validate_titulo(cls, v):
        v = v.strip()
        if len(v) < 5 or len(v) > 150:
            raise ValueError("El título debe tener entre 5 y 150 caracteres")
        return v

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v):
        if len(v) > 160:
            raise ValueError("El slug no puede superar 160 caracteres")
        if not SLUG_REGEX.match(v):
            raise ValueError("El slug solo puede contener letras minúsculas, números y guiones")
        return v

    @field_validator("cuerpo")
    @classmethod
    def validate_cuerpo(cls, v):
        v = v.strip()
        if len(v) < 1 or len(v) > 50000:
            raise ValueError("El cuerpo debe tener entre 1 y 50000 caracteres")
        return v


class PostUpdate(BaseModel):
    titulo: Optional[str] = None
    cuerpo: Optional[str] = None
    autor_id: Optional[int] = None
    categoria_id: Optional[int] = None
    slug: Optional[str] = None    # Se rechaza en el router con 409
    estado: Optional[str] = None  # Se rechaza en el router con 422

    @field_validator("titulo")
    @classmethod
    def validate_titulo(cls, v):
        if v is not None:
            v = v.strip()
            if len(v) < 5 or len(v) > 150:
                raise ValueError("El título debe tener entre 5 y 150 caracteres")
        return v

    @field_validator("cuerpo")
    @classmethod
    def validate_cuerpo(cls, v):
        if v is not None:
            v = v.strip()
            if len(v) < 1 or len(v) > 50000:
                raise ValueError("El cuerpo debe tener entre 1 y 50000 caracteres")
        return v


# Respuesta de creación de post
class PostCreatedResponse(BaseModel):
    post_id: int
    estado: str
    slug: str
    creado_en: str


# Respuesta de actualización de post
class PostUpdatedResponse(BaseModel):
    post_id: int
    estado: str
    actualizado_en: str


# Respuesta de publicación
class PostPublishedResponse(BaseModel):
    post_id: int
    estado: str
    publicado_en: str


# Respuesta de despublicación/archivo
class PostStateResponse(BaseModel):
    post_id: int
    estado: str
    actualizado_en: str


# Detalle completo de post (admin)
class PostDetailResponse(BaseModel):
    post_id: int
    titulo: str
    slug: str
    cuerpo: str
    estado: str
    autor_id: int
    categoria_id: int
    creado_en: str
    actualizado_en: str
    publicado_en: Optional[str]


# Item de listado admin
class PostListItem(BaseModel):
    post_id: int
    titulo: str
    slug: str
    estado: str
    autor_id: int
    categoria_id: int
    actualizado_en: str


# Embeds para listado público
class AuthorEmbed(BaseModel):
    autor_id: int
    nombre: str


class CategoryEmbed(BaseModel):
    categoria_id: int
    nombre: str
    slug: str


# Item de listado público
class PostPublicItem(BaseModel):
    post_id: int
    titulo: str
    slug: str
    cuerpo: str
    autor: AuthorEmbed
    categoria: CategoryEmbed
    publicado_en: str


# Respuestas paginadas genéricas
class PaginatedResponse(BaseModel):
    items: list
    total_items: int
