"""ASGI middlewares for X-Request-ID correlation and structured HTTP access logging."""
from contextvars import ContextVar
import json
import logging
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

request_id_ctx: ContextVar[str] = ContextVar('request_id', default='-')
user_id_ctx: ContextVar[str] = ContextVar('user_id', default='-')

access_logger = logging.getLogger('dailybase.access')


class RequestIdLogFilter(logging.Filter):
    """Inject the current request_id from ContextVar into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get()
        return True


def configure_logging() -> None:
    """Attach RequestIdLogFilter and structured formatter to root logger handlers."""
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s %(levelname)s [requestId=%(request_id)s] %(name)s: %(message)s',
        )
    flt = RequestIdLogFilter()
    for handler in root.handlers:
        if not any(isinstance(existing, RequestIdLogFilter) for existing in handler.filters):
            handler.addFilter(flt)
        handler.setFormatter(
            logging.Formatter(
                '%(asctime)s %(levelname)s [requestId=%(request_id)s] %(name)s: %(message)s'
            )
        )


class RequestIdMiddleware:
    """Assigns a unique X-Request-ID per HTTP request, exposes it in state, logs, and response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return

        incoming_id: str | None = None
        for key, value in scope.get('headers', []):
            if key.lower() == b'x-request-id':
                decoded = value.decode('latin-1').strip()
                if 1 <= len(decoded) <= 128 and decoded.isascii():
                    incoming_id = decoded
                break

        req_id = incoming_id or str(uuid.uuid4())
        scope.setdefault('state', {})['request_id'] = req_id
        token = request_id_ctx.set(req_id)
        uid_token = user_id_ctx.set('-')

        async def send_with_request_id(message: Message) -> None:
            if message['type'] == 'http.response.start':
                headers = list(message.get('headers', []))
                if not any(k.lower() == b'x-request-id' for k, _ in headers):
                    headers.append((b'x-request-id', req_id.encode('latin-1')))
                message['headers'] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            user_id_ctx.reset(uid_token)
            request_id_ctx.reset(token)


class AccessLogMiddleware:
    """Emit structured JSON access logs without ever recording Authorization headers, tokens, or bodies."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return

        start_ns = time.perf_counter_ns()
        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message['type'] == 'http.response.start':
                status_code = int(message['status'])
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            latency_ms = round((time.perf_counter_ns() - start_ns) / 1_000_000, 3)
            state = scope.get('state', {})
            req_id = state.get('request_id') or request_id_ctx.get()
            actor = state.get('actor')
            actor_id = getattr(actor, 'user_id', None) if actor is not None else None
            if not actor_id:
                ctx_uid = user_id_ctx.get()
                actor_id = ctx_uid if ctx_uid and ctx_uid != '-' else None
            payload = {
                'requestId': req_id,
                'method': scope.get('method', ''),
                'path': scope.get('path', ''),
                'status': status_code,
                'latency_ms': latency_ms,
                'userId': actor_id,
            }
            access_logger.info(json.dumps(payload, ensure_ascii=False))
