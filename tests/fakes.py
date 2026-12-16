"""Shared in-memory fake repositories and helpers for unit and HTTP slice tests."""
from datetime import datetime, timedelta, timezone
import uuid

from backend.app.config.settings import Settings
from backend.app.domain.errors import ErrAlreadyExists, ErrConflict, ErrNotFound
from backend.app.domain.models import Lesson, Student, Subject, User
from backend.app.infrastructure.clock import FixedWallClock
from backend.app.infrastructure.security import JwtProvider


def auth_header(
    user_id: str,
    role: str = 'teacher',
    *,
    settings: Settings | None = None,
    wall_clock: FixedWallClock | None = None,
) -> dict[str, str]:
    cfg = settings or make_test_settings()
    clock = wall_clock or FixedWallClock(datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc))
    token = JwtProvider(cfg.jwt_secret, cfg.jwt_ttl, clock).generate_token(user_id, role)
    return {'Authorization': f'Bearer {token}'}


class FakeDbUp:
    def ping(self) -> bool:
        return True


def make_test_settings(**overrides) -> Settings:
    data = dict(
        _env_file=None,
        app_name='Dailybase Test API',
        app_version='1.0.0',
        app_env='test',
        db_host='127.0.0.1',
        db_port=5432,
        db_user='dailybase',
        db_password='test_password',
        db_name='dailybase_test',
        db_max_conns=10,
        jwt_secret='test-jwt-secret-key-minimum-32-bytes',
        jwt_ttl=3600,
    )
    data.update(overrides)
    return Settings(**data)


class InMemoryUserRepo:
    def __init__(self) -> None:
        self.items: dict[str, User] = {}

    def create(self, user: User) -> User:
        norm = user.email.strip().lower()
        for existing in self.items.values():
            if existing.email == norm:
                raise ErrAlreadyExists('email is already registered')
        uid = user.id or str(uuid.uuid4())
        created = User(
            id=uid,
            email=norm,
            password_hash=user.password_hash,
            role=user.role,
            full_name=user.full_name,
            is_active=user.is_active,
            created_at=user.created_at or datetime.now(timezone.utc),
        )
        self.items[uid] = created
        return created

    def get_by_id(self, user_id: str) -> User:
        if user_id not in self.items:
            raise ErrNotFound(f'user {user_id} not found')
        return self.items[user_id]

    def get_by_email(self, email: str) -> User:
        norm = email.strip().lower()
        for user in self.items.values():
            if user.email == norm:
                return user
        raise ErrNotFound('user not found')

    def list(self, limit: int = 20, offset: int = 0) -> list[User]:
        vals = sorted(self.items.values(), key=lambda u: str(u.id))
        return vals[offset : offset + limit]

    def delete(self, user_id: str) -> None:
        if user_id not in self.items:
            raise ErrNotFound(f'user {user_id} not found')
        del self.items[user_id]


class InMemorySubjectRepo:
    def __init__(self) -> None:
        self.items: dict[str, Subject] = {}

    def create(self, subject: Subject) -> Subject:
        for existing in self.items.values():
            if existing.name == subject.name:
                raise ErrAlreadyExists('subject name already exists')
        sid = subject.id or str(uuid.uuid4())
        created = Subject(
            id=sid,
            name=subject.name,
            description=subject.description,
            is_active=subject.is_active,
            created_at=datetime.now(timezone.utc),
        )
        self.items[sid] = created
        return created

    def get_by_id(self, subject_id: str) -> Subject:
        if subject_id not in self.items:
            raise ErrNotFound(f'subject {subject_id} not found')
        return self.items[subject_id]

    def list(self, limit: int = 20, offset: int = 0) -> list[Subject]:
        vals = sorted(self.items.values(), key=lambda s: str(s.id))
        return vals[offset : offset + limit]

    def count(self) -> int:
        return len(self.items)

    def update(self, subject: Subject) -> Subject:
        if subject.id not in self.items:
            raise ErrNotFound(f'subject {subject.id} not found')
        for sid, existing in self.items.items():
            if sid != subject.id and existing.name == subject.name:
                raise ErrAlreadyExists('subject name already exists')
        self.items[subject.id] = subject
        return subject

    def delete(self, subject_id: str) -> None:
        if subject_id not in self.items:
            raise ErrNotFound(f'subject {subject_id} not found')
        del self.items[subject_id]


