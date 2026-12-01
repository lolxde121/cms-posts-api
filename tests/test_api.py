"""
tests/test_api.py - Pruebas de integración del CMS API (Fase 9)

Usa una base de datos SQLite temporal para no afectar la base real.
Ejecutar con: python -m pytest tests/test_api.py -v

Cubre:
- Flujo completo: crear categoría, autor, post → publicar → listar → archivar → intentar borrar (409)
- Errores principales: 401, 403, 404, 409, 422
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import User, RolEnum
from app.auth import hash_password

# ==================== CONFIGURACIÓN DE BD DE PRUEBA ====================

# Usamos SQLite en memoria para las pruebas (no toca cms.db)
TEST_DATABASE_URL = "sqlite:///./test_temp.db"

test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    """Reemplaza la BD real por la de prueba"""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==================== FIXTURES ====================

@pytest.fixture(scope="module")
def client():
    """
    Fixture principal: crea las tablas, los usuarios de prueba y el cliente HTTP.
    Se ejecuta una vez para todos los tests del módulo.
    """
    print("\n\n📦 Preparando base de datos de prueba...")

    # Reemplazamos la dependencia de BD con la BD de prueba
    app.dependency_overrides[get_db] = override_get_db

    # Creamos todas las tablas en la BD de prueba
    Base.metadata.create_all(bind=test_engine)

    # Creamos usuarios admin y editor en la BD de prueba
    db = TestingSessionLocal()
    try:
        admin = User(
            email="admin@test.com",
            password_hash=hash_password("Test1234!"),
            rol=RolEnum.ADMIN,
        )
        editor = User(
            email="editor@test.com",
            password_hash=hash_password("Test1234!"),
            rol=RolEnum.EDITOR,
        )
        db.add(admin)
        db.add(editor)
        db.commit()
        print("✅ Usuarios de prueba creados")
    finally:
        db.close()

    # Creamos el cliente HTTP
    with TestClient(app) as c:
        yield c

    # Al terminar, eliminamos las tablas
    Base.metadata.drop_all(bind=test_engine)
    print("\n🧹 Base de datos de prueba eliminada")
    app.dependency_overrides.clear()


def get_token(client, email="admin@test.com", password="Test1234!"):
    """Helper: hace login y devuelve el token JWT"""
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"Login falló: {r.json()}"
    return r.json()["access_token"]


def auth_header(token):
    """Helper: crea el header de autorización"""
    return {"Authorization": f"Bearer {token}"}


# ==================== TESTS DE AUTENTICACIÓN ====================

class TestAuth:
    def test_login_exitoso_admin(self, client):
        """El admin puede hacer login y recibe un token"""
        print("\n🔐 Test: login exitoso admin")
        r = client.post("/api/v1/auth/login", json={"email": "admin@test.com", "password": "Test1234!"})
        assert r.status_code == 200
        data = r.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        print(f"  ✅ Token recibido: {data['access_token'][:30]}...")

    def test_login_contrasena_incorrecta(self, client):
        """Contraseña incorrecta devuelve 401"""
        print("\n🔐 Test: contraseña incorrecta → 401")
        r = client.post("/api/v1/auth/login", json={"email": "admin@test.com", "password": "MalPassword"})
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "UNAUTHORIZED"
        print(f"  ✅ Error correcto: {r.json()}")

    def test_sin_token_devuelve_401(self, client):
        """Acceder a un endpoint protegido sin token devuelve 401"""
        print("\n🔐 Test: sin token → 401")
        r = client.get("/api/v1/admin/posts")
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "UNAUTHORIZED"
        print(f"  ✅ Error correcto: {r.json()}")

    def test_token_invalido_devuelve_401(self, client):
        """Token corrupto devuelve 401"""
        print("\n🔐 Test: token inválido → 401")
        r = client.get("/api/v1/admin/posts", headers={"Authorization": "Bearer token_falso"})
        assert r.status_code == 401
        print(f"  ✅ Error correcto: {r.json()}")


# ==================== FLUJO COMPLETO ====================

class TestFlujoCompleto:
    """
    Prueba el flujo de trabajo completo:
    categoría → autor → post → publicar → listar → archivar → intentar borrar
    """

    def test_01_crear_categoria(self, client):
        """Crear una categoría como admin"""
        print("\n\n🗂️  FLUJO COMPLETO - Paso 1: Crear categoría")
        token = get_token(client)
        r = client.post(
            "/api/v1/admin/categories",
            json={"nombre": "Tecnología de Prueba", "slug": "tecnologia-prueba"},
            headers=auth_header(token)
        )
        assert r.status_code == 201
        data = r.json()
        assert data["nombre"] == "Tecnología de Prueba"
        assert data["slug"] == "tecnologia-prueba"
        assert "categoria_id" in data
        # Guardamos el ID para los siguientes tests
        TestFlujoCompleto.categoria_id = data["categoria_id"]
        print(f"  ✅ Categoría creada con ID: {data['categoria_id']}")

    def test_02_crear_autor(self, client):
        """Crear un autor como admin"""
        print("\n🧑‍💻 Flujo - Paso 2: Crear autor")
        token = get_token(client)
        r = client.post(
            "/api/v1/admin/authors",
            json={"nombre": "Test Autor", "email": "testautor@example.com", "bio": "Autor de prueba"},
            headers=auth_header(token)
        )
        assert r.status_code == 201
        data = r.json()
        assert data["nombre"] == "Test Autor"
        TestFlujoCompleto.autor_id = data["autor_id"]
        print(f"  ✅ Autor creado con ID: {data['autor_id']}")

    def test_03_crear_post_borrador(self, client):
        """Crear un post en estado BORRADOR"""
        print("\n📝 Flujo - Paso 3: Crear post (BORRADOR)")
        token = get_token(client)
        r = client.post(
            "/api/v1/admin/posts",
            json={
                "titulo": "Mi primer post de prueba",
                "slug": "mi-primer-post-prueba",
                "cuerpo": "Este es el contenido del post de prueba, tiene suficiente texto.",
                "autor_id": TestFlujoCompleto.autor_id,
                "categoria_id": TestFlujoCompleto.categoria_id,
            },
            headers=auth_header(token)
        )
        assert r.status_code == 201
        data = r.json()
        assert data["estado"] == "BORRADOR"
        TestFlujoCompleto.post_id = data["post_id"]
        TestFlujoCompleto.post_slug = data["slug"]
        print(f"  ✅ Post creado con ID: {data['post_id']}, estado: {data['estado']}")

    def test_04_post_no_visible_en_publico(self, client):
        """El post en BORRADOR NO aparece en el listado público"""
        print("\n🌐 Flujo - Paso 4: Verificar que BORRADOR no es público")
        r = client.get("/api/v1/posts")
        assert r.status_code == 200
        slugs = [item["slug"] for item in r.json()["items"]]
        assert TestFlujoCompleto.post_slug not in slugs
        print(f"  ✅ Post en borrador NO aparece en público (OK)")

    def test_05_publicar_post(self, client):
        """Publicar el post cambia su estado a PUBLICADO"""
        print("\n🚀 Flujo - Paso 5: Publicar post")
        token = get_token(client)
        r = client.post(
            f"/api/v1/admin/posts/{TestFlujoCompleto.post_id}/publish",
            headers=auth_header(token)
        )
        assert r.status_code == 200
        data = r.json()
        assert data["estado"] == "PUBLICADO"
        assert "publicado_en" in data
        print(f"  ✅ Post publicado: {data}")

    def test_06_post_visible_en_publico(self, client):
        """El post PUBLICADO aparece en el listado público"""
        print("\n🌐 Flujo - Paso 6: Verificar visibilidad pública del post")
        r = client.get("/api/v1/posts")
        assert r.status_code == 200
        slugs = [item["slug"] for item in r.json()["items"]]
        assert TestFlujoCompleto.post_slug in slugs
        print(f"  ✅ Post aparece en listado público")

    def test_07_obtener_post_publico_por_slug(self, client):
        """El endpoint público por slug devuelve el post con datos de autor y categoría"""
        print("\n🌐 Flujo - Paso 7: Obtener post público por slug")
        r = client.get(f"/api/v1/posts/{TestFlujoCompleto.post_slug}")
        assert r.status_code == 200
        data = r.json()
        assert "autor" in data
        assert "categoria" in data
        assert data["autor"]["autor_id"] == TestFlujoCompleto.autor_id
        print(f"  ✅ Post obtenido con autor: {data['autor']['nombre']}")

    def test_08_archivar_post(self, client):
        """Archivar un post PUBLICADO lo pone en ARCHIVADO"""
        print("\n📦 Flujo - Paso 8: Archivar post")
        token = get_token(client)
        r = client.post(
            f"/api/v1/admin/posts/{TestFlujoCompleto.post_id}/archive",
            headers=auth_header(token)
        )
        assert r.status_code == 200
        data = r.json()
        assert data["estado"] == "ARCHIVADO"
        print(f"  ✅ Post archivado: {data}")

    def test_09_post_archivado_no_visible(self, client):
        """El post ARCHIVADO no aparece en el listado público"""
        print("\n🌐 Flujo - Paso 9: Verificar que ARCHIVADO no es público")
        r = client.get(f"/api/v1/posts/{TestFlujoCompleto.post_slug}")
        assert r.status_code == 404
        print(f"  ✅ Post archivado devuelve 404 en público (OK)")

    def test_10_no_se_puede_borrar_post_archivado(self, client):
        """No se puede eliminar un post archivado → 409"""
        print("\n🗑️  Flujo - Paso 10: Intentar borrar post archivado → 409")
        token = get_token(client)
        r = client.delete(
            f"/api/v1/admin/posts/{TestFlujoCompleto.post_id}",
            headers=auth_header(token)
        )
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "CONFLICT"
        print(f"  ✅ Error correcto al intentar borrar archivado: {r.json()}")


# ==================== TESTS DE ERRORES ====================

class TestErroresPosts:
    def test_404_post_inexistente(self, client):
        """Buscar post que no existe devuelve 404"""
        print("\n❌ Test: post inexistente → 404")
        token = get_token(client)
        r = client.get("/api/v1/admin/posts/99999", headers=auth_header(token))
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "NOT_FOUND"
        print(f"  ✅ {r.json()}")

    def test_409_slug_duplicado(self, client):
        """Crear dos posts con el mismo slug devuelve 409"""
        print("\n❌ Test: slug duplicado → 409")
        token = get_token(client)
        # Primero creamos autor y categoría
        autor = client.post("/api/v1/admin/authors", json={"nombre": "Duplicado Test", "email": "dup@test.com"}, headers=auth_header(token))
        cat = client.post("/api/v1/admin/categories", json={"nombre": "Cat Dup", "slug": "cat-dup"}, headers=auth_header(token))
        aid = autor.json()["autor_id"]
        cid = cat.json()["categoria_id"]

        data = {"titulo": "Post slug dup", "slug": "post-slug-dup", "cuerpo": "Contenido de prueba para dup", "autor_id": aid, "categoria_id": cid}
        r1 = client.post("/api/v1/admin/posts", json=data, headers=auth_header(token))
        assert r1.status_code == 201
        r2 = client.post("/api/v1/admin/posts", json=data, headers=auth_header(token))
        assert r2.status_code == 409
        assert r2.json()["error"]["code"] == "CONFLICT"
        print(f"  ✅ {r2.json()}")

    def test_422_titulo_corto(self, client):
        """Título con menos de 5 caracteres devuelve 422"""
        print("\n❌ Test: título corto → 422")
        token = get_token(client)
        r = client.post(
            "/api/v1/admin/posts",
            json={"titulo": "Ah", "slug": "slug-valido", "cuerpo": "Contenido", "autor_id": 1, "categoria_id": 1},
            headers=auth_header(token)
        )
        assert r.status_code == 422
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"
        print(f"  ✅ {r.json()}")

    def test_422_estado_invalido_en_filtro(self, client):
        """Filtrar por estado inválido devuelve 422"""
        print("\n❌ Test: estado inválido en filtro → 422")
        token = get_token(client)
        r = client.get("/api/v1/admin/posts?estado=INEXISTENTE", headers=auth_header(token))
        assert r.status_code == 422
        print(f"  ✅ {r.json()}")

    def test_409_publicar_dos_veces(self, client):
        """Publicar un post ya publicado devuelve 409"""
        print("\n❌ Test: publicar dos veces → 409")
        token = get_token(client)
        # Creamos un post y lo publicamos
        autor = client.post("/api/v1/admin/authors", json={"nombre": "Pub Test", "email": "pub@test.com"}, headers=auth_header(token))
        cat = client.post("/api/v1/admin/categories", json={"nombre": "Cat Pub", "slug": "cat-pub"}, headers=auth_header(token))
        aid = autor.json()["autor_id"]
        cid = cat.json()["categoria_id"]

        post = client.post("/api/v1/admin/posts", json={
            "titulo": "Post para doble publish", "slug": "post-doble-pub",
            "cuerpo": "Contenido del post", "autor_id": aid, "categoria_id": cid
        }, headers=auth_header(token))
        pid = post.json()["post_id"]

        client.post(f"/api/v1/admin/posts/{pid}/publish", headers=auth_header(token))
        r = client.post(f"/api/v1/admin/posts/{pid}/publish", headers=auth_header(token))
        assert r.status_code == 409
        print(f"  ✅ {r.json()}")

    def test_409_put_con_slug(self, client):
        """Enviar slug en PUT devuelve 409"""
        print("\n❌ Test: slug en PUT → 409")
        token = get_token(client)
        autor = client.post("/api/v1/admin/authors", json={"nombre": "Slug Put", "email": "slugput@test.com"}, headers=auth_header(token))
        cat = client.post("/api/v1/admin/categories", json={"nombre": "Cat SlugPut", "slug": "cat-slugput"}, headers=auth_header(token))
        aid = autor.json()["autor_id"]
        cid = cat.json()["categoria_id"]
        post = client.post("/api/v1/admin/posts", json={
            "titulo": "Post para put slug", "slug": "post-put-slug",
            "cuerpo": "Contenido", "autor_id": aid, "categoria_id": cid
        }, headers=auth_header(token))
        pid = post.json()["post_id"]

        r = client.put(f"/api/v1/admin/posts/{pid}", json={"slug": "nuevo-slug"}, headers=auth_header(token))
        assert r.status_code == 409
        print(f"  ✅ {r.json()}")


class TestErroresRoles:
    def test_editor_no_puede_borrar_autor(self, client):
        """Un EDITOR no puede eliminar autores → 403"""
        print("\n🚫 Test: editor no puede borrar autor → 403")
        editor_token = get_token(client, "editor@test.com")
        # Primero creamos un autor con admin
        admin_token = get_token(client)
        r_crear = client.post(
            "/api/v1/admin/authors",
            json={"nombre": "Para Borrar", "email": "paraborrar@test.com"},
            headers=auth_header(admin_token)
        )
        autor_id = r_crear.json()["autor_id"]

        # El editor intenta borrar → 403
        r = client.delete(f"/api/v1/admin/authors/{autor_id}", headers=auth_header(editor_token))
        assert r.status_code == 403
        assert r.json()["error"]["code"] == "FORBIDDEN"
        print(f"  ✅ {r.json()}")

    def test_editor_no_puede_borrar_categoria(self, client):
        """Un EDITOR no puede eliminar categorías → 403"""
        print("\n🚫 Test: editor no puede borrar categoría → 403")
        admin_token = get_token(client)
        editor_token = get_token(client, "editor@test.com")

        r_crear = client.post(
            "/api/v1/admin/categories",
            json={"nombre": "Para Borrar Cat", "slug": "para-borrar-cat"},
            headers=auth_header(admin_token)
        )
        cat_id = r_crear.json()["categoria_id"]

        r = client.delete(f"/api/v1/admin/categories/{cat_id}", headers=auth_header(editor_token))
        assert r.status_code == 403
        print(f"  ✅ {r.json()}")


class TestErroresCategorias:
    def test_409_categoria_nombre_duplicado(self, client):
        """Crear categoría con nombre existente (sin importar mayúsculas) → 409"""
        print("\n❌ Test: nombre de categoría duplicado → 409")
        token = get_token(client)
        client.post("/api/v1/admin/categories", json={"nombre": "Duplicada", "slug": "duplicada-1"}, headers=auth_header(token))
        r = client.post("/api/v1/admin/categories", json={"nombre": "DUPLICADA", "slug": "duplicada-2"}, headers=auth_header(token))
        assert r.status_code == 409
        print(f"  ✅ {r.json()}")

    def test_409_slug_inmutable_en_put(self, client):
        """Enviar slug en PUT de categoría devuelve 409"""
        print("\n❌ Test: slug en PUT de categoría → 409")
        token = get_token(client)
        r = client.post("/api/v1/admin/categories", json={"nombre": "Cat Inmut", "slug": "cat-inmut"}, headers=auth_header(token))
        cat_id = r.json()["categoria_id"]
        r2 = client.put(f"/api/v1/admin/categories/{cat_id}", json={"nombre": "Nuevo nombre", "slug": "nuevo-slug"}, headers=auth_header(token))
        assert r2.status_code == 409
        print(f"  ✅ {r2.json()}")


class TestEndpointsPublicos:
    def test_listado_autores_sin_email(self, client):
        """El listado público de autores nunca expone email"""
        print("\n🌐 Test: listado público de autores sin email")
        r = client.get("/api/v1/authors")
        assert r.status_code == 200
        for item in r.json()["items"]:
            assert "email" not in item
        print(f"  ✅ Email no expuesto en {len(r.json()['items'])} autores")

    def test_autor_publico_sin_email(self, client):
        """El detalle público de autor no expone email"""
        print("\n🌐 Test: detalle público de autor sin email")
        # Primero obtenemos un autor
        token = get_token(client)
        r = client.post("/api/v1/admin/authors", json={"nombre": "Pub Sin Email", "email": "pubsinemail@test.com"}, headers=auth_header(token))
        autor_id = r.json()["autor_id"]

        r2 = client.get(f"/api/v1/authors/{autor_id}")
        assert r2.status_code == 200
        assert "email" not in r2.json()
        print(f"  ✅ {r2.json()}")

    def test_health_check(self, client):
        """El endpoint /health responde {"status": "ok"}"""
        print("\n💚 Test: health check")
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json() == {"status": "ok"}
        print(f"  ✅ {r.json()}")

    def test_listado_posts_publicos_ordenados(self, client):
        """Los posts públicos están ordenados por publicado_en descendente"""
        print("\n🌐 Test: posts públicos ordenados por fecha")
        r = client.get("/api/v1/posts")
        assert r.status_code == 200
        items = r.json()["items"]
        if len(items) >= 2:
            # Verificamos orden descendente de publicado_en
            fechas = [item["publicado_en"] for item in items]
            assert fechas == sorted(fechas, reverse=True), "Los posts no están ordenados por fecha"
        print(f"  ✅ {len(items)} posts publicados, ordenados correctamente")
