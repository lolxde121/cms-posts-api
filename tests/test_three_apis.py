"""
tests/test_three_apis.py
Pruebas integradas de extremo a extremo para las 3 APIs (CMS, Build, Metrics).
"""
import os
import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("SECRET_KEY", "test-secret-key-pytest")
os.environ.setdefault("REBUILD_WEBHOOK_URL", "")

from api_cms.main import app as cms_app
from api_build.main import app as build_app
from api_metrics.main import app as metrics_app


@pytest.fixture(scope="module")
def clients():
    with (
        TestClient(cms_app) as cms,
        TestClient(build_app) as build,
        TestClient(metrics_app) as metrics,
    ):
        yield cms, build, metrics


def _login(cms: TestClient, email: str, password: str = "Test1234!") -> dict:
    res = cms.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_all_apis(clients):
    cms, build, metrics = clients
    assert cms.get("/health").json()["api"] == "cms"
    assert build.get("/health").json()["api"] == "build"
    assert metrics.get("/health").json()["api"] == "metrics"


def test_auth_and_permissions(clients):
    cms, _, _ = clients
    # Sin token -> 401 con formato unificado
    r_no_auth = cms.get("/api/v1/admin/posts")
    assert r_no_auth.status_code == 401
    assert "error" in r_no_auth.json()
    assert r_no_auth.json()["error"]["code"] == "UNAUTHORIZED"

    # EDITOR no puede modificar configuración del sitio -> 403
    editor_hdrs = _login(cms, "editor@test.com")
    r_forbidden = cms.patch("/api/v1/admin/site/config", json={"site_name": "Hack"}, headers=editor_hdrs)
    assert r_forbidden.status_code == 403
    assert r_forbidden.json()["error"]["code"] == "FORBIDDEN"


def test_e2e_post_publish_build_and_metrics(clients):
    cms, build, metrics = clients
    admin_hdrs = _login(cms, "admin@test.com")

    # 1. Consultar autores y categorías existentes del seed
    authors = cms.get("/api/v1/admin/authors", headers=admin_hdrs).json()["items"]
    cats = cms.get("/api/v1/admin/categories", headers=admin_hdrs).json()["items"]
    assert len(authors) >= 1 and len(cats) >= 1

    # 2. Crear un post en borrador
    slug = "e2e-test-post-flow"
    r_create = cms.post(
        "/api/v1/admin/posts",
        json={
            "titulo": "Post de prueba E2E completo",
            "subtitulo": "Verificando flujo entre las 3 APIs",
            "slug": slug,
            "cuerpo": "Contenido de prueba para validar CMS, Build y Metrics.",
            "autor_id": authors[0]["autor_id"],
            "categoria_id": cats[0]["categoria_id"],
            "template": "minimal",
        },
        headers=admin_hdrs,
    )
    # Si ya existía de una corrida previa, usar un slug único
    if r_create.status_code == 409:
        import time
        slug = f"e2e-test-post-{int(time.time())}"
        r_create = cms.post(
            "/api/v1/admin/posts",
            json={
                "titulo": "Post de prueba E2E completo",
                "subtitulo": "Verificando flujo entre las 3 APIs",
                "slug": slug,
                "cuerpo": "Contenido de prueba para validar CMS, Build y Metrics.",
                "autor_id": authors[0]["autor_id"],
                "categoria_id": cats[0]["categoria_id"],
                "template": "minimal",
            },
            headers=admin_hdrs,
        )
    assert r_create.status_code == 201, r_create.text
    post_id = r_create.json()["post_id"]
    assert r_create.json()["estado"] == "BORRADOR"

    # 3. Publicar el post
    r_pub = cms.post(f"/api/v1/admin/posts/{post_id}/publish", headers=admin_hdrs)
    assert r_pub.status_code == 200, r_pub.text
    assert r_pub.json()["estado"] == "PUBLICADO"

    # 4. Verificar que aparece en api_build (endpoints públicos sin token)
    r_public = build.get(f"/api/v1/posts/{slug}")
    assert r_public.status_code == 200, r_public.text
    assert r_public.json()["slug"] == slug

    # 5. Disparar build y verificar historial + sitio estático generado en api_build
    r_trig = build.post("/api/v1/build/trigger", json={"triggered_by": slug})
    assert r_trig.status_code in (200, 202), r_trig.text
    r_hist = build.get("/api/v1/build/history")
    assert r_hist.status_code == 200
    assert len(r_hist.json()["items"]) >= 1

    r_info = build.get(f"/api/v1/build/deploy-info?slug={slug}")
    assert r_info.status_code == 200
    assert slug in r_info.json()["public_url"]

    r_static_idx = build.get("/site/")
    assert r_static_idx.status_code == 200
    r_static_post = build.get(f"/site/posts/{slug}.html")
    assert r_static_post.status_code == 200
    assert "Post de prueba E2E completo" in r_static_post.text

    # 6. Registrar visita y tiempo de lectura en api_metrics
    r_track = metrics.post(f"/api/v1/metrics/track/{slug}")
    assert r_track.status_code == 201, r_track.text
    assert r_track.json()["registrado"] is True

    r_comp = metrics.post(
        f"/api/v1/metrics/track/{slug}/complete",
        json={"read_time_seconds": 95, "referrer": "https://google.com"},
    )
    assert r_comp.status_code == 200

    # 7. Consultar reportes en api_metrics
    r_sum = metrics.get("/api/v1/metrics/summary", headers=admin_hdrs)
    assert r_sum.status_code == 200
    assert r_sum.json()["total_visitas"] >= 1

    r_daily = metrics.get("/api/v1/metrics/daily?days=7", headers=admin_hdrs)
    assert r_daily.status_code == 200
    assert "items" in r_daily.json()

    r_pop = metrics.get("/api/v1/metrics/popular?limit=5", headers=admin_hdrs)
    assert r_pop.status_code == 200
    assert "items" in r_pop.json()

    r_src = metrics.get("/api/v1/metrics/traffic-sources", headers=admin_hdrs)
    assert r_src.status_code == 200
    assert "items" in r_src.json()
