"""
routers/posts.py - API de Posts (Fase 4)
10 endpoints: 8 admin (requieren token) + 2 públicos
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Post, Author, Category, User, EstadoPostEnum
from app.auth import require_admin_or_editor
from app.schemas import PostCreate, PostUpdate, fmt_dt
from app.services.rebuild import trigger_rebuild

router = APIRouter(tags=["Posts"])


def utcnow_naive():
    """Hora actual UTC sin timezone (para SQLite)"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ==================== ENDPOINTS ADMIN ====================

@router.post("/api/v1/admin/posts", status_code=201, summary="Crear post (admin/editor)")
def create_post(
    body: PostCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """
    Crea un post en estado BORRADOR.
    422 si autor_id o categoria_id no existen.
    409 si el slug ya existe.
    """
    # Validamos que el autor exista
    if not db.get(Author, body.autor_id):
        raise HTTPException(status_code=422, detail="autor_id: El autor especificado no existe")

    # Validamos que la categoría exista
    if not db.get(Category, body.categoria_id):
        raise HTTPException(status_code=422, detail="categoria_id: La categoría especificada no existe")

    # El slug debe ser único
    if db.query(Post).filter(Post.slug == body.slug).first():
        raise HTTPException(status_code=409, detail="Ya existe un post con ese slug")

    post = Post(
        titulo=body.titulo,
        slug=body.slug,
        cuerpo=body.cuerpo,
        autor_id=body.autor_id,
        categoria_id=body.categoria_id,
        estado=EstadoPostEnum.BORRADOR,
    )
    db.add(post)
    db.commit()
    db.refresh(post)

    return {
        "post_id": post.id,
        "estado": post.estado.value,
        "slug": post.slug,
        "creado_en": fmt_dt(post.creado_en),
    }


@router.put("/api/v1/admin/posts/{post_id}", summary="Editar post (admin/editor)")
def update_post(
    post_id: int,
    body: PostUpdate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """
    Edita título, cuerpo, autor o categoría de un post.
    - 404 si no existe.
    - 409 si está ARCHIVADO.
    - 409 si se envía slug.
    - 422 si se envía estado.
    - 422 si deja titulo/cuerpo vacíos estando PUBLICADO.
    - 422 si autor_id o categoria_id no existen.
    Dispara rebuild si el post está PUBLICADO.
    """
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post no encontrado")

    # No se puede editar un post archivado
    if post.estado == EstadoPostEnum.ARCHIVADO:
        raise HTTPException(status_code=409, detail="No se puede editar un post archivado")

    # El slug no se puede cambiar por PUT
    if body.slug is not None:
        raise HTTPException(status_code=409, detail="El slug no se puede modificar con PUT")

    # El estado no se puede cambiar por PUT
    if body.estado is not None:
        raise HTTPException(status_code=422, detail="El estado solo se puede cambiar con publish/unpublish/archive")

    # Si el post está PUBLICADO, título y cuerpo no pueden quedar vacíos
    if post.estado == EstadoPostEnum.PUBLICADO:
        new_titulo = body.titulo if body.titulo is not None else post.titulo
        new_cuerpo = body.cuerpo if body.cuerpo is not None else post.cuerpo
        if not new_titulo or not new_titulo.strip():
            raise HTTPException(status_code=422, detail="El título no puede quedar vacío en un post publicado")
        if not new_cuerpo or not new_cuerpo.strip():
            raise HTTPException(status_code=422, detail="El cuerpo no puede quedar vacío en un post publicado")

    # Validamos autor si se envía
    if body.autor_id is not None:
        if not db.get(Author, body.autor_id):
            raise HTTPException(status_code=422, detail="autor_id: El autor especificado no existe")
        post.autor_id = body.autor_id

    # Validamos categoría si se envía
    if body.categoria_id is not None:
        if not db.get(Category, body.categoria_id):
            raise HTTPException(status_code=422, detail="categoria_id: La categoría especificada no existe")
        post.categoria_id = body.categoria_id

    if body.titulo is not None:
        post.titulo = body.titulo
    if body.cuerpo is not None:
        post.cuerpo = body.cuerpo

    # Actualizamos manualmente para asegurarnos
    post.actualizado_en = utcnow_naive()
    db.commit()
    db.refresh(post)

    # Disparamos rebuild si el post está publicado
    if post.estado == EstadoPostEnum.PUBLICADO:
        background_tasks.add_task(trigger_rebuild)

    return {
        "post_id": post.id,
        "estado": post.estado.value,
        "actualizado_en": fmt_dt(post.actualizado_en),
    }


@router.post("/api/v1/admin/posts/{post_id}/publish", summary="Publicar post (admin/editor)")
def publish_post(
    post_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """
    Cambia el estado de BORRADOR a PUBLICADO.
    409 si ya no está en BORRADOR.
    Asigna publicado_en solo la primera vez.
    Dispara rebuild.
    """
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post no encontrado")

    if post.estado != EstadoPostEnum.BORRADOR:
        raise HTTPException(status_code=409, detail=f"No se puede publicar: el post está en estado {post.estado.value}")

    # Validamos que tenga contenido
    if not post.titulo or not post.titulo.strip():
        raise HTTPException(status_code=422, detail="El post debe tener título para publicarse")
    if not post.cuerpo or not post.cuerpo.strip():
        raise HTTPException(status_code=422, detail="El post debe tener cuerpo para publicarse")

    post.estado = EstadoPostEnum.PUBLICADO
    # Asignamos publicado_en solo si es la primera vez
    if post.publicado_en is None:
        post.publicado_en = utcnow_naive()
    post.actualizado_en = utcnow_naive()

    db.commit()
    db.refresh(post)

    # Disparamos rebuild en segundo plano
    background_tasks.add_task(trigger_rebuild)

    return {
        "post_id": post.id,
        "estado": post.estado.value,
        "publicado_en": fmt_dt(post.publicado_en),
    }


@router.post("/api/v1/admin/posts/{post_id}/unpublish", summary="Despublicar post (admin/editor)")
def unpublish_post(
    post_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """
    Cambia el estado de PUBLICADO a BORRADOR.
    409 si no está PUBLICADO.
    Dispara rebuild.
    """
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post no encontrado")

    if post.estado != EstadoPostEnum.PUBLICADO:
        raise HTTPException(status_code=409, detail=f"No se puede despublicar: el post está en estado {post.estado.value}")

    post.estado = EstadoPostEnum.BORRADOR
    post.actualizado_en = utcnow_naive()
    db.commit()
    db.refresh(post)

    background_tasks.add_task(trigger_rebuild)

    return {
        "post_id": post.id,
        "estado": post.estado.value,
        "actualizado_en": fmt_dt(post.actualizado_en),
    }


@router.post("/api/v1/admin/posts/{post_id}/archive", summary="Archivar post (admin/editor)")
def archive_post(
    post_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """
    Cambia el estado de PUBLICADO a ARCHIVADO (estado terminal).
    409 si no está PUBLICADO.
    Dispara rebuild.
    """
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post no encontrado")

    if post.estado != EstadoPostEnum.PUBLICADO:
        raise HTTPException(status_code=409, detail=f"No se puede archivar: el post está en estado {post.estado.value}")

    post.estado = EstadoPostEnum.ARCHIVADO
    post.actualizado_en = utcnow_naive()
    db.commit()
    db.refresh(post)

    background_tasks.add_task(trigger_rebuild)

    return {
        "post_id": post.id,
        "estado": post.estado.value,
        "actualizado_en": fmt_dt(post.actualizado_en),
    }


@router.delete("/api/v1/admin/posts/{post_id}", status_code=204, summary="Eliminar post (admin/editor)")
def delete_post(
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """
    Elimina un post permanentemente.
    - 404 si no existe.
    - 409 si está PUBLICADO o ARCHIVADO.
    - 409 si alguna vez fue publicado (publicado_en != null).
    """
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post no encontrado")

    if post.estado in (EstadoPostEnum.PUBLICADO, EstadoPostEnum.ARCHIVADO):
        raise HTTPException(status_code=409, detail=f"No se puede eliminar un post en estado {post.estado.value}")

    # Tampoco si alguna vez estuvo publicado
    if post.publicado_en is not None:
        raise HTTPException(status_code=409, detail="No se puede eliminar: el post tuvo visibilidad pública")

    db.delete(post)
    db.commit()


@router.get("/api/v1/admin/posts", summary="Listar posts (admin/editor)")
def list_posts_admin(
    estado: str = Query(None, description="Filtrar por estado: BORRADOR, PUBLICADO, ARCHIVADO"),
    categoria_id: int = Query(None),
    autor_id: int = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """Lista todos los posts (todos los estados) con filtros y paginación."""
    # Validamos el enum si se envía estado
    if estado is not None:
        valid = [e.value for e in EstadoPostEnum]
        if estado not in valid:
            raise HTTPException(status_code=422, detail=f"estado debe ser uno de: {', '.join(valid)}")

    query = db.query(Post)
    if estado:
        query = query.filter(Post.estado == EstadoPostEnum(estado))
    if categoria_id:
        query = query.filter(Post.categoria_id == categoria_id)
    if autor_id:
        query = query.filter(Post.autor_id == autor_id)

    total = query.count()
    posts = query.offset((page - 1) * limit).limit(limit).all()

    return {
        "items": [
            {
                "post_id": p.id,
                "titulo": p.titulo,
                "slug": p.slug,
                "estado": p.estado.value,
                "autor_id": p.autor_id,
                "categoria_id": p.categoria_id,
                "actualizado_en": fmt_dt(p.actualizado_en),
            }
            for p in posts
        ],
        "total_items": total,
    }


@router.get("/api/v1/admin/posts/{post_id}", summary="Ver post por ID (admin/editor)")
def get_post_admin(
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_editor)
):
    """Devuelve el detalle completo de un post. 404 si no existe."""
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post no encontrado")

    return {
        "post_id": post.id,
        "titulo": post.titulo,
        "slug": post.slug,
        "cuerpo": post.cuerpo,
        "estado": post.estado.value,
        "autor_id": post.autor_id,
        "categoria_id": post.categoria_id,
        "creado_en": fmt_dt(post.creado_en),
        "actualizado_en": fmt_dt(post.actualizado_en),
        "publicado_en": fmt_dt(post.publicado_en),
    }


# ==================== ENDPOINTS PÚBLICOS ====================

@router.get("/api/v1/posts", summary="Listar posts publicados (público)")
def list_posts_public(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    categoria_id: int = Query(None),
    autor_id: int = Query(None),
    db: Session = Depends(get_db)
):
    """Lista solo posts PUBLICADOS. Incluye datos de autor y categoría embebidos."""
    query = (
        db.query(Post)
        .options(joinedload(Post.author), joinedload(Post.category))
        .filter(Post.estado == EstadoPostEnum.PUBLICADO)
        .order_by(Post.publicado_en.desc())
    )

    if categoria_id:
        query = query.filter(Post.categoria_id == categoria_id)
    if autor_id:
        query = query.filter(Post.autor_id == autor_id)

    total = query.count()
    posts = query.offset((page - 1) * limit).limit(limit).all()

    return {
        "items": [
            {
                "post_id": p.id,
                "titulo": p.titulo,
                "slug": p.slug,
                "cuerpo": p.cuerpo,
                "autor": {"autor_id": p.author.id, "nombre": p.author.nombre},
                "categoria": {"categoria_id": p.category.id, "nombre": p.category.nombre, "slug": p.category.slug},
                "publicado_en": fmt_dt(p.publicado_en),
            }
            for p in posts
        ],
        "total_items": total,
    }


@router.get("/api/v1/posts/{slug}", summary="Ver post por slug (público)")
def get_post_public(slug: str, db: Session = Depends(get_db)):
    """
    Devuelve un post publicado por su slug.
    404 si no existe O si no está PUBLICADO (sin distinguir el motivo).
    """
    post = (
        db.query(Post)
        .options(joinedload(Post.author), joinedload(Post.category))
        .filter(Post.slug == slug, Post.estado == EstadoPostEnum.PUBLICADO)
        .first()
    )
    if not post:
        raise HTTPException(status_code=404, detail="Post no encontrado")

    return {
        "post_id": post.id,
        "titulo": post.titulo,
        "slug": post.slug,
        "cuerpo": post.cuerpo,
        "autor": {"autor_id": post.author.id, "nombre": post.author.nombre},
        "categoria": {"categoria_id": post.category.id, "nombre": post.category.nombre, "slug": post.category.slug},
        "publicado_en": fmt_dt(post.publicado_en),
    }
