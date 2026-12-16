"""Core domain entities matching the 3NF database model."""
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal


UserRole = Literal['teacher', 'admin']
StudentStatus = Literal['active', 'archived']
LessonStatus = Literal['scheduled', 'completed', 'cancelled', 'missed']


@dataclass
class User:
    id: str | None
    email: str
    password_hash: str  # Confidential: never exposed in HTTP DTOs or logs
    role: UserRole
    full_name: str
    is_active: bool = True
    created_at: datetime | None = None


@dataclass
class Subject:
    id: str | None
    name: str
    description: str | None = None
    is_active: bool = True
    created_at: datetime | None = None


@dataclass
class Student:
    id: str | None
    teacher_id: str
    full_name: str
    birth_date: date | None = None
    grade_or_course: str | None = None
    contact_info: str | None = None
    learning_level: str | None = None
    goals: str | None = None
    notes: str | None = None
    status: StudentStatus = 'active'
    created_at: datetime | None = None


@dataclass
class Lesson:
    id: str | None
    teacher_id: str
    student_id: str
    subject_id: str
    starts_at: datetime
    duration_minutes: int
    status: LessonStatus = 'scheduled'
    teacher_notes: str | None = None
    created_at: datetime | None = None
