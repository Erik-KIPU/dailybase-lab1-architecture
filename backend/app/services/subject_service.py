"""Service layer for Subject catalog CRUD."""
from typing import Any

from backend.app.domain.errors import ErrInvalidInput
from backend.app.domain.models import Subject
from backend.app.repositories.interfaces import SubjectRepository

_UNSET: Any = object()


class SubjectService:
    def __init__(self, subjects: SubjectRepository) -> None:
        self._subjects = subjects

    @staticmethod
    def _clean_name(name: str) -> str:
        cleaned = name.strip()
        if not cleaned:
            raise ErrInvalidInput('subject name must not be blank')
        return cleaned

    def create(self, name: str, description: str | None = None) -> Subject:
        subject = Subject(
            id=None,
            name=self._clean_name(name),
            description=description,
            is_active=True,
        )
        return self._subjects.create(subject)

    def get(self, subject_id: str) -> Subject:
        return self._subjects.get_by_id(subject_id)

    def list(self, limit: int = 20, offset: int = 0) -> tuple[list[Subject], int]:
        items = self._subjects.list(limit=limit, offset=offset)
        total = self._subjects.count()
        return items, total

    def replace(self, subject_id: str, name: str, description: str | None) -> Subject:
        existing = self._subjects.get_by_id(subject_id)
        updated = Subject(
            id=existing.id,
            name=self._clean_name(name),
            description=description,
            is_active=existing.is_active,
            created_at=existing.created_at,
        )
        return self._subjects.update(updated)

    def patch(
        self,
        subject_id: str,
        *,
        name: str | Any = _UNSET,
        description: str | None | Any = _UNSET,
        is_active: bool | Any = _UNSET,
    ) -> Subject:
        existing = self._subjects.get_by_id(subject_id)
        new_name = existing.name if name is _UNSET else self._clean_name(name)
        new_desc = existing.description if description is _UNSET else description
        new_active = existing.is_active if is_active is _UNSET else is_active
        updated = Subject(
            id=existing.id,
            name=new_name,
            description=new_desc,
            is_active=new_active,
            created_at=existing.created_at,
        )
        return self._subjects.update(updated)

    def delete(self, subject_id: str) -> None:
        self._subjects.delete(subject_id)
