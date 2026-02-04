# Notes API Service

FastAPI микросервис для управления заметками с JWT-авторизацией и асинхронной обработкой через RabbitMQ.

## Архитектура

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Client    │────▶│  FastAPI    │────▶│  RabbitMQ   │
│             │◀────│   (API)     │◀────│             │
└─────────────┘     └─────────────┘     └──────┬──────┘
                                               │
                                               ▼
                    ┌─────────────┐     ┌─────────────┐
                    │ PostgreSQL  │◀────│   Worker    │
                    │             │     │             │
                    └─────────────┘     └─────────────┘
```

- **API Service** - обрабатывает HTTP запросы, отправляет RPC сообщения в RabbitMQ
- **Worker** - потребляет сообщения из очереди, выполняет операции с БД
- **RabbitMQ** - асинхронная коммуникация между сервисами (RPC pattern)
- **PostgreSQL** - хранение данных

## Требования

- Python 3.11+
- Docker и Docker Compose

## Быстрый старт

### 1. Клонировать и настроить

```bash
# Создать .env файл
cp .env.example .env

# Отредактировать .env (особенно JWT_SECRET для production)
```

### 2. Запустить инфраструктуру

```bash
docker compose up -d
```

### 3. Установить зависимости

```bash
# С использованием pip
pip install -e .

# Или с использованием uv
uv pip install -e .
```

### 4. Применить миграции

```bash
alembic upgrade head
```

### 5. Запустить сервисы

В отдельных терминалах:

```bash
# API сервис
python -m src.main

# Worker
python -m src.worker
```

API будет доступен на http://localhost:8000

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- RabbitMQ Management: http://localhost:15672 (notes_user / notes_password)

## API Endpoints

### Авторизация

| Метод | Endpoint | Описание |
|-------|----------|----------|
| POST | `/api/v1/auth/register` | Регистрация |
| POST | `/api/v1/auth/login` | Вход (получение токенов) |
| POST | `/api/v1/auth/refresh` | Обновление access токена |
| POST | `/api/v1/auth/logout` | Выход (отзыв refresh токена) |
| POST | `/api/v1/auth/logout-all` | Выход со всех устройств |
| GET | `/api/v1/auth/me` | Информация о текущем пользователе |

### Заметки

| Метод | Endpoint | Описание |
|-------|----------|----------|
| POST | `/api/v1/notes` | Создать заметку |
| GET | `/api/v1/notes` | Список заметок (с пагинацией и фильтрами) |
| GET | `/api/v1/notes/{id}` | Получить заметку |
| PATCH | `/api/v1/notes/{id}` | Обновить заметку |
| POST | `/api/v1/notes/{id}/archive` | Архивировать |
| POST | `/api/v1/notes/{id}/unarchive` | Разархивировать |
| DELETE | `/api/v1/notes/{id}` | Удалить заметку |

### Фильтрация и пагинация

```
GET /api/v1/notes?search=текст&is_archived=false&page=1&per_page=20&sort_by=created_at&sort_order=desc
```

## Структура проекта

```
src/
├── config.py              # Настройки приложения
├── main.py                # FastAPI entrypoint
├── worker.py              # Worker entrypoint
│
├── domain/                # Domain Layer
│   ├── entities/          # Бизнес-сущности
│   └── interfaces/        # Абстрактные интерфейсы
│
├── application/           # Application Layer
│   ├── auth/              # Сервис авторизации
│   └── notes/             # Обработчики заметок
│
├── infrastructure/        # Infrastructure Layer
│   ├── database/          # SQLAlchemy, репозитории
│   ├── messaging/         # RabbitMQ, RPC
│   └── security/          # JWT, хеширование паролей
│
└── api/                   # Presentation Layer
    ├── dependencies.py    # FastAPI dependencies
    ├── exceptions.py      # Обработка ошибок
    └── v1/                # API v1
        ├── schemas/       # Pydantic schemas
        ├── auth.py        # Auth endpoints
        └── notes.py       # Notes endpoints
```

## Разработка

### Запуск тестов

```bash
pip install -e ".[dev]"
pytest
```

### Линтинг

```bash
ruff check src/
ruff format src/
```

### Создание миграции

```bash
alembic revision --autogenerate -m "description"
```

## Конфигурация

| Переменная | Описание | По умолчанию |
|------------|----------|--------------|
| `DATABASE_URL` | PostgreSQL connection string | - |
| `RABBITMQ_URL` | RabbitMQ connection string | - |
| `JWT_SECRET` | Секретный ключ для JWT | - |
| `JWT_ALGORITHM` | Алгоритм JWT | HS256 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Время жизни access токена | 15 |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Время жизни refresh токена | 7 |
