# Habits Tracker (Трекер полезных привычек)

Бэкенд-часть SPA-приложения для трекера привычек по книге Джеймса Клира «Атомные привычки».  
Проект на Django + Django REST Framework.

> Важно: этот README подготовлен как документация к проекту. Текущее состояние кода проверено отдельно в файле `Справка_course_work_5_соответствие_и_код.md` на рабочем столе: часть функций в коде ещё не реализована/не подключена.

## Стек

- Python 3.12+ (в `pyproject.toml` сейчас указано `>=3.15` — при необходимости привести в соответствие с окружением)
- Django
- Django REST Framework
- Simple JWT (JWT-авторизация)
- PostgreSQL
- Celery + Redis (отложенные напоминания)
- Telegram Bot API (уведомления)
- drf-spectacular (документация API)
- django-cors-headers (CORS для SPA-фронтенда)

## Возможности (по заданию)

- Регистрация и авторизация пользователей (JWT).
- CRUD привычек текущего пользователя.
- Публичный список привычек (только просмотр).
- Валидация правил привычек:
  - нельзя одновременно указать вознаграждение и связанную привычку;
  - время выполнения не больше 120 секунд;
  - в связанные привычки можно выбирать только приятные привычки;
  - у приятной привычки не может быть вознаграждения или связанной привычки;
  - периодичность от 1 до 7 дней (не реже 1 раза в 7 дней).
- Пагинация списка привычек (5 на страницу, `limit/offset/count/results`).
- Напоминания в Telegram через Celery по расписанию.
- CORS для подключения фронтенда.
- Документация API (Swagger/Redoc).

## Структура проекта

```text
course_work_5/
├── habits_tracker/          # Настройки Django, urls, celery
├── habits/                  # Приложение привычек
├── users/                   # Пользователи, регистрация, JWT
├── telegram_bot/            # Интеграция с Telegram и задачи напоминаний
├── manage.py
├── pyproject.toml
├── requirements.txt
├── .env                     # Локальные секреты (не коммитить)
└── .env.template            # Шаблон переменных окружения
```

## Переменные окружения

Создайте `.env` на основе `.env.template`.

Пример:

```env
SECRET_KEY=your-secret-key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost

DATABASE_NAME=habits_db
DATABASE_USER=postgres
DATABASE_PASSWORD=postgres
DATABASE_HOST=127.0.0.1
DATABASE_PORT=5432

# CORS
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# Telegram
TELEGRAM_BOT_TOKEN=your-telegram-bot-token

# Celery / Redis
CELERY_BROKER_URL=redis://127.0.0.1:6379/0
CELERY_RESULT_BACKEND=redis://127.0.0.1:6379/0
```

Нельзя коммитить реальный `.env` и токен Telegram-бота.

## Установка и запуск

### 1. Клонирование и переход в проект

```bash
git clone <repo_url>
cd course_work_5
```

### 2. Виртуальное окружение

Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:
```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Установка зависимостей

```bash
pip install -r requirements.txt
```

Или через uv (если используется):
```bash
uv sync
```

### 4. Настройка `.env`

```bash
# Скопируйте шаблон и заполните значения
# Windows PowerShell:
Copy-Item .env.template .env
```

### 5. Миграции

```bash
python manage.py migrate
```

### 6. Создание суперпользователя (для админки)

```bash
python manage.py createsuperuser
```

### 7. Запуск сервера

```bash
python manage.py runserver
```

API будет доступно по адресу: `http://127.0.0.1:8000/`

## Запуск Celery (напоминания)

Для напоминаний нужен запущенный Redis.

### 1. Запустить Redis

Пример (если Redis установлен локально):
```bash
redis-server
```

### 2. Запустить Celery worker

Linux/macOS:
```bash
celery -A habits_tracker worker -l info
```

Windows:
```bash
celery -A habits_tracker worker -l info --pool=solo
```

### 3. Запустить Celery Beat (планировщик)

```bash
celery -A habits_tracker beat -l info
```

Beat периодически запускает задачу, которая проверяет привычки с наступившим временем напоминания и отправляет сообщения в Telegram.

