"""
api_build/routers/rebuild.py
Endpoints relacionados con la construcción del sitio estático:
- POST /api/v1/build/trigger  → dispara el rebuild y guarda registro en BuildLog
- GET  /api/v1/build/status   → estado del último rebuild
"""
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Body, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from shared.database import get_db, SessionLocal
from shared.models import BuildLog
from shared.errors import fmt_dt
from api_build.routers.deploy import run_build_and_log

router = APIRouter(prefix="/api/v1/build", tags=["Build · Construcción"])


class TriggerRequest(BaseModel):
    triggered_by: Optional[str] = "manual"
    provider: Optional[str] = None


@router.post("/trigger", summary="Disparar rebuild del sitio estático")
async def trigger_rebuild(
    background_tasks: BackgroundTasks,
    body: Optional[TriggerRequest] = Body(default=None),
):
    """
    Recibe la señal (del CMS u otro cliente), registra el build en BD
    y ejecuta el rebuild en segundo plano.
    """
    triggered_by = (body.triggered_by if body else None) or "manual"
    background_tasks.add_task(run_build_and_log, SessionLocal, triggered_by)
    return {
        "message": "Rebuild iniciado en segundo plano",
        "status": "accepted",
        "triggered_by": triggered_by,
    }


@router.get("/status", summary="Estado del último rebuild")
def build_status(db: Session = Depends(get_db)):
    """Devuelve el último build registrado en BD."""
    last = db.query(BuildLog).order_by(BuildLog.iniciado_en.desc()).first()
    if not last:
        return {"disparado_en": None, "resultado": "nunca ejecutado", "status": None}
    return {
        "id": last.id,
        "status": last.status.value,
        "triggered_by": last.triggered_by,
        "disparado_en": fmt_dt(last.iniciado_en),
        "resultado": last.message,
    }
