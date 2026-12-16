# Платформа индивидуальной траектории обучения (Dailybase)

Сквозной backend-сервис платформы для преподавателей и репетиторов (`teacher-first` CRM + LMS): ведение учащихся, расписание занятий с контролем пересечений, справочник предметов, аутентификация JWT, ролевая модель доступа (`teacher` / `admin`), диагностика БД и наблюдаемость.

---

## Архитектура и технологический стек

Подробная архитектура, C4 Container, 3NF ER-диаграмма и спецификация ролей описаны в [ARCHITECTURE.md](ARCHITECTURE.md).

- **Язык и фреймворк:** Python 3.11, FastAPI, Uvicorn, Pydantic v2 (`extra='forbid'`), `pydantic-settings`.
- **База данных и миграции:** PostgreSQL 16 (`psycopg 3` + `psycopg_pool`), версионируемые SQL-миграции (`golang-migrate`, [migrations/](migrations/)).
- **Безопасность:** `bcrypt` (адаптивное солёное хэширование паролей), `PyJWT` (`HS256`), RBAC и проверка владения ресурсом (`Ownership`).
- **Наблюдаемость и контракт:** `X-Request-ID`, структурированные JSON access-логи, диагностический `GET /api/v1/health` (`SELECT 1`), контракт [openapi.yaml](openapi.yaml) (OpenAPI 3.0.3).
- **Контейнеризация и CI:** Docker, Docker Compose (`db`, `migrate`, `app`), GitHub Actions ([checks.yml](.github/workflows/checks.yml)).

### Слои приложения

```text
backend/app/
├── api/            # HTTP-роутеры, DTO (Pydantic), middleware (RequestId, AccessLog), error_handlers
├── services/       # Бизнес-правила, проверка владения и переходов статусов (без SQL и HTTP)
├── domain/         # Доменные сущности, доменные ошибки, протоколы часов и проверок БД
├── repositories/   # Интерфейсы репозиториев и параметризованные PostgreSQL-реализации
├── infrastructure/ # ConnectionPool с ретраями, PasswordHasher (bcrypt), JwtProvider, Clock
└── config/         # Типизированная загрузка и валидация переменных окружения (Settings)
```

---

## Переменные окружения

Шаблон находится в [.env.example](.env.example). Рабочий `.env` в Git не публикуется.

| Переменная | Назначение | Пример / По умолчанию |
|---|---|---|
| `APP_NAME` | Имя сервиса | `Dailybase Learning Platform API` |
| `APP_VERSION` | Версия API | `1.0.0` |
| `APP_ENV` | Среда выполнения (`development` / `test` / `production`) | `development` |
| `HTTP_HOST` / `HTTP_PORT` | Адрес и порт HTTP-сервера | `127.0.0.1` / `8000` |
| `DB_HOST` / `DB_PORT` | Хост и порт PostgreSQL (в Compose: `db:5432`) | `127.0.0.1` / `5432` |
| `DB_HOST_PORT` | Порт PostgreSQL на хост-машине | `5432` |
| `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Учётные данные и имя БД (обязательные) | `dailybase_user`, `...`, `dailybase_db` |
| `DB_MAX_CONNS` | Максимальный размер пула соединений | `10` |
| `JWT_SECRET` | Секретный ключ подписи JWT (обязательный, ≥ 16 символов) | задаётся в `.env` |
| `JWT_TTL` | Время жизни access-токена (секунды) | `3600` |

---

## Быстрый запуск через Docker Compose (с чистого листа)

```powershell
Copy-Item .env.example .env
docker compose down -v
docker compose up --build -d
docker compose ps -a
```

Автоматически поднимается PostgreSQL 16 (`db`), накатываются миграции `migrations/000001_init_schema.up.sql` (`migrate`), после чего стартует API (`app`) на `http://127.0.0.1:8000`.

### Примеры запросов (`curl`)

```powershell
# 1. Диагностика сервиса и БД (200 UP / 503 DOWN)
curl.exe -i http://127.0.0.1:8000/api/v1/health

# 2. Регистрация преподавателя (201 Created)
curl.exe -i -X POST http://127.0.0.1:8000/api/v1/auth/register -H "Content-Type: application/json" -d '{"email":"teacher@dailybase.edu","password":"StrongPassword123","full_name":"Елена Соколова"}'

# 3. Вход и получение JWT (200 OK)
curl.exe -s -X POST http://127.0.0.1:8000/api/v1/auth/login -H "Content-Type: application/json" -d '{"email":"teacher@dailybase.edu","password":"StrongPassword123"}'

# 4. Создание учащегося с Bearer-токеном (201 Created + Location)
curl.exe -i -X POST http://127.0.0.1:8000/api/v1/students -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" -d '{"full_name":"Артём Волков","grade_or_course":"11 класс"}'
```

- Интерактивный Swagger реализованного API: `http://127.0.0.1:8000/docs`.
- Локальная документация контракта из ЛР2: [docs/swagger.html](docs/swagger.html).

---

## Запуск тестов и проверка контракта OpenAPI

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe scripts/validate_openapi.py
.\.venv\Scripts\python.exe -m pytest -v
```

Для запуска интеграционных тестов репозиториев на живой тестовой PostgreSQL БД задайте `TEST_DATABASE_URL`:

```powershell
$env:TEST_DATABASE_URL="postgresql://dailybase_user:change_me_alphanumeric@127.0.0.1:5432/dailybase_test?sslmode=disable"
.\.venv\Scripts\python.exe -m pytest tests/test_repositories_integration.py -v
```

---

## Отчёты по лабораторным работам (ЛР №1–10)

| Работа | Содержание | Документ / Артефакт |
|---|---|---|
| ЛР 1 | Архитектура, роли, Use Cases, C4 Container, ERD 3NF, план | [ARCHITECTURE.md](ARCHITECTURE.md), [PLAN.md](PLAN.md) |
| ЛР 2 | Проектный контракт REST API (OpenAPI 3.0.3) и Swagger UI | [openapi.yaml](openapi.yaml), [docs/LAB2.md](docs/LAB2.md) |
| ЛР 3 | Слоистый каркас FastAPI, настройки, модульные и контрактные тесты | [docs/LAB3.md](docs/LAB3.md) |
| ЛР 4 | Контейнеризация backend (`Dockerfile`, `.dockerignore`, `appuser`) | [Dockerfile](Dockerfile), [docs/LAB4.md](docs/LAB4.md) |
| ЛР 5 | Миграции PostgreSQL, пул соединений с ретраями и `docker-compose.yml` | [docker-compose.yml](docker-compose.yml), [docs/LAB5.md](docs/LAB5.md) |
| ЛР 6 | Слой доступа к данным (Repository), `SQLSTATE` → доменные ошибки, `FOR UPDATE` | [docs/LAB6.md](docs/LAB6.md) |
| ЛР 7 | Сервисный слой (`Subject`, `Student`, `Lesson`) и CRUD REST API | [docs/LAB7.md](docs/LAB7.md) |
| ЛР 8 | Декларативная валидация DTO, `X-Request-ID`, централизованный обработчик ошибок | [docs/LAB8.md](docs/LAB8.md) |
| ЛР 9 | JWT-аутентификация (`bcrypt`, `PyJWT`), RBAC и проверка владения ресурсом | [docs/LAB9.md](docs/LAB9.md) |
| ЛР 10 | Наблюдаемость (`AccessLogMiddleware`, `/health` БД), сквозной E2E-тест, сборка | [docs/LAB10.md](docs/LAB10.md) |
