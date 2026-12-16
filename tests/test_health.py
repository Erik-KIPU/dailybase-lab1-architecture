from datetime import datetime, timezone

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from backend.app.config.settings import Settings
from backend.app.infrastructure.clock import FixedWallClock
from backend.app.main import create_app
from backend.app.services.health import HealthService


class FakeClock:
    value = 100.0

    def now(self) -> float:
        return self.value


class FakeDbChecker:
    def __init__(self, healthy: bool = True) -> None:
        self.healthy = healthy

    def ping(self) -> bool:
        return self.healthy


def make_settings(**overrides) -> Settings:
    base = dict(
        _env_file=None,
        app_name='Health Test',
        app_version='2.0.0',
        app_env='test',
        db_host='127.0.0.1',
        db_port=5432,
        db_user='dailybase',
        db_password='secret_password',
        db_name='dailybase_test',
        db_max_conns=10,
        jwt_secret='test-jwt-secret-key-minimum-32-bytes',
    )
    base.update(overrides)
    return Settings(**base)


def test_service_uptime_uses_injected_clock():
    clock = FakeClock()
    wall = FixedWallClock(datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc))
    service = HealthService('test', '1.2.3', 'test', clock, wall, FakeDbChecker(True))
    clock.value = 112.5
    snapshot = service.check()
    assert snapshot.uptime_seconds == 12.5
    assert snapshot.status == 'UP'
    assert snapshot.db == 'UP'
    assert snapshot.app_name == 'test'


def test_health_endpoint_up_and_down_states():
    checker = FakeDbChecker(True)
    with TestClient(create_app(make_settings(), db_checker=checker)) as client:
        first = client.get('/api/v1/health')
        second = client.get('/api/v1/health')
        assert first.status_code == 200
        assert first.headers['content-type'] == 'application/json'
        assert first.headers['cache-control'] == 'no-store'
        data = first.json()
        assert set(data) == {
            'status',
            'db',
            'app_name',
            'version',
            'environment',
            'uptime_seconds',
            'timestamp',
        }
        assert data['status'] == 'UP'
        assert data['db'] == 'UP'
        assert data['app_name'] == 'Health Test'
        assert data['version'] == '2.0.0'
        assert data['environment'] == 'test'
        assert 0 <= data['uptime_seconds'] <= second.json()['uptime_seconds']

        checker.healthy = False
        down = client.get('/api/v1/health')
        assert down.status_code == 503
        down_data = down.json()
        assert down_data['status'] == 'DOWN'
        assert down_data['db'] == 'DOWN'


def test_dotenv_and_environment_precedence(tmp_path, monkeypatch):
    for name in [
        'APP_NAME', 'APP_VERSION', 'APP_ENV', 'HTTP_HOST', 'HTTP_PORT',
        'DB_HOST', 'DB_PORT', 'DB_USER', 'DB_PASSWORD', 'DB_NAME',
        'DB_MAX_CONNS', 'JWT_SECRET', 'JWT_TTL',
    ]:
        monkeypatch.delenv(name, raising=False)
    dotenv = tmp_path / '.env'
    dotenv.write_text(
        'APP_NAME="Имя из файла"\n'
        'HTTP_PORT=8123\n'
        'APP_ENV=test\n'
        'DB_HOST=db\n'
        'DB_USER=dailybase\n'
        'DB_PASSWORD=pass123\n'
        'DB_NAME=dailybase_db\n'
        'JWT_SECRET=test-jwt-secret-key-minimum-32-bytes\n',
        encoding='utf-8',
    )
    config = Settings(_env_file=dotenv)
    assert config.app_name == 'Имя из файла'
    assert config.http_port == 8123
    assert config.db_host == 'db'
    monkeypatch.setenv('HTTP_PORT', '8124')
    assert Settings(_env_file=dotenv).http_port == 8124


def test_missing_required_db_env_fails_fast(monkeypatch):
    for name in ['DB_HOST', 'DB_USER', 'DB_PASSWORD', 'DB_NAME', 'JWT_SECRET']:
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_dsn_escapes_special_characters_and_never_in_repr():
    cfg = make_settings(db_password='p@ss:w/rd?#%', jwt_secret='super-secret-jwt-key-123456')
    dsn = cfg.db_dsn()
    assert 'p%40ss%3Aw%2Frd%3F%23%25' in dsn
    assert 'super-secret-jwt-key-123456' not in repr(cfg)
    assert 'p@ss:w/rd?#%' not in repr(cfg)


@pytest.mark.parametrize('port', ['0', '65536', 'invalid'])
def test_invalid_port_fails_fast(port):
    with pytest.raises(ValidationError):
        make_settings(http_port=port)


def test_invalid_environment_fails_fast():
    with pytest.raises(ValidationError):
        make_settings(app_env='unknown')
