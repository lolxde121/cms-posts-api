"""
api_build/routers/public_content.py
Endpoints públicos que consume el generador de sitios estáticos:
- Posts publicados (listado + por slug)
- Autores públicos (sin email)
- Categorías públicas
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload
from shared.database import get_db
from shared.models import Post, Author, Category, EstadoPostEnum, LandingContent
from shared.errors import fmt_dt
from shared.landing_defaults import landing_to_dict, ensure_landing_columns

router = APIRouter(tags=["Build · Contenido Público"])


# ─── Posts públicos ───────────────────────────────────────────────────────────

@router.get("/api/v1/posts", summary="Listar posts publicados")
def list_posts(page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100),
               categoria_id: int = Query(None), autor_id: int = Query(None),
               db: Session = Depends(get_db)):
    """Solo devuelve posts PUBLICADOS, ordenados por fecha descendente. Incluye autor y categoría embebidos."""
    q = (db.query(Post)
         .options(joinedload(Post.author), joinedload(Post.category))
         .filter(Post.estado == EstadoPostEnum.PUBLICADO)
         .order_by(Post.publicado_en.desc()))
    if categoria_id:
        q = q.filter(Post.categoria_id == categoria_id)
    if autor_id:
        q = q.filter(Post.autor_id == autor_id)

    total = q.count()
    posts = q.offset((page - 1) * limit).limit(limit).all()
    return {
        "items": [{
            "post_id": p.id, "titulo": p.titulo, "subtitulo": p.subtitulo,
            "slug": p.slug, "cuerpo": p.cuerpo, "cover_image": p.cover_image,
            "autor": {"autor_id": p.author.id, "nombre": p.author.nombre},
            "categoria": {"categoria_id": p.category.id, "nombre": p.category.nombre, "slug": p.category.slug},
            "publicado_en": fmt_dt(p.publicado_en),
        } for p in posts],
        "total_items": total
    }


@router.get("/api/v1/posts/{slug}", summary="Ver post publicado por slug")
def get_post(slug: str, db: Session = Depends(get_db)):
    """404 si no existe O si no está PUBLICADO (sin distinguir el motivo)."""
    p = (db.query(Post)
         .options(joinedload(Post.author), joinedload(Post.category))
         .filter(Post.slug == slug, Post.estado == EstadoPostEnum.PUBLICADO)
         .first())
    if not p:
        raise HTTPException(404, "Post no encontrado")
    return {
        "post_id": p.id, "titulo": p.titulo, "subtitulo": p.subtitulo,
        "slug": p.slug, "cuerpo": p.cuerpo, "cover_image": p.cover_image,
        "autor": {"autor_id": p.author.id, "nombre": p.author.nombre},
        "categoria": {"categoria_id": p.category.id, "nombre": p.category.nombre, "slug": p.category.slug},
        "publicado_en": fmt_dt(p.publicado_en),
    }


# ─── Autores públicos (sin email) ─────────────────────────────────────────────

@router.get("/api/v1/authors", summary="Listar autores (sin email)")
def list_authors(page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100),
                 db: Session = Depends(get_db)):
    total = db.query(Author).count()
    authors = db.query(Author).offset((page - 1) * limit).limit(limit).all()
    return {
        "items": [{"autor_id": a.id, "nombre": a.nombre, "bio": a.bio} for a in authors],
        "total_items": total
    }


@router.get("/api/v1/authors/{autor_id}", summary="Ver autor por ID (sin email)")
def get_author(autor_id: int, db: Session = Depends(get_db)):
    a = db.get(Author, autor_id)
    if not a:
        raise HTTPException(404, "Autor no encontrado")
    return {"autor_id": a.id, "nombre": a.nombre, "bio": a.bio}


# ─── Categorías públicas ──────────────────────────────────────────────────────

@router.get("/api/v1/categories", summary="Listar categorías")
def list_categories(page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100),
                    db: Session = Depends(get_db)):
    total = db.query(Category).count()
    cats = db.query(Category).offset((page - 1) * limit).limit(limit).all()
    return {
        "items": [{"categoria_id": c.id, "nombre": c.nombre, "slug": c.slug} for c in cats],
        "total_items": total
    }


@router.get("/api/v1/categories/{slug}", summary="Ver categoría por slug")
def get_category(slug: str, db: Session = Depends(get_db)):
    c = db.query(Category).filter(Category.slug == slug).first()
    if not c:
        raise HTTPException(404, "Categoría no encontrada")
    return {"categoria_id": c.id, "nombre": c.nombre, "slug": c.slug}


# ─── Contenido público de la Landing ──────────────────────────────────────────

@router.get("/api/v1/landing", summary="Contenido público de la landing page")
def get_public_landing(db: Session = Depends(get_db)):
    """Devuelve perfil, estadísticas, cursos, proyectos y eventos administrados desde el CMS."""
    ensure_landing_columns(db.get_bind())
    row = db.get(LandingContent, 1)
    return landing_to_dict(row)
