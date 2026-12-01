# Yambda-50M — музыкальные данные и аналитическая база

## 1. О проекте

Проект посвящён работе с датасетом **Yambda-50M**, содержащим пользовательские взаимодействия с музыкальными треками. Основная задача технического этапа — подготовить единую структуру хранения данных, обеспечить их целостность и создать инфраструктуру для совместной аналитической работы команды.

В качестве СУБД используется PostgreSQL. База разворачивается локально с помощью Docker, что позволяет всем участникам работать с одинаковой структурой и содержимым без зависимости от внешних облачных платформ.

## 2. Используемые технологии

| Технология | Назначение |
|---|---|
| Python 3 | Обработка и загрузка данных |
| PostgreSQL 18 | Реляционная база данных |
| Docker | Контейнеризация СУБД |
| Docker Compose | Управление контейнерами |
| DuckDB | Чтение и анализ Parquet-файлов |
| DBeaver | Работа с базой данных и SQL-запросами |
| VS Code | Разработка и управление проектом |
| Git | Контроль версий |

## 3. Источник данных

Используется датасет [Yambda-50M](https://huggingface.co/datasets/yandex/yambda).

Основные исходные файлы:

| Файл | Содержание | Количество записей |
|---|---|---:|
| `multi_event.parquet` | Пользовательские события | 47 790 449 |
| `artist_item_mapping.parquet` | Связи исполнителей и треков | 9 271 906 |
| `album_item_mapping.parquet` | Связи альбомов и треков | 9 651 644 |

Основные поля событий:
- `uid` — идентификатор пользователя;
- `timestamp` — время события;
- `item_id` — идентификатор музыкального трека;
- `is_organic` — признак органического взаимодействия;
- `played_ratio_pct` — процент прослушивания;
- `track_length_seconds` — продолжительность трека;
- `event_type` — тип пользовательского взаимодействия.

В датасете представлены пять типов событий:
- `listen` — прослушивание;
- `like` — положительная оценка;
- `unlike` — отмена положительной оценки;
- `dislike` — отрицательная оценка;
- `undislike` — отмена отрицательной оценки.

## 4. Архитектура базы данных

База данных разделена на три логические схемы.

### staging

Промежуточный слой для подготовки и загрузки исходных данных.

### core

Основной слой хранения данных.

| Таблица | Назначение |
|---|---|
| `users` | Пользователи |
| `tracks` | Музыкальные треки |
| `artists` | Исполнители |
| `albums` | Альбомы |
| `events` | Пользовательские события |
| `artist_item_mapping` | Связи исполнителей и треков |
| `album_item_mapping` | Связи альбомов и треков |

### analytics

Аналитический слой, содержащий представления:

| Представление | Назначение |
|---|---|
| `event_summary` | Распределение событий по типам и источникам |
| `user_activity` | Активность пользователей |
| `listening_statistics` | Статистика прослушиваний |

## 5. Структура проекта

```text
Dataton26/
│
├── database/
│   ├── backups/
│   │   └── yambda_50m.dump
│   │
│   ├── scripts/
│   │   ├── inspect_data.py
│   │   ├── profile_data.py
│   │   ├── check_relationships.py
│   │   ├── estimate_storage.py
│   │   └── load_events.py
│   │
│   ├── sql/
│   │   ├── 01_create_schemas.sql
│   │   ├── 02_create_tables.sql
│   │   ├── 03_create_indexes.sql
│   │   ├── 04_create_views.sql
│   │   └── 05_validation.sql
│   │
│   └── tmp/
│
├── data/
│   └── raw/
│       └── yambda_50m/
│
├── docker-compose.yml
├── .env
├── .gitignore
└── README.md
```

*Структура отражает текущую организацию проекта. Резервная копия и временные файлы не должны попадать в Git.*

## 6. Запуск проекта

### Требования

Перед началом работы необходимо установить:
- Docker Desktop;
- Docker Compose;
- Git;
- Python 3;
- VS Code.

### Получение проекта

```bash
git clone ...
cd Dataton26
```

### Настройка окружения

Создайте файл `.env` в корне проекта.

Пример:

```env
POSTGRES_DB=yambda_db
POSTGRES_USER=yambda
POSTGRES_PASSWORD=ваш_пароль
DATABASE_URL=postgresql://yambda:ваш_пароль@localhost:5433/yambda_db
```

Пароли и другие секретные данные нельзя публиковать в GitHub.

### Запуск PostgreSQL

```bash
docker compose up -d
```

Проверка состояния контейнера:

```bash
docker compose ps
```

Подключение к PostgreSQL:

```bash
docker exec -it yambda_postgres psql -U yambda -d yambda_db
```

### Восстановление полной базы

Для получения уже загруженных данных используется резервная копия PostgreSQL в формате Custom.

Поместите файл `yambda_50m.dump` в каталог `database/backups/`.

Запустите контейнер и восстановите данные:

```bash
docker exec -i yambda_postgres pg_restore \
    -U yambda \
    -d yambda_db \
    --no-owner \
    < database/backups/yambda_50m.dump
```

Команда рассчитана на восстановление в предварительно созданную пустую базу данных. Не запускайте её поверх существующей рабочей базы без предварительной резервной копии.

После восстановления проверьте наличие таблиц:

```bash
docker exec -it yambda_postgres psql \
    -U yambda \
    -d yambda_db \
    -c "\dt core.*"
```

## 7. Проверка загруженных данных

Для проверки количества записей используйте:

```sql
SELECT 'users' AS table_name, COUNT(*) FROM core.users
UNION ALL
SELECT 'tracks', COUNT(*) FROM core.tracks
UNION ALL
SELECT 'artists', COUNT(*) FROM core.artists
UNION ALL
SELECT 'albums', COUNT(*) FROM core.albums
UNION ALL
SELECT 'events', COUNT(*) FROM core.events
UNION ALL
SELECT 'artist_item_mapping', COUNT(*) FROM core.artist_item_mapping
UNION ALL
SELECT 'album_item_mapping', COUNT(*) FROM core.album_item_mapping;
```

Ожидаемые результаты:

| Таблица | Записей |
|---|---:|
| users | 10 000 |
| tracks | 9 389 283 |
| artists | 1 293 394 |
| albums | 3 367 691 |
| events | 47 790 449 |
| artist_item_mapping | 9 271 906 |
| album_item_mapping | 9 651 644 |

## 8. Индексация и производительность

Для ускорения аналитических запросов используются индексы:
- `idx_events_uid_timestamp`;
- `idx_events_item_id`;
- `idx_events_type_source`;
- `idx_artist_mapping_item`;
- `idx_album_mapping_item`.

Также используются индексы первичных ключей и уникальный индекс `idx_events_source_row`.

После загрузки данных необходимо обновить статистику PostgreSQL:

```sql
ANALYZE core.users;
ANALYZE core.tracks;
ANALYZE core.artists;
ANALYZE core.albums;
ANALYZE core.events;
ANALYZE core.artist_item_mapping;
ANALYZE core.album_item_mapping;
```

## 9. Совместная работа

Все участники команды используют:
- общую версию исходного кода в GitHub;
- единую структуру базы данных;
- одинаковую версию Docker-конфигурации;
- общую резервную копию данных.

Каждый участник разворачивает собственный локальный экземпляр PostgreSQL. Это