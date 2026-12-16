# Платформа индивидуальной траектории обучения

Результаты лабораторных работ №1–4 по проекту платформы для преподавателей и репетиторов.

Платформа помогает вести учащихся, планировать занятия, хранить учебные материалы, выдавать домашние задания, проводить тестирование и анализировать прогресс. На основании накопленных результатов система формирует рекомендации и помогает корректировать индивидуальную траекторию обучения.

## Лабораторная работа №1

В репозитории представлены:

- [ARCHITECTURE.md](ARCHITECTURE.md) — архитектурный отчёт;
- [C4 Container diagram](docs/c4-container.mmd) — исходник диаграммы контейнеров;
- [ER diagram](docs/erd.mmd) — исходник ER-диаграммы базы данных;
- [план разработки](PLAN.md) — расширенный план реализации проекта.

## Основные роли

- **Преподаватель** — работает с учащимися, занятиями, учебными планами, материалами, заданиями, тестами и аналитикой.
- **Администратор** — управляет пользователями, ролями, предметами, заданиями и общими учебными планами.

Личный кабинет учащегося в первую версию проекта не входит и может быть добавлен отдельным этапом.

## Технологический контур

- Frontend: React + TypeScript;
- Backend: FastAPI + Python;
- Database: PostgreSQL;
- фоновые задачи: Redis и worker;
- файлы: MinIO или S3-совместимое хранилище;
- уведомления: Telegram Bot API и SMTP;
- развёртывание: Docker Compose;
- API: REST и OpenAPI.

## Архитектурный подход

Первая версия строится как модульный монолит: React-клиент обращается к FastAPI REST API, а backend работает с PostgreSQL и объектным хранилищем. Redis используется для очереди фоновых задач, включая отправку уведомлений. Такое решение сохраняет простоту разработки и позволяет выделить worker без преждевременного перехода к микросервисам.

Подробные сценарии, сущности, ограничения и диаграммы находятся в [ARCHITECTURE.md](ARCHITECTURE.md).

## Лабораторная работа №2 — REST API и OpenAPI

