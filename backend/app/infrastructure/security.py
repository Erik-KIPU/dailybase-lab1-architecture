"""Password hashing (bcrypt) and stateless JWT authentication (HS256)."""
from dataclasses import dataclass
from datetime import datetime, timedelta
import uuid

import bcrypt
import jwt

from backend.app.domain.errors import ErrInvalidInput, ErrUnauthorized
from backend.app.domain.health import WallClock


@dataclass(frozen=True)
class JwtClaims:
    user_id: str
    role: str


class PasswordHasher:
    """Adaptive salted bcrypt password hashing."""

    def hash(self, password: str) -> str:
        raw = password.encode('utf-8')
        if len(raw) > 72:
            raise ErrInvalidInput('password exceeds bcrypt 72-byte limit')
        hashed = bcrypt.hashpw(raw, bcrypt.gensalt())
        return hashed.decode('utf-8')

    def verify(self, password: str, password_hash: str) -> bool:
        raw = password.encode('utf-8')
        if len(raw) > 72:
            return False
        try:
            return bcrypt.checkpw(raw, password_hash.encode('utf-8'))
        except ValueError:
            return False


class JwtProvider:
    """Issue and validate signed HS256 JWT access tokens."""

    def __init__(self, secret: str, ttl_seconds: int, wall_clock: WallClock) -> None:
        self._secret = secret
        self._ttl_seconds = ttl_seconds
        self._wall_clock = wall_clock

    @property
    def ttl_seconds(self) -> int:
        return self._ttl_seconds

    def generate_token(self, user_id: str, role: str) -> str:
        now = self._wall_clock.now()
        exp = now + timedelta(seconds=self._ttl_seconds)
        payload = {
            'sub': str(user_id),
            'role': role,
            'iat': int(now.timestamp()),
            'exp': int(exp.timestamp()),
        }
        return jwt.encode(payload, self._secret, algorithm='HS256')

    def parse_and_validate(self, token: str) -> JwtClaims:
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=['HS256'],
                options={'require': ['sub', 'role', 'exp', 'iat'], 'verify_exp': False},
            )
            exp_ts = int(payload['exp'])
            if exp_ts <= int(self._wall_clock.now().timestamp()):
                raise ErrUnauthorized('invalid or expired token')
            sub = str(payload['sub'])
            uuid.UUID(sub)
            role = str(payload['role'])
            if role not in ('teacher', 'admin'):
                raise ErrUnauthorized('invalid or expired token')
            return JwtClaims(user_id=sub, role=role)
        except ErrUnauthorized:
            raise
        except (jwt.PyJWTError, ValueError, KeyError, TypeError) as exc:
            raise ErrUnauthorized('invalid or expired token') from exc
