"""Service layer for user registration, login (JWT), and current profile."""
from dataclasses import dataclass

from backend.app.domain.errors import ErrAlreadyExists, ErrForbidden, ErrInvalidInput, ErrUnauthorized
from backend.app.domain.models import User
from backend.app.infrastructure.security import JwtProvider, PasswordHasher
from backend.app.repositories.interfaces import UserRepository


@dataclass(frozen=True)
class AuthToken:
    access_token: str
    token_type: str
    expires_in: int


class AuthService:
    def __init__(
        self,
        users: UserRepository,
        hasher: PasswordHasher,
        jwt_provider: JwtProvider,
    ) -> None:
        self._users = users
        self._hasher = hasher
        self._jwt = jwt_provider

    def register(self, *, email: str, password: str, full_name: str) -> User:
        cleaned_name = full_name.strip()
        if not cleaned_name:
            raise ErrInvalidInput('full_name must not be blank')
        normalized_email = email.strip().lower()

        # Check duplicate before expensive hashing; DB UNIQUE constraint enforces atomicity too
        try:
            self._users.get_by_email(normalized_email)
        except Exception:
            pass
        else:
            raise ErrAlreadyExists('email is already registered')

        password_hash = self._hasher.hash(password)
        user = User(
            id=None,
            email=normalized_email,
            password_hash=password_hash,
            role='teacher',
            full_name=cleaned_name,
            is_active=True,
        )
        return self._users.create(user)

    def login(self, *, email: str, password: str) -> AuthToken:
        normalized_email = email.strip().lower()
        try:
            user = self._users.get_by_email(normalized_email)
        except Exception as exc:
            raise ErrUnauthorized('invalid email or password') from exc

        if not self._hasher.verify(password, user.password_hash):
            raise ErrUnauthorized('invalid email or password')

        if not user.is_active:
            raise ErrForbidden('user account is disabled')

        token = self._jwt.generate_token(str(user.id), user.role)
        return AuthToken(
            access_token=token,
            token_type='Bearer',
            expires_in=self._jwt.ttl_seconds,
        )

    def get_me(self, user_id: str) -> User:
        user = self._users.get_by_id(user_id)
        if not user.is_active:
            raise ErrForbidden('user account is disabled')
        return user
