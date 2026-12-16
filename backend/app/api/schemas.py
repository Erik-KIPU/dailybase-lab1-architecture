"""API Data Transfer Objects (strictly separated from domain entities)."""
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


def _require_non_blank(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError('must not be blank')
    return cleaned


# ==================== HEALTH ====================

class HealthResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')

    status: Literal['UP', 'DOWN']
    db: Literal['UP', 'DOWN']
    app_name: str
    version: str
    environment: Literal['development', 'test', 'production']
    uptime_seconds: float = Field(ge=0, description='Seconds since application startup')
    timestamp: datetime


# ==================== ERRORS (Unified Lab 8 format) ====================

class ErrorDetail(BaseModel):
    model_config = ConfigDict(extra='forbid')

    field: str
    issue: str


class ErrorBody(BaseModel):
    model_config = ConfigDict(extra='forbid')

    code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)
    requestId: str
    timestamp: datetime


class ErrorResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')

    error: ErrorBody


# ==================== AUTH & USERS ====================

class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)

    @field_validator('full_name')
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        return _require_non_blank(v)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')

    id: UUID
    email: EmailStr
    full_name: str
    role: Literal['teacher', 'admin']
    is_active: bool


class TokenResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')

    access_token: str
    token_type: Literal['Bearer'] = 'Bearer'
    expires_in: int = Field(ge=1)


# ==================== SUBJECTS ====================

class SubjectCreateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=4000)

    @field_validator('name')
    @classmethod
    def validate_name(cls, v: str) -> str:
        return _require_non_blank(v)


class SubjectReplaceRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(max_length=4000)

    @field_validator('name')
    @classmethod
    def validate_name(cls, v: str) -> str:
        return _require_non_blank(v)


class SubjectPatchRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=4000)
    is_active: bool | None = None

    @field_validator('name')
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        return _require_non_blank(v) if v is not None else None

    @model_validator(mode='after')
    def check_non_empty(self) -> 'SubjectPatchRequest':
        if not self.model_fields_set:
            raise ValueError('at least one field must be provided')
        if 'name' in self.model_fields_set and self.name is None:
            raise ValueError('name cannot be null')
        if 'is_active' in self.model_fields_set and self.is_active is None:
            raise ValueError('is_active cannot be null')
        return self


class SubjectResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')

    id: UUID
    name: str
    description: str | None
    is_active: bool


class SubjectListResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')

    items: list[SubjectResponse]
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)


# ==================== STUDENTS ====================

class StudentCreateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    full_name: str = Field(min_length=1, max_length=200)
    birth_date: date | None = None
    grade_or_course: str | None = Field(default=None, max_length=50)
    contact_info: str | None = Field(default=None, max_length=500)
    learning_level: str | None = Field(default=None, max_length=100)
    goals: str | None = Field(default=None, max_length=4000)
    notes: str | None = Field(default=None, max_length=4000)

    @field_validator('full_name')
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        return _require_non_blank(v)


class StudentReplaceRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    full_name: str = Field(min_length=1, max_length=200)
    birth_date: date | None
    grade_or_course: str | None = Field(max_length=50)
    contact_info: str | None = Field(max_length=500)
    learning_level: str | None = Field(max_length=100)
    goals: str | None = Field(max_length=4000)
    notes: str | None = Field(max_length=4000)

    @field_validator('full_name')
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        return _require_non_blank(v)


class StudentPatchRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    birth_date: date | None = None
    grade_or_course: str | None = Field(default=None, max_length=50)
    contact_info: str | None = Field(default=None, max_length=500)
    learning_level: str | None = Field(default=None, max_length=100)
    goals: str | None = Field(default=None, max_length=4000)
    notes: str | None = Field(default=None, max_length=4000)
    status: Literal['active', 'archived'] | None = None

    @model_validator(mode='after')
    def check_non_empty(self) -> 'StudentPatchRequest':
        if not self.model_fields_set:
            raise ValueError('at least one field must be provided')
        if 'full_name' in self.model_fields_set and self.full_name is None:
            raise ValueError('full_name cannot be null')
        if 'status' in self.model_fields_set and self.status is None:
            raise ValueError('status cannot be null')
        return self


class StudentResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')

    id: UUID
    teacher_id: UUID
    full_name: str
    birth_date: date | None
    grade_or_course: str | None
    contact_info: str | None
    learning_level: str | None
    goals: str | None
    notes: str | None
    status: Literal['active', 'archived']
    created_at: datetime


class StudentListResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')

    items: list[StudentResponse]
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)


# ==================== LESSONS ====================

class LessonCreateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    student_id: UUID
    subject_id: UUID
    starts_at: datetime
    duration_minutes: int = Field(ge=1, le=480)
    teacher_notes: str | None = Field(default=None, max_length=4000)

    @model_validator(mode='after')
    def check_timezone(self) -> 'LessonCreateRequest':
        if self.starts_at.tzinfo is None or self.starts_at.utcoffset() is None:
            raise ValueError('starts_at must include timezone offset')
        return self


class LessonReplaceRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    student_id: UUID
    subject_id: UUID
    starts_at: datetime
    duration_minutes: int = Field(ge=1, le=480)
    teacher_notes: str | None = Field(max_length=4000)

    @model_validator(mode='after')
    def check_timezone(self) -> 'LessonReplaceRequest':
        if self.starts_at.tzinfo is None or self.starts_at.utcoffset() is None:
            raise ValueError('starts_at must include timezone offset')
        return self


class LessonPatchRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    student_id: UUID | None = None
    subject_id: UUID | None = None
    starts_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=1, le=480)
    teacher_notes: str | None = Field(default=None, max_length=4000)
    status: Literal['scheduled', 'completed', 'cancelled', 'missed'] | None = None

    @model_validator(mode='after')
    def check_fields(self) -> 'LessonPatchRequest':
        if not self.model_fields_set:
            raise ValueError('at least one field must be provided')
        for non_null in ('student_id', 'subject_id', 'starts_at', 'duration_minutes', 'status'):
            if non_null in self.model_fields_set and getattr(self, non_null) is None:
                raise ValueError(f'{non_null} cannot be null')
        if self.starts_at is not None and (
            self.starts_at.tzinfo is None or self.starts_at.utcoffset() is None
        ):
            raise ValueError('starts_at must include timezone offset')
        return self


class LessonListQuery(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)
    student_id: UUID | None = None
    from_dt: datetime | None = Field(default=None, alias='from')
    to_dt: datetime | None = Field(default=None, alias='to')

    @model_validator(mode='after')
    def check_date_range(self) -> 'LessonListQuery':
        if self.from_dt is not None and self.to_dt is not None and self.to_dt <= self.from_dt:
            raise ValueError('to must be strictly later than from')
        return self


class LessonResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')

    id: UUID
    teacher_id: UUID
    student_id: UUID
    subject_id: UUID
    starts_at: datetime
    duration_minutes: int
    teacher_notes: str | None
    status: Literal['scheduled', 'completed', 'cancelled', 'missed']
    created_at: datetime


class LessonListResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')

    items: list[LessonResponse]
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)