- [openapi.yaml](openapi.yaml) — OpenAPI 3.0.3, аутентификация и CRUD учащихся, занятий и предметов.
- [REST API Specs](ARCHITECTURE.md#11-rest-api-specs--лабораторная-работа-2) — таблица методов, ролей и кодов ответа.
- [Инструкция и контрольные вопросы](docs/LAB2.md).
- [Swagger UI](docs/swagger.html) — локальная интерактивная документация.

Просмотр: `python -m http.server 8080 --bind 127.0.0.1`, затем открыть
`http://127.0.0.1:8080/docs/swagger.html`. Это сервер документации, а не backend API.

## Лабораторная работа №3 — каркас FastAPI

Реализованы слои API, сервиса и доменной модели, адаптер часов, конфигурация окружения и публичный GET /api/v1/health. PostgreSQL и бизнес-операции из проектного контракта пока не реализованы.

Быстрый запуск из корня репозитория в PowerShell (Python 3.10+):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m backend.app
```

Копировать .env.example нужно только при первом запуске. В локальном .env настраиваются APP_NAME, APP_VERSION, APP_ENV, HTTP_HOST, HTTP_PORT.

- [Health check](http://127.0.0.1:8000/api/v1/health).
- [Swagger реализованного backend](http://127.0.0.1:8000/docs).
- [Подробный отчёт, проверки и ответы для защиты](docs/LAB3.md).

Тестирование:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/validate_openapi.py
```

GitHub Actions запускает эти проверки на push и pull request.

## Лабораторная работа №4 — Docker

Каркас backend из ЛР3 упакован в образ на основе `python:3.11-slim`.
В корне находятся [Dockerfile](Dockerfile) и [.dockerignore](.dockerignore).

При запущенном Docker Desktop в режиме Linux containers выполните из корня репозитория:

```powershell
docker build -t dailybase-backend:lab4 .
docker images dailybase-backend
docker run --name dailybase-lab4 -d -p 127.0.0.1:8084:8000 -e HTTP_HOST=0.0.0.0 -e HTTP_PORT=8000 -e APP_ENV=production dailybase-backend:lab4
curl.exe http://127.0.0.1:8084/api/v1/health
docker logs dailybase-lab4
```

- [Health контейнера](http://127.0.0.1:8084/api/v1/health).
- [Swagger контейнера](http://127.0.0.1:8084/docs).
- [Отчёт, порядок демонстрации и пять контрольных вопросов](docs/LAB4.md).

Порт `8084` на компьютере перенаправляется на `8000` внутри контейнера;
`8080` остаётся доступным для документации ЛР2. Настройки передаются при запуске,
локальный `.env` в образ не включается.

Остановка и удаление контейнера (образ сохраняется):

```powershell
docker stop dailybase-lab4
docker rm dailybase-lab4
```

## Лабораторная работа №5 — PostgreSQL, миграции и Docker Compose

Схема ключевых таблиц (`users`, `subjects`, `students`, `lessons`) переведена в 3NF-миграцию `migrations/000001_init_schema.{up,down}.sql`, добавлены ограниченный пул соединений `psycopg_pool` с повторными попытками подключения при старте и оркестрация сервисов `db`, `migrate` и `app` в [docker-compose.yml](docker-compose.yml).

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps -a
curl.exe -i http://127.0.0.1:8000/api/v1/health
```

Подробности, проверка отката миграций и сохранности данных: [docs/LAB5.md](docs/LAB5.md).

## Лабораторная работа №6 — слой доступа к данным (Repository)

Реализованы доменные модели и ошибки (`backend/app/domain/models.py`, `errors.py`), интерфейсы репозиториев (`backend/app/repositories/interfaces.py`) и параметризованные PostgreSQL-репозитории для `users`, `subjects`, `students`, `lessons` с преобразованием `SQLSTATE` (`23505`, `23503`, `23514`, `22P02`) и транзакционной проверкой пересечения расписания (`FOR UPDATE`).

Подробности и запуск интеграционных тестов: [docs/LAB6.md](docs/LAB6.md).

## ЛР 7 — сервисный слой и CRUD REST API

Реализованы сервисы `SubjectService`, `StudentService`, `LessonService` с внедрением зависимостей и `WallClock`, а также эндпоинты `/api/v1/subjects`, `/api/v1/students`, `/api/v1/lessons` и `POST /api/v1/lessons/{id}/cancel` с заголовком `Location` при создании (`201`) и единым преобразованием доменных ошибок.

Запуск через Docker Compose и прогон модульных тестов:

```powershell
docker compose up --build -d
.\.venv\Scripts\python.exe -m pytest -v
```

Подробная таблица бизнес-правил: [docs/LAB7.md](docs/LAB7.md).

## ЛР 8 — валидация и централизованная обработка ошибок

- Все входные DTO используют `ConfigDict(extra='forbid')` (защита от неизвестных полей / mass assignment), ограничения длины/диапазонов и проверки связей полей (`from < to`, часовой пояс `starts_at`, непустой `PATCH`).
- Все ошибки (включая `RequestValidationError` и неперехваченные `500`) обрабатываются в одном месте ([backend/app/api/error_handlers.py](backend/app/api/error_handlers.py)) в формате `{"error": {"code", "message", "details", "requestId", "timestamp"}}` с заголовком `X-Request-ID`.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_validation_errors.py -v
```

Подробная таблица кодов и правил валидации: [docs/LAB8.md](docs/LAB8.md).

## ЛР 9 — аутентификация (JWT) и авторизация (RBAC / Ownership)

- Реализованы `POST /api/v1/auth/register` (хэширование `bcrypt`, всегда роль `teacher`), `POST /api/v1/auth/login` (выпуск подписанного HS256 JWT с `sub`, `role`, `iat`, `exp`) и `GET /api/v1/users/me`.
- Секрет `JWT_SECRET` и `JWT_TTL` загружаются из переменных окружения; публичными оставлены только `/api/v1/health`, `/api/v1/auth/register`, `/api/v1/auth/login`.
- Изменение справочника предметов доступно только роли `admin` (`403 FORBIDDEN` для `teacher`), а доступ к учащимся и занятиям проверяется по владельцу (`teacher_id`).

Пример авторизованного запроса:

```powershell
$token = (Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/auth/login -ContentType application/json -Body '{"email":"teacher@example.com","password":"StrongPassword123"}').access_token
curl.exe -i -H "Authorization: Bearer $token" http://127.0.0.1:8000/api/v1/students
```

Матрица доступа и детали: [docs/LAB9.md](docs/LAB9.md).