## Telegram-бот

1. Создать бота через [@BotFather](https://t.me/BotFather).
2. Получить токен и записать его в `.env` (`TELEGRAM_BOT_TOKEN`).
3. Запустить бота:

```bash
python telegram_bot/bot.py
```

4. Получить access-токен через `POST /users/login/` и отправить боту команду `/bind <access_token>`.
5. Для напоминаний запустить Celery worker и beat (см. выше).

Команды бота: `/start`, `/help`, `/bind`, `/unbind`, `/habits`, `/add`, `/done`, `/del`.

Если `api.telegram.org` недоступен, укажите прокси в `.env` (`TELEGRAM_PROXY`).
Для SOCKS5-прокси используется пакет `PySocks` (уже добавлен в зависимости).

## Авторизация (JWT)

1. Зарегистрировать пользователя.
2. Получить access/refresh токены через логин.
3. Передавать access-токен в заголовке:

```http
Authorization: Bearer <access_token>
```

Обновление access-токена:
```http
POST /users/token/refresh/
```

## Эндпоинты

Ниже — целевой набор эндпоинтов по заданию.

### Пользователи
- `POST /users/register/` — регистрация.
- `POST /users/login/` — получение JWT токенов.
- `POST /users/token/refresh/` — обновление access-токена.

### Привычки (только для авторизованного пользователя)
- `GET /habits/` — список привычек текущего пользователя (пагинация).
- `POST /habits/` — создание привычки.
- `GET /habits/{id}/` — просмотр своей привычки.
- `PUT /habits/{id}/` — полное обновление своей привычки.
- `PATCH /habits/{id}/` — частичное обновление своей привычки.
- `DELETE /habits/{id}/` — удаление своей привычки.

### Публичные привычки
- `GET /habits/public/` — список публичных привычек (только чтение).

### Документация
- `GET /api/schema/` — OpenAPI schema.
- `GET /api/docs/` — Swagger UI.
- `GET /api/redoc/` — Redoc.

## Пример создания привычки

```json
{
  "name_habit": "Прогулка после ужина",
  "place": "Во дворе",
  "time": "20:30:00",
  "action": "Пройтись 10 минут вокруг квартала",
  "a_pleasant_habit": false,
  "connected_habit": null,
  "period": 1,
  "remuneration": null,
  "time_to_complete": 120,
  "public": false
}
```

## Правила валидации привычек

- Нельзя одновременно указывать `remuneration` и `connected_habit`.
- `time_to_complete` должно быть от 1 до 120 секунд.
- В `connected_habit` можно выбрать только приятную привычку (`a_pleasant_habit=true`).
- У приятной привычки нельзя указывать `remuneration` или `connected_habit`.
- `period` должен быть от 1 до 7 дней.

## Пагинация

Список привычек возвращается постранично (по 5 элементов).

Формат ответа:
```json
{
  "count": 12,
  "next": "http://127.0.0.1:8000/habits/?limit=5&offset=5",
  "previous": null,
  "results": []
}
```

Параметры:
- `limit` — количество элементов на странице.
- `offset` — смещение.

## CORS

Для SPA-фронтенда в настройках должны быть разрешены домены фронтенда через `CORS_ALLOWED_ORIGINS` (через `.env`).

## Тесты и покрытие

Запуск тестов:
```bash
python manage.py test
```

Проверка покрытия:
```bash
coverage run manage.py test
coverage report -m
coverage html
```

Цель по заданию: покрытие тестами 80%+.

## Проверка стиля

```bash
ruff check .
black --check .
```

## Примечания по текущему состоянию репозитория

На момент проверки кода:
- CORS, Celery/Beat, Telegram-рассылка, документация API, `.env.template`, публичный эндпоинт и тесты требуют доработки/подключения;
- в `habits/serializers.py` есть ошибка в валидации создания привычки;
- пагинация описана по заданию, но в коде пока не подключена;
- зависимости в `requirements.txt` нужно синхронизировать с фактическим стеком.

Подробный список несоответствий и примеры недостающего кода: `Справка_course_work_5_соответствие_и_код.md` (на рабочем столе).
