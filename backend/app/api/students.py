from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from backend.app.api.dependencies import Actor, get_current_actor, get_student_service
from backend.app.api.schemas import (
    StudentCreateRequest,
    StudentListResponse,
    StudentPatchRequest,
    StudentReplaceRequest,
    StudentResponse,
)
from backend.app.domain.models import Student
from backend.app.services.student_service import StudentService

router = APIRouter(prefix='/api/v1/students', tags=['Students'])


def _to_response(student: Student) -> StudentResponse:
    assert student.created_at is not None
    return StudentResponse(
        id=UUID(str(student.id)),
        teacher_id=UUID(str(student.teacher_id)),
        full_name=student.full_name,
        birth_date=student.birth_date,
        grade_or_course=student.grade_or_course,
        contact_info=student.contact_info,
        learning_level=student.learning_level,
        goals=student.goals,
        notes=student.notes,
        status=student.status,
        created_at=student.created_at,
    )


@router.get('', response_model=StudentListResponse, operation_id='get_students', summary='Список учащихся')
def list_students(
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[StudentService, Depends(get_student_service)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status_filter: Literal['active', 'archived'] | None = Query(default=None, alias='status'),
) -> StudentListResponse:
    items, total = service.list(
        actor_id=actor.user_id,
        actor_role=actor.role,
        limit=limit,
        offset=offset,
        status=status_filter,
    )
    return StudentListResponse(
        items=[_to_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    '',
    response_model=StudentResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id='post_students',
    summary='Создать учащегося',
)
def create_student(
    payload: StudentCreateRequest,
    response: Response,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[StudentService, Depends(get_student_service)],
) -> StudentResponse:
    created = service.create(
        actor.user_id,
        full_name=payload.full_name,
        birth_date=payload.birth_date,
        grade_or_course=payload.grade_or_course,
        contact_info=payload.contact_info,
        learning_level=payload.learning_level,
        goals=payload.goals,
        notes=payload.notes,
    )
    response.headers['Location'] = f'/api/v1/students/{created.id}'
    return _to_response(created)


@router.get('/{id}', response_model=StudentResponse, operation_id='get_students_id', summary='Получить учащегося')
def get_student(
    id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[StudentService, Depends(get_student_service)],
) -> StudentResponse:
    return _to_response(service.get(str(id), actor_id=actor.user_id, actor_role=actor.role))


@router.put('/{id}', response_model=StudentResponse, operation_id='put_students_id', summary='Полностью обновить карточку учащегося')
def replace_student(
    id: UUID,
    payload: StudentReplaceRequest,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[StudentService, Depends(get_student_service)],
) -> StudentResponse:
    updated = service.replace(
        str(id),
        actor_id=actor.user_id,
        actor_role=actor.role,
        full_name=payload.full_name,
        birth_date=payload.birth_date,
        grade_or_course=payload.grade_or_course,
        contact_info=payload.contact_info,
        learning_level=payload.learning_level,
        goals=payload.goals,
        notes=payload.notes,
    )
    return _to_response(updated)


@router.patch('/{id}', response_model=StudentResponse, operation_id='patch_students_id', summary='Частично обновить карточку учащегося')
def patch_student(
    id: UUID,
    payload: StudentPatchRequest,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[StudentService, Depends(get_student_service)],
) -> StudentResponse:
    kwargs = {field: getattr(payload, field) for field in payload.model_fields_set}
    updated = service.patch(str(id), actor_id=actor.user_id, actor_role=actor.role, **kwargs)
    return _to_response(updated)


@router.delete(
    '/{id}',
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id='delete_students_id',
    summary='Удалить учащегося',
)
def delete_student(
    id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[StudentService, Depends(get_student_service)],
) -> Response:
    service.delete(str(id), actor_id=actor.user_id, actor_role=actor.role)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
