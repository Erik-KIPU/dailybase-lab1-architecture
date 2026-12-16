-- Lab 5: Initial 3NF schema for Dailybase Learning Platform (PostgreSQL 16)

CREATE TABLE IF NOT EXISTS users (
    id            UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    email         VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          VARCHAR(20)  NOT NULL DEFAULT 'teacher'
                               CHECK (role IN ('teacher', 'admin')),
    full_name     VARCHAR(200) NOT NULL CHECK (char_length(btrim(full_name)) >= 1),
    is_active     BOOLEAN      NOT NULL DEFAULT true,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS subjects (
    id          UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(150) NOT NULL UNIQUE CHECK (char_length(btrim(name)) >= 1),
    description TEXT,
    is_active   BOOLEAN      NOT NULL DEFAULT true,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS students (
    id              UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    teacher_id      UUID         NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    full_name       VARCHAR(200) NOT NULL CHECK (char_length(btrim(full_name)) >= 1),
    birth_date      DATE,
    grade_or_course VARCHAR(50),
    contact_info    VARCHAR(500),
    learning_level  VARCHAR(100),
    goals           TEXT,
    notes           TEXT,
    status          VARCHAR(20)  NOT NULL DEFAULT 'active'
                                 CHECK (status IN ('active', 'archived')),
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS lessons (
    id               UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    teacher_id       UUID        NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    student_id       UUID        NOT NULL REFERENCES students (id) ON DELETE RESTRICT,
    subject_id       UUID        NOT NULL REFERENCES subjects (id) ON DELETE RESTRICT,
    starts_at        TIMESTAMPTZ NOT NULL,
    duration_minutes INT         NOT NULL CHECK (duration_minutes >= 1 AND duration_minutes <= 480),
    status           VARCHAR(20) NOT NULL DEFAULT 'scheduled'
                                 CHECK (status IN ('scheduled', 'completed', 'cancelled', 'missed')),
    teacher_notes    TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- PostgreSQL does not automatically index foreign key columns
CREATE INDEX IF NOT EXISTS idx_students_teacher_id   ON students (teacher_id);
CREATE INDEX IF NOT EXISTS idx_lessons_teacher_start ON lessons (teacher_id, starts_at);
CREATE INDEX IF NOT EXISTS idx_lessons_student_id    ON lessons (student_id);
CREATE INDEX IF NOT EXISTS idx_lessons_subject_id    ON lessons (subject_id);
