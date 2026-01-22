# LeadGen System

Система генерации и обогащения B2B лидов с AI-powered поиском и деанонимизацией ЛПР.

## Обзор

LeadGen автоматизирует полный цикл работы с лидами:
1. **Сбор** — парсинг вакансий с HeadHunter для выявления компаний
2. **Обогащение** — получение юридических данных через ФНС API
3. **AI-поиск** — интеллектуальный поиск по базе с помощью OpenAI
4. **Деанонимизация** — поиск контактов ЛПР через VEKTOR и Dyxless
5. **Экспорт** — выгрузка готовых лидов в Excel

## Ключевые возможности

### Парсинг и сбор данных
- Автоматический сбор вакансий с hh.ru по заданным фильтрам
- Извлечение информации о компаниях: название, адрес, контакты
- Фоновый парсинг через Celery с планировщиком

### Обогащение данных
- Интеграция с ФНС API для получения юридической информации
- ИНН, ОГРН, КПП, юридический адрес
- Данные о директоре (ФИО, ИНН директора)
- Финансовые показатели (выручка, расходы)
- Количество сотрудников, ОКВЭД, налоговая система

### AI-функции (OpenAI GPT-4o-mini)

#### Нормализация названий компаний
```
"М.Видео-Эльдорадо" → "М.Видео"
"билайн" → "ВымпелКом"
"МАГНИТ, Розничная сеть" → "Магнит"
```
Улучшает точность поиска в базах ФНС и DaData.

#### Интеллектуальный поиск организаций
Поиск по естественному языку:
- "IT компании с выручкой больше 100 млн"
- "Ритейл в Москве со штатом от 50 человек"
- "Производители продуктов питания"

#### Сопоставление контактов ЛПР
Анализ ответов от VEKTOR бота для точного извлечения телефона директора из множества результатов с похожими ФИО.

### Деанонимизация ЛПР
- **VEKTOR Bot** — поиск по ФИО через Telegram бота
- **Dyxless API** — поиск по ИНН физлица
- Комбинированный поиск с приоритетом точных совпадений по ИНН

### Фильтрация
- По статусу: все / обогащённые / с телефоном ЛПР
- По ОКВЭД, региону, выручке, штату
- Поиск по названию и описанию

### Экспорт
- Выгрузка в Excel с полной информацией
- Выбор полей для экспорта

## Технологии

| Компонент | Технологии |
|-----------|------------|
| **Backend** | Python 3.10+, FastAPI, SQLAlchemy 2.0, Pydantic |
| **AI** | OpenAI GPT-4o-mini |
| **Database** | PostgreSQL 15, Redis 7 |
| **Queue** | Celery 5.3 |
| **Scraping** | Playwright, BeautifulSoup, httpx, aiohttp |
| **Telegram** | Telethon (User API), python-telegram-bot |
| **Frontend** | React 18, TypeScript, TailwindCSS, shadcn/ui |
| **Deploy** | Docker, Docker Compose |

## Быстрый старт

### 1. Клонирование и настройка

```bash
git clone <repository>
cd leadgen
cp .env.example .env
```

### 2. Настройка переменных окружения

Заполните `.env`:

```env
# Database
DATABASE_URL=postgresql://postgres:password@localhost:5432/leadgen
REDIS_URL=redis://localhost:6379/0

# OpenAI (обязательно для AI-функций)
OPENAI_API_KEY=sk-...

# HeadHunter OAuth
HH_CLIENT_ID=your_client_id
HH_CLIENT_SECRET=your_client_secret

# ФНС API
FNS_API_KEY=your_fns_key

# DaData (опционально)
DADATA_API_KEY=your_api_key
DADATA_SECRET_KEY=your_secret_key

# Telegram (для VEKTOR)
TELEGRAM_API_ID=your_api_id
TELEGRAM_API_HASH=your_api_hash
TELEGRAM_PHONE=+79001234567

# Telegram Bot (уведомления)
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=-1001234567890

# VEKTOR
VEKTOR_DAILY_LIMIT=1000
```

### 3. Запуск через Docker

```bash
docker-compose up -d
```

### 4. Инициализация базы данных

```bash
docker exec -it leadgen_app alembic upgrade head
```

### 5. Доступ

- **API**: http://localhost:8000
- **Swagger**: http://localhost:8000/docs
- **Frontend**: http://localhost:3000 (отдельный репозиторий)

## Структура проекта

