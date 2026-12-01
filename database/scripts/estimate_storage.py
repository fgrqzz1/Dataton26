
import os
from pathlib import Path

import duckdb
import psycopg
from dotenv import load_dotenv


# Определяем пути к проекту и исходным данным
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "raw" / "yambda_50m"
EVENTS_FILE = DATA / "flat" / "50m" / "multi_event.parquet"

# Загружаем настройки подключения
load_dotenv(ROOT / ".env")

DATABASE_URL = os.getenv("NEON_DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("Не найдена переменная NEON_DATABASE_URL в файле .env")

# Количество записей для тестовой загрузки
SAMPLE_SIZE = 200_000

print("ОЦЕНКА РАЗМЕРА YAMBDA В NEON")
print("=" * 55)

if not EVENTS_FILE.exists():
    raise FileNotFoundError(f"Файл не найден: {EVENTS_FILE}")

# Получаем тестовую выборку из Parquet
duck = duckdb.connect()

query = f"""
    SELECT
        uid,
        timestamp,
        item_id,
        is_organic,
        played_ratio_pct,
        track_length_seconds,
        event_type
    FROM read_parquet('{EVENTS_FILE}')
    LIMIT {SAMPLE_SIZE}
"""

cursor = duck.execute(query)

print("Подготовка выборки завершена.")

# Подключаемся к общей PostgreSQL
with psycopg.connect(DATABASE_URL) as conn:

    with conn.cursor() as cur:

        # Удаляем предыдущую тестовую таблицу
        cur.execute("""
            DROP TABLE IF EXISTS staging.storage_test_events;
        """)

        # Создаём временную по назначению таблицу оценки
        cur.execute("""
            CREATE TABLE staging.storage_test_events (
                sample_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                uid BIGINT NOT NULL,
                timestamp BIGINT NOT NULL,
                item_id BIGINT NOT NULL,
                is_organic BOOLEAN NOT NULL,
                played_ratio_pct INTEGER,
                track_length_seconds BIGINT,
                event_type VARCHAR(20) NOT NULL
            );
        """)

        # Копируем данные пакетами
        inserted = 0

        print("Загрузка тестовой выборки...")

        while True:
            rows = cursor.fetchmany(10_000)

            if not rows:
                break

            with cur.copy("""
                COPY staging.storage_test_events (
                    uid,
                    timestamp,
                    item_id,
                    is_organic,
                    played_ratio_pct,
                    track_length_seconds,
                    event_type
                ) FROM STDIN
            """) as copy:

                for row in rows:
                    prepared_row = (
                        row[0],
                        row[1],
                        row[2],
                        bool(row[3]),
                        row[4],
                        row[5],
                        row[6]
                    )

                    copy.write_row(prepared_row)

            inserted += len(rows)
            print(f"Загружено: {inserted:,}")

        # Создаём индексы, аналогичные основным индексам событий
        cur.execute("""
            CREATE INDEX idx_test_uid_timestamp
            ON staging.storage_test_events (uid, timestamp);

            CREATE INDEX idx_test_item_id
            ON staging.storage_test_events (item_id);

            CREATE INDEX idx_test_type_source
            ON staging.storage_test_events (event_type, is_organic);
        """)

        # Получаем фактический размер тестовой таблицы
        cur.execute("""
            SELECT pg_total_relation_size(
                'staging.storage_test_events'
            );
        """)

        size_bytes = cur.fetchone()[0]

        # Рассчитываем предварительный размер полной таблицы событий
        estimated_bytes = (
            size_bytes / inserted * 47_790_449
            if inserted else 0
        )

        print("\nРЕЗУЛЬТАТЫ")
        print("=" * 55)
        print(f"Загружено записей: {inserted:,}")
        print(f"Размер тестовой таблицы: {size_bytes / 1024**2:.2f} MB")
        print(
            "Расчётный размер полной таблицы событий: "
            f"{estimated_bytes / 1024**3:.2f} GB"
        )

        # Удаляем тестовую таблицу после измерения
        cur.execute("""
            DROP TABLE staging.storage_test_events;
        """)

        print("\nТестовая таблица удалена.")
        print("Измерение завершено.")

duck.close()
