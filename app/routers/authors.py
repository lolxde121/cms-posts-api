"""
routers/authors.py - API de Autores (Fase 5)
7 endpoints: 4 admin (requieren token) + 3 públicos
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Author, Post, User, RolEnum
from app.auth import require_admin_or_editor, require_admin, get_current_user
from app.schemas import (
    AuthorCreate, AuthorUpdate,
    AuthorAdminResponse, AuthorAdminListItem,
    AuthorPublicResponse, AuthorCreatedResponse,
    fmt_dt
)

router = APIRouter(tags=["Autores"])


# ==================== ENDPOINTS ADMIN ====================

@router.post("/api/v1/admin/authors", status_code=201, summary="Crear autor (admin/editor)")
def create_author(
    body: AuthorCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """Crea un nuevo autor. 409 si el email ya existe."""
    # Verificamos que el email no esté en uso
    existing = db.query(Author).filter(Author.email == body.email).first()
    if existing:
        raise HTTPException(status_code=409, detail="Ya existe un autor con ese email")

    author = Author(nombre=body.nombre, email=body.email, bio=body.bio)
    db.add(author)
    db.commit()
    db.refresh(author)

    return {
        "autor_id": author.id,
        "nombre": author.nombre,
        "email": author.email,
        "bio": author.bio,
        "creado_en": fmt_dt(author.creado_en),
    }


@router.put("/api/v1/admin/authors/{autor_id}", summary="Actualizar autor (admin/editor)")
def update_author(
    autor_id: int,
    body: AuthorUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """Actualiza datos de un autor. 404 si no existe. 409 si email pertenece a otro."""
    author = db.get(Author, autor_id)
    if not author:
        raise HTTPException(status_code=404, detail="Autor no encontrado")

    # Si se envía email, verificar que no pertenezca a otro autor
    if body.email is not None:
        conflict = db.query(Author).filter(
            Author.email == body.email,
            Author.id != autor_id
        ).first()
        if conflict:
            raise HTTPException(status_code=409, detail="El email ya está en uso por otro autor")
        author.email = body.email

    if body.nombre is not None:
        author.nombre = body.nombre
    if body.bio is not None:
        author.bio = body.bio

    db.commit()
    db.refresh(author)

    return {
        "autor_id": author.id,
        "nombre": author.nombre,
        "email": author.email,
        "bio": author.bio,
        "actualizado_en": fmt_dt(author.actualizado_en),
    }


@router.delete("/api/v1/admin/authors/{autor_id}", status_code=204, summary="Eliminar autor (solo ADMIN)")
def delete_author(
    autor_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)  # Solo ADMIN puede borrar
):
    """Elimina un autor. 404 si no existe. 409 si tiene posts asociados."""
    author = db.get(Author, autor_id)
    if not author:
        raise HTTPException(status_code=404, detail="Autor no encontrado")

    # No se puede borrar si tiene posts (de cualquier estado)
    post_count = db.query(Post).filter(Post.autor_id == autor_id).count()
    if post_count > 0:
        raise HTTPException(status_code=409, detail="No se puede eliminar: el autor tiene posts asociados")

    db.delete(author)
    db.commit()


@router.get("/api/v1/admin/authors/{autor_id}", summary="Ver autor por ID (admin/editor)")
def get_author_admin(
    autor_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """Devuelve todos los datos de un autor. 404 si no existe."""
    author = db.get(Author, autor_id)
    if not author:
        raise HTTPException(status_code=404, detail="Autor no encontrado")

    return {
        "autor_id": author.id,
        "nombre": author.nombre,
        "email": author.email,
        "bio": author.bio,
        "creado_en": fmt_dt(author.creado_en),
        "actualizado_en": fmt_dt(author.actualizado_en),
    }


@router.get("/api/v1/admin/authors", summary="Listar autores (admin/editor)")
def list_authors_admin(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    q: str = Query(None, description="Busca por nombre"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """Lista autores paginados. Filtra por nombre con ?q=. 422 si limit>100."""
    query = db.query(Author)
    if q:
        query = query.filter(Author.nombre.ilike(f"%{q}%"))

    total = query.count()
    authors = query.offset((page - 1) * limit).limit(limit).all()

    return {
        "items": [
            {
                "autor_id": a.id,
                "nombre": a.nombre,
                "email": a.email,
                "creado_en": fmt_dt(a.creado_en),
            }
            for a in authors
        ],
        "total_items": total,
    }


# ==================== ENDPOINTS PÚBLICOS ====================

@router.get("/api/v1/authors", summary="Listar autores (público, sin email)")
def list_authors_public(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Lista autores paginados. NUNCA expone el email."""
    total = db.query(Author).count()
    authors = db.query(Author).offset((page - 1) * limit).limit(limit).all()

    return {
        "items": [
            {"autor_id": a.id, "nombre": a.nombre, "bio": a.bio}
            for a in authors
        ],
        "total_items": total,
    }


@router.get("/api/v1/authors/{autor_id}", summary="Ver autor por ID (público, sin email)")
def get_author_public(autor_id: int, db: Session = Depends(get_db)):
    """Devuelve datos públicos de un autor. 404 si no existe. NUNCA expone email."""
    author = db.get(Author, autor_id)
    if not author:
        raise HTTPException(status_code=404, detail="Autor no encontrado")

    return {"autor_id": author.id, "nombre": author.nombre, "bio": author.bio}
