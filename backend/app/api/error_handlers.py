"""Centralized exception-to-HTTP error mapping in a single place."""
from datetime import datetime, timezone
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app.api.middleware import request_id_ctx
from backend.app.domain.errors import (
    ErrAlreadyExists,
    ErrConflict,
    ErrForbidden,
    ErrInvalidInput,
    ErrNotFound,
    ErrUnauthorized,
)

logger = logging.getLogger('dailybase.errors')

_HTTP_STATUS_CODES = {
    400: 'BAD_REQUEST',
    401: 'UNAUTHORIZED',
    403: 'FORBIDDEN',
    404: 'NOT_FOUND',
    405: 'METHOD_NOT_ALLOWED',
    409: 'CONFLICT',
    415: 'UNSUPPORTED_MEDIA_TYPE',
}


def _resolve_request_id(request: Request) -> str:
    return getattr(request.state, 'request_id', '') or request_id_ctx.get()


def _error_payload(
    code: str,
    message: str,
    request_id: str,
    details: list[dict[str, str]] | None = None,
) -> dict:
    return {
        'error': {
            'code': code,
            'message': message,
            'details': details or [],
            'requestId': request_id,
            'timestamp': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        }
    }


def _extract_validation_details(exc: RequestValidationError) -> tuple[str, str, list[dict[str, str]]]:
    errors = exc.errors()
    has_json_syntax = any(err.get('type') == 'json_invalid' for err in errors)
    has_extra_forbidden = any(err.get('type') == 'extra_forbidden' for err in errors)

    details: list[dict[str, str]] = []
    for err in errors:
        loc = err.get('loc', ())
        if loc and loc[0] in ('body', 'query', 'path', 'header'):
            field_parts = [str(part) for part in loc[1:]]
        else:
            field_parts = [str(part) for part in loc]
        field = '.'.join(field_parts) if field_parts else 'body'
        issue = 'unknown field' if err.get('type') == 'extra_forbidden' else str(err.get('msg', 'invalid value'))
        details.append({'field': field, 'issue': issue})

    if has_json_syntax:
        return (
            'MALFORMED_JSON',
            'request body is not valid JSON for this operation',
            details,
        )
    if has_extra_forbidden and all(err.get('type') == 'extra_forbidden' for err in errors):
        return (
            'MALFORMED_JSON',
            'request body is not valid JSON for this operation',
            details,
        )
    return ('VALIDATION_ERROR', 'request validation failed', details)


def _error_response(
    status_code: int,
    code: str,
    message: str,
    request_id: str,
    details: list[dict[str, str]] | None = None,
    extra_headers: dict[str, str] | None = None,
) -> JSONResponse:
    headers = {'X-Request-ID': request_id}
    if extra_headers:
        headers.update(extra_headers)
    return JSONResponse(
        status_code=status_code,
        headers=headers,
        content=_error_payload(code, message, request_id, details),
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        req_id = _resolve_request_id(request)
        code, message, details = _extract_validation_details(exc)
        return _error_response(400, code, message, req_id, details)

    @app.exception_handler(ValidationError)
    async def handle_pydantic_validation_error(request: Request, exc: ValidationError) -> JSONResponse:
        req_id = _resolve_request_id(request)
        details = [
            {
                'field': '.'.join(str(p) for p in err.get('loc', ())) or 'query',
                'issue': str(err.get('msg', 'invalid value')),
            }
            for err in exc.errors()
        ]
        return _error_response(400, 'VALIDATION_ERROR', 'request validation failed', req_id, details)

    @app.exception_handler(ErrInvalidInput)
    async def handle_invalid_input(request: Request, exc: ErrInvalidInput) -> JSONResponse:
        req_id = _resolve_request_id(request)
        return _error_response(400, 'INVALID_INPUT', str(exc), req_id)

    @app.exception_handler(ErrUnauthorized)
    async def handle_unauthorized(request: Request, exc: ErrUnauthorized) -> JSONResponse:
        req_id = _resolve_request_id(request)
        return _error_response(401, 'UNAUTHORIZED', str(exc), req_id, extra_headers={'WWW-Authenticate': 'Bearer'})

    @app.exception_handler(ErrForbidden)
    async def handle_forbidden(request: Request, exc: ErrForbidden) -> JSONResponse:
        req_id = _resolve_request_id(request)
        return _error_response(403, 'FORBIDDEN', str(exc), req_id)

    @app.exception_handler(ErrNotFound)
    async def handle_not_found(request: Request, exc: ErrNotFound) -> JSONResponse:
        req_id = _resolve_request_id(request)
        return _error_response(404, 'NOT_FOUND', str(exc), req_id)

    @app.exception_handler(ErrAlreadyExists)
    async def handle_already_exists(request: Request, exc: ErrAlreadyExists) -> JSONResponse:
        req_id = _resolve_request_id(request)
        return _error_response(409, 'CONFLICT', str(exc), req_id)

    @app.exception_handler(ErrConflict)
    async def handle_conflict(request: Request, exc: ErrConflict) -> JSONResponse:
        req_id = _resolve_request_id(request)
        return _error_response(409, 'CONFLICT', str(exc), req_id)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        req_id = _resolve_request_id(request)
        code = _HTTP_STATUS_CODES.get(exc.status_code, 'HTTP_ERROR')
        detail = exc.detail if isinstance(exc.detail, str) else code.lower().replace('_', ' ')
        return _error_response(exc.status_code, code, detail, req_id)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        req_id = _resolve_request_id(request)
        token = request_id_ctx.set(req_id)
        try:
            logger.exception('Unhandled error while processing %s %s', request.method, request.url.path)
        finally:
            request_id_ctx.reset(token)
        return _error_response(500, 'INTERNAL_ERROR', 'internal server error', req_id)
