# Лабораторная работа №9 — Аутентификация и авторизация (JWT и RBAC)

**Дисциплина:** Разработка серверных приложений.

**Тема:** Аутентификация на основе JWT, безопасное хэширование паролей (`bcrypt`) и разграничение прав доступа (RBAC + Ownership).

**Проект:** Dailybase — платформа индивидуальной траектории обучения.

## 1. Цель работы

Защитить REST API с помощью stateless JWT (`HS256`), реализовать регистрацию и вход пользователей с односторонним солёным хэшированием паролей (`bcrypt`) и обеспечить проверку ролей (`teacher` / `admin`) и владения ресурсом (`Ownership`).

## 2. Матрица доступа

| Эндпоинт | Аутентификация | Разрешённые роли | Проверка владения (Ownership) |
|---|---|---|---|
| `GET /api/v1/health` | Публичный | Все | — |
| `POST /api/v1/auth/register` | Публичный | Все (создаёт `teacher`) | — |
| `POST /api/v1/auth/login` | Публичный | Все | — |
| `GET /api/v1/users/me` | `Bearer JWT` | `teacher`, `admin` | Текущий `sub` из токена |
| `GET/POST /api/v1/students*`, `PUT/PATCH/DELETE` | `Bearer JWT` | `teacher`, `admin` | Только свой `teacher_id`; чужой → `403 FORBIDDEN` (`admin` — разрешено) |
| `GET/POST /api/v1/lessons*`, `PUT/PATCH/DELETE`, `/cancel` | `Bearer JWT` | `teacher`, `admin` | Только свой `teacher_id`; чужой → `403 FORBIDDEN` (`admin` — разрешено) |
| `GET /api/v1/subjects*` | `Bearer JWT` | `teacher`, `admin` | Общий каталог |
| `POST/PUT/PATCH/DELETE /api/v1/subjects*` | `Bearer JWT` | Только `admin` (`teacher` → `403`) | — |

## 3. Коды ошибок безопасности

- `401 UNAUTHORIZED` — неверный email или пароль (`"invalid email or password"` без раскрытия существования email), отсутствие/неверный формат `Authorization: Bearer`, неверная подпись или истёкший токен.
- `403 FORBIDDEN` — недостаточно прав роли (`teacher` на изменении предметов), попытка доступа к чужому ресурсу или заблокированная учётная запись.
- `409 CONFLICT` — повторная регистрация на уже существующий email.

## 4. Тестирование безопасности

[tests/test_auth_security.py](../tests/test_auth_security.py) проверяет регистрацию (без утечки `password_hash`), конфликт дубликата email (`409`), единое сообщение при ошибке входа (`401`), доступ без/с просроченным токеном (`401`), RBAC (`403` на `POST /subjects` для `teacher`) и проверку владения ресурсом (`403` на чужого ученика).
