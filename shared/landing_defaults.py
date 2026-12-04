"""
shared/landing_defaults.py
Datos por defecto y helpers de serialización para el contenido administrable de la landing.
Compartido entre api_cms (edición admin) y api_build (lectura pública).
"""
import json
from copy import deepcopy
from sqlalchemy import text
from sqlalchemy.orm import Session
from shared.errors import fmt_dt

DEFAULT_LANDING_DATA = {
    "hero_name": "Edgar Solis Hernandez",
    "hero_role": "Estudiante de Tecnologías de la Información",
    "hero_bio": (
        "Apasionado por el desarrollo de software, las redes y la infraestructura cloud. "
        "Construyendo proyectos reales con Java, JavaScript, Linux y Cisco desde México."
    ),
    "avatar_url": "assets/mifotoV2.png",
    "email": "solisesgar31@gmail.com",
    "github_url": "https://github.com/lolxde121",
    "blog_url": "https://edevblog.vercel.app/",
    "landing_url": "https://lolxde121.github.io/landing-edev/",
    "stats": [
        {"num": "6+", "label": "Certificaciones"},
        {"num": "3", "label": "Proyectos"},
        {"num": "Full stack", "label": "Web & Backend"},
    ],
    "courses": [
        {
            "id": "os-support",
            "title": "Operating Systems Support",
            "issuer": "Cisco Networking Academy",
            "category": "cisco-os",
            "badgeType": "cisco",
            "badgeLabel": "Certificación Cisco",
            "date": "13 Mar 2026",
            "description": (
                "Formación integral en soporte técnico, mantenimiento y resolución de incidencias "
                "en sistemas operativos modernos (Linux y Windows). Configuración de servicios "
                "esenciales, administración de usuarios y diagnóstico a nivel de hardware y software."
            ),
            "topics": [
                "Linux & Windows OS", "Resolución de Problemas", "Gestión de Servicios",
                "Soporte Técnico TI", "Instalación & Mantenimiento",
            ],
            "certificateUrl": "assets/operating_systems_support_certificate.pdf",
            "details": [
                "Diagnóstico avanzado de fallas en el arranque y servicios del sistema operativo.",
                "Gestión de permisos, grupos de usuarios y políticas de acceso.",
                "Monitoreo de procesos en tiempo real y optimización de recursos de CPU/RAM.",
                "Administración remota segura y configuración de interfaces de red.",
                "Mantenimiento preventivo, parches de seguridad y recuperación ante desastres.",
            ],
        },
        {
            "id": "os-basics",
            "title": "Operating Systems Basics",
            "issuer": "Cisco Networking Academy",
            "category": "cisco-os",
            "badgeType": "cisco",
            "badgeLabel": "Cisco Academy",
            "date": "2026",
            "description": (
                "Comprensión profunda de la arquitectura interna de los sistemas operativos, "
                "interacción con el hardware, abstracción de recursos, sistemas de archivos y "
                "ejecución de comandos en terminales UNIX/Linux y Windows."
            ),
            "topics": [
                "Kernel & Arquitectura", "Procesos & Hilos", "Sistemas de Archivos",
                "Memoria Virtual", "Línea de Comandos (CLI)",
            ],
            "certificateUrl": "",
            "details": [
                "Estructura del kernel y ciclo de vida de los procesos.",
                "Algoritmos de planificación de CPU (CPU Scheduling) y concurrencia.",
                "Organización y permisos en sistemas de archivos (ext4, NTFS).",
                "Manejo eficiente de la interfaz de línea de comandos (Bash CLI).",
                "Conceptos clave de virtualización y aislamiento de recursos.",
            ],
        },
        {
            "id": "iot-intro",
            "title": "Introducción al Internet de las Cosas (IoT)",
            "issuer": "Cisco Networking Academy",
            "category": "iot",
            "badgeType": "cisco",
            "badgeLabel": "Cisco Academy",
            "date": "2026",
            "description": (
                "Estudio de la transformación digital a través de dispositivos conectados, "
                "sensorización del entorno, integración de microcontroladores y flujo de datos "
                "hacia plataformas en la nube."
            ),
            "topics": [
                "Sensores & Actuadores", "Protocolos IoT", "Microcontroladores (Arduino)",
                "Conectividad IP", "Automatización",
            ],
            "certificateUrl": "",
            "details": [
                "Integración de sensores de luz (LDR), humedad, temperatura y servomotores.",
                "Simulación y prototipado de circuitos electrónicos en Tinkercad.",
                "Protocolos de comunicación de red y convergencia de tecnologías de la información (TI/OT).",
                "Procesamiento de datos en el borde (Edge Computing) y servicios en la nube.",
                "Seguridad y privacidad en arquitecturas de dispositivos distribuidos.",
            ],
        },
        {
            "id": "web-frontend",
            "title": "Desarrollo Web Frontend (HTML, CSS, JavaScript)",
            "issuer": "UPChiapas & Práctica Profesional",
            "category": "web",
            "badgeType": "web",
            "badgeLabel": "Frontend & Web",
            "date": "2026",
            "description": (
                "Construcción de interfaces web interactivas, responsivas y optimizadas. "
                "Aplicación de buenas prácticas de maquetación semántica, CSS moderno y "
                "programación asíncrona en JavaScript."
            ),
            "topics": [
                "HTML5 Semántico", "CSS Grid & Flexbox", "JavaScript Moderno (ES6+)",
                "Manipulación del DOM", "Diseño Responsivo",
            ],
            "certificateUrl": "",
            "details": [
                "Estructuras web accesibles y semánticas bajo estándares W3C.",
                "Diseño de sistemas visuales con variables CSS, animaciones y soporte Dark Mode.",
                "Programación reactiva y asíncrona con Fetch API, Promesas y Async/Await.",
                "Optimización de rendimiento y SEO en sitios estáticos y dinámicos.",
                "Integración y preparación hacia ecosistemas de componentes con React y Next.js.",
            ],
        },
        {
            "id": "cisco-networking",
            "title": "Administración de Redes & Conectividad Cisco",
            "issuer": "Formación Académica UPChiapas / Cisco",
            "category": "cisco-os",
            "badgeType": "cisco",
            "badgeLabel": "Redes & Cisco",
            "date": "2026",
            "description": (
                "Diseño, simulación y configuración de infraestructuras de red escalables. "
                "Implementación de enrutamiento dinámico, segmentación lógica mediante VLANs y "
                "auditoría con analizadores de paquetes."
            ),
            "topics": [
                "Cisco Packet Tracer", "OSPF / EIGRP / RIPng", "VLANs (802.1Q)",
                "Wireshark", "IPv4 / IPv6 Subnetting",
            ],
            "certificateUrl": "",
            "details": [
                "Configuración de conmutadores (Switches) y enrutadores (Routers) mediante Cisco IOS.",
                "Enrutamiento inter-VLAN con protocolo 802.1Q (Router-on-a-Stick).",
                "Diseño de topologías de alta disponibilidad con protocolos de enrutamiento dinámico.",
                "Filtrado de paquetes y políticas de tráfico con Listas de Control de Acceso (ACL).",
                "Diagnóstico profundo de protocolos de red utilizando Wireshark.",
            ],
        },
        {
            "id": "cloud-linux",
            "title": "Infraestructura Cloud (AWS) & Administración Linux",
            "issuer": "AWS & Entornos Linux (Ubuntu / Arch)",
            "category": "cloud",
            "badgeType": "cloud",
            "badgeLabel": "Cloud & DevOps",
            "date": "2026",
            "description": (
                "Despliegue y mantenimiento de instancias en la nube (AWS EC2), configuración de "
                "servidores web (Apache), certificados de seguridad SSL/TLS y scripts Bash de "
                "monitoreo continuo."
            ),
            "topics": [
                "AWS EC2", "Ubuntu Server / Arch", "Apache & DNS",
                "Let's Encrypt / SSL", "Bash Scripting & Crontab",
            ],
            "certificateUrl": "",
            "details": [
                "Aprovisionamiento y configuración de máquinas virtuales en AWS EC2 con Ubuntu Server.",
                "Mapeo de DNS (Registros A) y cifrado HTTPS automático con Let's Encrypt / Certbot.",
                "Desarrollo de scripts de monitoreo en Bash para telemetría de CPU, RAM y espacio en disco.",
                "Integración de alertas en tiempo real mediante bots de Telegram y automatización con cron.",
                "Fortalecimiento de seguridad del servidor con SSH keys y firewalls.",
            ],
        },
    ],
    "projects": [
        {
            "title": "SAM · Smart Apiary Monitoring",
            "description": (
                "Sistema integral de monitoreo inteligente para la gestión de apiarios y colmenas. "
                "Backend desarrollado en Java con el framework Javalin."
            ),
            "tags": ["Java", "Javalin", "MariaDB", "JWT"],
            "links": [
                {"label": "Frontend ↗", "url": "https://github.com/lolxde121/SAM_frontend"},
                {"label": "Repo ↗", "url": "https://github.com/lolxde121"},
            ],
        },
        {
            "title": "Blog Edev",
            "description": (
                "Blog estático de alto rendimiento creado con Next.js App Router, "
                "generación estática de Markdown (SSG)."
            ),
            "tags": ["Next.js", "React", "Markdown", "SSG"],
            "links": [
                {"label": "Ver Blog ↗", "url": "https://edevblog.vercel.app/"},
                {"label": "Repo ↗", "url": "https://github.com/lolxde121/Blog_edev"},
            ],
        },
        {
            "title": "Algoritmos & NeetCode",
            "description": (
                "Colección estructurada de soluciones óptimas a problemas de estructuras de "
                "datos y algoritmos en JavaScript & Python."
            ),
            "tags": ["JavaScript", "Python", "DSA", "Big-O"],
            "links": [
                {"label": "Repo ↗", "url": "https://github.com/lolxde121/neetcode-submissions"},
            ],
        },
    ],
    "events": [],
}


