"""
api_metrics/routers/reports.py v2
Añade: visitantes únicos, avg read time, fuentes de tráfico, ingresos Google Ads.
"""
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, distinct
from sqlalchemy.orm import Session
from shared.database import get_db
from shared.models import Post, PageView, Author, Category, EstadoPostEnum, SiteConfig
from shared.auth import require_admin_or_editor
from shared.errors import fmt_dt

router = APIRouter(prefix="/api/v1/metrics", tags=["Métricas · Reportes"])


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@router.get("/summary", summary="Resumen global de métricas (admin)")
def summary(db: Session = Depends(get_db), cu=Depends(require_admin_or_editor)):
    ahora = _utcnow()
    hoy = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    semana = ahora - timedelta(days=7)
    mes = ahora - timedelta(days=30)

    total = db.query(PageView).count()
    hoy_count = db.query(PageView).filter(PageView.viewed_at >= hoy).count()
    semana_count = db.query(PageView).filter(PageView.viewed_at >= semana).count()
    mes_count = db.query(PageView).filter(PageView.viewed_at >= mes).count()

    # Visitantes únicos (ip_hash distintos)
    unique_total = db.query(func.count(distinct(PageView.ip_hash))).scalar() or 0
    unique_hoy = db.query(func.count(distinct(PageView.ip_hash))).filter(PageView.viewed_at >= hoy).scalar() or 0

    # Tiempo promedio de lectura
    avg_read = db.query(func.avg(PageView.read_time_seconds)).filter(
        PageView.read_time_seconds != None
    ).scalar() or 0

    posts_pub = db.query(Post).filter(Post.estado == EstadoPostEnum.PUBLICADO).count()

    # Ingresos Google Ads desde SiteConfig
    cfg = db.get(SiteConfig, 1)
    ad_revenue = cfg.google_ads_revenue if cfg else 0.0
    ads_enabled = cfg.google_ads_enabled if cfg else False

    return {
        "total_visitas": total,
        "visitas_hoy": hoy_count,
        "visitas_7_dias": semana_count,
        "visitas_30_dias": mes_count,
        "unique_visitors_total": unique_total,
        "unique_visitors_hoy": unique_hoy,
        "avg_read_time_seconds": round(avg_read, 1),
        "posts_publicados": posts_pub,
        "ad_revenue": ad_revenue,
        "ads_enabled": ads_enabled,
    }


@router.get("/daily", summary="Visitas diarias de los últimos N días (admin)")
def daily_views(days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db),
                cu=Depends(require_admin_or_editor)):
    """Devuelve array de {date, views, unique_visitors} para graficar."""
    ahora = _utcnow()
    result = []
    for i in range(days - 1, -1, -1):
        day_start = (ahora - timedelta(days=i)).replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        views = db.query(PageView).filter(
            PageView.viewed_at >= day_start, PageView.viewed_at < day_end
        ).count()
        unique = db.query(func.count(distinct(PageView.ip_hash))).filter(
            PageView.viewed_at >= day_start, PageView.viewed_at < day_end
        ).scalar() or 0
        result.append({
            "date": day_start.strftime("%Y-%m-%d"),
            "views": views,
            "unique_visitors": unique,
        })
    return {"items": result}


@router.get("/popular", summary="Posts más visitados (admin)")
def popular_posts(limit: int = Query(10, ge=1, le=50), db: Session = Depends(get_db),
                  cu=Depends(require_admin_or_editor)):
    rows = (
        db.query(PageView.post_id, func.count(PageView.id).label("visitas"))
        .group_by(PageView.post_id)
        .order_by(func.count(PageView.id).desc())
        .limit(limit).all()
    )
    result = []
    for post_id, visitas in rows:
        p = db.get(Post, post_id)
        if p:
            unique = db.query(func.count(distinct(PageView.ip_hash))).filter(
                PageView.post_id == post_id
            ).scalar() or 0
            result.append({
                "post_id": p.id,
                "titulo": p.titulo,
                "slug": p.slug,
                "estado": p.estado.value,
                "cover_image": p.cover_image,
                "visitas": visitas,
                "unique_visitors": unique,
            })
    return {"items": result}


@router.get("/posts/{post_id}", summary="Métricas de un post específico (admin)")
def post_metrics(post_id: int, db: Session = Depends(get_db), cu=Depends(require_admin_or_editor)):
    p = db.get(Post, post_id)
    if not p:
        raise HTTPException(404, "Post no encontrado")

    ahora = _utcnow()
    total = db.query(PageView).filter(PageView.post_id == post_id).count()
    hoy_count = db.query(PageView).filter(
        PageView.post_id == post_id,
        PageView.viewed_at >= ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    ).count()
    mes_count = db.query(PageView).filter(
        PageView.post_id == post_id,
        PageView.viewed_at >= ahora - timedelta(days=30)
    ).count()
    unique = db.query(func.count(distinct(PageView.ip_hash))).filter(
        PageView.post_id == post_id
    ).scalar() or 0
    avg_read = db.query(func.avg(PageView.read_time_seconds)).filter(
        PageView.post_id == post_id, PageView.read_time_seconds != None
    ).scalar() or 0

    ultimas = (db.query(PageView).filter(PageView.post_id == post_id)
               .order_by(PageView.viewed_at.desc()).limit(10).all())

    return {
        "post_id": p.id,
        "titulo": p.titulo,
        "slug": p.slug,
        "total_visitas": total,
        "unique_visitors": unique,
        "visitas_hoy": hoy_count,
        "visitas_30_dias": mes_count,
        "avg_read_time_seconds": round(avg_read, 1),
        "ultimas_visitas": [{"viewed_at": fmt_dt(v.viewed_at), "referrer": v.referrer} for v in ultimas],
    }


@router.get("/by-category", summary="Visitas por categoría (admin)")
def by_category(db: Session = Depends(get_db), cu=Depends(require_admin_or_editor)):
    rows = (
        db.query(Category.id, Category.nombre, Category.slug, func.count(PageView.id).label("visitas"))
        .join(Post, Post.categoria_id == Category.id)
        .join(PageView, PageView.post_id == Post.id)
        .group_by(Category.id)
        .order_by(func.count(PageView.id).desc()).all()
    )
    return {"items": [{"categoria_id": r[0], "nombre": r[1], "slug": r[2], "visitas": r[3]} for r in rows]}


@router.get("/by-author", summary="Visitas por autor (admin)")
def by_author(db: Session = Depends(get_db), cu=Depends(require_admin_or_editor)):
    rows = (
        db.query(Author.id, Author.nombre, func.count(PageView.id).label("visitas"))
        .join(Post, Post.autor_id == Author.id)
        .join(PageView, PageView.post_id == Post.id)
        .group_by(Author.id)
        .order_by(func.count(PageView.id).desc()).all()
    )
    return {"items": [{"autor_id": r[0], "nombre": r[1], "visitas": r[2]} for r in rows]}


@router.get("/traffic-sources", summary="Fuentes de tráfico (admin)")
def traffic_sources(db: Session = Depends(get_db), cu=Depends(require_admin_or_editor)):
    """Agrupa visitas por referrer (dominio base) para mostrar fuentes de tráfico."""
    rows = db.query(PageView.referrer, func.count(PageView.id).label("visits")).group_by(
        PageView.referrer
    ).order_by(func.count(PageView.id).desc()).limit(10).all()

    total = db.query(PageView).count() or 1
    sources = []
    for ref, visits in rows:
        label = "Directo" if not ref else (ref[:50])
        sources.append({"source": label, "visits": visits, "percent": round(visits / total * 100, 1)})
    return {"items": sources}
