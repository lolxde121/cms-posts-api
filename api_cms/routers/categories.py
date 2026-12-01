"""
api_cms/routers/categories.py - CRUD de Categorías (admin)
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from shared.database import get_db
from shared.models import Category, Post, User
from shared.auth import require_admin, require_admin_or_editor
from shared.errors import fmt_dt
import re

router = APIRouter(prefix="/api/v1/admin/categories", tags=["CMS · Categorías"])

SLUG_RE = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')


def _val_nombre(v: str):
    v = v.strip()
    if len(v) < 2 or len(v) > 60:
        raise HTTPException(422, "nombre: debe tener entre 2 y 60 caracteres")
    return v


def _val_slug(v: str):
    if len(v) > 80 or not SLUG_RE.match(v):
        raise HTTPException(422, "slug: solo minúsculas, números y guiones (ej: mi-categoria)")
    return v


@router.post("", status_code=201, summary="Crear categoría")
def create_category(body: dict, db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    nombre = _val_nombre(body.get("nombre", ""))
    slug = _val_slug(body.get("slug", ""))

    if db.query(Category).filter(Category.nombre.ilike(nombre)).first():
        raise HTTPException(409, "Ya existe una categoría con ese nombre")
    if db.query(Category).filter(Category.slug == slug).first():
        raise HTTPException(409, "Ya existe una categoría con ese slug")

    c = Category(nombre=nombre, slug=slug)
    db.add(c); db.commit(); db.refresh(c)
    return {"categoria_id": c.id, "nombre": c.nombre, "slug": c.slug, "creado_en": fmt_dt(c.creado_en)}


@router.put("/{categoria_id}", summary="Actualizar nombre de categoría (slug es inmutable)")
def update_category(categoria_id: int, body: dict, db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    if "slug" in body:
        raise HTTPException(409, "El slug de una categoría no se puede modificar")

    c = db.get(Category, categoria_id)
    if not c:
        raise HTTPException(404, "Categoría no encontrada")

    if "nombre" in body:
        nombre = _val_nombre(body["nombre"])
        conflict = db.query(Category).filter(Category.nombre.ilike(nombre), Category.id != categoria_id).first()
        if conflict:
            raise HTTPException(409, "El nombre ya pertenece a otra categoría")
        c.nombre = nombre

    db.commit(); db.refresh(c)
    return {"categoria_id": c.id, "nombre": c.nombre, "slug": c.slug, "actualizado_en": fmt_dt(c.actualizado_en)}


@router.delete("/{categoria_id}", status_code=204, summary="Eliminar categoría (solo ADMIN)")
def delete_category(categoria_id: int, db: Session = Depends(get_db), cu: User = Depends(require_admin)):
    c = db.get(Category, categoria_id)
    if not c:
        raise HTTPException(404, "Categoría no encontrada")
    if db.query(Post).filter(Post.categoria_id == categoria_id).count():
        raise HTTPException(409, "La categoría tiene posts asociados, no se puede eliminar")
    db.delete(c); db.commit()


@router.get("/{categoria_id}", summary="Ver categoría por ID")
def get_category(categoria_id: int, db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    c = db.get(Category, categoria_id)
    if not c:
        raise HTTPException(404, "Categoría no encontrada")
    return {"categoria_id": c.id, "nombre": c.nombre, "slug": c.slug,
            "creado_en": fmt_dt(c.creado_en), "actualizado_en": fmt_dt(c.actualizado_en)}


@router.get("", summary="Listar categorías (paginado)")
def list_categories(page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100),
                    db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    total = db.query(Category).count()
    cats = db.query(Category).offset((page - 1) * limit).limit(limit).all()
    return {
        "items": [{"categoria_id": c.id, "nombre": c.nombre, "slug": c.slug, "creado_en": fmt_dt(c.creado_en)} for c in cats],
        "total_items": total
    }
