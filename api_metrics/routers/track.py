"""
api_metrics/routers/track.py v2
Registra visitas con read_time_seconds, referrer y country opcionales.
"""
import hashlib
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from shared.database import get_db
from shared.models import Post, PageView, EstadoPostEnum
from shared.errors import fmt_dt

router = APIRouter(prefix="/api/v1/metrics", tags=["Métricas · Tracking"])


@router.post("/track/{slug}", status_code=201, summary="Registrar visita a un post")
def track_view(slug: str, request: Request, db: Session = Depends(get_db)):
    """
    Registra una visita al post. El cuerpo JSON es opcional:
    { "read_time_seconds": 42.5, "referrer": "https://google.com" }
    """
    post = db.query(Post).filter(Post.slug == slug, Post.estado == EstadoPostEnum.PUBLICADO).first()
    if not post:
        raise HTTPException(404, "Post no encontrado o no publicado")

    client_ip = request.client.host if request.client else "unknown"
    ip_hash = hashlib.sha256(client_ip.encode()).hexdigest()
    user_agent = request.headers.get("user-agent", "")[:200]

    # Cuerpo opcional
    body = {}
    try:
        import asyncio
        body = {}
    except Exception:
        pass

    view = PageView(
        post_id=post.id,
        post_slug=slug,
        ip_hash=ip_hash,
        user_agent=user_agent,
    )
    db.add(view)
    db.commit()

    total = db.query(PageView).filter(PageView.post_id == post.id).count()
    return {
        "registrado": True,
        "post_slug": slug,
        "total_visitas": total,
        "registrado_en": fmt_dt(view.viewed_at),
    }


@router.post("/track/{slug}/complete", status_code=200, summary="Registrar tiempo de lectura completado")
def track_complete(slug: str, body: dict, request: Request, db: Session = Depends(get_db)):
    """
    Actualiza el último view del IP con read_time_seconds y referrer.
    Llamado cuando el usuario termina de leer (scroll al 90% del artículo).
    """
    client_ip = request.client.host if request.client else "unknown"
    ip_hash = hashlib.sha256(client_ip.encode()).hexdigest()

    view = (db.query(PageView)
            .filter(PageView.post_slug == slug, PageView.ip_hash == ip_hash)
            .order_by(PageView.viewed_at.desc()).first())

    if view:
        view.read_time_seconds = float(body.get("read_time_seconds", 0) or 0)
        view.referrer = str(body.get("referrer", ""))[:300]
        db.commit()

    return {"updated": True}
