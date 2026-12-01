"""
api_cms/routers/authors.py - CRUD de Autores (admin)
5 endpoints admin + no hay públicos aquí (esos van en api_build)
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from shared.database import get_db
from shared.models import Author, Post, User
from shared.auth import require_admin, require_admin_or_editor
from shared.errors import fmt_dt
import re

router = APIRouter(prefix="/api/v1/admin/authors", tags=["CMS · Autores"])

EMAIL_RE = re.compile(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$')


def _val_nombre(v: str, label="nombre"):
    v = v.strip()
    if len(v) < 2 or len(v) > 100:
        raise HTTPException(422, f"{label}: debe tener entre 2 y 100 caracteres")
    return v


def _val_email(v: str):
    v = v.strip().lower()
    if not EMAIL_RE.match(v) or len(v) > 254:
        raise HTTPException(422, "email: formato inválido o supera 254 caracteres")
    return v


def _val_bio(v):
    if v and len(v) > 500:
        raise HTTPException(422, "bio: no puede superar 500 caracteres")
    return v


@router.post("", status_code=201, summary="Crear autor")
def create_author(body: dict, db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    nombre = _val_nombre(body.get("nombre", ""))
    email = _val_email(body.get("email", ""))
    bio = _val_bio(body.get("bio"))

    if db.query(Author).filter(Author.email == email).first():
        raise HTTPException(409, "Ya existe un autor con ese email")

    a = Author(nombre=nombre, email=email, bio=bio)
    db.add(a); db.commit(); db.refresh(a)
    return {"autor_id": a.id, "nombre": a.nombre, "email": a.email, "bio": a.bio, "creado_en": fmt_dt(a.creado_en)}


@router.put("/{autor_id}", summary="Actualizar autor")
def update_author(autor_id: int, body: dict, db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    a = db.get(Author, autor_id)
    if not a:
        raise HTTPException(404, "Autor no encontrado")

    if "email" in body:
        email = _val_email(body["email"])
        conflict = db.query(Author).filter(Author.email == email, Author.id != autor_id).first()
        if conflict:
            raise HTTPException(409, "El email ya está en uso por otro autor")
        a.email = email

    if "nombre" in body:
        a.nombre = _val_nombre(body["nombre"])
    if "bio" in body:
        a.bio = _val_bio(body["bio"])

    db.commit(); db.refresh(a)
    return {"autor_id": a.id, "nombre": a.nombre, "email": a.email, "bio": a.bio, "actualizado_en": fmt_dt(a.actualizado_en)}


@router.delete("/{autor_id}", status_code=204, summary="Eliminar autor (solo ADMIN)")
def delete_author(autor_id: int, db: Session = Depends(get_db), cu: User = Depends(require_admin)):
    a = db.get(Author, autor_id)
    if not a:
        raise HTTPException(404, "Autor no encontrado")
    if db.query(Post).filter(Post.autor_id == autor_id).count():
        raise HTTPException(409, "El autor tiene posts asociados, no se puede eliminar")
    db.delete(a); db.commit()


@router.get("/{autor_id}", summary="Ver autor por ID")
def get_author(autor_id: int, db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    a = db.get(Author, autor_id)
    if not a:
        raise HTTPException(404, "Autor no encontrado")
    return {"autor_id": a.id, "nombre": a.nombre, "email": a.email, "bio": a.bio,
            "creado_en": fmt_dt(a.creado_en), "actualizado_en": fmt_dt(a.actualizado_en)}


@router.get("", summary="Listar autores (paginado)")
def list_authors(page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100),
                 q: str = Query(None), db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    query = db.query(Author)
    if q:
        query = query.filter(Author.nombre.ilike(f"%{q}%"))
    total = query.count()
    items = query.offset((page - 1) * limit).limit(limit).all()
    return {
        "items": [{"autor_id": a.id, "nombre": a.nombre, "email": a.email, "creado_en": fmt_dt(a.creado_en)} for a in items],
        "total_items": total
    }
