"""
api_cms/routers/integrations.py
Gestión de la configuración del sitio e integraciones externas:
GitHub Pages, Vercel, Google Analytics, Google Ads y contenido de la Landing.
Un único registro en site_configs (id=1) y landing_contents (id=1).
"""
import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from shared.database import get_db
from shared.models import SiteConfig, User
from shared.auth import require_admin, require_admin_or_editor
from shared.errors import fmt_dt
from shared.landing_defaults import get_or_create_landing, landing_to_dict

router = APIRouter(prefix="/api/v1/admin/site", tags=["CMS · Configuración del sitio"])


def _get_or_create_config(db: Session) -> SiteConfig:
    cfg = db.get(SiteConfig, 1)
    if not cfg:
        cfg = SiteConfig(id=1)
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def _cfg_to_dict(cfg: SiteConfig) -> dict:
    return {
        "site_name": cfg.site_name,
        "site_url": cfg.site_url,
        "hosting_provider": cfg.hosting_provider,
        "github_repo": cfg.github_repo,
        "github_branch": cfg.github_branch,
        "github_token_set": bool(cfg.github_token),
        "vercel_project_id": cfg.vercel_project_id,
        "vercel_token_set": bool(cfg.vercel_token),
        "custom_domain": cfg.custom_domain,
        "ga_measurement_id": cfg.ga_measurement_id,
        "ga_enabled": cfg.ga_enabled,
        "google_ads_id": cfg.google_ads_id,
        "google_ads_enabled": cfg.google_ads_enabled,
        "google_ads_revenue": cfg.google_ads_revenue,
        "default_template": cfg.default_template,
        "rebuild_webhook_url": cfg.rebuild_webhook_url,
        "actualizado_en": fmt_dt(cfg.actualizado_en),
    }


@router.get("/config", summary="Ver configuración del sitio")
def get_config(db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    return _cfg_to_dict(_get_or_create_config(db))


@router.patch("/config", summary="Actualizar configuración del sitio (admin)")
def update_config(body: dict, db: Session = Depends(get_db), cu: User = Depends(require_admin)):
    cfg = _get_or_create_config(db)
    allowed = [
        "site_name", "site_url", "hosting_provider", "github_repo", "github_branch",
        "github_token", "vercel_token", "vercel_project_id", "custom_domain",
        "ga_measurement_id", "ga_enabled", "google_ads_id", "google_ads_enabled",
        "google_ads_revenue", "default_template", "rebuild_webhook_url",
    ]
    for key in allowed:
        if key in body:
            setattr(cfg, key, body[key])
    db.commit()
    db.refresh(cfg)
    return _cfg_to_dict(cfg)


@router.get("/templates", summary="Listar plantillas disponibles")
def list_templates(cu: User = Depends(require_admin_or_editor)):
    """Plantillas estáticas disponibles para el generador de sitios."""
    return {
        "items": [
            {
                "id": "minimal",
                "name": "Blog Minimalista",
                "description": "Diseño limpio, tipografía elegante, fondo blanco.",
                "preview_url": "/templates/minimal.png",
                "category": "blog",
            },
            {
                "id": "landing",
                "name": "Landing Page",
                "description": "Página de aterrizaje con héroe, features y CTA.",
                "preview_url": "/templates/landing.png",
                "category": "marketing",
            },
            {
                "id": "magazine",
                "name": "Revista Digital",
                "description": "Layout de múltiples columnas estilo revista.",
                "preview_url": "/templates/magazine.png",
                "category": "blog",
            },
            {
                "id": "portfolio",
                "name": "Portfolio",
                "description": "Muestra proyectos con galería y sección de contacto.",
                "preview_url": "/templates/portfolio.png",
                "category": "portfolio",
            },
        ]
    }


@router.get("/landing", summary="Obtener contenido administrable de la landing")
def get_landing(db: Session = Depends(get_db), cu: User = Depends(require_admin_or_editor)):
    return landing_to_dict(get_or_create_landing(db))


@router.put("/landing", summary="Actualizar contenido administrable de la landing (admin)")
def update_landing(body: dict, db: Session = Depends(get_db), cu: User = Depends(require_admin)):
    row = get_or_create_landing(db)
    for field in ["hero_name", "hero_role", "hero_bio", "avatar_url", "email", "github_url", "blog_url", "landing_url"]:
        if field in body and body[field] is not None:
            setattr(row, field, str(body[field]).strip())

    for key, attr in [
        ("stats", "stats_json"),
        ("courses", "courses_json"),
        ("projects", "projects_json"),
        ("events", "events_json"),
    ]:
        if key in body:
            if not isinstance(body[key], list):
                raise HTTPException(422, f"'{key}' debe ser una lista")
            setattr(row, attr, json.dumps(body[key], ensure_ascii=False))

    db.commit()
    db.refresh(row)
    return landing_to_dict(row)
