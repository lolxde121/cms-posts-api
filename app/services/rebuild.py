"""
rebuild.py - Servicio para disparar el webhook de rebuild del sitio estático (Fase 7)
Se ejecuta en segundo plano para no retrasar la respuesta al cliente.
"""
import os
import httpx


async def trigger_rebuild():
    """
    Hace POST al webhook de rebuild configurado en REBUILD_WEBHOOK_URL.
    Si la URL está vacía, solo imprime en consola.
    Si falla, registra el error pero NO interrumpe el flujo.
    """
    url = os.getenv("REBUILD_WEBHOOK_URL", "").strip()

    if not url:
        # Sin URL configurada: solo avisamos en consola
        print("🔔 Rebuild disparado (sin URL configurada)")
        return

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            response = await client.post(url)
            print(f"✅ Rebuild enviado a {url} - status: {response.status_code}")
    except Exception as e:
        # El error se registra pero NO rompe la petición original
        print(f"⚠️  Error al enviar rebuild a {url}: {e}")
