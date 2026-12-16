# Лабораторная работа №7 — Сервисный слой (Service Layer) и CRUD REST API

**Дисциплина:** Разработка серверных приложений.

**Тема:** Реализация слоя бизнес-логики и CRUD-операций REST API.

**Проект:** Dailybase — платформа индивидуальной траектории обучения.

## 1. Цель работы

Вынести бизнес-правила и жизненный цикл сущностей в независимый сервисный слой с внедрением зависимостей (репозитории и `WallClock`), реализовать CRUD REST API для `subjects`, `students`, `lessons` (включая `POST /api/v1/lessons/{id}/cancel`) и централизованно преобразовывать доменные ошибки в HTTP-коды.

## 2. Таблица бизнес-правил

| Бизнес-правило | Ошибка предметной области | Код HTTP |
|---|---|---|
| Длительность занятия от 1 до 480 минут; `starts_at` с часовым поясом и не в прошлом | `ErrInvalidInput` | `400 Bad Request` |
| Указанные учащийся и предмет существуют в системе | `ErrNotFound` | `404 Not Found` |
| Учащийся в статусе `active`, предмет активен (`is_active=true`) | `ErrConflict` | `409 Conflict` |
| Нет пересечения интервала `[starts_at, end)` с неотменёнными занятиями преподавателя | `ErrConflict` | `409 Conflict` |
| Отмена (`POST /lessons/{id}/cancel`) допустима только для `scheduled` до начала занятия | `ErrConflict` | `409 Conflict` |

## 3. Реализованные эндпоинты

- `GET/POST /api/v1/subjects`, `GET/PUT/PATCH/DELETE /api/v1/subjects/{id}`
- `GET/POST /api/v1/students`, `GET/PUT/PATCH/DELETE /api/v1/students/{id}`
- `GET/POST /api/v1/lessons`, `GET/PUT/PATCH/DELETE /api/v1/lessons/{id}`, `POST /api/v1/lessons/{id}/cancel`

## 4. Модульные тесты

Тесты в [tests/test_services_unit.py](../tests/test_services_unit.py) используют in-memory заглушки репозиториев (`tests/fakes.py`) и замороженные часы `FixedWallClock`, проверяя все бизнес-правила без запуска PostgreSQL.
