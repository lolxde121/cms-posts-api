"""
api_build/services/static_generator.py
Genera archivos HTML estáticos reales en dist_static/ a partir de los posts PUBLICADOS.
Incluye script ligero de tracking hacia api_metrics y Google Analytics si está habilitado.
"""
import html
import os
import re
from pathlib import Path
from sqlalchemy.orm import Session
from shared.models import Post, SiteConfig, EstadoPostEnum

OUTPUT_DIR = Path("dist_static")


def _safe_url(raw_url: str) -> str | None:
    """Valida que la URL use http(s) o ruta relativa antes de renderizarla."""
    u = html.unescape(raw_url.strip())
    if u.startswith(("https://", "http://", "/")):
        return html.escape(u, quote=True)
    return None


def _render_inline_md(raw: str) -> str:
    """Convierte sintaxis Markdown en línea (imágenes, enlaces, negrita, cursiva, código)."""
    esc = html.escape(raw)
    esc = re.sub(
        r"!\[([^\]]*)\]\(([^)\s]+)\)",
        lambda m: (
            f'<img class="body-img" src="{u}" alt="{m.group(1)}" />'
            if (u := _safe_url(m.group(2))) else m.group(0)
        ),
        esc,
    )
    esc = re.sub(
        r"\[([^\]]+)\]\(([^)\s]+)\)",
        lambda m: (
            f'<a href="{u}" target="_blank" rel="noopener noreferrer">{m.group(1)}</a>'
            if (u := _safe_url(m.group(2))) else m.group(0)
        ),
        esc,
    )
    esc = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc)
    esc = re.sub(r"\*(.+?)\*", r"<em>\1</em>", esc)
    esc = re.sub(r"`([^`]+)`", r"<code>\1</code>", esc)
    return esc


def _md_to_html(text: str) -> str:
    """Conversor ligero de Markdown a HTML seguro para el sitio estático."""
    if not text:
        return ""
    blocks = []

    def _save_code(match):
        lang = html.escape(match.group(1) or "")
        code = html.escape(match.group(2))
        hdr = f'<div class="code-lang">{lang}</div>' if lang else ""
        blocks.append(f'<div class="code-box">{hdr}<pre><code>{code}</code></pre></div>')
        return f"@@CODE_{len(blocks) - 1}@@"

    processed = re.sub(r"```([\w.-]*)\n([\s\S]*?)```", _save_code, text)
    lines = []
    for raw_line in processed.splitlines():
        line = raw_line.strip()
        if line.startswith("@@CODE_") and line.endswith("@@"):
            lines.append(line)
        elif line.startswith("### "):
            lines.append(f"<h3>{_render_inline_md(line[4:])}</h3>")
        elif line.startswith("## "):
            lines.append(f"<h2>{_render_inline_md(line[3:])}</h2>")
        elif line.startswith("# "):
            lines.append(f"<h1>{_render_inline_md(line[2:])}</h1>")
        elif line.startswith("> "):
            lines.append(f"<blockquote>{_render_inline_md(line[2:])}</blockquote>")
        elif line.startswith("- ") or line.startswith("* "):
            lines.append(f"<li>{_render_inline_md(line[2:])}</li>")
        elif line:
            lines.append(f"<p>{_render_inline_md(line)}</p>")

    out = "\n".join(lines)
    for idx, blk in enumerate(blocks):
        out = out.replace(f"@@CODE_{idx}@@", blk)
    return out


_BASE_CSS = """
  :root { --accent: #2563EB; --bg: #F8FAFC; --card: #FFFFFF; --border: #E2E8F0; --text: #1E293B; --muted: #64748B; }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: Inter, system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); line-height: 1.65; }
  .wrap { max-width: 780px; margin: 0 auto; padding: 32px 20px; }
  header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 32px; }
  header a { text-decoration: none; color: var(--text); font-weight: 700; font-size: 1.1rem; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 16px; padding: 28px; margin-bottom: 18px; }
  .cat { font-size: 11px; font-weight: 700; letter-spacing: .06em; color: var(--accent); text-transform: uppercase; }
  h1 { font-size: 2rem; line-height: 1.2; margin: 8px 0 10px; }
  h2 { font-size: 1.3rem; margin-top: 28px; }
  .sub { color: var(--muted); font-size: 1.05rem; margin-bottom: 20px; }
  .meta { font-size: 13px; color: var(--muted); margin-bottom: 20px; }
  img.cover { width: 100%; max-height: 320px; object-fit: cover; border-radius: 12px; margin-bottom: 20px; border: 1px solid var(--border); }
  img.card-cover { width: 100%; max-height: 200px; object-fit: cover; border-radius: 10px; margin-bottom: 14px; border: 1px solid var(--border); display: block; }
  img.body-img { max-width: 100%; height: auto; border-radius: 12px; margin: 16px 0; border: 1px solid var(--border); display: block; }
  blockquote { border-left: 3px solid var(--accent); margin: 16px 0; padding-left: 14px; color: var(--muted); font-style: italic; }
  .code-box { background: #F8FAFC; border: 1px solid var(--border); border-radius: 12px; margin: 16px 0; overflow: hidden; }
  .code-lang { font-size: 11px; color: var(--muted); padding: 8px 14px 0; font-family: monospace; }
  pre { margin: 0; padding: 12px 14px; overflow-x: auto; font-size: 13px; }
  code { background: #F1F5F9; padding: 2px 5px; border-radius: 5px; font-size: 0.9em; }
  pre code { background: none; padding: 0; }
  a.post-link { color: inherit; text-decoration: none; display: block; }
  a.post-link:hover h2 { color: var(--accent); }
"""


