from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from backend.app.api.dependencies import Actor, get_current_actor, get_lesson_service
from backend.app.api.schemas import (
    LessonCreateRequest,
    LessonListQuery,
    LessonListResponse,
    LessonPatchRequest,
    LessonReplaceRequest,
    LessonResponse,
)
from backend.app.domain.models import Lesson
from backend.app.services.lesson_service import LessonService

router = APIRouter(prefix='/api/v1/lessons', tags=['Lessons'])


def _to_response(lesson: Lesson) -> LessonResponse:
    assert lesson.created_at is not None
    return LessonResponse(
        id=UUID(str(lesson.id)),
        teacher_id=UUID(str(lesson.teacher_id)),
        student_id=UUID(str(lesson.student_id)),
        subject_id=UUID(str(lesson.subject_id)),
        starts_at=lesson.starts_at,
        duration_minutes=lesson.duration_minutes,
        teacher_notes=lesson.teacher_notes,
        status=lesson.status,
        created_at=lesson.created_at,
    )


@router.get('', response_model=LessonListResponse, operation_id='get_lessons', summary='Список занятий')
def list_lessons(
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[LessonService, Depends(get_lesson_service)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    student_id: UUID | None = Query(default=None),
    from_dt: datetime | None = Query(default=None, alias='from'),
    to_dt: datetime | None = Query(default=None, alias='to'),
) -> LessonListResponse:
    query = LessonListQuery(
        limit=limit,
        offset=offset,
        student_id=student_id,
        from_dt=from_dt,
        to_dt=to_dt,
    )
    items, total = service.list(
        actor_id=actor.user_id,
        actor_role=actor.role,
        limit=query.limit,
        offset=query.offset,
        student_id=str(query.student_id) if query.student_id is not None else None,
        from_dt=query.from_dt,
        to_dt=query.to_dt,
    )
    return LessonListResponse(
        items=[_to_response(item) for item in items],
        total=total,
        limit=query.limit,
        offset=query.offset,
    )


@router.post(
    '',
    response_model=LessonResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id='post_lessons',
    summary='Создать занятие',
)
def create_lesson(
    payload: LessonCreateRequest,
    response: Response,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[LessonService, Depends(get_lesson_service)],
) -> LessonResponse:
    created = service.create(
        actor_id=actor.user_id,
        actor_role=actor.role,
        student_id=str(payload.student_id),
        subject_id=str(payload.subject_id),
        starts_at=payload.starts_at,
        duration_minutes=payload.duration_minutes,
        teacher_notes=payload.teacher_notes,
    )
    response.headers['Location'] = f'/api/v1/lessons/{created.id}'
    return _to_response(created)


@router.get('/{id}', response_model=LessonResponse, operation_id='get_lessons_id', summary='Получить занятие')
def get_lesson(
    id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[LessonService, Depends(get_lesson_service)],
) -> LessonResponse:
    return _to_response(service.get(str(id), actor_id=actor.user_id, actor_role=actor.role))


@router.put('/{id}', response_model=LessonResponse, operation_id='put_lessons_id', summary='Полностью обновить занятие')
def replace_lesson(
    id: UUID,
    payload: LessonReplaceRequest,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[LessonService, Depends(get_lesson_service)],
) -> LessonResponse:
    updated = service.replace(
        str(id),
        actor_id=actor.user_id,
        actor_role=actor.role,
        student_id=str(payload.student_id),
        subject_id=str(payload.subject_id),
        starts_at=payload.starts_at,
        duration_minutes=payload.duration_minutes,
        teacher_notes=payload.teacher_notes,
    )
    return _to_response(updated)


@router.patch('/{id}', response_model=LessonResponse, operation_id='patch_lessons_id', summary='Частично обновить занятие')
def patch_lesson(
    id: UUID,
    payload: LessonPatchRequest,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[LessonService, Depends(get_lesson_service)],
) -> LessonResponse:
    kwargs: dict = {}
    for field in payload.model_fields_set:
        val = getattr(payload, field)
        if field in ('student_id', 'subject_id') and val is not None:
            val = str(val)
        kwargs[field] = val
    updated = service.patch(str(id), actor_id=actor.user_id, actor_role=actor.role, **kwargs)
    return _to_response(updated)


@router.post('/{id}/cancel', response_model=LessonResponse, operation_id='post_lessons_id_cancel', summary='Отменить занятие')
def cancel_lesson(
    id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[LessonService, Depends(get_lesson_service)],
) -> LessonResponse:
    cancelled = service.cancel(str(id), actor_id=actor.user_id, actor_role=actor.role)
    return _to_response(cancelled)


@router.delete(
    '/{id}',
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id='delete_lessons_id',
    summary='Удалить занятие',
)
def delete_lesson(
    id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[LessonService, Depends(get_lesson_service)],
) -> Response:
    service.delete(str(id), actor_id=actor.user_id, actor_role=actor.role)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
