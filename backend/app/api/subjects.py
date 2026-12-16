from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from backend.app.api.dependencies import Actor, get_current_actor, get_subject_service, require_admin
from backend.app.api.schemas import (
    SubjectCreateRequest,
    SubjectListResponse,
    SubjectPatchRequest,
    SubjectReplaceRequest,
    SubjectResponse,
)
from backend.app.domain.models import Subject
from backend.app.services.subject_service import SubjectService

router = APIRouter(prefix='/api/v1/subjects', tags=['Subjects'])


def _to_response(subject: Subject) -> SubjectResponse:
    return SubjectResponse(
        id=UUID(str(subject.id)),
        name=subject.name,
        description=subject.description,
        is_active=subject.is_active,
    )


@router.get('', response_model=SubjectListResponse, operation_id='get_subjects', summary='Список предметов')
def list_subjects(
    _actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[SubjectService, Depends(get_subject_service)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> SubjectListResponse:
    items, total = service.list(limit=limit, offset=offset)
    return SubjectListResponse(
        items=[_to_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    '',
    response_model=SubjectResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id='post_subjects',
    summary='Создать предмет',
)
def create_subject(
    payload: SubjectCreateRequest,
    response: Response,
    _admin: Annotated[Actor, Depends(require_admin)],
    service: Annotated[SubjectService, Depends(get_subject_service)],
) -> SubjectResponse:
    created = service.create(name=payload.name, description=payload.description)
    response.headers['Location'] = f'/api/v1/subjects/{created.id}'
    return _to_response(created)


@router.get('/{id}', response_model=SubjectResponse, operation_id='get_subjects_id', summary='Получить предмет')
def get_subject(
    id: UUID,
    _actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[SubjectService, Depends(get_subject_service)],
) -> SubjectResponse:
    return _to_response(service.get(str(id)))


@router.put('/{id}', response_model=SubjectResponse, operation_id='put_subjects_id', summary='Полностью обновить предмет')
def replace_subject(
    id: UUID,
    payload: SubjectReplaceRequest,
    _admin: Annotated[Actor, Depends(require_admin)],
    service: Annotated[SubjectService, Depends(get_subject_service)],
) -> SubjectResponse:
    updated = service.replace(str(id), name=payload.name, description=payload.description)
    return _to_response(updated)


@router.patch('/{id}', response_model=SubjectResponse, operation_id='patch_subjects_id', summary='Частично обновить предмет')
def patch_subject(
    id: UUID,
    payload: SubjectPatchRequest,
    _admin: Annotated[Actor, Depends(require_admin)],
    service: Annotated[SubjectService, Depends(get_subject_service)],
) -> SubjectResponse:
    kwargs = {field: getattr(payload, field) for field in payload.model_fields_set}
    updated = service.patch(str(id), **kwargs)
    return _to_response(updated)


@router.delete(
    '/{id}',
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id='delete_subjects_id',
    summary='Удалить предмет',
)
def delete_subject(
    id: UUID,
    _admin: Annotated[Actor, Depends(require_admin)],
    service: Annotated[SubjectService, Depends(get_subject_service)],
) -> Response:
    service.delete(str(id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
