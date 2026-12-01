"""
shared/errors.py
Manejadores de errores comunes a las 3 APIs.
Reemplaza el formato de error de FastAPI con {"error": {"code": "...", "message": "..."}}.
"""
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


def error_response(code: str, message: str, status_code: int) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}}
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    code_map = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND",
                409: "CONFLICT", 422: "VALIDATION_ERROR"}
    code = code_map.get(exc.status_code, "ERROR")
    return error_response(code, str(exc.detail), exc.status_code)


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    if errors:
        first = errors[0]
        field = " -> ".join(str(loc) for loc in first.get("loc", []))
        msg = f"{field}: {first.get('msg', 'Error de validación')}" if field else first.get("msg", "Error de validación")
    else:
        msg = "Error de validación"
    return error_response("VALIDATION_ERROR", msg, 422)


def fmt_dt(dt):
    """Convierte datetime a ISO 8601 UTC con sufijo Z"""
    if dt is None:
        return None
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def register_error_handlers(app):
    """Registra los manejadores en una app FastAPI dada"""
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
