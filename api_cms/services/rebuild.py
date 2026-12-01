"""
api_cms/services/rebuild.py
Notifica a la API de Construcción cuando el contenido cambia.
Llama al endpoint interno de la API Build para disparar el rebuild.
"""
import os
import httpx


async def trigger_rebuild():
    """
    Envía POST a la API Build (puerto 8002) para disparar el rebuild del sitio estático.
    Si falla, solo registra el error y continúa (no rompe la respuesta del CMS).
    """
    # URL interna de la API Build (configurable vía .env)
    build_url = os.getenv("BUILD_API_URL", "http://localhost:8002").rstrip("/")
    endpoint = f"{build_url}/api/v1/build/trigger"

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.post(endpoint)
            print(f"✅ Rebuild disparado → {endpoint} [{r.status_code}]")
    except Exception as e:
        print(f"⚠️  Error al contactar API Build ({endpoint}): {e}")
