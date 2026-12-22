# Habits Tracker (Трекер полезных привычек)

Бэкенд SPA-приложения для трекера привычек по книге Джеймса Клира «Атомные привычки».  
Стек: Python, Django 6, Django REST Framework, Simple JWT, PostgreSQL, Celery, Redis, Telegram Bot API, drf-spectacular.

## Возможности

- Регистрация и авторизация пользователей (JWT).
- CRUD привычек текущего пользователя.
- Публичный список привычек (только чтение).
- Валидация бизнес-правил привычек (время выполнения <= 120 сек, период 1-7 дней, ограничения для приятных/связанных привычек).
- Пагинация списка привычек: 5 на страницу (`limit/offset`).
- Напоминания в Telegram через Celery Beat.
- Документация API: Swagger / Redoc / OpenAPI schema.
- CORS для подключения SPA-фронтенда.

## Структура проекта

```text
course_work_5/
├── habits/                 # Приложение привычек (модели, API, валидация)
├── users/                  # Пользователи, регистрация, JWT
├── telegram_bot/           # Telegram-бот, привязка чата, задачи напоминаний
├── habits_tracker/         # Настройки Django, celery, urls, wsgi/asgi
├── nginx/                  # Конфигурация Nginx для Docker
├── .github/workflows/      # CI/CD (GitHub Actions)
├── docker-compose.yml      # Локальный запуск в Docker
├── docker-compose.prod.yml # Продакшн-конфигурация Docker Compose
├── Dockerfile
├── manage.py
├── pyproject.toml
├── requirements.txt
└── .env.template
```

## Требования

- Python 3.12+ (проект проверялся на Python 3.14/3.15)
- PostgreSQL 16+
- Redis 7+ (для Celery broker и/или backend)
- Git

Для Docker-запуска: Docker + Docker Compose plugin.

## Локальный запуск (без Docker)

### 1. Клонировать проект

```bash
git clone <URL_РЕПОЗИТОРИЯ>
cd course_work_5
```

### 2. Создать и активировать виртуальное окружение

Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Установить зависимости

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

Альтернатива (uv):
```bash
uv sync
```

### 4. Настроить переменные окружения

Скопируйте шаблон и заполните значения:

```powershell
Copy-Item .env.template .env
```

```bash
# Linux/macOS
cp .env.template .env
```

Минимально нужные параметры (`.env`):

```env
SECRET_KEY=your-secret-key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost

DATABASE_NAME=habit_tracker
DATABASE_USER=postgres
DATABASE_PASSWORD=postgres
DATABASE_HOST=127.0.0.1
DATABASE_PORT=5432

CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
TIME_ZONE=Europe/Moscow

# Telegram (необязательно для запуска API)
TELEGRAM_BOT_TOKEN=
TELEGRAM_PROXY=

# Celery / Redis
CELERY_BROKER_URL=redis://127.0.0.1:6379/0
CELERY_RESULT_BACKEND=django-db
```

> Не коммитьте реальный `.env` и токены. `.env` уже игнорируется git.

### 5. Подготовить базу данных

Создайте БД PostgreSQL (имя/пользователь/пароль должны совпадать с `.env`), затем примените миграции:

```bash
python manage.py migrate
```

Создайте суперпользователя (для админки):

```bash
python manage.py createsuperuser
```

### 6. Запустить сервер разработки

```bash
python manage.py runserver
```

API: `http://127.0.0.1:8000/`  
Админка: `http://127.0.0.1:8000/admin/`

## Локальный запуск через Docker

1. Создайте `.env` из `.env.template`.
2. Для Docker укажите хосты сервисов по именам контейнеров:

```env
DATABASE_HOST=db
DATABASE_PORT=5432
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=django-db
```

3. Запустите сервисы:

```bash
docker compose up --build
```

Сервисы `docker-compose.yml`: `web`, `db`, `redis`, `celery`, `celery-beat`, `nginx`.  
Nginx публикуется на `http://localhost:8080/` (проксирует запросы в `web`).

Остановка:

```bash
docker compose down
```

## Celery и Telegram-напоминания

Для отправки напоминаний должны быть запущены Redis, Celery worker и Celery Beat.

Worker:
```bash
celery -A habits_tracker worker -l info
```

Beat:
```bash
celery -A habits_tracker beat -l info
```

Windows (worker):
```bash
celery -A habits_tracker worker -l info --pool=solo
```

Периодическая задача настроена в `habits_tracker/settings.py` (`CELERY_BEAT_SCHEDULE`) и выполняется каждую минуту.

### Telegram-бот

