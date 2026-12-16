"""Centralized domain-to-HTTP exception mapping."""
from datetime import datetime, timezone
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend.app.domain.errors import (
    ErrAlreadyExists,
    ErrConflict,
    ErrForbidden,
    ErrInvalidInput,
    ErrNotFound,
    ErrUnauthorized,
)

logger = logging.getLogger('dailybase.errors')


def _error_payload(code: str, message: str, request_id: str, details: list[dict] | None = None) -> dict:
    return {
        'error': {
            'code': code,
            'message': message,
            'details': details or [],
            'requestId': request_id,
            'timestamp': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ErrInvalidInput)
    async def handle_invalid_input(request: Request, exc: ErrInvalidInput) -> JSONResponse:
        req_id = getattr(request.state, 'request_id', '')
        return JSONResponse(status_code=400, content=_error_payload('INVALID_INPUT', str(exc), req_id))

    @app.exception_handler(ErrUnauthorized)
    async def handle_unauthorized(request: Request, exc: ErrUnauthorized) -> JSONResponse:
        req_id = getattr(request.state, 'request_id', '')
        return JSONResponse(
            status_code=401,
            headers={'WWW-Authenticate': 'Bearer'},
            content=_error_payload('UNAUTHORIZED', str(exc), req_id),
        )

    @app.exception_handler(ErrForbidden)
    async def handle_forbidden(request: Request, exc: ErrForbidden) -> JSONResponse:
        req_id = getattr(request.state, 'request_id', '')
        return JSONResponse(status_code=403, content=_error_payload('FORBIDDEN', str(exc), req_id))

    @app.exception_handler(ErrNotFound)
    async def handle_not_found(request: Request, exc: ErrNotFound) -> JSONResponse:
        req_id = getattr(request.state, 'request_id', '')
        return JSONResponse(status_code=404, content=_error_payload('NOT_FOUND', str(exc), req_id))

    @app.exception_handler(ErrAlreadyExists)
    async def handle_already_exists(request: Request, exc: ErrAlreadyExists) -> JSONResponse:
        req_id = getattr(request.state, 'request_id', '')
        return JSONResponse(status_code=409, content=_error_payload('CONFLICT', str(exc), req_id))

    @app.exception_handler(ErrConflict)
    async def handle_conflict(request: Request, exc: ErrConflict) -> JSONResponse:
        req_id = getattr(request.state, 'request_id', '')
        return JSONResponse(status_code=409, content=_error_payload('CONFLICT', str(exc), req_id))
