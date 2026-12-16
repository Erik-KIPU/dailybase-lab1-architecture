"""ASGI middleware for X-Request-ID propagation and logging correlation."""
from contextvars import ContextVar
import logging
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

request_id_ctx: ContextVar[str] = ContextVar('request_id', default='-')
user_id_ctx: ContextVar[str] = ContextVar('user_id', default='-')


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
