# Лабораторная работа №6 — Реализация слоя доступа к данным (Repository)

**Дисциплина:** Разработка серверных приложений.

**Тема:** Реализация слоя доступа к данным (паттерн Repository).

**Проект:** Dailybase — платформа индивидуальной траектории обучения.

## 1. Цель работы

Изолировать работу с PostgreSQL от бизнес-логики и HTTP-обработчиков с помощью паттерна Repository, использовать исключительно параметризованные SQL-запросы и преобразовывать ошибки СУБД (`SQLSTATE`) в доменные ошибки.

## 2. Структура слоя данных

- **Доменные модели и ошибки:** [backend/app/domain/models.py](../backend/app/domain/models.py), [backend/app/domain/errors.py](../backend/app/domain/errors.py) (`ErrNotFound`, `ErrAlreadyExists`, `ErrConflict`, `ErrInvalidInput`, `ErrUnauthorized`, `ErrForbidden`). Поле `User.password_hash` остаётся только в доменной модели и не попадает в DTO ответов.
- **Интерфейсы (Protocols):** [backend/app/repositories/interfaces.py](../backend/app/repositories/interfaces.py) — `UserRepository`, `SubjectRepository`, `StudentRepository`, `LessonRepository`.
- **PostgreSQL-реализации:** [backend/app/repositories/postgres/](../backend/app/repositories/postgres/) — `db.py` (`DBTX`, `with_tx`, `map_pg_error`), `user_repo.py`, `subject_repo.py`, `student_repo.py`, `lesson_repo.py`.

## 3. Таблица соответствия ошибок СУБД, доменных ошибок и HTTP-статусов

| Ситуация | Признак в PostgreSQL / psycopg | Доменная ошибка | HTTP-статус |
|---|---|---|---|
| Запись не найдена | `fetchone() is None` / `cur.rowcount == 0` | `ErrNotFound` | `404 Not Found` |
| Нарушение уникальности (`users.email`, `subjects.name`) | `SQLSTATE 23505` (`UniqueViolation`) | `ErrAlreadyExists` | `409 Conflict` |
| Нарушение внешнего ключа (удаление ученика/предмета с занятиями) | `SQLSTATE 23503` (`ForeignKeyViolation`) | `ErrConflict` | `409 Conflict` |
| Нарушение `CHECK` или неверный UUID | `SQLSTATE 23514`, `22P02` | `ErrInvalidInput` | `400 Bad Request` |
| Прочие сбои БД / сети | Неперехваченный `psycopg.Error` | Обрабатывается централизованно | `500 Internal Server Error` |

## 4. Безопасность запросов и транзакционность

- Все запросы используют позиционные параметры `%s`, что исключает SQL-инъекции (проверено в тесте `test_user_repo_get_by_email_blocks_sql_injection`).
- Вместо `SELECT *` везде указан явный список столбцов.
- В `list(limit, offset)` применена однозначная сортировка (`ORDER BY id ASC` / `ORDER BY starts_at ASC, id ASC`) и ограничение `limit` до `100`.
- В `PostgresLessonRepo.create_checked_tx` реализовано дополнительное задание: блокировка строки преподавателя (`SELECT id FROM users WHERE id = %s FOR UPDATE`), проверка пересечения расписания и вставка в одной ACID-транзакции.

## 5. Запуск тестов

```powershell
# Модульные и контрактные тесты (без запущенной БД интеграционные пропускаются)
.\.venv\Scripts\python.exe -m pytest -v

# Полные интеграционные тесты против тестовой PostgreSQL БД
$env:TEST_DATABASE_URL="postgresql://dailybase_user:dailybase_dev_pass123@127.0.0.1:5432/dailybase_test?sslmode=disable"
.\.venv\Scripts\python.exe -m pytest tests/test_repositories_integration.py -v
```
