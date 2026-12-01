from pathlib import Path
import os
import sys

import duckdb
import psycopg
from dotenv import load_dotenv


# Определяем пути проекта
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "raw" / "yambda_50m"
EVENTS_FILE = DATA / "flat" / "50m" / "multi_event.parquet"

# Настройки импорта
EXPECTED_ROWS = 47_790_449
BATCH_SIZE = 25_000

# Загружаем настройки подключения
load_dotenv(ROOT / ".env")
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("Не найдена DATABASE_URL в файле .env")

if not EVENTS_FILE.exists():
    raise FileNotFoundError(f"Файл не найден: {EVENTS_FILE}")

# Подготавливаем временную директорию
TEMP_DIR = ROOT / "database" / "tmp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

duck = duckdb.connect()
duck.execute(f"SET temp_directory = '{TEMP_DIR.as_posix()}'")

print("=" * 65)
print("ЗАГРУЗКА СОБЫТИЙ YAMBDA")
print("=" * 65)

try:
    with psycopg.connect(DATABASE_URL) as conn:

        # Проверяем структуру таблицы и получаем контрольную точку
        with conn.cursor() as cur:
            cur.execute("""
                ALTER TABLE core.events
                ADD COLUMN IF NOT EXISTS source_row_number BIGINT;
            """)

            cur.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS idx_events_source_row
                ON core.events (source_row_number);
            """)

            cur.execute("""
                SELECT
                    COUNT(*),
                    COALESCE(MAX(source_row_number), 0),
                    COUNT(*) FILTER (
                        WHERE source_row_number IS NULL
                    )
                FROM core.events;
            """)

            total_loaded, checkpoint, null_rows = cur.fetchone()

        conn.commit()

        # Проверяем целостность предыдущей загрузки
        if null_rows:
            raise RuntimeError(
                "Обнаружены записи без source_row_number. "
                "Необходимо проверить таблицу перед продолжением."
            )

        if total_loaded != checkpoint:
            raise RuntimeError(
                f"Обнаружен разрыв в нумерации: "
                f"записей {total_loaded:,}, "
                f"максимальный номер {checkpoint:,}. "
                "Автоматическое продолжение остановлено."
            )

        if checkpoint > EXPECTED_ROWS:
            raise RuntimeError("В таблице больше записей, чем в исходном файле.")

        print(f"Уже загружено: {checkpoint:,}")
        print(f"Осталось загрузить: {EXPECTED_ROWS - checkpoint:,}")

        # Подготавливаем чтение исходного файла
        query = f"""
            SELECT
                uid,
                timestamp,
                item_id,
                is_organic,
                played_ratio_pct,
                track_length_seconds,
                event_type
            FROM read_parquet('{EVENTS_FILE.as_posix()}')
        """

        cursor = duck.execute(query)

        # Пропускаем ранее загруженные строки
        skipped = 0

        while skipped < checkpoint:
            rows = cursor.fetchmany(
                min(BATCH_SIZE, checkpoint - skipped)
            )

            if not rows:
                raise RuntimeError(
                    "Исходный файл закончился раньше контрольной точки."
                )

            skipped += len(rows)

        # Продолжаем загрузку с последней контрольной точки
        loaded = checkpoint

        print("\nНачинаем загрузку...")
        
        while True:
            rows = cursor.fetchmany(BATCH_SIZE)

            if not rows:
                break

            prepared_rows = []

            for row in rows:
                source_row_number = loaded + len(prepared_rows) + 1

                prepared_rows.append((
                    source_row_number,
                    row[0],
                    row[1],
                    row[2],
                    bool(row[3]),
                    row[4],
                    row[5],
                    row[6]
                ))

            # Сохраняем каждый пакет отдельной транзакцией
            with conn.cursor() as cur:
                with cur.copy("""
                    COPY core.events (
                        source_row_number,
                        uid,
                        timestamp,
                        item_id,
                        is_organic,
                        played_ratio_pct,
                        track_length_seconds,
                        event_type
                    ) FROM STDIN
                """) as copy:

                    for row in prepared_rows:
                        copy.write_row(row)

            conn.commit()

            loaded += len(prepared_rows)

            print(
                f"Загружено: {loaded:,} / {EXPECTED_ROWS:,} "
                f"({loaded / EXPECTED_ROWS * 100:.2f}%)"
            )

        # Итоговая проверка
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    COUNT(*),
                    COUNT(DISTINCT source_row_number),
                    MIN(source_row_number),
                    MAX(source_row_number)
                FROM core.events;
            """)

            result = cur.fetchone()

        print("\n" + "=" * 65)
        print("ПРОВЕРКА ЗАГРУЗКИ")
        print("=" * 65)

        print(f"Всего событий: {result[0]:,}")
        print(f"Уникальных номеров строк: {result[1]:,}")
        print(f"Первый номер: {result[2]}")
        print(f"Последний номер: {result[3]}")

        if result[0] != EXPECTED_ROWS:
            raise RuntimeError("Количество событий не совпадает с исходным файлом.")

        if result[1] != EXPECTED_ROWS:
            raise RuntimeError("Обнаружены повторяющиеся номера строк.")

        if result[2] != 1 or result[3] != EXPECTED_ROWS:
            raise RuntimeError("Нарушена последовательность исходных строк.")

        print("\nЗАГРУЗКА СОБЫТИЙ УСПЕШНО ЗАВЕРШЕНА")

finally:
    duck.close()
