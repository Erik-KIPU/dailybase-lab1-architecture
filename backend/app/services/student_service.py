"""Service layer for Student CRM operations with ownership enforcement."""
from datetime import date
from typing import Any

from backend.app.domain.errors import ErrForbidden, ErrInvalidInput
from backend.app.domain.models import Student, StudentStatus
from backend.app.repositories.interfaces import StudentRepository

_UNSET: Any = object()


class StudentService:
    def __init__(self, students: StudentRepository) -> None:
        self._students = students

    @staticmethod
    def _clean_name(name: str) -> str:
        cleaned = name.strip()
        if not cleaned:
            raise ErrInvalidInput('student full_name must not be blank')
        return cleaned

    @staticmethod
    def _assert_access(student: Student, actor_id: str, actor_role: str) -> None:
        if actor_role != 'admin' and student.teacher_id != actor_id:
            raise ErrForbidden('access denied to another teacher student')

    def create(
        self,
        actor_id: str,
        *,
        full_name: str,
        birth_date: date | None = None,
        grade_or_course: str | None = None,
        contact_info: str | None = None,
        learning_level: str | None = None,
        goals: str | None = None,
        notes: str | None = None,
    ) -> Student:
        student = Student(
            id=None,
            teacher_id=actor_id,
            full_name=self._clean_name(full_name),
            birth_date=birth_date,
            grade_or_course=grade_or_course,
            contact_info=contact_info,
            learning_level=learning_level,
            goals=goals,
            notes=notes,
            status='active',
        )
        return self._students.create(student)

    def get(self, student_id: str, *, actor_id: str, actor_role: str) -> Student:
        student = self._students.get_by_id(student_id)
        self._assert_access(student, actor_id, actor_role)
        return student

    def list(
        self,
        *,
        actor_id: str,
        actor_role: str,
        limit: int = 20,
        offset: int = 0,
        status: str | None = None,
    ) -> tuple[list[Student], int]:
        teacher_filter = None if actor_role == 'admin' else actor_id
        items = self._students.list(limit=limit, offset=offset, teacher_id=teacher_filter, status=status)
        total = self._students.count(teacher_id=teacher_filter, status=status)
        return items, total

    def replace(
        self,
        student_id: str,
        *,
        actor_id: str,
        actor_role: str,
        full_name: str,
        birth_date: date | None,
        grade_or_course: str | None,
        contact_info: str | None,
        learning_level: str | None,
        goals: str | None,
        notes: str | None,
    ) -> Student:
        existing = self.get(student_id, actor_id=actor_id, actor_role=actor_role)
        updated = Student(
            id=existing.id,
            teacher_id=existing.teacher_id,
            full_name=self._clean_name(full_name),
            birth_date=birth_date,
            grade_or_course=grade_or_course,
            contact_info=contact_info,
            learning_level=learning_level,
            goals=goals,
            notes=notes,
            status=existing.status,
            created_at=existing.created_at,
        )
        return self._students.update(updated)

    def patch(
        self,
        student_id: str,
        *,
        actor_id: str,
        actor_role: str,
        full_name: str | Any = _UNSET,
        birth_date: date | None | Any = _UNSET,
        grade_or_course: str | None | Any = _UNSET,
        contact_info: str | None | Any = _UNSET,
        learning_level: str | None | Any = _UNSET,
        goals: str | None | Any = _UNSET,
        notes: str | None | Any = _UNSET,
        status: StudentStatus | Any = _UNSET,
    ) -> Student:
        existing = self.get(student_id, actor_id=actor_id, actor_role=actor_role)
        updated = Student(
            id=existing.id,
            teacher_id=existing.teacher_id,
            full_name=existing.full_name if full_name is _UNSET else self._clean_name(full_name),
            birth_date=existing.birth_date if birth_date is _UNSET else birth_date,
            grade_or_course=existing.grade_or_course if grade_or_course is _UNSET else grade_or_course,
            contact_info=existing.contact_info if contact_info is _UNSET else contact_info,
            learning_level=existing.learning_level if learning_level is _UNSET else learning_level,
            goals=existing.goals if goals is _UNSET else goals,
            notes=existing.notes if notes is _UNSET else notes,
            status=existing.status if status is _UNSET else status,
            created_at=existing.created_at,
        )
        return self._students.update(updated)

    def delete(self, student_id: str, *, actor_id: str, actor_role: str) -> None:
        self.get(student_id, actor_id=actor_id, actor_role=actor_role)
        self._students.delete(student_id)
