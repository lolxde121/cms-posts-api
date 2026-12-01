"""
api_cms/routers/posts.py - CRUD completo de Posts (admin)
v2: añade cover_image, seo_title, seo_description, seo_tags, subtitulo, template
"""
import base64
import os
import re
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks, Request
from sqlalchemy.orm import Session
from shared.database import get_db
from shared.models import Post, Author, Category, User, EstadoPostEnum
from shared.auth import require_admin_or_editor
from shared.errors import fmt_dt
from api_cms.services.rebuild import trigger_rebuild
import re, os

router = APIRouter(prefix="/api/v1/admin/posts", tags=["CMS · Posts"])

SLUG_RE = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
UPLOADS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "uploads")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _val_titulo(v: str):
    v = v.strip()
    if len(v) < 5 or len(v) > 150:
        raise HTTPException(422, "titulo: debe tener entre 5 y 150 caracteres")
    return v


def _val_cuerpo(v: str):
    v = v.strip()
    if len(v) < 1 or len(v) > 50000:
        raise HTTPException(422, "cuerpo: debe tener entre 1 y 50000 caracteres")
    return v


def _val_slug(v: str):
    if len(v) > 160 or not SLUG_RE.match(v):
        raise HTTPException(422, "slug: solo minúsculas, números y guiones")
    return v


def _post_to_dict_full(p: Post) -> dict:
    return {
        "post_id": p.id,
        "titulo": p.titulo,
        "subtitulo": p.subtitulo,
        "slug": p.slug,
        "cuerpo": p.cuerpo,
        "estado": p.estado.value,
        "autor_id": p.autor_id,
        "categoria_id": p.categoria_id,
        "cover_image": p.cover_image,
        "seo_title": p.seo_title,
        "seo_description": p.seo_description,
        "seo_tags": p.seo_tags,
        "template": p.template,
        "creado_en": fmt_dt(p.creado_en),
        "actualizado_en": fmt_dt(p.actualizado_en),
        "publicado_en": fmt_dt(p.publicado_en),
    }


