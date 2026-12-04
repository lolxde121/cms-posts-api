"""
shared/models.py
Tablas SQLite compartidas por las 3 APIs.
Versión 2: añade cover_image, seo_tags en Post;
           SiteConfig (integraciones), BuildLog (historial deploy);
           read_time_seconds en PageView para métricas de lectura.
"""
import enum
from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, Text, Boolean, Enum as SAEnum, ForeignKey, DateTime, Float
from sqlalchemy.orm import relationship

from shared.database import Base


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ─── Enums ────────────────────────────────────────────────────────────────────

class RolEnum(str, enum.Enum):
    ADMIN = "ADMIN"
    EDITOR = "EDITOR"


class EstadoPostEnum(str, enum.Enum):
    BORRADOR = "BORRADOR"
    PUBLICADO = "PUBLICADO"
    ARCHIVADO = "ARCHIVADO"


class BuildStatusEnum(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"


# ─── Modelos ──────────────────────────────────────────────────────────────────

class User(Base):
    """Usuarios del CMS (autenticación)"""
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(254), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    rol = Column(SAEnum(RolEnum), nullable=False)


class Author(Base):
    """Autores de los posts"""
    __tablename__ = "authors"
    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), nullable=False)
    email = Column(String(254), unique=True, nullable=False, index=True)
    bio = Column(String(500), nullable=True)
    avatar_url = Column(String(500), nullable=True)
    creado_en = Column(DateTime, default=utcnow, nullable=False)
    actualizado_en = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
    posts = relationship("Post", back_populates="author")


class Category(Base):
    """Categorías de los posts"""
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(60), nullable=False)
    slug = Column(String(80), unique=True, nullable=False, index=True)
    color = Column(String(20), nullable=True, default="#2563EB")
    creado_en = Column(DateTime, default=utcnow, nullable=False)
    actualizado_en = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
    posts = relationship("Post", back_populates="category")


class Post(Base):
    """Posts del blog — extendido con cover_image, seo_tags"""
    __tablename__ = "posts"
    id = Column(Integer, primary_key=True, index=True)
    titulo = Column(String(150), nullable=False)
    subtitulo = Column(String(300), nullable=True)
    slug = Column(String(160), unique=True, nullable=False, index=True)
    cuerpo = Column(Text, nullable=False)
    estado = Column(SAEnum(EstadoPostEnum), default=EstadoPostEnum.BORRADOR, nullable=False)
    autor_id = Column(Integer, ForeignKey("authors.id"), nullable=False)
    categoria_id = Column(Integer, ForeignKey("categories.id"), nullable=False)
    # Imagen de portada (URL o ruta relativa)
    cover_image = Column(String(500), nullable=True)
    # SEO
    seo_title = Column(String(160), nullable=True)
    seo_description = Column(String(320), nullable=True)
    seo_tags = Column(String(500), nullable=True)   # CSV: "fastapi,python,tutorial"
    # Plantilla visual usada en el sitio estático
    template = Column(String(80), nullable=True, default="minimal")
    # Tiempos
    creado_en = Column(DateTime, default=utcnow, nullable=False)
    actualizado_en = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
    publicado_en = Column(DateTime, nullable=True)
    # Relaciones
    author = relationship("Author", back_populates="posts")
    category = relationship("Category", back_populates="posts")
    views = relationship("PageView", back_populates="post")


class PageView(Base):
    """
    Registro de visitas a posts publicados (API de Métricas).
    ip_hash: SHA-256 del IP (anonimizado).
    read_time_seconds: tiempo de lectura enviado opcionalmente por el cliente.
    referrer: URL de la fuente de tráfico.
    """
    __tablename__ = "page_views"
    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("posts.id"), nullable=False)
    post_slug = Column(String(160), nullable=False, index=True)
    viewed_at = Column(DateTime, default=utcnow, nullable=False, index=True)
    ip_hash = Column(String(64), nullable=True)
    user_agent = Column(String(200), nullable=True)
    read_time_seconds = Column(Float, nullable=True)   # enviado por el cliente JS
    referrer = Column(String(300), nullable=True)       # fuente de tráfico
    country = Column(String(60), nullable=True)         # país (opcional, obtenido de headers)
    post = relationship("Post", back_populates="views")


class SiteConfig(Base):
    """
    Configuración del sitio/integraciones del CMS.
    Almacena tokens de GitHub, Vercel, Google Analytics, Google Ads.
    Solo un registro por instancia (id=1).
    """
    __tablename__ = "site_configs"
    id = Column(Integer, primary_key=True, default=1)
    site_name = Column(String(100), nullable=True, default="Mi Blog")
    site_url = Column(String(300), nullable=True)
    # Hosting
    github_token = Column(String(500), nullable=True)
    github_repo = Column(String(200), nullable=True)   # usuario/repo
    github_branch = Column(String(100), nullable=True, default="gh-pages")
    vercel_token = Column(String(500), nullable=True)
    vercel_project_id = Column(String(200), nullable=True)
    custom_domain = Column(String(200), nullable=True)
    hosting_provider = Column(String(50), nullable=True, default="github_pages")  # github_pages | vercel
    # Google Analytics
    ga_measurement_id = Column(String(50), nullable=True)
    ga_enabled = Column(Boolean, default=False)
    # Google Ads
    google_ads_id = Column(String(50), nullable=True)
    google_ads_enabled = Column(Boolean, default=False)
    google_ads_revenue = Column(Float, default=0.0)
    # Template por defecto
    default_template = Column(String(80), nullable=True, default="minimal")
    # Webhook externo
    rebuild_webhook_url = Column(String(500), nullable=True)
    actualizado_en = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class BuildLog(Base):
    """
    Historial de builds/deploys del sitio estático.
    """
    __tablename__ = "build_logs"
    id = Column(Integer, primary_key=True, index=True)
    status = Column(SAEnum(BuildStatusEnum), default=BuildStatusEnum.PENDING, nullable=False)
    provider = Column(String(50), nullable=True)        # github_pages | vercel | webhook
    triggered_by = Column(String(100), nullable=True)   # post slug o "manual"
    message = Column(String(500), nullable=True)
    duration_ms = Column(Integer, nullable=True)
    iniciado_en = Column(DateTime, default=utcnow, nullable=False, index=True)
    terminado_en = Column(DateTime, nullable=True)


class LandingContent(Base):
    """
    Contenido administrable de la landing page (perfil, estadísticas, cursos y proyectos).
    Un único registro por instancia (id=1).
    """
    __tablename__ = "landing_contents"
    id = Column(Integer, primary_key=True, default=1)
    hero_name = Column(String(120), nullable=False)
    hero_role = Column(String(160), nullable=False)
    hero_bio = Column(Text, nullable=False)
    avatar_url = Column(String(500), nullable=True)
    email = Column(String(160), nullable=True)
    github_url = Column(String(300), nullable=True)
    blog_url = Column(String(300), nullable=True)
    landing_url = Column(String(300), nullable=True)
    stats_json = Column(Text, nullable=False, default="[]")
    courses_json = Column(Text, nullable=False, default="[]")
    projects_json = Column(Text, nullable=False, default="[]")
    events_json = Column(Text, nullable=False, default="[]")
    actualizado_en = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
