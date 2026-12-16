"""Authentication and current user HTTP endpoints."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status

from backend.app.api.dependencies import Actor, get_auth_service, get_current_actor
from backend.app.api.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from backend.app.domain.models import User
from backend.app.services.auth_service import AuthService

auth_router = APIRouter(prefix='/api/v1/auth', tags=['Auth'])
users_router = APIRouter(prefix='/api/v1/users', tags=['Users'])


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=UUID(str(user.id)),
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
    )


@auth_router.post(
    '/register',
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id='post_auth_register',
    summary='Регистрация преподавателя',
)
def register(
    payload: RegisterRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserResponse:
    created = service.register(
        email=str(payload.email),
        password=payload.password,
        full_name=payload.full_name,
    )
    response.headers['Location'] = '/api/v1/users/me'
    return _to_user_response(created)


@auth_router.post(
    '/login',
    response_model=TokenResponse,
    operation_id='post_auth_login',
    summary='Вход и получение JWT',
)
def login(
    payload: LoginRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    token = service.login(email=str(payload.email), password=payload.password)
    return TokenResponse(
        access_token=token.access_token,
        token_type='Bearer',
        expires_in=token.expires_in,
    )


@users_router.get(
    '/me',
    response_model=UserResponse,
    operation_id='get_users_me',
    summary='Текущий пользователь',
)
def get_me(
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserResponse:
    return _to_user_response(service.get_me(actor.user_id))