class InMemoryStudentRepo:
    def __init__(self, lesson_repo: 'InMemoryLessonRepo | None' = None) -> None:
        self.items: dict[str, Student] = {}
        self._lesson_repo = lesson_repo

    def create(self, student: Student) -> Student:
        sid = student.id or str(uuid.uuid4())
        created = Student(
            id=sid,
            teacher_id=student.teacher_id,
            full_name=student.full_name,
            birth_date=student.birth_date,
            grade_or_course=student.grade_or_course,
            contact_info=student.contact_info,
            learning_level=student.learning_level,
            goals=student.goals,
            notes=student.notes,
            status=student.status,
            created_at=datetime.now(timezone.utc),
        )
        self.items[sid] = created
        return created

    def get_by_id(self, student_id: str) -> Student:
        if student_id not in self.items:
            raise ErrNotFound(f'student {student_id} not found')
        return self.items[student_id]

    def _filtered(self, *, teacher_id: str | None = None, status: str | None = None) -> list[Student]:
        vals = sorted(self.items.values(), key=lambda s: str(s.id))
        if teacher_id is not None:
            vals = [s for s in vals if s.teacher_id == teacher_id]
        if status is not None:
            vals = [s for s in vals if s.status == status]
        return vals

    def list(
        self,
        limit: int = 20,
        offset: int = 0,
        *,
        teacher_id: str | None = None,
        status: str | None = None,
    ) -> list[Student]:
        return self._filtered(teacher_id=teacher_id, status=status)[offset : offset + limit]

    def count(self, *, teacher_id: str | None = None, status: str | None = None) -> int:
        return len(self._filtered(teacher_id=teacher_id, status=status))

    def update(self, student: Student) -> Student:
        if student.id not in self.items:
            raise ErrNotFound(f'student {student.id} not found')
        self.items[str(student.id)] = student
        return student

    def delete(self, student_id: str) -> None:
        if student_id not in self.items:
            raise ErrNotFound(f'student {student_id} not found')
        if self._lesson_repo is not None:
            for lesson in self._lesson_repo.items.values():
                if lesson.student_id == student_id:
                    raise ErrConflict('student has linked lessons')
        del self.items[student_id]


class InMemoryLessonRepo:
    def __init__(self) -> None:
        self.items: dict[str, Lesson] = {}

    def create(self, lesson: Lesson) -> Lesson:
        lid = lesson.id or str(uuid.uuid4())
        created = Lesson(
            id=lid,
            teacher_id=lesson.teacher_id,
            student_id=lesson.student_id,
            subject_id=lesson.subject_id,
            starts_at=lesson.starts_at,
            duration_minutes=lesson.duration_minutes,
            status=lesson.status,
            teacher_notes=lesson.teacher_notes,
            created_at=datetime.now(timezone.utc),
        )
        self.items[lid] = created
        return created

    def get_by_id(self, lesson_id: str) -> Lesson:
        if lesson_id not in self.items:
            raise ErrNotFound(f'lesson {lesson_id} not found')
        return self.items[lesson_id]

    def _filtered(
        self,
        *,
        teacher_id: str | None = None,
        student_id: str | None = None,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
    ) -> list[Lesson]:
        vals = sorted(self.items.values(), key=lambda item: (item.starts_at, str(item.id)))
        if teacher_id is not None:
            vals = [x for x in vals if x.teacher_id == teacher_id]
        if student_id is not None:
            vals = [x for x in vals if x.student_id == student_id]
        if from_dt is not None:
            vals = [x for x in vals if x.starts_at >= from_dt]
        if to_dt is not None:
            vals = [x for x in vals if x.starts_at < to_dt]
        return vals

    def list(
        self,
        limit: int = 20,
        offset: int = 0,
        *,
        teacher_id: str | None = None,
        student_id: str | None = None,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
    ) -> list[Lesson]:
        return self._filtered(
            teacher_id=teacher_id,
            student_id=student_id,
            from_dt=from_dt,
            to_dt=to_dt,
        )[offset : offset + limit]

    def count(
        self,
        *,
        teacher_id: str | None = None,
        student_id: str | None = None,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
    ) -> int:
        return len(
            self._filtered(
                teacher_id=teacher_id,
                student_id=student_id,
                from_dt=from_dt,
                to_dt=to_dt,
            )
        )

    def has_overlap(
        self,
        teacher_id: str,
        starts_at: datetime,
        duration_minutes: int,
        *,
        exclude_lesson_id: str | None = None,
    ) -> bool:
        new_end = starts_at + timedelta(minutes=duration_minutes)
        for item in self.items.values():
            if item.id == exclude_lesson_id or item.teacher_id != teacher_id or item.status == 'cancelled':
                continue
            item_end = item.starts_at + timedelta(minutes=item.duration_minutes)
            if item.starts_at < new_end and item_end > starts_at:
                return True
        return False

    def update(self, lesson: Lesson) -> Lesson:
        if lesson.id not in self.items:
            raise ErrNotFound(f'lesson {lesson.id} not found')
        self.items[str(lesson.id)] = lesson
        return lesson

    def delete(self, lesson_id: str) -> None:
        if lesson_id not in self.items:
            raise ErrNotFound(f'lesson {lesson_id} not found')
        del self.items[lesson_id]
