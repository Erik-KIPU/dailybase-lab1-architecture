from pathlib import Path

from fastapi.testclient import TestClient
from openapi_schema_validator import OAS30Validator
import yaml

from backend.app.config.settings import Settings
from backend.app.main import create_app


class _AlwaysUpDb:
    def ping(self) -> bool:
        return True


class _AlwaysDownDb:
    def ping(self) -> bool:
        return False


def _test_settings() -> Settings:
    return Settings(
        _env_file=None,
        db_host='127.0.0.1',
        db_user='dailybase',
        db_password='secret',
        db_name='dailybase_test',
        jwt_secret='test-jwt-secret-key-minimum-32-bytes',
    )


def test_real_response_matches_design_contract():
    root = Path(__file__).resolve().parents[1]
    spec = yaml.safe_load((root / 'openapi.yaml').read_text(encoding='utf-8'))
    contract = spec['components']['schemas']['HealthResponse']

    with TestClient(create_app(_test_settings(), db_checker=_AlwaysUpDb())) as client:
        up_res = client.get('/api/v1/health')
    assert up_res.status_code == 200
    OAS30Validator(contract).validate(up_res.json())

    with TestClient(create_app(_test_settings(), db_checker=_AlwaysDownDb())) as client:
        down_res = client.get('/api/v1/health')
    assert down_res.status_code == 503
    OAS30Validator(contract).validate(down_res.json())
