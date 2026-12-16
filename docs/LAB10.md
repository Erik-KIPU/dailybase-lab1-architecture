# Лабораторная работа №10 (Итоговая) — Наблюдаемость, сквозное тестирование и сборка проекта

**Дисциплина:** Разработка серверных приложений.

**Тема:** Тестирование API, эксплуатационная готовность и финальная сборка сквозного проекта.

**Проект:** Dailybase — платформа индивидуальной траектории обучения.

## 1. Цель работы

Завершить разработку сквозного серверного приложения Dailybase: добавить диагностику PostgreSQL в `/api/v1/health`, структурированное access-логирование без утечек секретов, сквозные интеграционные (End-to-End) тесты, полную синхронизацию `openapi.yaml` и воспроизводимую сборку через Docker Compose.

## 2. Наблюдаемость (Health & Access Logs)

- **Health Check (`GET /api/v1/health`):** проверяет процесс и БД (`SELECT 1`), возвращая `200 OK` (`{"status":"UP","db":"UP",...}`) или `503 Service Unavailable` (`{"status":"DOWN","db":"DOWN",...}`).
- **AccessLogMiddleware ([backend/app/api/middleware.py](../backend/app/api/middleware.py)):** логирует каждый HTTP-запрос в JSON-формате с полями `requestId`, `method`, `path`, `status`, `latency_ms`, `userId`. Заголовки `Authorization`, JWT-токены и пароли в лог не попадают.
- **Healthcheck в `docker-compose.yml`:** настроен и для `db` (`pg_isready`), и для `app` (`GET /api/v1/health`), миграции накатываются автоматически до запуска API.

## 3. Пирамида тестирования

1. **Модульные тесты (Unit):** [tests/test_services_unit.py](../tests/test_services_unit.py) — бизнес-правила сервисов на заглушках репозиториев и `FixedWallClock`.
2. **Тесты веб-слоя и безопасности:** [tests/test_validation_errors.py](../tests/test_validation_errors.py) и [tests/test_auth_security.py](../tests/test_auth_security.py) — декларативная валидация, единый формат ошибок, `401`/`403` RBAC и владение ресурсом.
3. **Сквозной E2E-тест:** [tests/test_e2e_flow.py](../tests/test_e2e_flow.py) — полный сценарий от `register → login → /users/me → subjects → students → lessons → conflict 409 → cancel → delete` и проверка структурированных логов без утечки секретов.
4. **Интеграционные тесты PostgreSQL:** [tests/test_repositories_integration.py](../tests/test_repositories_integration.py) — проверка SQL-запросов, `SQLSTATE`, `FOR UPDATE` транзакций при заданном `TEST_DATABASE_URL`.
5. **Контракт OpenAPI:** [scripts/validate_openapi.py](../scripts/validate_openapi.py) и [tests/test_health_contract.py](../tests/test_health_contract.py).

## 4. Чистый запуск и прогон проверок

```powershell
Copy-Item .env.example .env
docker compose down -v
docker compose up --build -d
curl.exe -i http://127.0.0.1:8000/api/v1/health
docker compose logs --tail=20 app
.\.venv\Scripts\python.exe scripts/validate_openapi.py
.\.venv\Scripts\python.exe -m pytest -v
```
