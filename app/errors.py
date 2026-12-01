"""
errors.py - Manejo de errores personalizados (Fase 3)
Reemplaza los errores de FastAPI y Pydantic con el formato {"error": {...}}
"""
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


def error_response(code: str, message: str, status_code: int) -> JSONResponse:
    """Construye la respuesta de error estándar del proyecto"""
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}}
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Captura todos los HTTPException y los convierte al formato estándar"""
    # Mapeamos códigos HTTP a nombres de código
    code_map = {
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        422: "VALIDATION_ERROR",
    }
    code = code_map.get(exc.status_code, "ERROR")
    return error_response(code, str(exc.detail), exc.status_code)


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Captura errores de validación de Pydantic y los convierte al formato estándar"""
    # Tomamos el primer error para el mensaje
    errors = exc.errors()
    if errors:
        first = errors[0]
        field = " -> ".join(str(loc) for loc in first.get("loc", []))
        msg = f"{field}: {first.get('msg', 'Error de validación')}" if field else first.get("msg", "Error de validación")
    else:
        msg = "Error de validación"
    return error_response("VALIDATION_ERROR", msg, 422)