def _ga_snippet(cfg: SiteConfig | None) -> str:
    if not cfg or not cfg.ga_enabled or not cfg.ga_measurement_id:
        return ""
    gid = html.escape(cfg.ga_measurement_id)
    return (
        f'<script async src="https://www.googletagmanager.com/gtag/js?id={gid}"></script>'
        f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}"
        f"gtag('js',new Date());gtag('config','{gid}');</script>"
    )


def generate_static_site(db: Session, output_dir: Path = OUTPUT_DIR) -> list[Path]:
    """Genera index.html y posts/{slug}.html para todos los posts PUBLICADOS."""
    posts_dir = output_dir / "posts"
    posts_dir.mkdir(parents=True, exist_ok=True)

    cfg = db.get(SiteConfig, 1)
    site_name = html.escape((cfg.site_name if cfg else None) or "Mi Blog")
    metrics_url = os.getenv("METRICS_API_URL", "http://localhost:8003").rstrip("/")
    ga_html = _ga_snippet(cfg)

    posts = (
        db.query(Post)
        .filter(Post.estado == EstadoPostEnum.PUBLICADO)
        .order_by(Post.publicado_en.desc())
        .all()
    )

    generated: list[Path] = []
    cards_html = []

    for post in posts:
        cat_name = html.escape(post.category.nombre if post.category else "General")
        author_name = html.escape(post.author.nombre if post.author else "Equipo")
        pub_date = (post.publicado_en or post.creado_en).strftime("%d %b %Y")
        cover_html = (
            f'<img class="cover" src="{html.escape(post.cover_image)}" alt="{html.escape(post.titulo)}" />'
            if post.cover_image else ""
        )
        sub_html = f'<p class="sub">{html.escape(post.subtitulo)}</p>' if post.subtitulo else ""
        body_html = _md_to_html(post.cuerpo)
        seo_desc = html.escape(post.seo_description or post.subtitulo or post.titulo)

        # Script de tracking automático hacia api_metrics
        track_script = f"""
<script>
  (function() {{
    var t0 = Date.now();
    fetch('{metrics_url}/api/v1/metrics/track/{post.slug}', {{ method: 'POST' }}).catch(function(){{}});
    window.addEventListener('beforeunload', function() {{
      var sec = Math.round((Date.now() - t0) / 1000);
      navigator.sendBeacon && navigator.sendBeacon(
        '{metrics_url}/api/v1/metrics/track/{post.slug}/complete',
        new Blob([JSON.stringify({{ read_time_seconds: sec, referrer: document.referrer }})], {{ type: 'application/json' }})
      );
    }});
  }})();
</script>"""

        post_html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="description" content="{seo_desc}" />
  <title>{html.escape(post.seo_title or post.titulo)} — {site_name}</title>
  <style>{_BASE_CSS}</style>
  {ga_html}
</head>
<body>
  <div class="wrap">
    <header>
      <a href="../index.html">← {site_name}</a>
      <span class="meta">Publicado · {pub_date}</span>
    </header>
    <article class="card">
      <div class="cat">{cat_name} · {html.escape(post.template or 'minimal')}</div>
      <h1>{html.escape(post.titulo)}</h1>
      {sub_html}
      <div class="meta">Por {author_name}</div>
      {cover_html}
      <div>{body_html}</div>
    </article>
  </div>
  {track_script}
</body>
</html>"""

        post_file = posts_dir / f"{post.slug}.html"
        post_file.write_text(post_html, encoding="utf-8")
        generated.append(post_file)

        card_cover_html = (
            f'<img class="card-cover" src="{html.escape(post.cover_image)}" alt="{html.escape(post.titulo)}" />'
            if post.cover_image else ""
        )
        cards_html.append(f"""
    <article class="card">
      <a class="post-link" href="posts/{post.slug}.html">
        {card_cover_html}
        <div class="cat">{cat_name} · {pub_date}</div>
        <h2 style="margin:6px 0 8px;">{html.escape(post.titulo)}</h2>
        {sub_html}
        <div class="meta" style="margin-bottom:0;">Por {author_name} · Leer artículo →</div>
      </a>
    </article>""")

    index_html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{site_name}</title>
  <style>{_BASE_CSS}</style>
  {ga_html}
</head>
<body>
  <div class="wrap">
    <header>
      <a href="index.html">{site_name}</a>
      <span class="meta">{len(posts)} artículos publicados</span>
    </header>
    {''.join(cards_html) or '<div class="card"><p>Aún no hay posts publicados.</p></div>'}
  </div>
</body>
</html>"""

    index_file = output_dir / "index.html"
    index_file.write_text(index_html, encoding="utf-8")
    generated.append(index_file)
    return generated
