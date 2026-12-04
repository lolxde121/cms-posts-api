"""
api_build/routers/deploy.py
Generación del sitio estático, despliegue real (GitHub Pages / Vercel / local) e historial de builds.
"""
import base64
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
import httpx
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from shared.database import get_db, SessionLocal
from shared.models import BuildLog, BuildStatusEnum, Post, EstadoPostEnum, SiteConfig
from shared.errors import fmt_dt
from api_build.services.static_generator import generate_static_site, OUTPUT_DIR

router = APIRouter(prefix="/api/v1/build", tags=["Build · Deploy"])


def resolve_public_url(cfg: SiteConfig | None, slug: str | None = None) -> str:
    """Devuelve la URL pública real según la configuración o el servidor local /site/."""
    suffix = f"posts/{slug}.html" if slug else ""
    if cfg:
        if cfg.custom_domain and cfg.custom_domain.strip():
            base = f"https://{cfg.custom_domain.strip().rstrip('/')}"
            return f"{base}/{suffix}" if suffix else base
        if cfg.hosting_provider == "github_pages" and cfg.github_repo and "/" in cfg.github_repo and cfg.github_token:
            owner, repo = cfg.github_repo.strip().split("/", 1)
            base = f"https://{owner}.github.io/{repo}"
            return f"{base}/{suffix}" if suffix else base
        if cfg.site_url and cfg.site_url.strip() and "example.com" not in cfg.site_url:
            base = cfg.site_url.strip().rstrip("/")
            return f"{base}/{suffix}" if suffix else base
    build_base = os.getenv("PUBLIC_BUILD_URL", "http://localhost:8002").rstrip("/")
    return f"{build_base}/site/{suffix}" if suffix else f"{build_base}/site/"


@router.get("/deploy-info", summary="URL pública activa y proveedor de despliegue")
def deploy_info(slug: str | None = None, db: Session = Depends(get_db)):
    cfg = db.get(SiteConfig, 1)
    last = db.query(BuildLog).order_by(BuildLog.iniciado_en.desc()).first()
    return {
        "provider": (cfg.hosting_provider if cfg else None) or "local",
        "public_url": resolve_public_url(cfg, slug),
        "site_url": resolve_public_url(cfg, None),
        "github_configured": bool(cfg and cfg.github_token and cfg.github_repo),
        "vercel_configured": bool(cfg and (cfg.vercel_token or cfg.rebuild_webhook_url)),
        "last_build_status": last.status.value if last else None,
        "last_build_at": fmt_dt(last.iniciado_en) if last else None,
    }