```
leadgen/
├── api/                    # FastAPI роуты
│   └── routes.py           # Все API endpoints
├── core/                   # Ядро системы
│   ├── database/           # SQLAlchemy модели и CRUD
│   └── queue/              # Celery задачи
├── scrapers/               # Парсеры
│   ├── hh_scraper.py       # HeadHunter
│   ├── twogis_scraper.py   # 2GIS
│   └── yandex_scraper.py   # Яндекс.Карты
├── enrichment/             # Обогащение данных
│   ├── fns_client.py       # ФНС API
│   ├── dadata_client.py    # DaData API
│   └── ai_normalizer.py    # AI нормализация названий
├── deanon/                 # Деанонимизация
│   ├── vektor_client.py    # VEKTOR Telegram бот
│   ├── dyxless_client.py   # Dyxless API
│   └── ai_matcher.py       # AI сопоставление контактов
├── filters/                # Конфигурация фильтров
│   └── sources.yaml        # Настройки источников
├── config/                 # Конфигурация
│   ├── settings.py         # Pydantic settings
│   └── logging.py          # Structlog
├── scripts/                # Утилиты
└── tests/                  # Тесты
```

## API Endpoints

### Аутентификация
| Метод | Endpoint | Описание |
|-------|----------|----------|
| POST | `/api/auth/login` | Авторизация |

### Лиды
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/api/leads` | Список лидов с пагинацией и поиском |
| GET | `/api/leads/{id}` | Детали лида |

### Организации
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/api/organizations` | Список организаций с фильтрами |
| POST | `/api/organizations/ai-search` | AI-поиск по запросу |
| POST | `/api/organizations/identify` | Обогащение через ФНС |
| POST | `/api/organizations/reenrich` | Повторное обогащение |
| POST | `/api/organizations/deanon` | Деанонимизация ЛПР |
| GET | `/api/organizations/{name}/deanon-results` | Результаты деанонимизации |
| POST | `/api/organizations/enrich-hh` | Обогащение через HH |
| POST | `/api/organizations/enrich-hh-all` | Массовое обогащение через HH |

### Персоны
| Метод | Endpoint | Описание |
|-------|----------|----------|
| POST | `/api/persons/enrich` | Обогащение данных о персоне |
| GET | `/api/persons/{inn}` | Получить данные персоны по ИНН |

### Скрапинг
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/api/scraper/status` | Статус парсеров |
| POST | `/api/scraper/start/{source}` | Запуск парсера |
| POST | `/api/scraper/stop/{source}` | Остановка парсера |

### Telegram
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/api/telegram/status` | Статус Telegram сессии |
| POST | `/api/telegram/auth` | Начать авторизацию |
| POST | `/api/telegram/verify` | Подтвердить код |

### Конфигурация
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/api/config/sources` | Настройки источников |
| PUT | `/api/config/sources` | Обновить настройки |
| GET | `/api/fns/config` | Настройки ФНС API |
| POST | `/api/fns/config` | Обновить ФНС API ключ |
| GET | `/api/vektor/config` | Настройки VEKTOR |
| POST | `/api/vektor/config` | Обновить VEKTOR |
| GET | `/api/vektor/balance` | Баланс VEKTOR |

## Docker сервисы

| Сервис | Контейнер | Порт | Описание |
|--------|-----------|------|----------|
| `app` | leadgen_app | 8000 | FastAPI приложение |
| `celery_worker` | leadgen_worker | — | Celery воркер |
| `celery_beat` | leadgen_beat | — | Celery планировщик |
| `telegram_bot` | leadgen_bot | — | Telegram бот уведомлений |
| `db` | leadgen_db | 5432 | PostgreSQL |
| `redis` | leadgen_redis | 6379 | Redis |

## Разработка

### Локальный запуск

```bash
# Установка зависимостей
pip install -r requirements.txt

# Установка Playwright
playwright install chromium

# Запуск PostgreSQL и Redis (через Docker)
docker-compose up -d db redis

# Миграции
alembic upgrade head

# Запуск API
python -m leadgen.main

# Запуск Celery worker (в отдельном терминале)
celery -A leadgen.core.queue.celery_app worker --loglevel=info --pool=solo

# Запуск Celery beat (в отдельном терминале)
celery -A leadgen.core.queue.celery_app beat --loglevel=info
```

### Тесты

```bash
pytest tests/ -v
```

### Миграции базы данных

```bash
# Создать миграцию
alembic revision --autogenerate -m "description"

# Применить миграции
alembic upgrade head

# Откатить миграцию
alembic downgrade -1
```

## Внешние API

| API | Назначение | Документация |
|-----|------------|--------------|
| OpenAI | AI-функции | https://platform.openai.com/docs |
| ФНС API | Данные о юрлицах | https://www.nalog.gov.ru/opendata/ |
| DaData | Обогащение данных | https://dadata.ru/api/ |
| HeadHunter | Парсинг вакансий | https://api.hh.ru/ |
| VEKTOR Bot | Деанонимизация | Telegram @VEKTOR_MPFey_Robot |
| Dyxless | Деанонимизация | Приватный API |

## Лицензия

Proprietary. All rights reserved.
