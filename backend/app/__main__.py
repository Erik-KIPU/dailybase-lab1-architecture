"""Run from the repository root: python -m backend.app."""
import logging
import sys

from pydantic import ValidationError
import uvicorn

from backend.app.config.settings import Settings
from backend.app.main import create_app

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s %(message)s',
)
logger = logging.getLogger('dailybase.bootstrap')


def main() -> None:
    try:
        settings = Settings()
    except ValidationError as exc:
        logger.critical('[CONFIG] Missing or invalid environment configuration: %s', exc)
        sys.exit(1)

    logger.info('[CONFIG] Environment variables loaded successfully (env=%s)', settings.app_env)
    uvicorn.run(create_app(settings), host=settings.http_host, port=settings.http_port)


if __name__ == '__main__':
    main()