1. Создайте бота через [@BotFather](https://t.me/BotFather) и укажите токен в `.env` (`TELEGRAM_BOT_TOKEN`).
2. Запустите бота:

```bash
python telegram_bot/bot.py
```

3. Получите access-токен (`POST /users/login/`) и привяжите чат командой боту:
`/bind <access_token>`

Команды бота: `/start`, `/help`, `/bind`, `/unbind`, `/habits`, `/add`, `/done`, `/del`.

Если Telegram API недоступен напрямую, задайте прокси в `.env` (`TELEGRAM_PROXY`, например `http://127.0.0.1:8080` или `socks5h://127.0.0.1:9150`).

## API (основные эндпоинты)

### Пользователи
- `POST /users/register/` — регистрация
- `POST /users/login/` — получение JWT (access/refresh)
- `POST /users/token/refresh/` — обновление access-токена

### Привычки (требуется JWT)
- `GET /habits/` — список привычек текущего пользователя (пагинация)
- `POST /habits/` — создание привычки
- `GET /habits/{id}/` — получение привычки
- `PUT /habits/{id}/` — полное обновление
- `PATCH /habits/{id}/` — частичное обновление
- `DELETE /habits/{id}/` — удаление
- `GET /habits/public/` — список публичных привычек

### Документация
- `GET /api/schema/` — OpenAPI schema
- `GET /api/docs/` — Swagger UI
- `GET /api/redoc/` — Redoc

Пример заголовка авторизации:

```http
Authorization: Bearer <access_token>
```

## Тесты и качество кода

Запуск тестов:

```bash
python manage.py test
```

Покрытие:

```bash
coverage run manage.py test
coverage report -m
```

Линтеры/форматирование:

```bash
black --check .
isort --check-only .
flake8 .
ruff check .
```

Конфигурация инструментов находится в `pyproject.toml` (и `.flake8` для flake8).

## CI/CD (GitHub Actions)

Workflow: `.github/workflows/ci_cd.yml`.

### Что делает pipeline

- **Триггеры:** `push` (все ветки), `pull_request` в `main`, ручной запуск (`workflow_dispatch`).
- **Job `test` (Ubuntu):**
  - поднимает сервисы PostgreSQL 16 и Redis 7;
  - устанавливает Python 3.14 и зависимости из `requirements.txt`;
  - выполняет `python manage.py check`;
  - выполняет `python manage.py test`.
- **Job `deploy` (после успешного `test`):**
  - подключается к серверу по SSH;
  - обновляет код в `/srv/course_work` до текущей ветки;
  - пересобирает и перезапускает контейнеры через `docker-compose.prod.yml`;
  - выполняет миграции и `collectstatic`;
  - проверяет и перезагружает Nginx.

### Настройка CI/CD

1. В GitHub откройте `Settings -> Secrets and variables -> Actions` и добавьте secrets:
   - `SSH_HOST` — IP/домен сервера
   - `SSH_USER` — пользователь SSH
   - `SSH_KEY` — приватный SSH-ключ
   - `SSH_FINGERPRINT` — fingerprint ключа хоста (для проверки)
2. (Опционально) настройте Environment `production` в GitHub (URL уже указан в workflow).
3. Убедитесь, что сервер подготовлен (см. раздел ниже) и каталог деплоя совпадает с workflow (`/srv/course_work`).
4. Проверьте workflow вручную через вкладку **Actions -> CI/CD -> Run workflow** или пушем в репозиторий.

## Деплой на сервер (Docker Compose)

Ниже инструкция для продакшн-конфигурации из `docker-compose.prod.yml` (web + db + redis + celery + celery-beat + nginx).

### 1. Подготовить сервер

- Установите Docker и Docker Compose plugin.
- Откройте порты (минимум 80/HTTP; для внешнего доступа к Nginx в текущей конфигурации используется порт 8080 на хосте).
- Создайте каталог проекта, например:

```bash
sudo mkdir -p /srv/course_work
sudo chown $USER:$USER /srv/course_work
```

### 2. Клонировать проект на сервер

```bash
cd /srv
git clone <URL_РЕПОЗИТОРИЯ> course_work
cd /srv/course_work
```

### 3. Создать production `.env`

```bash
cp .env.template .env
```

Заполните production-значения (пример):

```env
SECRET_KEY=<случайный-секретный-ключ>
DEBUG=False
ALLOWED_HOSTS=your-domain.com,XX.XX.XX.XX

DATABASE_NAME=habit_tracker
DATABASE_USER=postgres
DATABASE_PASSWORD=<надежный-пароль>
DATABASE_HOST=db
DATABASE_PORT=5432

CORS_ALLOWED_ORIGINS=https://your-frontend-domain.com
TIME_ZONE=Europe/Moscow

TELEGRAM_BOT_TOKEN=<токен-бота>
TELEGRAM_PROXY=

CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=django-db
```

Важно: для Docker Compose внутри сети используйте `DATABASE_HOST=db` и `redis://redis:6379/0`.

### 4. Первый запуск

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml run --rm web python manage.py migrate --noinput
docker compose -f docker-compose.prod.yml run --rm web python manage.py collectstatic --noinput
docker compose -f docker-compose.prod.yml ps
```

Проверка:

```bash
docker compose -f docker-compose.prod.yml logs -f web
curl http://127.0.0.1:8080/admin/
```

### 5. Обновление вручную (без CI)

```bash
cd /srv/course_work
git pull
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml run --rm web python manage.py migrate --noinput
docker compose -f docker-compose.prod.yml run --rm web python manage.py collectstatic --noinput
docker compose -f docker-compose.prod.yml exec -T nginx nginx -s reload
```

### Примечания по продакшну

- В `docker-compose.prod.yml` Nginx опубликован на `8080:80` (можно заменить на `80:80` при наличии домена/стандартного HTTP).
- `nginx/default.conf` проксирует Django на `web:8080` и отдаёт статику из `/app/staticfiles`.
- Для HTTPS добавьте сертификаты и 443-порт в Nginx/compose (в шаблоне есть закомментированные подсказки).
- Перед production-запуском убедитесь, что `DEBUG=False`, задан надёжный `SECRET_KEY`, и `ALLOWED_HOSTS` ограничен вашими доменами/IP.
