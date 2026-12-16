"""Service layer for Lesson scheduling, business invariants, and lifecycle transitions."""
from datetime import datetime, timezone
from typing import Any

from backend.app.domain.errors import ErrConflict, ErrForbidden, ErrInvalidInput
from backend.app.domain.health import WallClock
from backend.app.domain.models import Lesson, LessonStatus
from backend.app.repositories.interfaces import LessonRepository, StudentRepository, SubjectRepository

_UNSET: Any = object()
_TERMINAL_STATUSES = {'completed', 'cancelled', 'missed'}


class LessonService:
    MIN_DURATION_MINUTES = 1
    MAX_DURATION_MINUTES = 480

    def __init__(
        self,
        lessons: LessonRepository,
        students: StudentRepository,
        subjects: SubjectRepository,
        wall_clock: WallClock,
    ) -> None:
        self._lessons = lessons
        self._students = students
        self._subjects = subjects
        self._wall_clock = wall_clock

    @staticmethod
    def _normalize_utc(dt: datetime) -> datetime:
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise ErrInvalidInput('starts_at must include UTC or timezone offset')
        return dt.astimezone(timezone.utc)

    def _validate_duration(self, duration_minutes: int) -> None:
        if not (self.MIN_DURATION_MINUTES <= duration_minutes <= self.MAX_DURATION_MINUTES):
            raise ErrInvalidInput(
                f'duration_minutes must be between {self.MIN_DURATION_MINUTES} and {self.MAX_DURATION_MINUTES}'
            )

    def _validate_not_in_past(self, starts_at_utc: datetime) -> None:
        if starts_at_utc <= self._wall_clock.now():
            raise ErrInvalidInput('lesson cannot be scheduled in the past')

    def _validate_references(
        self,
        *,
        teacher_id: str,
        actor_role: str,
        student_id: str,
        subject_id: str,
    ) -> None:
        student = self._students.get_by_id(student_id)
        if actor_role != 'admin' and student.teacher_id != teacher_id:
            raise ErrForbidden('access denied to another teacher student')
        if student.status != 'active':
            raise ErrConflict('cannot schedule lesson for an archived student')

        subject = self._subjects.get_by_id(subject_id)
        if not subject.is_active:
            raise ErrConflict('cannot schedule lesson for an inactive subject')

    @staticmethod
    def _assert_access(lesson: Lesson, actor_id: str, actor_role: str) -> None:
        if actor_role != 'admin' and lesson.teacher_id != actor_id:
            raise ErrForbidden('access denied to another teacher lesson')

    def create(
        self,
        *,
        actor_id: str,
        actor_role: str,
        student_id: str,
        subject_id: str,
        starts_at: datetime,
        duration_minutes: int,
        teacher_notes: str | None = None,
    ) -> Lesson:
        # 1. Pure domain invariants
        self._validate_duration(duration_minutes)
        starts_utc = self._normalize_utc(starts_at)
        self._validate_not_in_past(starts_utc)

        # 2. Related entity & ownership checks
        self._validate_references(
            teacher_id=actor_id,
            actor_role=actor_role,
            student_id=student_id,
            subject_id=subject_id,
        )

        # 3. Schedule overlap check (system state rule)
        if self._lessons.has_overlap(actor_id, starts_utc, duration_minutes):
            raise ErrConflict('teacher already has an overlapping lesson in this time interval')

        lesson = Lesson(
            id=None,
            teacher_id=actor_id,
            student_id=student_id,
            subject_id=subject_id,
            starts_at=starts_utc,
            duration_minutes=duration_minutes,
            status='scheduled',
            teacher_notes=teacher_notes,
        )
        return self._lessons.create(lesson)

    def get(self, lesson_id: str, *, actor_id: str, actor_role: str) -> Lesson:
        lesson = self._lessons.get_by_id(lesson_id)
        self._assert_access(lesson, actor_id, actor_role)
        return lesson

    def list(
        self,
        *,
        actor_id: str,
        actor_role: str,
        limit: int = 20,
        offset: int = 0,
        student_id: str | None = None,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
    ) -> tuple[list[Lesson], int]:
        if from_dt is not None and to_dt is not None and to_dt <= from_dt:
            raise ErrInvalidInput('to must be strictly later than from')
        teacher_filter = None if actor_role == 'admin' else actor_id
        items = self._lessons.list(
            limit=limit,
            offset=offset,
            teacher_id=teacher_filter,
            student_id=student_id,
            from_dt=from_dt,
            to_dt=to_dt,
        )
        total = self._lessons.count(
            teacher_id=teacher_filter,
            student_id=student_id,
            from_dt=from_dt,
            to_dt=to_dt,
        )
        return items, total

    def replace(
        self,
        lesson_id: str,
        *,
        actor_id: str,
        actor_role: str,
        student_id: str,
        subject_id: str,
        starts_at: datetime,
        duration_minutes: int,
        teacher_notes: str | None,
    ) -> Lesson:
        existing = self.get(lesson_id, actor_id=actor_id, actor_role=actor_role)
        if existing.status != 'scheduled':
            raise ErrConflict('only scheduled lessons can be modified')

        self._validate_duration(duration_minutes)
        starts_utc = self._normalize_utc(starts_at)
        self._validate_not_in_past(starts_utc)
        self._validate_references(
            teacher_id=existing.teacher_id,
            actor_role=actor_role,
            student_id=student_id,
            subject_id=subject_id,
        )

        if self._lessons.has_overlap(
            existing.teacher_id,
            starts_utc,
            duration_minutes,
            exclude_lesson_id=existing.id,
        ):
            raise ErrConflict('teacher already has an overlapping lesson in this time interval')

        updated = Lesson(
            id=existing.id,
            teacher_id=existing.teacher_id,
            student_id=student_id,
            subject_id=subject_id,
            starts_at=starts_utc,
            duration_minutes=duration_minutes,
            status=existing.status,
            teacher_notes=teacher_notes,
            created_at=existing.created_at,
        )
        return self._lessons.update(updated)

    def patch(
        self,
        lesson_id: str,
        *,
        actor_id: str,
        actor_role: str,
        student_id: str | Any = _UNSET,
        subject_id: str | Any = _UNSET,
        starts_at: datetime | Any = _UNSET,
        duration_minutes: int | Any = _UNSET,
        teacher_notes: str | None | Any = _UNSET,
        status: LessonStatus | Any = _UNSET,
    ) -> Lesson:
        existing = self.get(lesson_id, actor_id=actor_id, actor_role=actor_role)

        # Terminal status checks
        if existing.status in _TERMINAL_STATUSES:
            only_same_status = (
                status is not _UNSET
                and status == existing.status
                and student_id is _UNSET
                and subject_id is _UNSET
                and starts_at is _UNSET
                and duration_minutes is _UNSET
                and teacher_notes is _UNSET
            )
            if only_same_status:
                return existing
            raise ErrConflict(f'lesson in terminal status "{existing.status}" cannot be changed')

        new_student_id = existing.student_id if student_id is _UNSET else student_id
        new_subject_id = existing.subject_id if subject_id is _UNSET else subject_id
        new_starts_at = (
            existing.starts_at if starts_at is _UNSET else self._normalize_utc(starts_at)
        )
        new_duration = existing.duration_minutes if duration_minutes is _UNSET else duration_minutes
        new_notes = existing.teacher_notes if teacher_notes is _UNSET else teacher_notes
        new_status = existing.status if status is _UNSET else status

        self._validate_duration(new_duration)
        if starts_at is not _UNSET:
            self._validate_not_in_past(new_starts_at)
        if student_id is not _UNSET or subject_id is not _UNSET:
            self._validate_references(
                teacher_id=existing.teacher_id,
                actor_role=actor_role,
                student_id=new_student_id,
                subject_id=new_subject_id,
            )

        if new_status != 'cancelled' and (
            starts_at is not _UNSET or duration_minutes is not _UNSET
        ):
            if self._lessons.has_overlap(
                existing.teacher_id,
                new_starts_at,
                new_duration,
                exclude_lesson_id=existing.id,
            ):
                raise ErrConflict('teacher already has an overlapping lesson in this time interval')

        updated = Lesson(
            id=existing.id,
            teacher_id=existing.teacher_id,
            student_id=new_student_id,
            subject_id=new_subject_id,
            starts_at=new_starts_at,
            duration_minutes=new_duration,
            status=new_status,
            teacher_notes=new_notes,
            created_at=existing.created_at,
        )
        return self._lessons.update(updated)

    def cancel(self, lesson_id: str, *, actor_id: str, actor_role: str) -> Lesson:
        existing = self.get(lesson_id, actor_id=actor_id, actor_role=actor_role)
        if existing.status == 'cancelled':
            raise ErrConflict('lesson is already cancelled')
        if existing.status in _TERMINAL_STATUSES:
            raise ErrConflict(f'lesson with status "{existing.status}" cannot be cancelled')
        if existing.starts_at <= self._wall_clock.now():
            raise ErrConflict('cannot cancel a lesson that has already started')

        updated = Lesson(
            id=existing.id,
            teacher_id=existing.teacher_id,
            student_id=existing.student_id,
            subject_id=existing.subject_id,
            starts_at=existing.starts_at,
            duration_minutes=existing.duration_minutes,
            status='cancelled',
            teacher_notes=existing.teacher_notes,
            created_at=existing.created_at,
        )
        return self._lessons.update(updated)

    def delete(self, lesson_id: str, *, actor_id: str, actor_role: str) -> None:
        existing = self.get(lesson_id, actor_id=actor_id, actor_role=actor_role)
        if existing.status != 'scheduled':
            raise ErrConflict('only scheduled lessons without history can be deleted')
        self._lessons.delete(lesson_id)
