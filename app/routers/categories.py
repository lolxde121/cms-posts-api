"""
routers/categories.py - API de Categorías (Fase 6)
7 endpoints: 4 admin (requieren token) + 3 públicos
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Category, Post, User
from app.auth import require_admin_or_editor, require_admin
from app.schemas import CategoryCreate, CategoryUpdate, fmt_dt

router = APIRouter(tags=["Categorías"])


# ==================== ENDPOINTS ADMIN ====================

@router.post("/api/v1/admin/categories", status_code=201, summary="Crear categoría (admin/editor)")
def create_category(
    body: CategoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """Crea una categoría. 409 si nombre o slug ya existen."""
    # Verificamos unicidad de nombre (sin distinguir mayúsculas)
    nombre_conflict = db.query(Category).filter(
        Category.nombre.ilike(body.nombre)
    ).first()
    if nombre_conflict:
        raise HTTPException(status_code=409, detail="Ya existe una categoría con ese nombre")

    # Verificamos unicidad de slug
    slug_conflict = db.query(Category).filter(Category.slug == body.slug).first()
    if slug_conflict:
        raise HTTPException(status_code=409, detail="Ya existe una categoría con ese slug")

    cat = Category(nombre=body.nombre, slug=body.slug)
    db.add(cat)
    db.commit()
    db.refresh(cat)

    return {
        "categoria_id": cat.id,
        "nombre": cat.nombre,
        "slug": cat.slug,
        "creado_en": fmt_dt(cat.creado_en),
    }


@router.put("/api/v1/admin/categories/{categoria_id}", summary="Actualizar categoría (admin/editor)")
def update_category(
    categoria_id: int,
    body: CategoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """
    Actualiza el nombre de una categoría.
    409 si se intenta enviar slug (es inmutable).
    409 si el nombre pertenece a otra categoría.
    """
    # El slug es inmutable: si se envía, rechazamos con 409
    if body.slug is not None:
        raise HTTPException(status_code=409, detail="El slug de una categoría no se puede modificar")

    cat = db.get(Category, categoria_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Categoría no encontrada")

    if body.nombre is not None:
        # Verificamos que el nombre no pertenezca a otra categoría
        conflict = db.query(Category).filter(
            Category.nombre.ilike(body.nombre),
            Category.id != categoria_id
        ).first()
        if conflict:
            raise HTTPException(status_code=409, detail="El nombre ya pertenece a otra categoría")
        cat.nombre = body.nombre

    db.commit()
    db.refresh(cat)

    return {
        "categoria_id": cat.id,
        "nombre": cat.nombre,
        "slug": cat.slug,
        "actualizado_en": fmt_dt(cat.actualizado_en),
    }


@router.delete("/api/v1/admin/categories/{categoria_id}", status_code=204, summary="Eliminar categoría (solo ADMIN)")
def delete_category(
    categoria_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Elimina una categoría. 404 si no existe. 409 si tiene posts asociados."""
    cat = db.get(Category, categoria_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Categoría no encontrada")

    post_count = db.query(Post).filter(Post.categoria_id == categoria_id).count()
    if post_count > 0:
        raise HTTPException(status_code=409, detail="No se puede eliminar: la categoría tiene posts asociados")

    db.delete(cat)
    db.commit()


@router.get("/api/v1/admin/categories/{categoria_id}", summary="Ver categoría por ID (admin/editor)")
def get_category_admin(
    categoria_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """Devuelve todos los datos de una categoría. 404 si no existe."""
    cat = db.get(Category, categoria_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Categoría no encontrada")

    return {
        "categoria_id": cat.id,
        "nombre": cat.nombre,
        "slug": cat.slug,
        "creado_en": fmt_dt(cat.creado_en),
        "actualizado_en": fmt_dt(cat.actualizado_en),
    }


@router.get("/api/v1/admin/categories", summary="Listar categorías (admin/editor)")
def list_categories_admin(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """Lista categorías paginadas. 422 si limit>100."""
    total = db.query(Category).count()
    cats = db.query(Category).offset((page - 1) * limit).limit(limit).all()

    return {
        "items": [
            {
                "categoria_id": c.id,
                "nombre": c.nombre,
                "slug": c.slug,
                "creado_en": fmt_dt(c.creado_en),
            }
            for c in cats
        ],
        "total_items": total,
    }


# ==================== ENDPOINTS PÚBLICOS ====================

@router.get("/api/v1/categories", summary="Listar categorías (público)")
def list_categories_public(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Lista categorías paginadas. Endpoint público."""
    total = db.query(Category).count()
    cats = db.query(Category).offset((page - 1) * limit).limit(limit).all()

    return {
        "items": [{"categoria_id": c.id, "nombre": c.nombre, "slug": c.slug} for c in cats],
        "total_items": total,
    }


@router.get("/api/v1/categories/{slug}", summary="Ver categoría por slug (público)")
def get_category_public(slug: str, db: Session = Depends(get_db)):
    """Devuelve una categoría por su slug. 404 si no existe."""
    cat = db.query(Category).filter(Category.slug == slug).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Categoría no encontrada")

    return {"categoria_id": cat.id, "nombre": cat.nombre, "slug": cat.slug}