@router.post("", status_code=201, summary="Crear post (estado inicial: BORRADOR)")
def create_post(body: dict, db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    titulo = _val_titulo(body.get("titulo", ""))
    slug = _val_slug(body.get("slug", ""))
    cuerpo = _val_cuerpo(body.get("cuerpo", " "))
    autor_id = body.get("autor_id")
    categoria_id = body.get("categoria_id")

    if not autor_id or not db.get(Author, autor_id):
        raise HTTPException(422, "autor_id: el autor no existe")
    if not categoria_id or not db.get(Category, categoria_id):
        raise HTTPException(422, "categoria_id: la categoría no existe")
    if db.query(Post).filter(Post.slug == slug).first():
        raise HTTPException(409, "Ya existe un post con ese slug")

    p = Post(
        titulo=titulo, slug=slug, cuerpo=cuerpo,
        autor_id=autor_id, categoria_id=categoria_id,
        estado=EstadoPostEnum.BORRADOR,
        subtitulo=body.get("subtitulo"),
        cover_image=body.get("cover_image"),
        seo_title=body.get("seo_title"),
        seo_description=body.get("seo_description"),
        seo_tags=body.get("seo_tags"),
        template=body.get("template", "minimal"),
    )
    db.add(p); db.commit(); db.refresh(p)
    return {"post_id": p.id, "estado": p.estado.value, "slug": p.slug, "creado_en": fmt_dt(p.creado_en)}


@router.put("/{post_id}", summary="Editar post (no cambia estado)")
def update_post(post_id: int, body: dict, background_tasks: BackgroundTasks,
                db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    p = db.get(Post, post_id)
    if not p:
        raise HTTPException(404, "Post no encontrado")
    if p.estado == EstadoPostEnum.ARCHIVADO:
        raise HTTPException(409, "No se puede editar un post archivado")
    if "slug" in body:
        raise HTTPException(409, "El slug no se puede modificar con PUT")
    if "estado" in body:
        raise HTTPException(422, "El estado solo cambia con /publish, /unpublish o /archive")

    if "autor_id" in body:
        if not db.get(Author, body["autor_id"]):
            raise HTTPException(422, "autor_id: el autor no existe")
        p.autor_id = body["autor_id"]
    if "categoria_id" in body:
        if not db.get(Category, body["categoria_id"]):
            raise HTTPException(422, "categoria_id: la categoría no existe")
        p.categoria_id = body["categoria_id"]
    if "titulo" in body:
        p.titulo = _val_titulo(body["titulo"])
    if "cuerpo" in body:
        p.cuerpo = _val_cuerpo(body["cuerpo"])
    # Campos opcionales nuevos
    for field in ["subtitulo", "cover_image", "seo_title", "seo_description", "seo_tags", "template"]:
        if field in body:
            setattr(p, field, body[field])

    if p.estado == EstadoPostEnum.PUBLICADO:
        if not p.titulo.strip():
            raise HTTPException(422, "El título no puede quedar vacío en un post publicado")

    p.actualizado_en = utcnow()
    db.commit(); db.refresh(p)

    if p.estado == EstadoPostEnum.PUBLICADO:
        background_tasks.add_task(trigger_rebuild)

    return {"post_id": p.id, "estado": p.estado.value, "actualizado_en": fmt_dt(p.actualizado_en)}


@router.post("/{post_id}/publish", summary="Publicar post (BORRADOR → PUBLICADO)")
def publish_post(post_id: int, background_tasks: BackgroundTasks,
                 db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    p = db.get(Post, post_id)
    if not p:
        raise HTTPException(404, "Post no encontrado")
    if p.estado != EstadoPostEnum.BORRADOR:
        raise HTTPException(409, f"El post está en estado {p.estado.value}, no BORRADOR")
    if not p.titulo.strip():
        raise HTTPException(422, "El post debe tener título para publicarse")

    p.estado = EstadoPostEnum.PUBLICADO
    if p.publicado_en is None:
        p.publicado_en = utcnow()
    p.actualizado_en = utcnow()
    db.commit(); db.refresh(p)
    background_tasks.add_task(trigger_rebuild)
    return {"post_id": p.id, "estado": p.estado.value, "publicado_en": fmt_dt(p.publicado_en)}


@router.post("/{post_id}/unpublish", summary="Despublicar (PUBLICADO → BORRADOR)")
def unpublish_post(post_id: int, background_tasks: BackgroundTasks,
                   db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    p = db.get(Post, post_id)
    if not p:
        raise HTTPException(404, "Post no encontrado")
    if p.estado != EstadoPostEnum.PUBLICADO:
        raise HTTPException(409, f"El post está en estado {p.estado.value}")
    p.estado = EstadoPostEnum.BORRADOR
    p.actualizado_en = utcnow()
    db.commit(); db.refresh(p)
    background_tasks.add_task(trigger_rebuild)
    return {"post_id": p.id, "estado": p.estado.value, "actualizado_en": fmt_dt(p.actualizado_en)}


@router.post("/{post_id}/archive", summary="Archivar (PUBLICADO → ARCHIVADO, terminal)")
def archive_post(post_id: int, background_tasks: BackgroundTasks,
                 db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    p = db.get(Post, post_id)
    if not p:
        raise HTTPException(404, "Post no encontrado")
    if p.estado != EstadoPostEnum.PUBLICADO:
        raise HTTPException(409, f"El post está en estado {p.estado.value}")
    p.estado = EstadoPostEnum.ARCHIVADO
    p.actualizado_en = utcnow()
    db.commit(); db.refresh(p)
    background_tasks.add_task(trigger_rebuild)
    return {"post_id": p.id, "estado": p.estado.value, "actualizado_en": fmt_dt(p.actualizado_en)}


@router.delete("/{post_id}", status_code=204, summary="Eliminar post (solo borradores sin historial)")
def delete_post(post_id: int, db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    p = db.get(Post, post_id)
    if not p:
        raise HTTPException(404, "Post no encontrado")
    if p.estado in (EstadoPostEnum.PUBLICADO, EstadoPostEnum.ARCHIVADO):
        raise HTTPException(409, f"No se puede eliminar: estado {p.estado.value}")
    if p.publicado_en is not None:
        raise HTTPException(409, "No se puede eliminar: el post tuvo visibilidad pública")
    db.delete(p); db.commit()


@router.get("", summary="Listar posts (todos los estados, paginado, filtrable)")
def list_posts(estado: str = Query(None), categoria_id: int = Query(None),
               autor_id: int = Query(None), q: str = Query(None),
               page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100),
               db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    if estado:
        valid = [e.value for e in EstadoPostEnum]
        if estado not in valid:
            raise HTTPException(422, f"estado debe ser: {', '.join(valid)}")

    query = db.query(Post)
    if estado:
        query = query.filter(Post.estado == EstadoPostEnum(estado))
    if categoria_id:
        query = query.filter(Post.categoria_id == categoria_id)
    if autor_id:
        query = query.filter(Post.autor_id == autor_id)
    if q:
        query = query.filter(Post.titulo.ilike(f"%{q}%"))

    total = query.count()
    posts = query.order_by(Post.actualizado_en.desc()).offset((page - 1) * limit).limit(limit).all()
    return {
        "items": [{
            "post_id": p.id, "titulo": p.titulo, "subtitulo": p.subtitulo,
            "slug": p.slug, "estado": p.estado.value,
            "autor_id": p.autor_id, "categoria_id": p.categoria_id,
            "cover_image": p.cover_image, "template": p.template,
            "actualizado_en": fmt_dt(p.actualizado_en),
            "publicado_en": fmt_dt(p.publicado_en),
        } for p in posts],
        "total_items": total
    }


@router.post("/upload-image", summary="Subir imagen de portada desde archivo")
def upload_cover_image(body: dict, request: Request, cu: User = Depends(require_admin_or_editor)):
    """Recibe {filename, data_base64}, guarda en uploads/ y devuelve la URL pública."""
    data_b64 = (body.get("data_base64") or "").strip()
    filename = (body.get("filename") or "cover.png").strip()
    if not data_b64:
        raise HTTPException(422, "Falta el contenido de la imagen")

    if "," in data_b64:
        header, data_b64 = data_b64.split(",", 1)
    try:
        raw = base64.b64decode(data_b64)
    except Exception:
        raise HTTPException(422, "Imagen base64 inválida")

    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(422, "La imagen no puede superar 5 MB")

    ext = os.path.splitext(filename)[1].lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
        ext = ".png"

    uploads_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "uploads"))
    os.makedirs(uploads_dir, exist_ok=True)
    safe_name = f"cover_{uuid.uuid4().hex[:12]}{ext}"
    with open(os.path.join(uploads_dir, safe_name), "wb") as f:
        f.write(raw)

    base = (os.getenv("PUBLIC_CMS_URL") or str(request.base_url)).rstrip("/")
    return {"url": f"{base}/uploads/{safe_name}"}


@router.get("/{post_id}", summary="Ver detalle completo de un post")
def get_post(post_id: int, db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    p = db.get(Post, post_id)
    if not p:
        raise HTTPException(404, "Post no encontrado")
    return _post_to_dict_full(p)


@router.patch("/{post_id}/cover", summary="Establecer URL de imagen de portada")
def set_cover(post_id: int, body: dict, db: Session = Depends(get_db),
              cu: User = Depends(require_admin_or_editor)):
    """Acepta {cover_image: 'https://...'} — URL de imagen ya hospedada."""
    p = db.get(Post, post_id)
    if not p:
        raise HTTPException(404, "Post no encontrado")
    p.cover_image = body.get("cover_image", "")[:500]
    p.actualizado_en = utcnow()
    db.commit()
    return {"cover_image": p.cover_image}