def ensure_landing_columns(bind) -> None:
    """Agrega columnas nuevas a landing_contents en bases SQLite ya existentes."""
    with bind.begin() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(landing_contents)"))}
        if cols and "events_json" not in cols:
            conn.execute(text("ALTER TABLE landing_contents ADD COLUMN events_json TEXT NOT NULL DEFAULT '[]'"))


def _loads_list(raw: str | None, fallback: list) -> list:
    if not raw:
        return deepcopy(fallback)
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else deepcopy(fallback)
    except (ValueError, TypeError):
        return deepcopy(fallback)


def get_or_create_landing(db: Session):
    """Obtiene el registro único de LandingContent (id=1) o lo inicializa con defaults."""
    from shared.models import LandingContent

    ensure_landing_columns(db.get_bind())
    row = db.get(LandingContent, 1)
    if not row:
        d = DEFAULT_LANDING_DATA
        row = LandingContent(
            id=1,
            hero_name=d["hero_name"],
            hero_role=d["hero_role"],
            hero_bio=d["hero_bio"],
            avatar_url=d["avatar_url"],
            email=d["email"],
            github_url=d["github_url"],
            blog_url=d["blog_url"],
            landing_url=d["landing_url"],
            stats_json=json.dumps(d["stats"], ensure_ascii=False),
            courses_json=json.dumps(d["courses"], ensure_ascii=False),
            projects_json=json.dumps(d["projects"], ensure_ascii=False),
            events_json=json.dumps(d["events"], ensure_ascii=False),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def landing_to_dict(row) -> dict:
    """Serializa LandingContent (o devuelve defaults si aún no existe en BD)."""
    d = DEFAULT_LANDING_DATA
    if not row:
        return {**deepcopy(d), "actualizado_en": None}
    return {
        "hero_name": row.hero_name or d["hero_name"],
        "hero_role": row.hero_role or d["hero_role"],
        "hero_bio": row.hero_bio or d["hero_bio"],
        "avatar_url": row.avatar_url or d["avatar_url"],
        "email": row.email or d["email"],
        "github_url": row.github_url or d["github_url"],
        "blog_url": row.blog_url or d["blog_url"],
        "landing_url": row.landing_url or d["landing_url"],
        "stats": _loads_list(row.stats_json, d["stats"]),
        "courses": _loads_list(row.courses_json, d["courses"]),
        "projects": _loads_list(row.projects_json, d["projects"]),
        "events": _loads_list(getattr(row, "events_json", None), d["events"]),
        "actualizado_en": fmt_dt(row.actualizado_en),
    }
