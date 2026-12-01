"""
seed.py - Datos de ejemplo para el CMS (versión shared)
Ejecutar con: python seed.py
Se puede ejecutar varias veces sin duplicar datos.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# Usamos los modelos y la BD compartidos entre las 3 APIs
from shared.database import engine, Base, SessionLocal
from shared.models import (
    Author, Category, Post, User, SiteConfig, BuildLog,
    RolEnum, EstadoPostEnum, BuildStatusEnum
)
from shared.auth import hash_password
from datetime import datetime, timezone, timedelta


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_or_create(db, Model, defaults=None, **kwargs):
    """Busca un registro o lo crea si no existe."""
    instance = db.query(Model).filter_by(**kwargs).first()
    if instance:
        return instance, False
    params = {**kwargs, **(defaults or {})}
    instance = Model(**params)
    db.add(instance)
    return instance, True


def seed():
    # Crear todas las tablas (incluye columnas nuevas)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # ── Usuarios ──────────────────────────────────────────────────────────
        admin, created = get_or_create(
            db, User,
            defaults={"password_hash": hash_password("Test1234!"), "rol": RolEnum.ADMIN},
            email="admin@test.com"
        )
        if created:
            print("  ✅ Usuario creado: admin@test.com (ADMIN)")
        else:
            print("  ℹ️  Usuario ya existe: admin@test.com")

        editor, created = get_or_create(
            db, User,
            defaults={"password_hash": hash_password("Test1234!"), "rol": RolEnum.EDITOR},
            email="editor@test.com"
        )
        if created:
            print("  ✅ Usuario creado: editor@test.com (EDITOR)")
        else:
            print("  ℹ️  Usuario ya existe: editor@test.com")

        db.commit()

        # ── Categorías ────────────────────────────────────────────────────────
        categorias_data = [
            {"nombre": "Tecnología", "slug": "tecnologia", "color": "#2563EB"},
            {"nombre": "Diseño",     "slug": "diseno",     "color": "#7C3AED"},
            {"nombre": "Negocios",   "slug": "negocios",   "color": "#059669"},
        ]
        categorias = {}
        for data in categorias_data:
            cat, created = get_or_create(
                db, Category,
                defaults={"color": data["color"]},
                nombre=data["nombre"], slug=data["slug"]
            )
            categorias[data["nombre"]] = cat
            if created:
                db.commit()
                print(f"  ✅ Categoría creada: {data['nombre']}")
            else:
                print(f"  ℹ️  Categoría ya existe: {data['nombre']}")

        # ── Autores ───────────────────────────────────────────────────────────
        autores_data = [
            {"nombre": "Ana García",        "email": "ana@example.com",    "bio": "Desarrolladora backend con 8 años de experiencia en Python y FastAPI.",   "avatar_url": None},
            {"nombre": "Carlos López",      "email": "carlos@example.com", "bio": "Diseñador UX/UI apasionado por la tipografía y el diseño minimalista.",    "avatar_url": None},
            {"nombre": "María Rodríguez",   "email": "maria@example.com",  "bio": "Emprendedora y consultora de negocios digitales con enfoque en startups.", "avatar_url": None},
        ]
        autores = {}
        for data in autores_data:
            autor, created = get_or_create(
                db, Author,
                defaults={"bio": data["bio"], "avatar_url": data["avatar_url"]},
                nombre=data["nombre"], email=data["email"]
            )
            autores[data["nombre"]] = autor
            if created:
                db.commit()
                print(f"  ✅ Autor creado: {data['nombre']}")
            else:
                print(f"  ℹ️  Autor ya existe: {data['nombre']}")

        # ── Posts ─────────────────────────────────────────────────────────────
        hace_15 = utcnow() - timedelta(days=15)
        hace_10 = utcnow() - timedelta(days=10)
        hace_5  = utcnow() - timedelta(days=5)
        hace_3  = utcnow() - timedelta(days=3)
        hace_2  = utcnow() - timedelta(days=2)

        posts_data = [
            {
                "titulo": "Introducción a FastAPI para principiantes",
                "subtitulo": "Crea tu primera API REST en menos de 30 minutos",
                "slug": "introduccion-fastapi-principiantes",
                "cuerpo": "FastAPI es un framework moderno y de alto rendimiento para construir APIs con Python...\n\n## ¿Qué aprenderás?\n\nEn este artículo veremos cómo instalar FastAPI, crear rutas básicas y ejecutar el servidor.",
                "estado": EstadoPostEnum.BORRADOR,
                "autor_id": autores["Ana García"].id,
                "categoria_id": categorias["Tecnología"].id,
                "seo_title": "FastAPI para principiantes - Guía completa",
                "seo_description": "Aprende a crear APIs REST con FastAPI en Python desde cero.",
                "template": "blog",
                "creado_en": hace_15,
                "actualizado_en": hace_15,
            },
            {
                "titulo": "Principios de diseño que todo desarrollador debe conocer",
                "subtitulo": "Del código al pixel: una guía práctica",
                "slug": "principios-diseno-desarrolladores",
                "cuerpo": "El diseño no es solo para diseñadores. Los desarrolladores que entienden los principios visuales crean mejores productos...\n\n## Los 5 principios clave\n\n1. Espacio en blanco\n2. Jerarquía tipográfica\n3. Contraste\n4. Alineación\n5. Consistencia",
                "estado": EstadoPostEnum.BORRADOR,
                "autor_id": autores["Carlos López"].id,
                "categoria_id": categorias["Diseño"].id,
                "seo_title": "Principios de diseño para desarrolladores",
                "seo_description": "Guía práctica de principios de diseño visual para programadores.",
                "template": "blog",
                "creado_en": hace_10,
                "actualizado_en": hace_10,
            },
            {
                "titulo": "SQLAlchemy 2.0: Guía de inicio rápido",
                "subtitulo": "ORM moderno y eficiente para Python",
                "slug": "sqlalchemy-2-guia-inicio",
                "cuerpo": "SQLAlchemy 2.0 trajo cambios importantes en la API. En esta guía veremos las diferencias principales...\n\n## Cambios principales\n\n- Nueva sintaxis de queries con `select()`\n- Tipado mejorado con Python type hints\n- Motor asíncrono nativo",
                "estado": EstadoPostEnum.PUBLICADO,
                "autor_id": autores["Ana García"].id,
                "categoria_id": categorias["Tecnología"].id,
                "seo_title": "SQLAlchemy 2.0 - Guía rápida",
                "seo_description": "Aprende SQLAlchemy 2.0 con ejemplos prácticos desde cero.",
                "template": "blog",
                "creado_en": hace_15,
                "actualizado_en": hace_5,
                "publicado_en": hace_5,
            },
            {
                "titulo": "Cómo construir una marca personal como desarrollador",
                "subtitulo": "Tu reputación online vale más que tu CV",
                "slug": "marca-personal-desarrollador",
                "cuerpo": "En un mercado saturado, tu marca personal es lo que te diferencia. Aprende a construirla paso a paso...\n\n## Por dónde empezar\n\n- Define tu nicho y propuesta de valor\n- Crea contenido consistente\n- Participa en comunidades",
                "estado": EstadoPostEnum.PUBLICADO,
                "autor_id": autores["María Rodríguez"].id,
                "categoria_id": categorias["Negocios"].id,
                "seo_title": "Marca personal para desarrolladores",
                "seo_description": "Guía completa para construir tu reputación online como programador.",
                "template": "landing",
                "creado_en": hace_10,
                "actualizado_en": hace_3,
                "publicado_en": hace_3,
            },
            {
                "titulo": "Tendencias de diseño UX para 2027",
                "subtitulo": "Lo que domina el diseño de interfaces el próximo año",
                "slug": "tendencias-ux-2027",
                "cuerpo": "El diseño UX evoluciona rápidamente. Estas son las tendencias que marcarán el 2027...\n\n## Las 6 tendencias principales\n\n1. Diseño adaptativo con IA\n2. Micro-interacciones inteligentes\n3. Interfaces de voz\n4. Tipografía variable\n5. Modo oscuro por defecto\n6. Accesibilidad como estándar",
                "estado": EstadoPostEnum.PUBLICADO,
                "autor_id": autores["Carlos López"].id,
                "categoria_id": categorias["Diseño"].id,
                "seo_title": "Tendencias UX 2027 - Guía completa",
                "seo_description": "Las 6 tendencias de diseño UX que dominarán 2027.",
                "template": "blog",
                "creado_en": hace_5,
                "actualizado_en": hace_2,
                "publicado_en": hace_2,
            },
            {
                "titulo": "Python 3.10 vs 3.11: ¿Vale la pena actualizar?",
                "subtitulo": "Benchmarks y novedades de las nuevas versiones",
                "slug": "python-310-vs-311-comparativa",
                "cuerpo": "Python 3.11 llegó con mejoras de rendimiento de hasta 60%. Analizamos si vale la pena actualizar...\n\n## Resultados de benchmark\n\n- Tiempo de arranque: 10% más rápido\n- Operaciones numéricas: 25% más rápidas\n- Código general: 15-60% más rápido",
                "estado": EstadoPostEnum.ARCHIVADO,
                "autor_id": autores["Ana García"].id,
                "categoria_id": categorias["Tecnología"].id,
                "seo_title": "Python 3.10 vs 3.11 - Comparativa",
                "seo_description": "Análisis de rendimiento y novedades entre Python 3.10 y 3.11.",
                "template": "blog",
                "creado_en": hace_15,
                "actualizado_en": hace_10,
                "publicado_en": hace_10,
            },
        ]

        for data in posts_data:
            existing = db.query(Post).filter_by(slug=data["slug"]).first()
            if existing:
                print(f"  ℹ️  Post ya existe: [{existing.estado.value}] {existing.titulo}")
                continue
            post = Post(**data)
            db.add(post)
            db.commit()
            print(f"  ✅ Post creado: [{data['estado'].value}] {data['titulo']}")

        # ── SiteConfig (singleton) ────────────────────────────────────────────
        config = db.query(SiteConfig).filter_by(id=1).first()
        if not config:
            config = SiteConfig(
                id=1,
                site_name="Mi Blog",
                site_url="https://mi-blog.example.com",
                github_repo="",
                github_token="",
                vercel_token="",
                vercel_project_id="",
                ga_measurement_id="",
                google_ads_id="",
            )
            db.add(config)
            db.commit()
            print("  ✅ SiteConfig creado (configuración del sitio)")
        else:
            print("  ℹ️  SiteConfig ya existe")

        print()
        print("✅ Seed completado con éxito!")
        print()
        print("   Usuarios: admin@test.com y editor@test.com (pass: Test1234!)")
        print("   Categorías: Tecnología, Diseño, Negocios")
        print("   Autores: Ana García, Carlos López, María Rodríguez")
        print("   Posts: 2 borradores, 3 publicados, 1 archivado")
        print()

    except Exception as e:
        db.rollback()
        print(f"❌ Error en seed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