@router.get("/history", summary="Historial de builds recientes")
def build_history(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    logs = db.query(BuildLog).order_by(BuildLog.iniciado_en.desc()).limit(limit).all()
    return {
        "items": [
            {
                "id": log.id,
                "status": log.status.value,
                "provider": log.provider,
                "triggered_by": log.triggered_by,
                "message": log.message,
                "duration_ms": log.duration_ms,
                "iniciado_en": fmt_dt(log.iniciado_en),
                "terminado_en": fmt_dt(log.terminado_en),
            }
            for log in logs
        ]
    }


async def _push_files_to_github(cfg: SiteConfig, files: list[Path]) -> str:
    """Sube los archivos HTML generados a la rama configurada usando GitHub Contents API."""
    repo = cfg.github_repo.strip()
    branch = (cfg.github_branch or "gh-pages").strip()
    headers = {
        "Authorization": f"Bearer {cfg.github_token.strip()}",
        "Accept": "application/vnd.github+json",
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        for file_path in files:
            rel = file_path.relative_to(OUTPUT_DIR).as_posix()
            url = f"https://api.github.com/repos/{repo}/contents/{rel}"
            sha = None
            get_r = await client.get(url, params={"ref": branch}, headers=headers)
            if get_r.status_code == 200:
                sha = get_r.json().get("sha")
            payload = {
                "message": f"CMS deploy: {rel}",
                "content": base64.b64encode(file_path.read_bytes()).decode("ascii"),
                "branch": branch,
            }
            if sha:
                payload["sha"] = sha
            put_r = await client.put(url, json=payload, headers=headers)
            if put_r.status_code not in (200, 201):
                raise RuntimeError(f"GitHub HTTP {put_r.status_code}: {put_r.text[:120]}")
    owner, rname = repo.split("/", 1)
    return f"Publicado en https://{owner}.github.io/{rname}/ ({len(files)} archivos)"


UPLOADS_DIR = Path(__file__).resolve().parents[2] / "uploads"
_UPLOAD_URL_RE = re.compile(r"(?:https?://[^/\s)\"']+)?/uploads/([A-Za-z0-9._-]+)")


def _yaml_escape(text: str) -> str:
    return (text or "").replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip()


def _rewrite_upload_urls(text: str, out: dict[str, bytes], uploads_dir: Path = UPLOADS_DIR) -> str:
    """Reescribe URLs locales /uploads/... a rutas públicas de Next.js y adjunta los binarios."""
    if not text:
        return text

    def _replace(match: re.Match) -> str:
        filename = match.group(1)
        local_file = uploads_dir / filename
        if local_file.is_file():
            out[f"public/uploads/{filename}"] = local_file.read_bytes()
            return f"/uploads/{filename}"
        return match.group(0)

    return _UPLOAD_URL_RE.sub(_replace, text)


def _build_markdown_posts(db: Session, uploads_dir: Path = UPLOADS_DIR) -> dict[str, bytes]:
    """Convierte los posts PUBLICADOS en archivos posts/{slug}.md y adjunta imágenes locales en public/uploads/."""
    posts = (
        db.query(Post)
        .filter(Post.estado == EstadoPostEnum.PUBLICADO)
        .order_by(Post.publicado_en.desc())
        .all()
    )
    out: dict[str, bytes] = {}
    for p in posts:
        dt = (p.publicado_en or p.creado_en or datetime.now(timezone.utc)).strftime("%Y-%m-%d")
        desc = _yaml_escape(p.seo_description or p.subtitulo or p.titulo)
        title = _yaml_escape(p.titulo)
        cover_url = _rewrite_upload_urls(p.cover_image or "", out, uploads_dir)
        body_md = _rewrite_upload_urls(p.cuerpo or "", out, uploads_dir)
        cover_line = f'cover_image: "{_yaml_escape(cover_url)}"\n' if cover_url else ""
        md = f'---\ntitle: "{title}"\ndate: "{dt}"\ndescription: "{desc}"\n{cover_line}---\n\n{body_md}\n'
        out[f"posts/{p.slug}.md"] = md.encode("utf-8")
    return out


def _collect_unpublished_markdown_paths(db: Session) -> list[str]:
    """Devuelve las rutas posts/{slug}.md de posts en el CMS que no están PUBLICADO (BORRADOR o ARCHIVADO)."""
    posts = (
        db.query(Post)
        .filter(Post.estado != EstadoPostEnum.PUBLICADO)
        .all()
    )
    return [f"posts/{p.slug}.md" for p in posts]


async def _push_markdown_to_github(
    cfg: SiteConfig,
    md_files: dict[str, bytes],
    delete_paths: list[str] | None = None,
) -> str:
    """Sincroniza posts/{slug}.md (publicados) y elimina de GitHub los archivados/borradores del CMS."""
    repo = cfg.github_repo.strip()
    branch = (cfg.github_branch or "main").strip()
    headers = {
        "Authorization": f"Bearer {cfg.github_token.strip()}",
        "Accept": "application/vnd.github+json",
    }
    updated = 0
    deleted = 0
    async with httpx.AsyncClient(timeout=15.0) as client:
        for rel_path, raw_bytes in md_files.items():
            url = f"https://api.github.com/repos/{repo}/contents/{rel_path}"
            b64_new = base64.b64encode(raw_bytes).decode("ascii")
            sha = None
            get_r = await client.get(url, params={"ref": branch}, headers=headers)
            if get_r.status_code == 200:
                data = get_r.json()
                sha = data.get("sha")
                existing_b64 = (data.get("content") or "").replace("\n", "")
                if existing_b64 == b64_new:
                    continue
            payload = {
                "message": f"CMS publish: {rel_path}",
                "content": b64_new,
                "branch": branch,
            }
            if sha:
                payload["sha"] = sha
            put_r = await client.put(url, json=payload, headers=headers)
            if put_r.status_code not in (200, 201):
                raise RuntimeError(f"GitHub HTTP {put_r.status_code}: {put_r.text[:120]}")
            updated += 1

        for rel_path in delete_paths or []:
            if rel_path in md_files:
                continue
            url = f"https://api.github.com/repos/{repo}/contents/{rel_path}"
            get_r = await client.get(url, params={"ref": branch}, headers=headers)
            if get_r.status_code == 200:
                sha = get_r.json().get("sha")
                if sha:
                    del_r = await client.request(
                        "DELETE",
                        url,
                        json={
                            "message": f"CMS archive/unpublish: {rel_path}",
                            "sha": sha,
                            "branch": branch,
                        },
                        headers=headers,
                    )
                    if del_r.status_code not in (200, 204):
                        raise RuntimeError(f"GitHub DELETE HTTP {del_r.status_code}: {del_r.text[:120]}")
                    deleted += 1

    return (
        f"Markdown sincronizado en {repo} ({branch}): "
        f"{updated} actualizado(s), {deleted} eliminado(s), {len(md_files)} total"
    )


async def run_build_and_log(db_factory, triggered_by: str = "manual"):
    """Genera el sitio estático real, despliega si hay credenciales y guarda BuildLog."""
    db = SessionLocal()
    try:
        cfg = db.get(SiteConfig, 1)
        provider = (cfg.hosting_provider if cfg else None) or "local"
        log = BuildLog(status=BuildStatusEnum.RUNNING, provider=provider, triggered_by=triggered_by)
        db.add(log)
        db.commit()
        db.refresh(log)

        t0 = time.time()
        status = BuildStatusEnum.SUCCESS
        files = generate_static_site(db)
        message = f"Sitio estático generado ({len(files)} archivos en /site/)"

        webhook_url = (cfg.rebuild_webhook_url if cfg else None) or os.getenv("REBUILD_WEBHOOK_URL", "")
        if provider == "github_markdown" and cfg and cfg.github_token and cfg.github_repo and "/" in cfg.github_repo:
            try:
                md_files = _build_markdown_posts(db)
                delete_paths = _collect_unpublished_markdown_paths(db)
                message = await _push_markdown_to_github(cfg, md_files, delete_paths)
            except Exception as e:
                status = BuildStatusEnum.FAILED
                message = f"Error GitHub Markdown: {str(e)[:180]}"
        elif provider == "github_pages" and cfg and cfg.github_token and cfg.github_repo and "/" in cfg.github_repo:
            try:
                message = await _push_files_to_github(cfg, files)
            except Exception as e:
                status = BuildStatusEnum.FAILED
                message = f"Error GitHub Pages: {str(e)[:180]}"
        elif webhook_url and webhook_url.strip():
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    r = await client.post(webhook_url.strip())
                    message = f"Webhook Vercel/Deploy OK (HTTP {r.status_code}) · {len(files)} HTML"
            except Exception as e:
                status = BuildStatusEnum.FAILED
                err_detail = str(e) or type(e).__name__
                message = f"Error webhook: {err_detail[:180]}"

        duration = int((time.time() - t0) * 1000)
        log.status = status
        log.message = message
        log.duration_ms = duration
        log.terminado_en = datetime.now(timezone.utc).replace(tzinfo=None)
        db.commit()
        print(f"🏗  Build #{log.id}: {status.value} — {message}")
    finally:
        db.close()
