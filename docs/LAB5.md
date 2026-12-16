# Лабораторная работа №5 — PostgreSQL, миграции и Docker Compose

**Дисциплина:** Разработка серверных приложений.

**Тема:** Интеграция серверного приложения с СУБД PostgreSQL, миграции схемы базы данных и оркестрация сервисов с помощью Docker Compose.

**Проект:** Dailybase — платформа индивидуальной траектории обучения.

## 1. Цель работы

Подключить FastAPI-приложение Dailybase к PostgreSQL 16 через ограниченный пул соединений (`psycopg_pool`) с повторными попытками подключения при старте, описать ключевые таблицы предметной области в 3NF в виде версионируемых SQL-миграций и оркестрировать запуск БД, мигратора и приложения в `docker-compose.yml`.

## 2. Реализованная схема (3NF)

Миграция [000001_init_schema.up.sql](../migrations/000001_init_schema.up.sql) создаёт 4 ключевые таблицы:

| Таблица | Назначение | Ключевые ограничения и связи |
|---|---|---|
| `users` | Преподаватели и администраторы | `PK(id)`, `UNIQUE(email)`, `CHECK(role IN ('teacher','admin'))`, `TIMESTAMPTZ` |
| `subjects` | Общий каталог предметов | `PK(id)`, `UNIQUE(name)`, `CHECK(char_length(btrim(name)) >= 1)` |
| `students` | Учащиеся преподавателя | `PK(id)`, `FK(teacher_id) -> users ON DELETE CASCADE`, `CHECK(status IN ('active','archived'))`, индекс `idx_students_teacher_id` |
| `lessons` | Занятия и расписание | `PK(id)`, `FK(teacher_id) -> users ON DELETE CASCADE`, `FK(student_id) -> students ON DELETE RESTRICT`, `FK(subject_id) -> subjects ON DELETE RESTRICT`, `CHECK(duration_minutes BETWEEN 1 AND 480)`, индексы на все внешние ключи |

Откат [000001_init_schema.down.sql](../migrations/000001_init_schema.down.sql) удаляет таблицы в обратном порядке зависимостей: `lessons → students → subjects → users`.

### Обоснование правил `ON DELETE`

- `ON DELETE CASCADE` на `teacher_id` очищает данные при удалении учётной записи преподавателя.
- `ON DELETE RESTRICT` на `students(id)` и `subjects(id)` в таблице `lessons` запрещает физически удалять учащегося или предмет, если к ним привязаны занятия, чтобы учебная история не терялась незаметно (в API это даёт `409 Conflict`).

## 3. Оркестрация в `docker-compose.yml`

- `db` (`postgres:16-alpine`): именованный том `pgdata:/var/lib/postgresql/data`, `healthcheck` через `pg_isready`.
- `migrate` (`migrate/migrate:v4.18.1`): одноразовый запуск `up` над `./migrations` после перехода `db` в состояние `healthy`.
- `app`: образ backend из [Dockerfile](../Dockerfile), стартует после `db` (`service_healthy`) и `migrate` (`service_completed_successfully`), получает `DB_HOST=db` и параметры из `.env`.

## 4. Модуль конфигурации, пул и `/api/v1/health`

- [backend/app/config/settings.py](../backend/app/config/settings.py) загружает `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `DB_MAX_CONNS`, `JWT_SECRET`, `JWT_TTL` и прерывает запуск при отсутствии обязательных переменных.
- [backend/app/infrastructure/database.py](../backend/app/infrastructure/database.py) реализует `DatabasePool` (`min_size = min(2, max_conns)`, `max_size = DB_MAX_CONNS`, до `DB_CONNECT_ATTEMPTS` попыток с линейной паузой и `SELECT 1`).
- `GET /api/v1/health` выполняет `SELECT 1` и возвращает `200 OK` (`{"status":"UP","db":"UP",...}`) при живой БД или `503 Service Unavailable` (`{"status":"DOWN","db":"DOWN",...}`) при её недоступности.

## 5. Команды проверки

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps -a
docker compose exec db psql -U dailybase_user -d dailybase_db -c "\dt"
docker compose exec db psql -U dailybase_user -d dailybase_db -c "SELECT version, dirty FROM schema_migrations;"
curl.exe -i http://127.0.0.1:8000/api/v1/health
docker compose stop db
curl.exe -i http://127.0.0.1:8000/api/v1/health
docker compose start db
```
